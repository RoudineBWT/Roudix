#!/usr/bin/env python3
# roudix-switcher drawn with the Noctalia team's toolkit (see ../roudix-ui).
# Data and local.nix editing come from roudix-switcher.py, extracted by
# extract_core.py into roudix_switcher_core.py. Only the screens live here: an
# option added to the GTK window must be added to build() below too.
import hashlib, os, re, shutil, subprocess, sys, threading, time
from dataclasses import dataclass
from pathlib import Path

_here = Path(__file__).resolve().parent
for _p in (_here.parent / "lib" / "roudix-switcher", _here.parent / "lib", _here.parent / "roudix-ui"):
    sys.path.insert(0, str(_p))
import roudix_switcher_core as core
import roudix_ui as ui

tr, log = core.tr, core.log
APP_ID = "io.roudix.switcher"
HOME = core.HOME_CONFIG_FILE


def plain(text):
    return re.sub(r"<[^>]+>", "", text)


def connect_gtk():
    """GTK draws nothing here, but Gdk lists the screens, Gtk reads the icon
    theme of the session and Pango draws the ASCII logo thumbnails."""
    try:
        import gi
        gi.require_version("Gtk", "4.0")
        gi.require_version("Gdk", "4.0")
        from gi.repository import Gdk, GLib, Gtk
        core.GLib = GLib   # ascii_preview_markup() escapes with it
        Gtk.init_check()  # Gdk aborts the process if used before this
        if Gdk.Display.get_default() is None:
            raise RuntimeError("no display")
        core.Gdk = Gdk
        _gtk.update(Gtk=Gtk, Gdk=Gdk)
    except Exception as e:  # noqa: BLE001 (only "Automatic", bundled icons, no ASCII thumbnails)
        log.warning("No display for GTK: %s", e)


# ── icons and thumbnails ─────────────────────────────────────────────────────
# The host draws files: every icon and preview is resolved to a path here.
_gtk = {}


def icon_themes():
    """The session's icon theme, then roudix-icon-theme: same order as load_icon() in the GTK app."""
    if "themes" not in _gtk:
        themes = []
        if "Gtk" in _gtk:
            Gtk = _gtk["Gtk"]
            themes.append(Gtk.IconTheme.get_for_display(_gtk["Gdk"].Display.get_default()))
            dirs = [d for d in os.environ.get("ROUDIX_ICON_THEME_PREVIEW_PATH", "").split(":")
                    if d and os.path.isdir(os.path.join(d, "Roudix"))]
            if dirs:
                roudix = Gtk.IconTheme()
                roudix.set_search_path(dirs)
                roudix.set_theme_name("Roudix")
                themes.append(roudix)
        _gtk["themes"] = themes
    return _gtk["themes"]


def themed_icon(names):
    """File of the first of these names that a theme ships, or None."""
    names = [names] if isinstance(names, str) else list(names or ())
    for theme in icon_themes():
        Gtk = _gtk["Gtk"]
        for name in names:
            if theme.has_icon(name):
                found = theme.lookup_icon(name, None, 32, 2, Gtk.TextDirection.NONE,
                                          Gtk.IconLookupFlags.FORCE_REGULAR).get_file()
                if found and found.get_path():
                    return found.get_path()
    return None


_ascii_cache = {}


def ascii_thumbnail(path, colors=None):
    """(png, width, height) of an ASCII logo on a terminal-dark card, as the
    GTK app shows it. None if it cannot be drawn."""
    if path not in _ascii_cache:
        try:
            _ascii_cache[path] = _draw_ascii(path, colors)
        except Exception as e:  # noqa: BLE001 (a thumbnail is never worth a crash)
            log.warning("No thumbnail for %s: %s", path, e)
            _ascii_cache[path] = None
    return _ascii_cache[path]


def _draw_ascii(path, colors):
    import cairo, gi
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import PangoCairo

    markup = core.ascii_preview_markup(path, colors)
    if markup is None:
        return None
    # Same text size as the GTK label; drawn 3x larger to stay sharp on HiDPI.
    markup = f'<span font_family="monospace" font_size="2560" line_height="1.0">{markup}</span>'
    scale, pad_x, pad_y, radius = 3, 8, 6, 8

    def layout_on(context):
        layout = PangoCairo.create_layout(context)
        layout.set_markup(markup, -1)
        return layout

    text_w, text_h = layout_on(cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1))).get_pixel_size()
    width, height = text_w + 2 * pad_x, text_h + 2 * pad_y
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width * scale, height * scale)
    cr = cairo.Context(surface)
    cr.scale(scale, scale)
    for x, y, start in ((width - radius, radius, -1), (width - radius, height - radius, 0),
                        (radius, height - radius, 1), (radius, radius, 2)):
        cr.arc(x, y, radius, start * 1.5707963, (start + 1) * 1.5707963)
    cr.close_path()
    cr.set_source_rgb(0x1e / 255, 0x1e / 255, 0x2e / 255)
    cr.fill()
    cr.move_to(pad_x, pad_y)
    cr.set_source_rgb(0.80, 0.84, 0.96)   # text without a $N colour
    PangoCairo.show_layout(cr, layout_on(cr))

    folder = Path(os.environ.get("XDG_CACHE_HOME") or "~/.cache").expanduser() / "roudix-switcher"
    folder.mkdir(parents=True, exist_ok=True)
    # Named after the content: a new palette or logo gives a new file.
    png = folder / f"ascii-{hashlib.sha256(markup.encode()).hexdigest()[:20]}.png"
    if not png.exists():
        tmp = png.with_suffix(".tmp")
        surface.write_to_png(str(tmp))
        tmp.replace(png)
    return str(png), width, height


def light_theme():
    try:
        text = Path("~/.config/roudix-ui/colors.toml").expanduser().read_text()
        r, g, b = bytes.fromhex(re.search(r'(?m)^surface\s*=\s*"#(\w{6})', text).group(1))
        return 0.299 * r + 0.587 * g + 0.114 * b > 128
    except (OSError, AttributeError, ValueError):
        return False


# ── options ──────────────────────────────────────────────────────────────────
@dataclass
class Option:
    id: str
    kind: str            # "one" (pick one), "bool", "many" (list), "text"
    title: str
    read: object         # () -> value in the config files
    write: object        # (value) -> True or an error message
    items: object = None         # () -> choices, for "one" and "many"
    default: object = None       # picked when the value is not among the choices
    shown: object = None         # () -> bool
    relevant: object = None      # () -> bool: compared on apply
    enabled: object = None       # () -> bool
    forced: object = None        # () -> value imposed by the machine, or None
    note: str = ""
    listed: bool = True          # offered by this host (hosts/<n>/local.nix.example)
    normalize: object = None


class Switcher:
    def __init__(self):
        self.app = ui.App(APP_ID, width=1040, height=760, icon=APP_ID)
        self.app.view = self.view
        self.edits = {}                  # option id -> value picked, not yet written
        self.page = self.category = "desktop"
        self.query = self.searched = ""
        self.template_name = self.message = self.error = ""
        self.ask = None                  # (template, new name or None) being managed
        self.running, self.rc, self.mode, self.output = False, None, "boot", []
        self.copied = False
        self.pages = {}                  # page id -> (title, glyph, [option | callable -> nodes])
        self.options = {}
        self.cache = {}
        self.build()

    # ── state ────────────────────────────────────────────────────────────
    def cur(self, oid):
        return self.options[oid].read()

    def val(self, oid):
        """What the window shows: forced, else picked, else read; always one of the choices."""
        o = self.options[oid]
        forced = o.forced() if o.forced else None
        if forced is not None:
            return forced
        value = self.edits[oid] if oid in self.edits else o.read()
        if o.kind == "one":
            ids = [i["id"] for i in o.items()]
            if value not in ids:
                value = o.default if o.default in ids else ids[0]
        return value

    def pick(self, oid, value):
        self.edits[oid] = value
        self.error = ""
        self.app.render()

    def changes(self):
        found = []
        for oid, o in self.options.items():
            if not o.listed or (o.relevant and not o.relevant()):
                continue
            old, new = o.read(), self.val(oid)
            if o.normalize:
                new = o.normalize(new.strip())
            elif o.kind == "text":
                new = new.strip()
            same = {str(v).lower() for v in old} == {str(v).lower() for v in new} if o.kind == "many" else old == new
            if not same:
                found.append((o, old, new))
        return found

    # ── option builders ──────────────────────────────────────────────────
    def add(self, page, option):
        self.options[option.id] = option
        self.pages[page][2].append(option)
        return option

    def one(self, page, key, title, items, default, *, read=None, write=None, active=True, path=None,
            listed=None, **extra):
        """A single choice. active: ignore commented-out lines of local.nix."""
        if read is None:
            if active:
                read = lambda: core.get_active_string_option(key, default, path=path)
                write = write or (lambda v: core.set_active_string_option(key, v, path=path))
            else:
                read = lambda: core.get_string_option(key, default)
                write = write or (lambda v: core.set_string_option(key, v))
        choices = items if callable(items) else (lambda: items)
        return self.add(page, Option(key, "one", title, read, write, choices, default,
                                     listed=core.host_lists(key) if listed is None else listed, **extra))

    def boolean(self, page, key, title, default, *, path=None, listed=None, **extra):
        return self.add(page, Option(key, "bool", title, lambda: core.get_bool_option(key, default, path=path),
                                     lambda v: core.set_bool_option(key, v, path=path),
                                     listed=core.host_lists(key) if listed is None else listed, **extra))

    def toggles(self, page, items, heading=None, **extra):
        items = core.host_filter_items(items)
        if heading and items:
            self.pages[page][2].append(lambda: [ui.label(heading, "heading")])
        for item in items:
            more = dict(extra)
            for name in ("enabled", "forced"):
                if callable(more.get(name)):
                    more[name] = more[name](item["id"])
            self.boolean(page, item["key"], item["name"], item.get("default", False), path=item.get("file"),
                         listed=True, note=item.get("subtitle", ""), **more)

    def many(self, page, key, title, items, *, default=(), path=None, active=True, keep_others=False,
             listed=None, **extra):
        choices = items if callable(items) else (lambda: items)

        def read():
            if active:
                return core.get_active_list_option(key, list(default), path=path)
            return core.get_list_option(key, list(default))

        def write(values):
            if active:
                return core.set_active_list_option(key, values, path=path)
            return core.set_list_option(key, values)

        option = Option(key, "many", title, read, write, choices,
                        listed=core.host_lists(key) if listed is None else listed, **extra)
        option.keep_others = keep_others
        return self.add(page, option)

    def toggle_item(self, option, item_id, on):
        value = list(self.val(option.id))
        offered = [i["id"] for i in option.items()]
        lower = {v.lower() for v in value}
        wanted = [i for i in offered if (i == item_id and on) or (i != item_id and i.lower() in lower)]
        if option.keep_others:
            wanted = [v for v in value if v.lower() not in {i.lower() for i in offered}] + wanted
        self.pick(option.id, wanted)

    def text(self, page, key, title, default, *, path=None, read=None, write=None, **extra):
        return self.add(page, Option(
            key, "text", title, read or (lambda: core.get_active_text_option(key, default, path=path)),
            write or (lambda v: core.set_active_text_option(key, v, path=path)), default=default,
            listed=core.host_lists(key), **extra))

    def heading(self, page, text, shown=None):
        self.pages[page][2].append(lambda: [ui.label(text, "heading")] if not shown or shown() else [])

    def gaming_counter(self):
        apps = [o for o in (self.options.get(i["key"]) for i in core.GAMING_APPS) if o]
        if not apps:
            return []
        if not self.val("roudix.gaming.enable"):
            return [ui.label(tr("Gaming disabled"), "caption")]
        enabled = sum(bool(self.val(o.id)) for o in apps)
        return [ui.label(tr("{enabled}/{len} gaming apps enabled").format(enabled=enabled, len=len(apps)),
                         "caption")]

    def note(self, page, text, shown=None):
        self.pages[page][2].append(lambda: [ui.label(text, "caption")] if not shown or shown() else [])

    # ── every option, page by page (same order as the GTK window) ────────
    def build(self):
        for pid, title, glyph in (
                ("desktop", tr("Desktop"), "device-desktop"), ("noctalia", "Noctalia", "palette"),
                ("gaming", "Gaming", "device-gamepad-2"), ("content_creation", tr("Content Creation"), "video"),
                ("editor", tr("Editor"), "edit"), ("terminal", "Terminal", "terminal-2"),
                ("fastfetch", "Fastfetch", "info-circle"), ("browser", tr("Browser"), "world"),
                ("login_shell", tr("Login Shell"), "prompt"), ("filemanager", tr("File Manager"), "folder"),
                ("default_apps", tr("Default Apps"), "star"), ("chat", tr("Chat Client"), "message"),
                ("apps", tr("Apps"), "apps"), ("drivers", tr("Drivers"), "cpu"), ("system", tr("System"), "settings"),
                ("integration", tr("Integration"), "puzzle"), ("icon_theme", tr("Icon Theme"), "icons")):
            self.pages[pid] = (title, glyph, [])
        self.build_desktop()
        de = lambda: self.val("roudix.desktop.type")
        self.build_gaming()
        self.build_browser()          # before default apps, which lists the ticked browsers
        self.build_apps(de)
        self.build_system()
        self.build_drivers()
        self.build_icons(de)
        self.build_fastfetch()
        self.build_noctalia(de)

    def build_desktop(self):
        c, page = core, "desktop"
        de = lambda: self.val("roudix.desktop.type")
        shell = lambda: self.val("roudix.desktop.shell")
        with_shell = lambda: de() in c.SHELL_SUPPORTED_DE
        poor_gpu = c.wayland_poor_gpu_now()
        current = c.get_current_de()

        def environments():
            items = c.offered_environments(current)
            if poor_gpu:
                items = [i for i in items if i["id"] in ("cinnamon", "xfce")]
            return items

        if poor_gpu:
            self.note(page, tr("This GPU runs Wayland compositors poorly or not at all, so only Cinnamon and Xfce (X11) work. "
                               "Set roudix.desktop.forceCinnamonOnLegacyGpu = false in local.nix to choose another desktop."))
        self.one(page, "roudix.desktop.type", tr("Desktop environment"), environments, "niri",
                 read=c.get_current_de, write=c.set_de,
                 listed=c.host_lists("roudix.desktop.type") or bool(c.switcher_desktops()))
        self.one(page, "roudix.desktop.shell", tr("Graphical shell"), lambda: c.shells_for_de(de()), "noctalia",
                 read=c.get_current_shell, write=c.set_shell, shown=with_shell, relevant=with_shell)
        app_style = lambda: with_shell() and shell() in c.APP_STYLE_SHELLS
        self.one(page, "roudix.desktop.appStyle", tr("Roudix apps style"), c.APP_STYLES, "gtk",
                 shown=app_style, relevant=app_style)
        for did in sorted(c.SCRATCHPAD_SUPPORTED_DE):
            on = lambda did=did: de() == did
            self.boolean(page, c.scratchpad_option_key(did), tr("Scratchpad apps"), False, shown=on, relevant=on,
                         note=c.SCRATCHPAD_NOTE[did])
        # One switch per Nix key; GNOME and Cinnamon each have their own.
        for did, key in c.ROUDIX_THEME_KEYS.items():
            if key in self.options:
                continue
            ids = {d for d, k in c.ROUDIX_THEME_KEYS.items() if k == key}
            on = lambda ids=ids: de() in ids
            self.boolean(page, key, tr("Roudix theme"), True, shown=on, relevant=on,
                         note=tr("Roudix colours for applications. On Cinnamon, also adds the Roudix panel themes."))
        umbriel = lambda: de() == "umbriel"
        self.one(page, "roudix.umbriel.effects", tr("Umbriel effects"), c.UMBRIEL_EFFECTS, "roudix",
                 shown=umbriel, relevant=umbriel)
        self.many(page, "roudix.umbriel.disabledEffects", tr("Umbriel — disable effects"), c.UMBRIEL_DISABLED_EFFECTS,
                  shown=umbriel, relevant=umbriel,
                  note=tr("Checked = switched off, on top of the effects chosen above. If a game "
                          "flips between composition and direct scanout, turn off “Screen” and “Cursor”."))
        def versions_shown():
            used = [de()] if de() in c.LATEST_DE_IDS else []
            if with_shell() and shell() in c.LATEST_SHELL_IDS:
                used.append(shell())
            return any(self.options[c.latest_option_key(x)].listed for x in used)

        self.heading(page, tr("Versions"), versions_shown)
        for component in sorted(c.LATEST_DE_IDS | c.LATEST_SHELL_IDS):
            if component in c.LATEST_DE_IDS:
                on = lambda x=component: de() == x
            else:
                on = lambda x=component: with_shell() and shell() == x
            self.boolean(page, c.latest_option_key(component), c.latest_switch_label(component), False,
                         shown=on, relevant=on, note=c.LATEST_NOTE)

        # Pages that depend on the desktop
        self.one("editor", "roudix.editor", tr("Default editor"), c.EDITORS, "none", active=False)
        self.one("terminal", "roudix.terminal", tr("Default terminal"), c.TERMINALS, "ghostty", active=False)
        self.one("login_shell", "roudix.shell", tr("Login shell"), c.LOGIN_SHELLS, "fish", active=False)
        self.note("login_shell", tr("This is your terminal login shell — not the graphical shell "
                                    "under Desktop (noctalia/dms/caelestia)."))
        self.one("filemanager", "roudix.fileManager", tr("File manager"),
                 lambda: c.file_managers_for_shell(shell()), "nautilus", active=False,
                 relevant=lambda: de() in c.FILE_MANAGER_SUPPORTED_DE)
        self.one("integration", "roudix.desktopIntegration", tr("Keyring & portal backend"), c.DESKTOP_INTEGRATIONS,
                 "gnome", active=False, relevant=lambda: de() in c.DESKTOP_INTEGRATION_SUPPORTED_DE)
        self.note("integration", tr("Only applies to niri, Hyprland, MangoWC and Umbriel — "
                                    "GNOME and KDE always keep their own native stack. "
                                    "With KDE, the GNOME apps (text editor, image viewer, disk utility, "
                                    "default file manager) are swapped for Kate, Gwenview, "
                                    "Partition Manager and Dolphin; adw-gtk3 stays installed."))

    def build_gaming(self):
        c, page = core, "gaming"
        self.boolean(page, "roudix.gaming.enable", "Gaming", False, note=tr("Launchers and tools installed for gaming."))
        master = lambda: self.val("roudix.gaming.enable")
        self.pages[page][2].append(self.gaming_counter)
        self.toggles(page, c.GAMING_APPS, enabled=lambda _i: master)
        self.toggles(page, c.GAMING_EXTRAS, heading="Tweaks")
        mangohud_key = "roudix.gaming.apps.mangohud.enable"
        mangohud = lambda: master() and (mangohud_key not in self.options or self.val(mangohud_key))
        self.one(page, "roudix.gaming.mangohud.defaultPreset", tr("MangoHud — default overlay level"),
                 c.MANGOHUD_PRESETS, "full", enabled=mangohud, relevant=mangohud)
        self.heading(page, tr("MangoHud — FPS limits and labels"),
                     lambda: self.options[c.MANGOHUD_FPS_LIMITS_KEY].listed)
        self.text(page, c.MANGOHUD_FPS_LIMITS_KEY, tr("FPS limits (comma-separated)"), c.MANGOHUD_FPS_LIMITS_DEFAULT,
                  read=c.get_mangohud_fps_limits, write=c.set_mangohud_fps_limits,
                  normalize=c.normalize_fps_limits, enabled=mangohud, relevant=mangohud,
                  note=tr("FPS limits cycle with Shift_L+F1; the first one applies at launch (0 = unlimited). "
                          "Labels replace GPU / CPU in the overlay, leave them empty for the defaults."))
        self.text(page, c.MANGOHUD_GPU_TEXT_KEY, tr("GPU label"), "", enabled=mangohud, relevant=mangohud)
        self.text(page, c.MANGOHUD_CPU_TEXT_KEY, tr("CPU label"), "", enabled=mangohud, relevant=mangohud)

        page = "content_creation"
        self.boolean(page, "roudix.contentCreation.enable", tr("Content Creation"), False)
        cc = lambda: self.val("roudix.contentCreation.enable")
        self.toggles(page, c.CONTENT_CREATION_TOGGLES, enabled=lambda _i: cc)
        self.toggles(page, c.OBS_PLUGINS, heading=tr("OBS plugins"), enabled=lambda _i: cc)
        self.one(page, "roudix.contentCreation.videoEditor", tr("Video editor"), c.VIDEO_EDITORS, "none",
                 active=False, enabled=cc)

    def build_browser(self):
        c, page = core, "browser"
        self.note(page, tr("Pick any number — the first one checked below becomes the "
                           "default (niri's MOD+B shortcut)."))
        self.many(page, "roudix.browsers", tr("Browsers"), c.BROWSERS, active=False)
        self.boolean(page, "roudix.zen.enable", "Zen Browser", False)
        zen = lambda: self.val("roudix.zen.enable")
        self.one(page, "roudix.zen.variant", tr("Zen channel"), c.ZEN_VARIANTS, "twilight", active=False, shown=zen)
        self.boolean(page, "roudix.zen.sine.enable", tr("Sine mod loader"), False, shown=zen)
        sine = lambda: self.val("roudix.zen.sine.enable")
        self.note(page, tr("Native Zen mods and Sine mods can't be active at the same "
                           "time — the list below always targets whichever is on."), lambda: zen() and sine())
        for key, with_sine in (("roudix.zen.mods", False), ("roudix.zen.sine.mods", True)):
            chosen = lambda s=with_sine: sine() == s
            self.many(page, key, tr("Mods") if c.ZEN_MODS else tr("Zen mods"), c.ZEN_MODS, active=False,
                      relevant=chosen, shown=lambda chosen=chosen: zen() and sine() and chosen() and bool(c.ZEN_MODS))
        if not c.ZEN_MODS:
            self.note(page, tr("No mods listed yet — add your mod IDs to ZEN_MODS in the script."), zen)
        self.toggles(page, c.ZEN_TWEAKS, heading=tr("Zen tweaks"), shown=zen, relevant=zen)

        def profiles(key, bases, subtitle):
            current = c.get_active_string_option(key, c.PROFILE_AUTO)
            return c.profile_selector_items(bases, current, subtitle)

        firefox = lambda: "firefox" in self.val("roudix.browsers")
        for key, title, bases, subtitle, on in (
                ("roudix.zen.tweaks.profile", tr("Zen profile for the tweaks"), c.ZEN_PROFILE_BASES,
                 tr("The profile Roudix manages"), zen),
                ("roudix.firefox.tweaks.profile", tr("Firefox profile for the tweaks"), c.FIREFOX_PROFILE_BASES,
                 tr("None: the Firefox tweaks are written nowhere"), firefox)):
            if key == "roudix.firefox.tweaks.profile":
                self.toggles(page, c.FIREFOX_TWEAKS, heading=tr("Firefox tweaks"), shown=firefox, relevant=firefox)
            items = profiles(key, bases, subtitle)
            self.one(page, key, title, items, c.PROFILE_AUTO, shown=on, relevant=on,
                     write=lambda v, k=key: c.set_active_string_option(k, None if v == c.PROFILE_AUTO else v))

    def build_apps(self, de):
        c = core
        page = "default_apps"
        supported = lambda: de() in c.DEFAULT_APPS_SUPPORTED_DE
        self.note(page, tr("Which app opens links, folders, text files, images and videos. "
                           "The file manager, video player, mail client and torrent client "
                           "follow the choice made on their own page."))

        def browsers():
            ticked = self.val("roudix.browsers")
            items = [{"id": c.DEFAULT_APP_AUTO, "name": tr("Automatic"),
                      "subtitle": tr("The first browser ticked on the Browser page (or Zen if it is the only one)")}]
            items += [{"id": b["id"], "name": b["name"]} for b in c.BROWSERS if b["id"] in ticked]
            if self.val("roudix.zen.enable"):
                items.append({"id": "zen", "name": "Zen Browser"})
            return items

        key = "roudix.defaultApps.browser"
        self.one(page, key, tr("Browser for links"), browsers, c.DEFAULT_APP_AUTO, relevant=supported,
                 write=lambda v: c.set_active_string_option(key, None if v == c.DEFAULT_APP_AUTO else v))
        self.one(page, "roudix.defaultApps.textEditor", tr("Text files"), c.DEFAULT_TEXT_EDITORS, "text-editor",
                 relevant=supported)

        self.one("chat", "roudix.matrixClient", tr("Matrix client"), c.MATRIX_CLIENTS, "none", active=False)
        self.one("chat", "roudix.discord", "Discord", c.DISCORD_OPTIONS, "none", active=False)
        self.one("chat", "roudix.telegram", "Telegram", c.TELEGRAM_OPTIONS, "none", active=False)

        page = "apps"
        self.toggles(page, c.APPS_TOGGLES, heading=tr("Optional apps"))
        fluxer_key = next((i["key"] for i in c.APPS_TOGGLES if i["id"] == "fluxer"), "")
        fluxer = lambda: fluxer_key in self.options and self.val(fluxer_key)
        self.one(page, "roudix.apps.fluxer.channel", tr("Fluxer channel"), c.FLUXER_CHANNELS, "stable",
                 shown=fluxer, relevant=fluxer)
        self.one(page, "roudix.videoPlayer", tr("Video player"), c.VIDEO_PLAYERS, "none", active=False)
        self.one(page, "roudix.torrentClient", tr("Torrent client"), c.TORRENT_CLIENTS, "none", active=False)
        self.one(page, "roudix.musicPlayer", tr("Music player"), c.MUSIC_PLAYERS, "none", active=False)
        spotify = lambda: self.val("roudix.musicPlayer") == "spotify"
        self.one(page, "roudix.spicetify.theme", tr("Spicetify theme"), c.SPICETIFY_THEMES, "colorful",
                 shown=spotify, relevant=spotify)
        self.toggles(page, c.SPICETIFY_TOGGLES, heading=tr("Spicetify"), shown=spotify, relevant=spotify)
        self.one(page, "roudix.mailClient", tr("Mail client"), c.MAIL_CLIENTS, "none", active=False)
        self.one(page, "roudix.passwordManager", tr("Password manager"), c.PASSWORD_MANAGERS, "none")
        self.one(page, "roudix.office", tr("Office suite"), c.OFFICE_SUITES, "none")
        self.many(page, "roudix.officeDictionaries", tr("Office dictionaries"), c.OFFICE_DICTIONARIES)

    def build_system(self):
        c, page = core, "system"
        gpu = c.get_string_option("hardware.myGpu", "amd")
        items = [t for t in c.SYSTEM_TOGGLES if t["id"] != "undervoltAmd" or gpu in ("amd", "amd-legacy")]
        keys = {t["id"]: t["key"] for t in items}
        mitigations = lambda: keys["mitigations"] not in self.options or self.val(keys["mitigations"])
        self.toggles(page, items, heading=tr("Toggles"),
                     enabled=lambda i: mitigations if i.startswith("blacklist") else None)
        laptop = lambda: keys["laptop"] in self.options and self.val(keys["laptop"])
        self.one(page, "roudix.laptop.backend", tr("Laptop power backend"), c.LAPTOP_BACKENDS, "tlp",
                 shown=laptop, relevant=laptop)
        self.one(page, "roudix.rgb", tr("RGB backend"), c.RGB_BACKENDS, "none", active=False)
        self.one(page, "roudix.autoupdate.branch", tr("Update branch"), c.BRANCHES, None,
                 read=c.current_repo_branch, write=lambda _v: True)   # written by the rebuild thread
        self.one(page, "roudix.autoupdate.interval", tr("Update check interval"), c.AUTOUPDATE_INTERVALS, "1h")

        res, detected = c.detect_main_screen()
        limine = c.get_active_string_option("roudix.boot.bootloader", "limine") == "limine"
        bios = (not os.path.exists("/sys/firmware/efi")
                or c.get_active_string_option("roudix.boot.biosDevice", "") != "")
        aspect = c.get_active_string_option("roudix.boot.wallpaperAspect", "16x9")
        resolution = c.get_active_string_option("roudix.boot.menuResolution", "auto")
        if detected and detected != aspect:
            note = tr("Your main screen ({res}) looks like {aspect}, but the boot wallpaper is "
                      "{current} — pick {aspect} if you changed screens.").format(
                res=res, aspect=detected.replace("x", ":"), current=aspect.replace("x", ":"))
        elif detected:
            note = tr("Main screen detected: {res}.").format(res=res)
        else:
            note = tr("Could not detect your screen — pick the format closest to your "
                      "main screen (the biggest one).")
        wallpaper = lambda: limine
        self.one(page, "roudix.boot.wallpaperAspect", tr("Boot wallpaper format (Limine)"),
                 c.boot_aspect_items(detected, res), "16x9", shown=wallpaper, relevant=wallpaper, note=note)
        count = c.screen_count()
        if count >= 2 and res and resolution != res:
            note = tr("{count} screens detected: Limine can use the smaller one — pick {res} "
                      "(your main screen) to force the menu and its wallpaper to it.").format(count=count, res=res)
        else:
            note = tr("Only useful with several screens of different sizes. If the firmware "
                      "doesn't offer the resolution, Limine falls back to another one.")
        self.one(page, "roudix.boot.menuResolution", tr("Limine menu resolution"),
                 c.boot_resolution_items(res, resolution), "auto", shown=wallpaper, relevant=wallpaper, note=note)

        plymouth = {t["id"]: t["key"] for t in c.PLYMOUTH_TOGGLES}
        splash = lambda: plymouth["enable"] not in self.options or self.val(plymouth["enable"])
        self.one(page, "roudix.boot.plymouth.theme", tr("Boot splash (Plymouth)"), c.PLYMOUTH_THEMES, "roudix",
                 enabled=splash)
        self.toggles(page, c.PLYMOUTH_TOGGLES, enabled=lambda i: splash if i == "quiet" else None)

        boot = {t["id"]: t["key"] for t in c.BOOT_SECURITY_TOGGLES}
        on = lambda i: boot[i] in self.options and self.val(boot[i])
        uefi = lambda: not bios

        def boot_enabled(item_id):
            if item_id == "autoKeys":
                return lambda: boot["secureBoot"] not in self.options or on("secureBoot")
            if item_id == "eacBootOrder":
                return lambda: on("eac")

        def boot_forced(item_id):      # the EAC entry is Limine-only
            if item_id in ("eac", "eacBootOrder") and not limine and not bios:
                return lambda: False

        self.toggles(page, c.BOOT_SECURITY_TOGGLES, heading=tr("Secure Boot and EAC (experimental)"),
                     shown=uefi, relevant=uefi, enabled=boot_enabled, forced=boot_forced)
        eac = lambda: limine and not bios and "eac" in boot and on("eac")
        self.one(page, "roudix.boot.eac.vendor", tr("EAC kernel"), c.EAC_VENDORS, "opensuse", shown=eac, relevant=eac)
        self.note(page, tr("Create and enroll the sbctl keys before turning Secure Boot on in the firmware "
                           "(docs/secure-boot-eac.md). Epic has not confirmed that EAC accepts this setup yet."), uefi)
        self.toggles(page, c.PIPEWIRE_TOGGLES, heading=tr("Audio (PipeWire)"))
        self.toggles(page, c.TUNING_MASTER, heading=tr("System tuning"))
        master_key = next(t["key"] for t in c.TUNING_MASTER if t["id"] == "enable")
        tuning = lambda: master_key not in self.options or self.val(master_key)
        self.toggles(page, c.TUNING_TOGGLES, enabled=lambda _i: tuning, relevant=tuning)

    def build_drivers(self):
        c, page = core, "drivers"
        nvidia = c.get_string_option("hardware.myGpu", "amd") == "nvidia"
        self.toggles(page, c.DRIVERS_MESA_TOGGLES, heading=tr("Mesa"))
        mesa_key = next((t["key"] for t in c.DRIVERS_MESA_TOGGLES if t["id"] == "mesaGit"), "")
        mesa = lambda: mesa_key in self.options and self.val(mesa_key)
        self.one(page, "roudix.mesa.gitSource", tr("Mesa-git source"), c.MESA_GIT_SOURCES, "chaotic",
                 enabled=mesa, relevant=mesa,
                 listed=c.host_lists("roudix.mesa.gitSource", "roudix.mesa.useGit"))
        if not nvidia:
            return
        keys = {t["id"]: t["key"] for t in c.DRIVERS_NVIDIA_TOGGLES}
        on = lambda i: keys.get(i) in self.options and self.val(keys[i])

        def enabled(item_id):
            if item_id in ("nvidiaOpen", "nvidiaBeta"):
                return lambda: not on("nvidiaLegacy")
            if item_id == "nvidiaLegacy":
                return lambda: on("nvidiaLegacy") or not on("nvidiaOpen")

        self.toggles(page, c.DRIVERS_NVIDIA_TOGGLES, heading="Nvidia", enabled=enabled)
        self.one(page, "hardware.nvidiaDriverSource", tr("Nvidia driver source"), c.NVIDIA_DRIVER_SOURCES, "chaotic",
                 enabled=lambda: not on("nvidiaLegacy"),
                 listed=c.host_lists("hardware.nvidiaDriverSource", "hardware.myGpu"))
        legacy = lambda: on("nvidiaLegacy")
        self.one(page, "hardware.nvidiaLegacyBranch", tr("Nvidia legacy driver branch"), c.NVIDIA_LEGACY_BRANCHES,
                 "580", enabled=legacy, relevant=legacy,
                 listed=c.host_lists("hardware.nvidiaLegacyBranch", "hardware.nvidiaLegacy"))
        self.note(page, tr("The precompiled Nvidia module only exists for a Chaotic-Nyx kernel on the stable "
                           "driver. With any other kernel, the beta driver or the nixpkgs source, the module "
                           "is built locally and rebuilds take longer. The kernel itself is chosen in "
                           "Roudix Kernel Switcher."))

    def build_icons(self, de):
        c, page = core, "icon_theme"
        wm = lambda: de() in c.DESKTOP_INTEGRATION_SUPPORTED_DE
        installable = [dict(i, subtitle=c.ICON_THEME_INSTALL_SUBTITLES.get(i["id"], i["subtitle"]))
                       for i in c.ICON_THEMES]
        self.many(page, "roudix.iconThemeInstall", tr("Icon themes to install"), installable, active=False,
                  keep_others=True,
                  note=tr("Installed next to the default one so you can switch between them in "
                          "your desktop's own settings (GNOME Tweaks, System Settings, nwg-look...) "
                          "without a rebuild. The default theme is always installed."))
        detected = c.scan_icon_themes()
        curated = []
        for item in c.ICON_THEMES:
            preview = c.curated_icon_theme_preview(item["id"])
            curated.append(dict(item, icon=preview) if preview else item)
        self.one(page, "roudix.iconTheme", tr("Icon theme"), curated + detected, "roudix", active=False, shown=wm)
        if detected:
            self.note(page, tr("{len} additional theme(s) detected on the system (a package you added "
                               "by hand, or dropped into ~/.icons).").format(len=len(detected)), wm)
        self.note(page, tr("Only applies to niri, Hyprland, MangoWC and Umbriel — "
                           "GNOME and KDE keep their own native icon picker. With Tela, "
                           "the first recolor happens on the next Noctalia theme/accent change."), wm)

    def build_fastfetch(self):
        c, page = core, "fastfetch"
        self.toggles(page, c.FASTFETCH_MAIN_TOGGLES)
        keys = {t["id"]: t["key"] for t in
                c.FASTFETCH_MAIN_TOGGLES + c.FASTFETCH_FOOTER_TOGGLES + c.FASTFETCH_RANDOM_TOGGLES}
        on = lambda i, fallback: self.val(keys[i]) if keys.get(i) in self.options else fallback
        nix = lambda: on("fastfetchNix", True)
        self.note(page, tr("Turn it off to keep your own ~/.config/fastfetch/config.jsonc: "
                           "Roudix then only installs fastfetch."))

        def pick(key, title, items, default, shown=nix):
            self.one(page, key, title, items, default, path=HOME, shown=shown, relevant=shown)

        pick("roudix.fastfetch.preset", tr("Layout preset"), c.FASTFETCH_PRESETS, "roudix")
        pick("roudix.fastfetch.tracker", tr("Install age"), c.FASTFETCH_TRACKERS, "challenge")
        self.toggles(page, c.FASTFETCH_FOOTER_TOGGLES, heading=tr("Footer"), shown=nix, relevant=nix)
        footer = lambda: nix() and on("footer", True)
        self.text(page, c.FASTFETCH_FOOTER_TEXT_KEY, tr("Footer text"), c.FASTFETCH_FOOTER_TEXT_DEFAULT, path=HOME,
                  shown=footer, relevant=footer,
                  note=tr("Your own text on the last line of fastfetch. Leave it empty for a blank line."))
        pick("roudix.fastfetch.logo.type", tr("Logo type"), c.FASTFETCH_LOGO_TYPES, "ascii")
        self.toggles(page, c.FASTFETCH_RANDOM_TOGGLES, heading=tr("Logo effects"), shown=nix, relevant=nix)
        png = lambda: self.val("roudix.fastfetch.logo.type") == "png"
        random = lambda: on("fastfetchRandom", False)
        # The GTK app hides the logo lists with random logos but still compares them.
        for key, title, items, is_png in (
                ("roudix.fastfetch.logo.ascii", tr("ASCII logo"), c.FASTFETCH_ASCII_LOGOS, False),
                ("roudix.fastfetch.logo.png", tr("PNG logo"), c.FASTFETCH_PNG_LOGOS, True)):
            kind = lambda p=is_png: nix() and png() == p
            self.one(page, key, title, items, "roudix", path=HOME, relevant=kind,
                     shown=lambda kind=kind: kind() and not random())
        pick("roudix.fastfetch.logo.imageProtocol", tr("Image protocol"), c.FASTFETCH_IMAGE_PROTOCOLS,
             "kitty-direct", lambda: nix() and png())

    def build_noctalia(self, de):
        c, page = core, "noctalia"
        here = lambda: de() in c.NOCTALIA_SUPPORTED_DE and self.val("roudix.desktop.shell") == "noctalia"
        managed = lambda: self.val("roudix.noctalia.mode") == "home-manager"
        both = lambda: here() and managed()
        self.one(page, "roudix.noctalia.template", tr("Settings template"), c.noctalia_template_items, "roudix",
                 path=HOME, relevant=here)
        self.one(page, "roudix.noctalia.mode", tr("Who manages the config"), c.NOCTALIA_MODES, "home-manager",
                 path=HOME, relevant=here)
        screen = lambda: c.noctalia_template_uses_screen(self.val("roudix.noctalia.template"))
        screens = c.noctalia_screen_items(c.get_noctalia_output())
        self.one(page, "roudix.noctalia.output", tr("Screen for the widgets"), screens, "auto",
                 read=c.get_noctalia_output, write=c.set_noctalia_output, shown=screen,
                 relevant=lambda: here() and screen())
        self.toggles(page, c.NOCTALIA_TOGGLES, heading=tr("Appearance"), relevant=here)
        features = [{"id": "template", "name": tr("Template")}, {"id": "true", "name": tr("On")},
                    {"id": "false", "name": tr("Off")}]
        self.heading(page, tr("Features"), lambda: managed() and any(
            self.options[f"roudix.noctalia.features.{n}"].listed for n, _t in c.NOCTALIA_FEATURES))
        for name, title in c.NOCTALIA_FEATURES:
            self.one(page, f"roudix.noctalia.features.{name}", title, features, "template",
                     read=lambda n=name: c.get_noctalia_feature(n),
                     write=lambda v, n=name: c.set_noctalia_feature(n, v), shown=managed, relevant=both)
        radii = [{"id": r, "name": tr("Template") if r == "template" else r} for r in c.NOCTALIA_RADII]
        radius = c.get_noctalia_radius()
        if radius not in c.NOCTALIA_RADII:
            radii.append({"id": radius, "name": radius})
        self.one(page, "roudix.noctalia.cornerRadius", tr("Noctalia corner radius"), radii, "template",
                 read=c.get_noctalia_radius, write=c.set_noctalia_radius, shown=managed, relevant=both)
        self.many(page, "roudix.noctalia.systemMonitor", tr("System monitor in the bar"), c.NOCTALIA_MONITORS,
                  path=HOME, shown=managed, relevant=both)
        self.pages[page][2].append(self.template_nodes)
        self.many(page, "roudix.noctalia.guiOwned", tr("Keep when the template changes"), c.NOCTALIA_KEEP,
                  default=c.NOCTALIA_GUI_OWNED_DEFAULT, path=HOME, keep_others=True, shown=managed, relevant=both)
        self.note(page, tr("Theme and wallpapers are not part of the template: change them live in Noctalia's "
                           "Settings, no rebuild needed, and a rebuild never overwrites them."))

    # ── your own Noctalia templates ──────────────────────────────────────
    def my_templates(self):
        root = core.NOCTALIA_USER_TEMPLATES_DIR
        try:
            return sorted(n for n in os.listdir(root) if os.path.isdir(os.path.join(root, n)))
        except OSError:
            return []

    def template_nodes(self):
        if not core.host_lists("roudix.noctalia.template"):
            return []
        nodes = [ui.label(tr("Your own template"), "heading"),
                 ui.label(self.message or tr("Saves the current Noctalia setup (without theme and wallpaper) "
                                             "to a folder git ignores."), "caption"),
                 ui.row(ui.entry(self.template_name, lambda v: setattr(self, "template_name", v),
                                 placeholder=tr("Name"), key="template-name"),
                        ui.button(tr("Save"), lambda: self.save_template()),
                        ui.button(tr("Copy"), lambda: self.save_template(self.val("roudix.noctalia.template")))),
                 ui.label(tr("Copy the selected template instead") + " — "
                          + tr("To edit its files, under the name above"), "caption")]
        names = self.my_templates()
        if names:
            nodes.append(ui.label(tr("Manage your templates"), "heading"))
        for name in names:
            nodes.append(ui.row(ui.label(name, grow=True),
                                ui.button(tr("Rename"), lambda n=name: self.ask_template(n, n), glyph="pencil"),
                                ui.button(tr("Remove"), lambda n=name: self.ask_template(n, None), glyph="trash")))
        return [ui.card(*nodes)]

    def helper(self, args):
        try:
            r = subprocess.run(["roudix-noctalia-save", *args], capture_output=True, text=True, timeout=30)
            ok, self.message = r.returncode == 0, (r.stdout if r.returncode == 0 else r.stderr).strip()
        except (OSError, subprocess.SubprocessError) as e:
            ok, self.message = False, str(e)
        return ok

    def save_template(self, source=None):
        name = self.template_name.strip()
        if self.helper([name] + (["--from", source] if source else [])):
            self.template_name = ""
        self.app.render()

    def ask_template(self, name, new):
        self.ask, self.template_new = (name, new), new
        self.go("template")

    def page_template(self):
        name, new = self.ask
        rename = new is not None
        nodes = [ui.label(name)]
        if rename:
            nodes.append(ui.row(ui.entry(self.template_new, lambda v: setattr(self, "template_new", v), key="rename")))

        def confirm():
            target = (self.template_new or "").strip() if rename else None
            if target != name:
                selected = self.val("roudix.noctalia.template")
                if self.helper([name, "--remove" if target is None else f"--rename={target}"]) and selected == name:
                    self.edits["roudix.noctalia.template"] = target or "roudix"
            self.go("noctalia")

        title = tr("Rename template") if rename else tr("Remove template?")
        buttons = ui.row(ui.label("", grow=True), ui.button(tr("Cancel"), lambda: self.go("noctalia")),
                         ui.button(tr("Rename") if rename else tr("Remove"), confirm,
                                   "primary" if rename else "destructive"))
        return ui.page(title, nodes + [buttons], name="template", back=lambda: self.go("noctalia"))

    # ── screens ──────────────────────────────────────────────────────────
    def go(self, page):
        self.page = page
        self.app.render()

    def view(self):
        # The category left open may no longer apply (other desktop or shell picked).
        shown = [pid for pid in self.pages if self.page_visible(pid)]
        if self.category not in shown and shown:
            if self.page == self.category:
                self.page = shown[0]
            self.category = shown[0]
        if self.page in self.pages:
            screen = self.page_options(self.page)
        else:
            screen = getattr(self, "page_" + self.page)()
        screen["sidebar"] = self.sidebar(shown)
        return screen

    def sidebar(self, shown):
        nodes = [ui.row(ui.entry(self.query, lambda v: setattr(self, "query", v),
                                 placeholder=tr("Search options…"), key="search"),
                        ui.button("", self.search, glyph="search"))]
        for pid in shown:
            title, glyph, _entries = self.pages[pid]
            nodes.append(ui.button(title, lambda p=pid: self.open_category(p),
                                   "primary" if pid == self.page else "ghost", glyph=glyph, align="start"))
        if self.running or self.rc is not None:
            nodes.append(ui.button(tr("Rebuild in progress") if self.running else "Log", lambda: self.go("run"),
                                   "primary" if self.page == "run" else "ghost", glyph="file-text", align="start"))
        return nodes

    def open_category(self, pid):
        self.category = pid
        self.error = ""
        self.go(pid)

    def leave(self):
        """Back to the category left open, from the review and log screens."""
        self.go(self.category)

    def visible(self, option):
        return option.listed and (not option.shown or bool(option.shown()))

    def page_visible(self, pid):
        de = self.val("roudix.desktop.type")
        limits = {"integration": core.DESKTOP_INTEGRATION_SUPPORTED_DE, "default_apps": core.DEFAULT_APPS_SUPPORTED_DE,
                  "filemanager": core.FILE_MANAGER_SUPPORTED_DE}
        if pid in limits and de not in limits[pid]:
            return False
        if pid == "noctalia" and not (de in core.NOCTALIA_SUPPORTED_DE
                                      and self.val("roudix.desktop.shell") == "noctalia"):
            return False
        options = [e for e in self.pages[pid][2] if isinstance(e, Option)]
        return any(o.listed for o in options)

    def apply_action(self):
        return [ui.button(tr("Apply & Rebuild"), self.review, "primary", not self.running)]

    def page_search(self):
        return ui.page(tr("Search options…"), self.results(), name="search", actions=self.apply_action(),
                       back=self.leave)

    def search(self):
        self.searched = self.query.strip()
        self.go("search" if self.searched else self.category)

    def results(self):
        words = core._fold(self.searched).split()
        found = []
        for pid, (title, _glyph, entries) in self.pages.items():
            if not self.page_visible(pid):
                continue
            for o in entries:
                if not isinstance(o, Option) or not self.visible(o):
                    continue
                choices = o.items() if o.items else []
                text = core._fold(" ".join([title, o.title, o.id, o.note]
                                           + [f"{i.get('name', '')} {i.get('subtitle', '')}" for i in choices]))
                if all(w in text for w in words):
                    found.append(ui.button(f"{title} → {o.title}", lambda p=pid: self.open_category(p)))
        found = found[:core.SEARCH_MAX_RESULTS] or [ui.label(tr("No results"), "heading"),
                                                     ui.label(tr("Try a different word."), "caption")]
        return [ui.card(*found)]

    def page_options(self, pid):
        title, _glyph, entries = self.pages[pid]
        nodes = [ui.label(self.error, "error")] if self.error else []
        for entry in entries:
            if not isinstance(entry, Option):
                nodes += entry()
            elif self.visible(entry):
                nodes.append(getattr(self, "draw_" + entry.kind)(entry))
        return ui.page(title, nodes, name=pid, actions=self.apply_action())

    def icon(self, item):
        """What goes before an item's name: app icon, picture preview, ASCII thumbnail."""
        nodes = []
        name = item.get("icon")
        if name:
            # Themed first (as load_icon() in the GTK app), then the bundled art.
            source = themed_icon(core.APP_ICON_THEME_NAMES.get(item["id"]))
            if not source:
                bundled = os.path.join(core.ICONS_DIR, "light" if light_theme() else "dark", name)
                if os.path.isabs(name) or not name.endswith(".svg"):
                    source = themed_icon(name) or name
                else:
                    source = bundled if os.path.isfile(bundled) else name.removesuffix(".svg")
            nodes.append(ui.image(source, 32))
        if item.get("preview"):
            path = os.path.join(item.get("preview_dir", core.PLYMOUTH_PREVIEW_DIR), item["preview"])
            if os.path.isfile(path):
                # Logos are shown whole in a square, wallpapers and overlays in 16:9.
                nodes.append(ui.image(path, 72 if item.get("preview_contain") else 128, 72))
        if item.get("ascii_preview"):
            drawn = ascii_thumbnail(os.path.join(item.get("preview_dir", core.FASTFETCH_DIR), item["ascii_preview"]),
                                    item.get("ascii_colors"))
            if drawn:
                nodes.append(ui.image(*drawn))
        return nodes

    def draw_one(self, o):
        value, active = self.val(o.id), not o.enabled or bool(o.enabled())
        items = o.items()
        head = [ui.label(o.title, "heading")] + ([ui.label(o.note, "caption")] if o.note else [])
        pictured = ("icon", "preview", "ascii_preview")
        if all(not i.get("subtitle") and not any(i.get(k) for k in pictured) for i in items) and len(items) <= 4:
            ids = [i["id"] for i in items]
            return ui.card(*head, ui.segmented([i["name"] for i in items], ids.index(value),
                                               lambda n: self.pick(o.id, ids[n]), active))
        rows = []
        for item in items:
            chosen = item["id"] == value
            line = ui.row(*self.icon(item), ui.label(item["name"], grow=True),
                          ui.button("", lambda i=item["id"]: self.pick(o.id, i),
                                    "primary" if chosen else None, active,
                                    glyph="check" if chosen else "circle"))
            subtitle = item.get("subtitle")
            rows.append(ui.column(line, ui.label(subtitle, "caption")) if subtitle else line)
        return ui.card(*head, *rows)

    def draw_bool(self, o):
        active = (not o.enabled or bool(o.enabled())) and not (o.forced and o.forced() is not None)
        line = ui.row(ui.label(o.title, grow=True), ui.toggle(self.val(o.id), lambda v: self.pick(o.id, v), active))
        return ui.column(line, ui.label(o.note, "caption")) if o.note else line

    def draw_many(self, o):
        value = {v.lower() for v in self.val(o.id)}
        active = not o.enabled or bool(o.enabled())
        nodes = [ui.label(o.title, "heading")] + ([ui.label(o.note, "caption")] if o.note else [])
        for item in o.items():
            line = ui.row(*self.icon(item), ui.label(item["name"], grow=True),
                          ui.toggle(item["id"].lower() in value,
                                    lambda on, i=item["id"]: self.toggle_item(o, i, on), active))
            subtitle = item.get("subtitle")
            nodes.append(ui.column(line, ui.label(subtitle, "caption")) if subtitle else line)
        return ui.card(*nodes)

    def draw_text(self, o):
        active = not o.enabled or bool(o.enabled())
        field = [ui.entry(self.val(o.id), lambda v: self.edits.__setitem__(o.id, v), enabled=active, key=o.id)]
        if o.default:
            field.append(ui.button("", lambda: self.pick(o.id, o.default), enabled=active, glyph="arrow-back-up"))
        nodes = [ui.label(o.title, "heading")] + ([ui.label(o.note, "caption")] if o.note else [])
        return ui.card(*nodes, ui.row(*field))

    # ── apply ────────────────────────────────────────────────────────────
    def describe(self, option, old, new):
        if option.kind == "bool":
            return f"{option.title}: {tr('enabled') if new else tr('disabled')}"
        if option.kind == "many":
            return f"{option.title}: {', '.join(new) or tr('none')}"
        return f"{option.title}: {old or tr('none')} → {new or tr('none')}"

    def review(self):
        self.error = ""
        if not self.changes():
            self.error = tr("No changes to apply")
            return self.leave()
        self.go("review")

    def page_review(self):
        changes = self.changes()
        desktop = any(o.id == "roudix.desktop.type" for o, _old, _new in changes)
        body = (tr("Changing the desktop is applied at the next boot only: the new "
                   "generation is prepared now, nothing changes until you restart.") if desktop else
                tr("Apply now switches your running session immediately (a few things, "
                   "like the desktop/shell, only fully take effect after you log out). "
                   "Apply at next boot just prepares the new generation — nothing "
                   "changes until you restart."))
        buttons = [ui.label("", grow=True), ui.button(tr("Cancel"), self.leave),
                   ui.button(tr("Apply at Next Boot"), lambda: self.apply("boot"), "primary" if desktop else None)]
        if not desktop:
            buttons.append(ui.button(tr("Apply Now"), lambda: self.apply("switch"), "primary"))
        nodes = [ui.card(*[ui.label(self.describe(*change)) for change in changes]), ui.label(body), ui.row(*buttons)]
        return ui.page(tr("Apply changes?"), nodes, name="review", back=self.leave)

    def apply(self, mode):
        if self.running:
            return
        branch = None
        for option, old, new in self.changes():
            if option.id == "roudix.desktop.type":
                mode = "boot"    # never swap the desktop under a running session
            if option.id == "roudix.autoupdate.branch":
                branch = new     # written once git has switched (run_rebuild)
                continue
            result = option.write(new)
            if result is not True:
                self.error = plain(tr("<span color='red'>Error writing {name} config: "
                                      "{markup_escape_text}</span>")).format(name=option.title,
                                                                             markup_escape_text=result)
                return self.leave()
        self.edits = {}
        self.running, self.rc, self.mode, self.output = True, None, mode, []
        self.copied = False
        core.reset_log()
        self.go("run")
        # Not a daemon thread: closing the window must not cut a rebuild short.
        threading.Thread(target=self.run_rebuild, args=(mode, branch)).start()

    def say(self, line):
        core.log.info(line)
        self.output.append(line)
        self.app.render()

    def run_rebuild(self, mode, branch):
        rc = -1
        try:
            if branch:
                self.say(tr("Switching to branch {new_branch}…").format(new_branch=branch))
                ok, message = core.switch_repo_branch(branch)
                if not ok:
                    self.say(tr("✗ Could not switch to {new_branch}: {msg}").format(new_branch=branch, msg=message))
                    return
                self.say(tr("✓ Repository on branch {new_branch}.").format(new_branch=branch))
                if message:
                    self.say(f"⚠ {message}")
                result = core.write_branch_option(branch)
                if result is not True:
                    self.say(tr("⚠ Branch not written to local.nix: {res}").format(res=result))
            cmd = ["nh", "os", mode, "--elevation-strategy", "pkexec", "--accept-flake-config",
                   f"path:{core.NH_FLAKE}"]
            self.say(f"{tr('Running')}: {' '.join(cmd)}")
            drawn = 0.0
            with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, errors="replace") as proc:
                for raw in proc.stdout:
                    line = ui.terminal_line(raw).strip()
                    if line:
                        log.info(line)
                        self.output.append(line)
                        if time.monotonic() - drawn > 0.1:     # nh redraws its timers constantly
                            drawn = time.monotonic()
                            self.app.render()
            rc = proc.returncode
        except Exception as e:  # noqa: BLE001
            log.exception("Unexpected error during rebuild.")
            self.output.append(tr("✗ Unexpected error: {e}").format(e=e))
        finally:
            self.rc, self.running = rc, False
            if rc == 0:
                self.say(tr("✓ Rebuild completed and applied to your running session.") if mode == "switch"
                         else tr("✓ Rebuild completed successfully. Reboot to apply changes."))
            else:
                self.say(tr("✗ Rebuild failed (exit code {returncode}).").format(returncode=rc))
            # A rebuild takes minutes: the user has often gone elsewhere.
            if rc != 0:
                self.notify(tr("Rebuild failed"), tr("Open the app to see the log."))
            else:
                self.notify(tr("Rebuild finished"), tr("Restart to apply your changes.") if mode == "boot"
                            else tr("Your changes are applied."))

    def page_run(self):
        nodes = [ui.label(tr("Log copied to clipboard"), "caption")] if self.copied else []
        nodes.append(ui.label("\n".join(self.output[-200:]), "caption"))
        actions = [ui.button("", self.copy_log, glyph="copy")]
        if not self.running and self.rc == 0 and self.mode == "boot":
            nodes.append(ui.card(
                ui.label(tr("Restart now?"), "heading"),
                ui.label(tr("The new generation is ready. Restart now to apply your changes, "
                            "or later — nothing changes until you restart.")),
                ui.row(ui.label("", grow=True), ui.button(tr("Later"), self.leave),
                       ui.button(tr("Restart Now"), lambda: subprocess.Popen(["systemctl", "reboot"]), "primary"))))
        back = None if self.running else (self.leave)
        return ui.page(tr("Apply & Rebuild"), nodes, name="run", actions=actions, back=back, follow=True)

    def copy_log(self):
        if shutil.which("wl-copy"):
            subprocess.run(["wl-copy"], input="\n".join(self.output), text=True, check=False)
            self.copied = True
            self.app.render()

    def notify(self, title, text):
        if shutil.which("notify-send"):
            subprocess.run(["notify-send", "-a", tr("Roudix — Customizer"), "-i", APP_ID, title, text], check=False)


def main():
    core.setup_logging()
    log.info("=== Roudix Switcher started (Noctalia) ===")
    connect_gtk()
    switcher = Switcher()
    rc = switcher.app.run()
    # The window cannot refuse to close: tell the user what happens next.
    if switcher.running:
        switcher.notify(tr("Rebuild in progress"), "")
        for thread in threading.enumerate():
            if thread is not threading.current_thread() and not thread.daemon:
                thread.join()
    elif switcher.changes():
        switcher.notify(tr("Discard unapplied changes?"), tr("You changed some options but haven't applied them yet."))
    return rc


if __name__ == "__main__":
    sys.exit(main())
