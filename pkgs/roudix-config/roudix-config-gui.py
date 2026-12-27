#!/usr/bin/env nix-shell
#! nix-shell -i python3 -p "python3.withPackages (ps: [ ps.pygobject3 ])" gtk4 libadwaita gobject-introspection adwaita-icon-theme
"""roudix-config-gui — GTK4/libadwaita front-end of roudix-config (Umbriel, Niri, MangoWC).

Same engine as the TUI (roudix_config_core.py): everything it manages lives in
one marked block of your own modules/home/<compositor>-custom.nix; what is outside
the block is yours and never touched. Pages: window rules, screens &
workspaces, keybinds, curated settings (gaps, corners, blur, animations, touchpad,
cursor...), and the -custom.nix file itself. A Rebuild button runs `nh os switch`
in a terminal window.

Launch it inside your session (so open windows and outputs are live):
    roudix-config   (or pkgs/roudix-config/roudix-config-gui.py from a checkout)
Then rebuild and reload the config (Mod+Shift+R).
"""
from __future__ import annotations

import copy
import re
import sys
import os
import threading
from pathlib import Path

_here = Path(__file__).resolve().parent
for _p in (_here.parent / "lib" / "roudix-config", _here):  # package layout, then checkout
    sys.path.insert(0, str(_p))

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from roudix_config_backends import BACKENDS, PAD_LAYOUTS
from roudix_config_core import (  # noqa: E402
    PLACEMENTS, TRANSFORMS, availability, use_wm, prefetch_refs, needs_wm, desktop_type, tr, backend, bind_action, blur_label, bootstrap, build_rule, capture_label,
    build_sources, custom_path, effective_binds, effective_outputs, get_overrides, list_desktop_apps,
    list_outputs, list_outputs_full, list_windows, load_data, load_live, load_seen, nix_parse_check, screen_names,
    placement_label, remember_windows, reset_override, rule_preview, rule_summary, save_binds_override,
    save_data, save_output_override, set_bind,
    changed_bind_keys, delete_bind as delete_bind_override, edit_bind as edit_bind_override, binds_frozen,
    build_pad, pad_summary, save_pad,
)
from roudix_config_core import (  # noqa: E402
    effective_settings, reset_setting, set_setting_override, settings_catalog, spawn_rebuild,
)
from roudix_config_backends import GROUPS, mode_from_string  # noqa: E402
from roudix_config_core import _same, tr_noop  # noqa: E402

APP_ID = "io.roudix.config"
UNSET = tr("(unchanged)")

# Sidebar categories of the Settings pages: (catalog group id, icon).
CATEGORIES = [
    ("look", "preferences-desktop-appearance-symbolic"),
    ("titlebar", "window-new-symbolic"),
    ("layout", "view-grid-symbolic"),
    ("anim", "media-playback-start-symbolic"),
    ("input", "input-mouse-symbolic"),
    ("behavior", "preferences-system-symbolic"),
]
GROUP_HINTS = {
    "look": tr_noop("Borders, corners, blur and shadows of your windows."),
    "titlebar": tr_noop("Minimize, maximize and close buttons. Tiled windows have no minimize button."),
    "layout": tr_noop("How windows are placed and sized on screen."),
    "anim": tr_noop("Movement and transitions."),
    "input": tr_noop("Mouse, touchpad, keyboard and cursor."),
    "behavior": tr_noop("How the desktop reacts to what you do."),
}
SEARCH_LIMIT = 60

# Friendly names for the raw values of "choice" settings.
VALUE_LABELS = {
    "never": tr_noop("Never"), "always": tr_noop("Always"), "hover": tr_noop("On hover"),
    "on_overflow": tr_noop("Only when needed"), "on-overflow": tr_noop("Only when needed"),
    "flat": tr_noop("Flat"), "adaptive": tr_noop("Adaptive"), "off": tr_noop("Off"),
    "carousel": tr_noop("Carousel"), "grid": tr_noop("Grid"), "compact": tr_noop("Compact"), "icons": tr_noop("Icons"),
    "negotiated": tr_noop("If the app asks"), "on": tr_noop("On"), "forced": tr_noop("Always"),
    "left": tr_noop("Left"), "right": tr_noop("Right"), "center": tr_noop("Center"),
    "sloppy": tr_noop("Sloppy"), "scrolling": tr_noop("Scrolling"), "dwindle": tr_noop("Dwindle"),
    "master": tr_noop("Master and stack"), "stacking": tr_noop("Stacking"),
    "button-areas": tr_noop("Button areas"), "clickfinger": tr_noop("Number of fingers"),
    "no-scroll": tr_noop("No scrolling"), "two-finger": tr_noop("Two fingers"),
    "edge": tr_noop("Along the edge"), "on-button-down": tr_noop("With a button held"),
    "left-middle-right": tr_noop("Left, middle, right"), "left-right-middle": tr_noop("Left, right, middle"),
    "normal": tr_noop("Normal"), "tabbed": tr_noop("Tabbed"), "slide": tr_noop("Slide"), "zoom": tr_noop("Zoom"),
    "vertical": tr_noop("Vertical"), "horizontal": tr_noop("Horizontal"),
}


def value_label(v) -> str:
    if v in VALUE_LABELS:
        return tr(VALUE_LABELS[v])
    s = str(v)
    if isinstance(v, str) and v[:1].isalpha():       # raw config word: "some-value" -> "Some value"
        s = s.replace("-", " ").replace("_", " ")
        return s[:1].upper() + s[1:]
    return s


CSS = """
.roudix-badge {
    background: alpha(@accent_bg_color, 0.2);
    color: @accent_color;
    border-radius: 99px;
    padding: 1px 8px;
    font-size: 0.8em;
    font-weight: 600;
}
"""


def load_css() -> None:
    display = Gdk.Display.get_default()
    if display is None:
        return
    provider = Gtk.CssProvider()
    try:
        provider.load_from_string(CSS)                 # GTK ≥ 4.12
    except AttributeError:
        provider.load_from_data(CSS.encode(), -1)
    Gtk.StyleContext.add_provider_for_display(display, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)



# ───────────────────────── small widget helpers ─────────────────────────

def combo(title: str, options: list[str], subtitle: str = "", searchable: bool = False) -> Adw.ComboRow:
    row = Adw.ComboRow(title=title, subtitle=subtitle, model=Gtk.StringList.new(options))
    if searchable:
        row.set_enable_search(True)
        row.set_expression(Gtk.PropertyExpression.new(Gtk.StringObject, None, "string"))
    return row


def entry(title: str, text: str = "") -> Adw.EntryRow:
    row = Adw.EntryRow(title=title)
    row.set_text(text)
    return row


def plain(row) -> None:
    """Rows show Pango markup by default: regexes contain & < >."""
    try:
        row.set_use_markup(False)
    except Exception:
        pass


def clear(listbox: Gtk.ListBox) -> None:
    while (child := listbox.get_first_child()) is not None:
        listbox.remove(child)


def icon_button(icon: str, tooltip: str, cb) -> Gtk.Button:
    b = Gtk.Button(icon_name=icon, tooltip_text=tooltip, valign=Gtk.Align.CENTER)
    b.add_css_class("flat")
    b.connect("clicked", lambda *_: cb())
    return b


# ───────────────────────── dialogs ─────────────────────────

class FormDialog(Adw.Window):
    """Modal form: header with Cancel / Save, a preferences page as body."""

    def __init__(self, parent: Gtk.Window, title: str, on_done, width: int = 560, height: int = 720):
        super().__init__(transient_for=parent, modal=True, title=title,
                         default_width=width, default_height=height)
        self.on_done = on_done
        self.overlay = Adw.ToastOverlay()
        self.page = Adw.PreferencesPage()
        self.overlay.set_child(self.page)

        header = Adw.HeaderBar()
        cancel = Gtk.Button(label=tr("Cancel"))
        cancel.connect("clicked", lambda *_: self.close())
        save = Gtk.Button(label=tr("Save"))
        save.add_css_class("suggested-action")
        save.connect("clicked", lambda *_: self.save())
        header.pack_start(cancel)
        header.pack_end(save)

        self.view = Adw.ToolbarView(content=self.overlay)
        self.view.add_top_bar(header)
        self.set_content(self.view)

        keys = Gtk.ShortcutController()
        keys.add_shortcut(Gtk.Shortcut.new(Gtk.ShortcutTrigger.parse_string("<Control>Return"),
                                           Gtk.CallbackAction.new(lambda *_: self.save() or True)))
        self.add_controller(keys)

    def bottom(self, widget: Gtk.Widget) -> None:
        """Always-visible strip under the scrolling form."""
        box = Gtk.Box(margin_top=8, margin_bottom=8, margin_start=16, margin_end=16)
        box.append(widget)
        self.view.add_bottom_bar(box)

    def group(self, title: str = "", description: str = "") -> Adw.PreferencesGroup:
        g = Adw.PreferencesGroup(title=title, description=description)
        self.page.add(g)
        return g

    def error(self, msg: str) -> None:
        self.overlay.add_toast(Adw.Toast(title=msg, timeout=4))

    def result(self):  # pragma: no cover - implemented by subclasses
        raise NotImplementedError

    def save(self) -> None:
        try:
            res = self.result()
        except ValueError as e:
            self.error(str(e))
            return
        self.close()
        self.on_done(res)


class RuleDialog(FormDialog):
    def __init__(self, parent, sources, outputs, initial, on_done):
        super().__init__(parent, tr("Window rule"), on_done)
        B = backend()
        self.sources, self.outputs = sources, outputs
        self.place_keys = [k for k in PLACEMENTS if k in B.placements]
        self.blur_values = list(B.blur_choices)
        self.capture_values = list(B.capture_choices)
        self.ws_choices = B.workspace_choices()

        g = self.group(tr("Application"),
                       tr("● open now · ○ seen open before · no symbol: installed (the app_id is then a guess)"))
        self.pick = combo(tr("Pick an app"),
                          [tr("(type it by hand)")] + [s["label"].strip() for s in sources],
                          searchable=True)
        self.pick.connect("notify::selected", self.on_pick)
        g.add(self.pick)
        self.app_id = entry(tr("app_id (regex)"))
        self.title_re = entry(tr("Title (regex, optional)"))
        g.add(self.app_id)
        g.add(self.title_re)

        g2 = self.group(tr("Settings (leave “unchanged” to force nothing)"))
        self.output = combo(tr("Screen"), [UNSET] + outputs)
        self.ws = combo(tr("Workspace"), [UNSET] + [lab for lab, _ in self.ws_choices])
        self.place = combo(tr("Placement"), [UNSET] + [placement_label(k) for k in self.place_keys])
        self.blur = combo(tr("Blur"), [UNSET] + [blur_label(v) for v in self.blur_values])
        self.opacity = entry(tr("Opacity (0 to 1, optional)"))
        self.capture = combo(tr("Screenshots and recordings"), [UNSET] + [capture_label(v) for v in self.capture_values])
        for w in (self.output, self.ws, self.place, self.blur, self.opacity):
            g2.add(w)
        if self.capture_values:
            g2.add(self.capture)

        self.preview = Gtk.Label(xalign=0, selectable=True, wrap=True, hexpand=True)
        self.preview.add_css_class("monospace")
        self.bottom(self.preview)

        if initial:
            self.app_id.set_text(initial["match"].get("app_id", ""))
            self.title_re.set_text(initial["match"].get("title", ""))
            if initial.get("default_output") in outputs:
                self.output.set_selected(outputs.index(initial["default_output"]) + 1)
            vals = [v for _, v in self.ws_choices]
            if initial.get("default_workspace") in vals:
                self.ws.set_selected(vals.index(initial["default_workspace"]) + 1)
            for i, k in enumerate(self.place_keys):
                if initial.get(PLACEMENTS[k]):
                    self.place.set_selected(i + 1)
            if "blur" in initial and initial["blur"] in self.blur_values:
                self.blur.set_selected(self.blur_values.index(initial["blur"]) + 1)
            if "opacity" in initial:
                self.opacity.set_text(str(initial["opacity"]))
            if initial.get("block_capture") in self.capture_values:
                self.capture.set_selected(self.capture_values.index(initial["block_capture"]) + 1)

        for w in (self.output, self.ws, self.place, self.blur, self.capture):
            w.connect("notify::selected", lambda *_: self.refresh())
        for w in (self.app_id, self.title_re, self.opacity):
            w.connect("changed", lambda *_: self.refresh())
        self.refresh()

    def on_pick(self, *_):
        i = self.pick.get_selected()
        if 1 <= i <= len(self.sources):
            self.app_id.set_text(self.sources[i - 1]["pattern"])

    def result(self) -> dict:
        op = self.opacity.get_text().strip()
        try:
            opacity = float(op) if op else None
        except ValueError:
            raise ValueError(tr("Opacity: a number between 0 and 1"))
        o, w, p, b, cap = (self.output.get_selected(), self.ws.get_selected(),
                           self.place.get_selected(), self.blur.get_selected(),
                           self.capture.get_selected())
        return build_rule(
            self.app_id.get_text().strip(), self.title_re.get_text().strip(),
            self.outputs[o - 1] if o > 0 else None,
            self.ws_choices[w - 1][1] if w > 0 else None,
            self.place_keys[p - 1] if p > 0 else None,
            self.blur_values[b - 1] if b > 0 else None,
            opacity,
            self.capture_values[cap - 1] if cap > 0 and self.capture_values else None,
        )

    def refresh(self) -> None:
        try:
            self.preview.set_text(rule_preview(self.result()))
        except ValueError as e:
            self.preview.set_text(f"⚠ {e}")


# ───────────────────────── special workspaces ─────────────────────────

class PadDialog(FormDialog):
    def __init__(self, parent, sources, outputs, initial, index, on_done):
        super().__init__(parent, tr("Special workspace"), on_done)
        pad = initial or {}
        self.sources, self.index = sources, index
        self.outputs = list(outputs)
        if pad.get("output") and pad["output"] not in self.outputs:
            self.outputs.append(pad["output"])          # screen currently unplugged
        g0 = self.group()
        self.kind = combo(tr("Type"), [tr("Scratchpad (opens on top)"), tr("Temporary workspace")])
        self.kind.set_selected(1 if pad.get("temporary") else 0)
        self.output = combo(tr("Screen"), [UNSET] + self.outputs)
        if pad.get("output"):
            self.output.set_selected(self.outputs.index(pad["output"]) + 1)
        g0.add(self.kind)
        g0.add(self.output)
        g = self.group(tr("Shortcuts"), tr("e.g. Mod+Y. “Send” moves the focused window there."))
        self.name = entry(tr("Name"), pad.get("name", ""))
        self.key = entry(tr("Show / hide shortcut"), pad.get("key", ""))
        self.send_key = entry(tr("Send window shortcut (optional)"), pad.get("send_key", ""))
        for w in (self.name, self.key, self.send_key):
            g.add(w)
        g2 = self.group(tr("Application"), tr("Both are optional"))
        self.command = entry(tr("Command run when empty"), pad.get("command", ""))
        self.pick = combo(tr("Pick an app"), [tr("(type it by hand)")] + [s["label"].strip() for s in sources],
                          searchable=True)
        self.pick.connect("notify::selected", self.on_pick)
        self.app_id = entry(tr("Windows that always open here (app_id)"), pad.get("app_id", ""))
        # xgettext:no-python-format
        self.size = entry(tr("Their size in % of the screen (optional)"),
                          str(round(pad["size"] * 100)) if pad.get("size") else "")
        for w in (self.command, self.pick, self.app_id, self.size):
            g2.add(w)
        g3 = self.group(tr("Behaviour"))
        self.layout = combo(tr("Window layout"), [tr("Default")] + list(PAD_LAYOUTS[1:]))
        if pad.get("layout") in PAD_LAYOUTS:
            self.layout.set_selected(PAD_LAYOUTS.index(pad["layout"]))
        g3.add(self.layout)
        self.flags = {}
        for field, title in (("sticky", tr("Stays visible when switching workspace")),
                             ("non_modal", tr("Windows behind stay clickable")),
                             ("hide_when_empty", tr("Hide when its last window closes"))):
            row = Adw.SwitchRow(title=title, active=bool(pad.get(field)))
            self.flags[field] = row
            g3.add(row)
        self.private = Adw.SwitchRow(title=tr("Hidden from screenshots and recordings"),
                                     active=bool(pad.get("private")))
        g3.add(self.private)
        self.kind.connect("notify::selected", lambda *_: self.sync_kind())
        self.sync_kind()

    def sync_kind(self) -> None:
        temp = self.kind.get_selected() == 1
        self.output.set_visible(temp)
        self.private.set_visible(temp)
        for w in (self.command, self.size, *self.flags.values()):
            w.set_visible(not temp)

    def on_pick(self, *_):
        i = self.pick.get_selected()
        if 1 <= i <= len(self.sources):
            self.app_id.set_text(self.sources[i - 1]["pattern"])

    def result(self) -> dict:
        return build_pad(self.name.get_text(), self.key.get_text(), self.send_key.get_text(),
                         self.app_id.get_text(), self.command.get_text(),
                         PAD_LAYOUTS[self.layout.get_selected()], self.size.get_text(),
                         index=self.index, temporary=self.kind.get_selected() == 1,
                         private=self.private.get_active(),
                         output=self.outputs[self.output.get_selected() - 1] if self.output.get_selected() else "",
                         **{k: r.get_active() for k, r in self.flags.items()})


# ───────────────────────── screens page ─────────────────────────

ROTATIONS = ["normal", "90", "180", "270"]


def split_transform(t: str | None) -> tuple[str, bool]:
    """'flipped-90' -> ('90', True) · 'flipped' -> ('normal', True) · '270' -> ('270', False)."""
    t = t or "normal"
    flip = t.startswith("flipped")
    rest = t.removeprefix("flipped").lstrip("-")
    return (rest if rest in ROTATIONS else "normal"), flip


def join_transform(rot: str, flip: bool) -> str:
    if not flip:
        return rot
    return "flipped" if rot == "normal" else f"flipped-{rot}"


def fmt_hz(r: float) -> str:
    return (f"{r:.2f}".rstrip("0").rstrip(".") if r else "—") + " Hz"


def fmt_scale(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".") + "×"


class LayoutArea(Gtk.DrawingArea):
    """The screens drawn to scale; drag one to move it (it snaps to the edges of the others
    and never overlaps them). Positions are in logical pixels (resolution ÷ scale, rotated)."""

    SNAP_PX = 14          # snapping distance, in widget pixels
    PAD = 20
    MAX_ZOOM = 0.16       # a lone screen shouldn't fill the whole area

    def __init__(self, on_select, on_moved):
        super().__init__(hexpand=True)
        self.set_content_height(230)
        self.rects: dict[str, list[int]] = {}      # name -> [x, y, w, h]
        self.titles: dict[str, tuple[str, str]] = {}
        self.selected: str | None = None
        self.on_select, self.on_moved = on_select, on_moved
        self._drag: dict | None = None
        self.set_draw_func(self._draw)
        g = Gtk.GestureDrag()
        g.connect("drag-begin", self._begin)
        g.connect("drag-update", self._update)
        g.connect("drag-end", self._end)
        self.add_controller(g)
        Adw.StyleManager.get_default().connect("notify::dark", lambda *_: self.queue_draw())

    # ── geometry ──
    def _view(self) -> tuple[float, float, float]:
        """(zoom, ox, oy): widget_x = ox + x * zoom."""
        W, H = max(self.get_width(), 1), max(self.get_height(), 1)
        if not self.rects:
            return 1.0, 0.0, 0.0
        rs = list(self.rects.values())
        minx, miny = min(r[0] for r in rs), min(r[1] for r in rs)
        bw = max(r[0] + r[2] for r in rs) - minx
        bh = max(r[1] + r[3] for r in rs) - miny
        # spare room around the group so a screen can be dragged above / below / aside
        sx, sy = max(r[2] for r in rs) * 0.6, max(r[3] for r in rs) * 0.6
        zoom = min((W - 2 * self.PAD) / (bw + 2 * sx), (H - 2 * self.PAD) / (bh + 2 * sy), self.MAX_ZOOM)
        zoom = max(zoom, 0.005)
        return zoom, (W - bw * zoom) / 2 - minx * zoom, (H - bh * zoom) / 2 - miny * zoom

    def _hit(self, x: float, y: float, view) -> str | None:
        zoom, ox, oy = view
        order = sorted(self.rects, key=lambda n: n == self.selected)     # selected one on top
        for n in reversed(order):
            rx, ry, rw, rh = self.rects[n]
            if ox + rx * zoom <= x <= ox + (rx + rw) * zoom and oy + ry * zoom <= y <= oy + (ry + rh) * zoom:
                return n
        return None

    def _overlaps(self, name: str, x: int, y: int, w: int, h: int) -> bool:
        return any(x < ox + ow and x + w > ox and y < oy + oh and y + h > oy
                   for n, (ox, oy, ow, oh) in self.rects.items() if n != name)

    def _snap(self, name: str, x: float, y: float, w: int, h: int, th: float) -> tuple[float, float]:
        bx = by = None
        for n, (ox, oy, ow, oh) in self.rects.items():
            if n == name:
                continue
            for c in (ox + ow, ox - w, ox, ox + ow - w):
                if abs(x - c) <= th and (bx is None or abs(x - c) < abs(x - bx)):
                    bx = c
            for c in (oy + oh, oy - h, oy, oy + oh - h):
                if abs(y - c) <= th and (by is None or abs(y - c) < abs(y - by)):
                    by = c
        return (x if bx is None else bx), (y if by is None else by)

    # ── interaction ──
    def _begin(self, _g, x, y) -> None:
        view = self._view()
        name = self._hit(x, y, view)
        if name is None:
            self._drag = None
            return
        self.on_select(name)
        self._drag = {"name": name, "view": view, "start": list(self.rects[name][:2]), "moved": False}

    def _update(self, _g, dx, dy) -> None:
        d = self._drag
        if not d:
            return
        zoom = d["view"][0]
        name = d["name"]
        r = self.rects[name]
        x, y = self._snap(name, d["start"][0] + dx / zoom, d["start"][1] + dy / zoom, r[2], r[3], self.SNAP_PX / zoom)
        x, y = int(round(x)), int(round(y))
        if not self._overlaps(name, x, y, r[2], r[3]):
            r[0], r[1] = x, y
        elif not self._overlaps(name, x, r[1], r[2], r[3]):     # slide along one axis instead of freezing
            r[0] = x
        elif not self._overlaps(name, r[0], y, r[2], r[3]):
            r[1] = y
        else:
            return
        d["moved"] = True
        self.queue_draw()

    def _end(self, _g, _dx, _dy) -> None:
        d, self._drag = self._drag, None
        if d and d["moved"]:
            self.on_moved()
        self.queue_draw()

    # ── drawing ──
    def _draw(self, _area, cr, w, h) -> None:
        try:
            self._paint(cr)
        except Exception:      # noqa: BLE001 - a drawing glitch must never take the window down
            pass

    def _colors(self):
        try:
            fg = self.get_color()                         # GTK ≥ 4.10
        except AttributeError:
            fg = self.get_style_context().get_color()
        try:
            acc = Adw.StyleManager.get_default().get_accent_color_rgba()    # libadwaita ≥ 1.6
        except AttributeError:
            acc = None
        accent = (acc.red, acc.green, acc.blue) if acc is not None else (0.21, 0.52, 0.89)
        return (fg.red, fg.green, fg.blue), accent

    def _paint(self, cr) -> None:
        import math
        (fr, fg_, fb), (ar, ag, ab) = self._colors()
        zoom, ox, oy = self._drag["view"] if self._drag else self._view()
        order = sorted(self.rects, key=lambda n: n == self.selected)
        for n in order:
            rx, ry, rw, rh = self.rects[n]
            x, y, w, h = ox + rx * zoom, oy + ry * zoom, rw * zoom, rh * zoom
            rad = min(8.0, w / 6, h / 6)
            cr.new_sub_path()
            cr.arc(x + w - rad, y + rad, rad, -math.pi / 2, 0)
            cr.arc(x + w - rad, y + h - rad, rad, 0, math.pi / 2)
            cr.arc(x + rad, y + h - rad, rad, math.pi / 2, math.pi)
            cr.arc(x + rad, y + rad, rad, math.pi, 3 * math.pi / 2)
            cr.close_path()
            sel = n == self.selected
            cr.set_source_rgba(ar, ag, ab, 0.22) if sel else cr.set_source_rgba(fr, fg_, fb, 0.07)
            cr.fill_preserve()
            cr.set_line_width(2.5 if sel else 1.0)
            cr.set_source_rgba(ar, ag, ab, 1.0) if sel else cr.set_source_rgba(fr, fg_, fb, 0.35)
            cr.stroke()
            title, sub = self.titles.get(n, (n, ""))
            cr.set_source_rgba(fr, fg_, fb, 0.95)
            cr.select_font_face("sans-serif")
            cr.set_font_size(13)
            ext = cr.text_extents(title)
            cr.move_to(x + (w - ext.width) / 2 - ext.x_bearing, y + h / 2 - (4 if sub else -ext.height / 2))
            cr.show_text(title)
            if sub:
                cr.set_source_rgba(fr, fg_, fb, 0.6)
                cr.set_font_size(11)
                ext = cr.text_extents(sub)
                cr.move_to(x + (w - ext.width) / 2 - ext.x_bearing, y + h / 2 + 14)
                cr.show_text(sub)


class ScreensPage(Gtk.Box):
    """Screens: arrange them on a canvas, then per screen resolution / refresh rate / scale /
    rotation / VRR (and the workspace names where the compositor supports them).
    Edits are held in `draft` until “Save”, which stores them as overrides (rebuild to apply)."""

    def __init__(self, win: "ConfigWindow"):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10,
                         margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        self.win = win
        self.B = backend()
        self.cur: str | None = None
        self.names: list[str] = []
        self.runtime: dict[str, dict] = {}
        self.base: dict[str, dict] = {}
        self.draft: dict[str, dict] = {}
        self._loading = False
        self._parsed: list[tuple[int, int, float, str]] = []
        self._res: list[tuple[int, int]] = []
        self._hz: list[tuple[float, str]] = []
        self._ws_rows: list[Adw.ComboRow] = []
        self._ws_modes: list[str] = []

        hint = Gtk.Label(xalign=0, wrap=True, label=tr(
            "Drag a screen to arrange them (they snap to each other's edges). Changes are applied by "
            "“Save” then “Rebuild”."))
        hint.add_css_class("dim-label")
        self.append(hint)

        self.area = LayoutArea(self.select, self.on_layout_moved)
        frame = Gtk.Frame(child=self.area)
        self.append(Adw.Clamp(maximum_size=900, child=frame))

        self.tabs = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
        tabs_scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.AUTOMATIC,
                                         vscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True)
        tabs_scroll.set_child(self.tabs)
        self.append(tabs_scroll)

        self.prefs = Adw.PreferencesPage()
        self.prefs.set_vexpand(True)
        self.append(self.prefs)
        self.build_form()

        self.dirty_label = Gtk.Label(label=tr("Unsaved changes"), hexpand=True, xalign=0)
        discard = Gtk.Button(label=tr("Discard"))
        discard.connect("clicked", lambda *_: self.refresh())
        save = Gtk.Button(label=tr("Save"))
        save.add_css_class("suggested-action")
        save.connect("clicked", lambda *_: self.save())
        bar = Gtk.Box(spacing=8, margin_top=4)
        for w in (self.dirty_label, discard, save):
            bar.append(w)
        self.bar = Gtk.Revealer(child=bar, reveal_child=False)
        self.append(self.bar)

    # ── form ──
    def build_form(self) -> None:
        B = self.B
        self.group = Adw.PreferencesGroup(title=tr("Display"))
        self.prefs.add(self.group)

        self.res_row = combo(tr("Resolution"), [])
        self.hz_row = combo(tr("Refresh rate"), [])
        self.custom_row = Adw.EntryRow(title=tr("Custom mode (2560x1440@144)"), show_apply_button=True)
        self.custom_row.connect("apply", lambda *_: self.on_custom_mode())
        self.res_row.connect("notify::selected", lambda *_: self.on_res())
        self.hz_row.connect("notify::selected", lambda *_: self.on_hz())

        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.5, 4.0, 0.25)
        self.scale.set_draw_value(False)
        self.scale.set_size_request(280, -1)
        self.scale.set_valign(Gtk.Align.CENTER)
        for v in (1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0):
            self.scale.add_mark(v, Gtk.PositionType.BOTTOM, fmt_scale(v))
        self.scale_val = Gtk.Label(width_chars=5, xalign=1)
        self.scale.connect("value-changed", self.on_scale)
        self.scale_row = Adw.ActionRow(title=tr("Scale"), subtitle=tr("1× = no zoom. Fractional values (1.25, 1.5…) are supported."))
        self.scale_row.add_suffix(self.scale)
        self.scale_row.add_suffix(self.scale_val)

        self.rot_btns: dict[str, Gtk.ToggleButton] = {}
        rot_box = Gtk.Box(valign=Gtk.Align.CENTER)
        rot_box.add_css_class("linked")
        first = None
        for r in ROTATIONS:
            b = Gtk.ToggleButton(label="0°" if r == "normal" else f"{r}°")
            if first is None:
                first = b
            else:
                b.set_group(first)
            b.connect("toggled", lambda btn, r=r: btn.get_active() and self.on_rotation(r))
            self.rot_btns[r] = b
            rot_box.append(b)
        self.rot_row = Adw.ActionRow(title=tr("Orientation"))
        self.rot_row.add_suffix(rot_box)
        self.flip_row = Adw.SwitchRow(title=tr("Flip"), subtitle=tr("Mirror the image horizontally"))
        self.flip_row.connect("notify::active", lambda *_: self.on_flip())

        self.vrr_row = None
        self._vrr_values: list[str] = []
        if B.vrr_choices:
            labels = {"off": tr("Off"), "on": tr("On"), "fullscreen": tr("Fullscreen only")}
            self._vrr_values = list(B.vrr_choices)
            self.vrr_row = combo(tr("Variable refresh rate"), [UNSET] + [labels[v] for v in self._vrr_values],
                                 tr("FreeSync / G-Sync (the monitor must support it)"))
            self.vrr_row.connect("notify::selected", lambda *_: self.on_vrr())

        for w in (self.res_row, self.hz_row, self.custom_row, self.scale_row, self.rot_row, self.flip_row):
            self.group.add(w)
        if self.vrr_row is not None:
            self.group.add(self.vrr_row)

        self.pos_group = Adw.PreferencesGroup(
            title=tr("Position"), description=tr("In logical pixels, from the top-left corner. Drag the screens above, "
                                                  "or type exact values here."))
        self.prefs.add(self.pos_group)
        self.x_row = Adw.SpinRow(title="X", adjustment=Gtk.Adjustment(lower=0, upper=65535, step_increment=10,
                                                                       page_increment=100))
        self.y_row = Adw.SpinRow(title="Y", adjustment=Gtk.Adjustment(lower=0, upper=65535, step_increment=10,
                                                                       page_increment=100))
        for r in (self.x_row, self.y_row):
            r.connect("notify::value", lambda *_: self.on_pos_spin())
            self.pos_group.add(r)

        self.ws_row = None
        if B.workspace_names:
            wg = Adw.PreferencesGroup(
                title=tr("Workspaces"),
                description=tr("Names separated by spaces. Avoid a purely numeric name that exists on one screen only: "
                              "the compositor treats it as unique and Mod+N would always jump to that screen."))
            self.prefs.add(wg)
            self.ws_row = entry(tr("This screen's workspace names"))
            self.ws_row.connect("changed", lambda *_: self.on_ws())
            wg.add(self.ws_row)

        self.ws_layout_group = None
        if B.ws_layout_modes:
            self.ws_layout_group = Adw.PreferencesGroup(
                title=tr("Workspace tiling"),
                description=tr("Tiling mode of each workspace on this screen. A workspace keeps the mode "
                               "chosen here until you change it again."))
            self.prefs.add(self.ws_layout_group)

        self.reset_group = Adw.PreferencesGroup()
        self.prefs.add(self.reset_group)
        self.reset_row = Adw.ActionRow(title=tr("Restore this screen's default values"))
        btn = Gtk.Button(label=tr("Default"), valign=Gtk.Align.CENTER)
        btn.connect("clicked", lambda *_: self.reset_current())
        self.reset_row.add_suffix(btn)
        self.reset_group.add(self.reset_row)

    # ── state ──
    def refresh(self) -> None:
        """(Re)load everything from disk / the compositor and drop unsaved edits."""
        self.runtime = list_outputs_full()
        self.names = self.win.screen_names()
        eff = effective_outputs(self.win.live(), get_overrides(self.win.data))
        self.base = {n: copy.deepcopy(eff.get(n, {})) for n in self.names}
        if self.B.ws_layout_modes:
            for n in self.names:
                self.base[n]["ws_layout"] = self.B.ws_layouts_effective(self.win.live(), get_overrides(self.win.data), n)
        self.draft = copy.deepcopy(self.base)
        if self.cur not in self.names:
            self.cur = self.names[0] if self.names else None
        self.rebuild_tabs()
        self.sync_all()

    def field(self, name: str, key: str, default=None):
        v = self.draft.get(name, {}).get(key)
        return v if v is not None else self.runtime.get(name, {}).get(key, default)

    def modes_for(self, name: str) -> list[tuple[int, int, float, str]]:
        ms = list(self.runtime.get(name, {}).get("modes", []))
        cfg = self.draft.get(name, {}).get("mode")
        if cfg and not any(_same(cfg, m) for m in ms):
            ms.append(cfg)
        out = []
        for m in ms:
            try:
                w, h, r = mode_from_string(m)
            except ValueError:
                continue
            out.append((w, h, r or 0.0, m))
        return out

    def current_mode(self, name: str):
        m = self.draft.get(name, {}).get("mode") or self.runtime.get(name, {}).get("current")
        try:
            return mode_from_string(m) if m else None
        except ValueError:
            return None

    def logical_size(self, name: str) -> tuple[int, int]:
        cm = self.current_mode(name)
        w, h = (cm[0], cm[1]) if cm else (1920, 1080)
        rot, _ = split_transform(self.field(name, "transform", "normal"))
        if rot in ("90", "270"):
            w, h = h, w
        try:
            sc = float(self.field(name, "scale", 1) or 1)
        except (TypeError, ValueError):
            sc = 1.0
        return max(1, round(w / sc)), max(1, round(h / sc))

    def positions(self) -> dict[str, list[int]]:
        out, cursor = {}, 0
        for n in self.names:
            p = self.draft.get(n, {}).get("position") or self.runtime.get(n, {}).get("position")
            p = list(p) if p else [cursor, 0]
            out[n] = p
            cursor = max(cursor, p[0] + self.logical_size(n)[0])
        return out

    def changed(self, name: str) -> bool:
        a, b = self.base.get(name, {}), self.draft.get(name, {})
        return any(not _same(a.get(k), b.get(k)) for k in set(a) | set(b))

    def set_field(self, key: str, value) -> None:
        if self._loading or not self.cur:
            return
        d = self.draft.setdefault(self.cur, {})
        if value is None or value == "" or value == []:
            d.pop(key, None)
        else:
            d[key] = value
        self.sync_canvas()
        self.update_dirty()

    def update_dirty(self) -> None:
        dirty = any(self.changed(n) for n in self.names)
        self.bar.set_reveal_child(dirty)

    # ── sync widgets ← state ──
    def rebuild_tabs(self) -> None:
        while (c := self.tabs.get_first_child()) is not None:
            self.tabs.remove(c)
        self._tab_btns: dict[str, Gtk.ToggleButton] = {}
        first = None
        for n in self.names:
            lab = self.runtime.get(n, {}).get("label")
            b = Gtk.ToggleButton(label=f"{n} — {lab}" if lab else n)
            if first is None:
                first = b
            else:
                b.set_group(first)
            b.connect("toggled", lambda btn, n=n: btn.get_active() and self.select(n))
            self._tab_btns[n] = b
            self.tabs.append(b)

    def sync_all(self) -> None:
        self.sync_canvas()
        self.sync_form()
        self.update_dirty()

    def sync_canvas(self) -> None:
        pos = self.positions()
        self.area.rects = {n: [pos[n][0], pos[n][1], *self.logical_size(n)] for n in self.names}
        titles = {}
        for n in self.names:
            cm = self.current_mode(n)
            titles[n] = (n, f"{cm[0]}×{cm[1]}" if cm else "")
        self.area.titles = titles
        self.area.selected = self.cur
        self.area.queue_draw()
        if self.cur in self.area.rects:
            was, self._loading = self._loading, True
            self.x_row.set_value(self.area.rects[self.cur][0])
            self.y_row.set_value(self.area.rects[self.cur][1])
            self._loading = was

    def select(self, name: str) -> None:
        if name == self.cur and self.area.selected == name:
            return
        self.cur = name
        self.area.selected = name
        self.area.queue_draw()
        self.sync_form()

    def sync_form(self) -> None:
        n = self.cur
        self._loading = True
        try:
            for name, b in getattr(self, "_tab_btns", {}).items():
                b.set_active(name == n)
            has = n is not None
            for w in (self.group, self.pos_group, self.reset_group, self.ws_layout_group):
                if w is not None:
                    w.set_sensitive(has)
            if not has:
                return
            self.group.set_title(n)
            self.group.set_description(self.runtime.get(n, {}).get("label", ""))
            self.fill_modes()
            sc = self.field(n, "scale", 1)
            try:
                sc = float(sc)
            except (TypeError, ValueError):
                sc = 1.0
            self.scale.set_value(sc)
            self.scale_val.set_label(fmt_scale(sc))
            rot, flip = split_transform(self.field(n, "transform", "normal"))
            self.rot_btns[rot].set_active(True)
            self.flip_row.set_active(flip)
            if self.vrr_row is not None:
                v = self.draft.get(n, {}).get("vrr")
                self.vrr_row.set_selected(self._vrr_values.index(v) + 1 if v in self._vrr_values else 0)
            if self.ws_row is not None:
                ws = self.draft.get(n, {}).get("workspaces")
                self.ws_row.set_text(" ".join(ws) if isinstance(ws, list) else "")
            self.fill_ws_layouts()
            ov = get_overrides(self.win.data)
            self.reset_row.set_visible(n in (ov.get("output") or {}) or n in (ov.get("workspace_layout") or {}))
        finally:
            self._loading = False

    def fill_ws_layouts(self) -> None:
        """One tiling-mode row per workspace position of the selected screen."""
        if self.ws_layout_group is None:
            return
        for row in self._ws_rows:
            self.ws_layout_group.remove(row)
        self._ws_rows = []
        n = self.cur
        if not n:
            return
        B, live = self.B, self.win.live()
        modes = list(B.ws_layout_modes)
        labels = {"scrolling": tr("Scrolling"), "dwindle": tr("Dwindle"), "master": tr("Master"),
                  "stacking": tr("Stacking")}
        self._ws_modes = modes
        cfg = self.draft.get(n, {})
        names = cfg.get("workspaces") if isinstance(cfg.get("workspaces"), list) else []
        default = B.ws_layout_default(live, n)
        chosen = cfg.get("ws_layout") or {}
        for i in range(1, B.ws_count(live, cfg, n) + 1):
            label = names[i - 1] if i <= len(names) else ""
            row = combo(tr("Workspace {i}").format(i=i), [labels.get(m, m) for m in modes], label)
            plain(row)
            row.set_selected(modes.index(chosen.get(i, default)) if chosen.get(i, default) in modes else 0)
            row.connect("notify::selected", lambda r, _pspec, i=i: self.on_ws_layout(i, r))
            self.ws_layout_group.add(row)
            self._ws_rows.append(row)

    def on_ws_layout(self, index: int, row) -> None:
        if self._loading or not self.cur:
            return
        n = self.cur
        mode = self._ws_modes[min(row.get_selected(), len(self._ws_modes) - 1)]
        base = self.base.get(n, {}).get("ws_layout") or {}
        baseline = base.get(index, self.B.ws_layout_default(self.win.live(), n))
        cur = dict(self.draft.setdefault(n, {}).get("ws_layout") or {})
        if mode == baseline and index not in base:
            cur.pop(index, None)                  # back to what the repo gives: no override
        else:
            cur[index] = mode
        self.draft[n]["ws_layout"] = cur
        self.update_dirty()

    def fill_modes(self) -> None:
        """Resolution list, then the refresh rates of the selected resolution."""
        n = self.cur
        self._parsed = self.modes_for(n)
        self._res = sorted({(w, h) for w, h, _, _ in self._parsed}, key=lambda t: (-t[0] * t[1], -t[0]))
        cm = self.current_mode(n)
        have = bool(self._res)
        self.res_row.set_sensitive(have)
        self.hz_row.set_sensitive(have)
        self.res_row.set_subtitle("" if have else tr("Not detected — the compositor must be running. Use the custom mode below."))
        self.res_row.set_model(Gtk.StringList.new([f"{w} × {h}" for w, h in self._res] or ["—"]))
        if cm and (cm[0], cm[1]) in self._res:
            self.res_row.set_selected(self._res.index((cm[0], cm[1])))
        self.fill_hz(cm[2] if cm else None)
        self.custom_row.set_text("")

    def fill_hz(self, prefer: float | None) -> None:
        if not self._res:
            self._hz = []
            self.hz_row.set_model(Gtk.StringList.new(["—"]))
            return
        w, h = self._res[min(self.res_row.get_selected(), len(self._res) - 1)]
        rates: dict[float, str] = {}
        for ww, hh, r, m in self._parsed:
            if (ww, hh) == (w, h) and round(r, 2) not in rates:
                rates[round(r, 2)] = m
        self._hz = sorted(((r, m) for r, m in rates.items()), key=lambda t: -t[0])
        self.hz_row.set_model(Gtk.StringList.new([fmt_hz(r) for r, _ in self._hz]))
        if self._hz:
            idx = 0
            if prefer:
                idx = min(range(len(self._hz)), key=lambda i: abs(self._hz[i][0] - prefer))
            self.hz_row.set_selected(idx)

    # ── handlers ──
    def on_res(self) -> None:
        if self._loading or not self.cur or not self._res:
            return
        cm = self.current_mode(self.cur)
        self._loading = True
        self.fill_hz(cm[2] if cm else None)
        self._loading = False
        self.on_hz(force=True)

    def on_hz(self, force: bool = False) -> None:
        if (self._loading and not force) or not self.cur or not self._hz:
            return
        i = min(self.hz_row.get_selected(), len(self._hz) - 1)
        was, self._loading = self._loading, False
        self.set_field("mode", self._hz[i][1])
        self._loading = was

    def on_custom_mode(self) -> None:
        text = self.custom_row.get_text().strip()
        if not text:
            return
        try:
            mode_from_string(text)
        except ValueError as e:
            self.win.toast(str(e))
            return
        self.set_field("mode", text)
        self.sync_form()

    def on_scale(self, scale) -> None:
        v = round(round(scale.get_value() / 0.05) * 0.05, 2)
        self.scale_val.set_label(fmt_scale(v))
        if self._loading:
            return
        self.set_field("scale", int(v) if v == int(v) else v)
        self.fit_current()

    def on_rotation(self, rot: str) -> None:
        if self._loading or not self.cur:
            return
        flip = self.flip_row.get_active()
        self.set_field("transform", join_transform(rot, flip))
        self.fit_current()

    def on_flip(self) -> None:
        if self._loading or not self.cur:
            return
        rot = next((r for r, b in self.rot_btns.items() if b.get_active()), "normal")
        self.set_field("transform", join_transform(rot, self.flip_row.get_active()))

    def on_vrr(self) -> None:
        i = self.vrr_row.get_selected()
        self.set_field("vrr", self._vrr_values[i - 1] if i > 0 else None)

    def on_ws(self) -> None:
        self.set_field("workspaces", self.ws_row.get_text().split())
        if self.ws_layout_group is not None and not self._loading:
            was, self._loading = self._loading, True      # the number of rows follows the names
            self.fill_ws_layouts()
            self._loading = was

    def on_pos_spin(self) -> None:
        if self._loading or not self.cur:
            return
        self.draft.setdefault(self.cur, {})["position"] = [int(self.x_row.get_value()), int(self.y_row.get_value())]
        self.materialize_positions(exclude=self.cur)
        self.sync_canvas()
        self.update_dirty()

    def materialize_positions(self, exclude: str | None = None) -> None:
        """A layout is one thing: once you place a screen, every screen gets an explicit position."""
        for n, p in self.positions().items():
            if n != exclude:
                self.draft.setdefault(n, {})["position"] = list(p)

    def fit_current(self) -> None:
        """A bigger/rotated screen may now overlap its neighbours: push it to the right of them."""
        n = self.cur
        if not n:
            return
        self.materialize_positions()
        x, y = self.draft[n]["position"]
        w, h = self.logical_size(n)
        for _ in range(len(self.names)):
            hit = [self.draft[o]["position"] + list(self.logical_size(o)) for o in self.names if o != n
                   and x < self.draft[o]["position"][0] + self.logical_size(o)[0] and x + w > self.draft[o]["position"][0]
                   and y < self.draft[o]["position"][1] + self.logical_size(o)[1] and y + h > self.draft[o]["position"][1]]
            if not hit:
                break
            x = max(o[0] + o[2] for o in hit)
        self.draft[n]["position"] = [x, y]
        self.sync_canvas()
        self.update_dirty()

    def on_layout_moved(self) -> None:
        """The user dropped a screen: keep the whole layout in the positive quadrant."""
        rects = self.area.rects
        if not rects:
            return
        dx, dy = min(r[0] for r in rects.values()), min(r[1] for r in rects.values())
        for n, r in rects.items():
            self.draft.setdefault(n, {})["position"] = [r[0] - dx, r[1] - dy]
        self.sync_canvas()
        self.update_dirty()

    # ── actions ──
    def save(self) -> None:
        if self.win.blocked():
            return
        saved = [n for n in self.names if self.changed(n)]
        try:
            for n in saved:
                desired = {k: v for k, v in self.draft[n].items() if v not in (None, "", [])}
                save_output_override(n, desired)
        except Exception as e:                     # never fail silently: tell what went wrong
            import traceback
            traceback.print_exc()
            self.win.toast(f"Not saved — {type(e).__name__}: {e}")   # raw error: no new string to translate
            return
        self.win.reload()
        self.refresh()
        if saved:
            self.win.toast(tr("{n} saved — rebuild required.").format(n=", ".join(saved)))

    def reset_current(self) -> None:
        if self.win.blocked() or not self.cur:
            return
        reset_override("output", self.cur)
        self.win.reload()
        self.refresh()
        self.win.toast(tr("{name} reset — rebuild required.").format(name=self.cur))

    def reset_all(self) -> None:
        reset_override("output")
        self.win.reload()
        self.refresh()
        self.win.toast(tr("Screens reset — rebuild required."))


class BindDialog(FormDialog):
    def __init__(self, parent, key, action, known, on_done):
        super().__init__(parent, tr("Shortcut"), on_done, height=840)
        B = backend()
        self.B, self.known = B, known
        self._lock = False
        editing = bool(key)
        frozen = editing and not B.can_move_binds     # e.g. Niri: only the action may change

        g = self.group(tr("Keys"), B.key_help())
        self.mod_rows: dict[str, Adw.SwitchRow] = {}
        for m in B.modifiers:
            r = Adw.SwitchRow(title=m)
            r.connect("notify::active", lambda *_: self.compose_raw())
            r.set_sensitive(not frozen)
            self.mod_rows[m] = r
            g.add(r)
        self.key = entry(tr("Key"))
        self.key.connect("changed", lambda *_: self.compose_raw())
        self.key.set_sensitive(not frozen)
        g.add(self.key)

        g2 = self.group(tr("Result"),
                        tr("Niri: an existing shortcut's key can't be changed here.") if frozen else "")
        self.raw = entry(tr("Full shortcut (editable)"))
        self.raw.connect("changed", lambda *_: self.parse_raw())
        self.raw.set_sensitive(not frozen)
        g2.add(self.raw)

        g3 = self.group(tr("Action"), B.action_help())
        self.action = entry(tr("Action"))
        self.action.set_text(action)
        self.known_row = combo(tr("Actions already in use"),
                               [tr("(pick to fill in)")] + [k[:80] for k in known],
                               searchable=True)
        self.known_row.connect("notify::selected", self.on_known)
        g3.add(self.action)
        g3.add(self.known_row)

        self.raw.set_text(key)
        self.parse_raw()

    def compose_raw(self) -> None:
        if self._lock:
            return
        self._lock = True
        mods = [m for m in self.B.modifiers if self.mod_rows[m].get_active()]
        self.raw.set_text(self.B.compose_key(mods, self.key.get_text().strip()))
        self._lock = False

    def parse_raw(self) -> None:
        if self._lock:
            return
        self._lock = True
        mods, key = self.B.parse_key(self.raw.get_text())
        up = {m.lower() for m in mods}
        for m in self.B.modifiers:
            self.mod_rows[m].set_active(m.lower() in up)
        self.key.set_text(key)
        self._lock = False

    def on_known(self, *_):
        i = self.known_row.get_selected()
        if 1 <= i <= len(self.known):
            self.action.set_text(self.known[i - 1])

    def result(self):
        key, action = self.raw.get_text().strip(), self.action.get_text().strip()
        self.B.validate_bind(key, action)          # keep the dialog open on a bad shortcut/action
        return key, action


# ───────────────────────── main window ─────────────────────────

class ConfigWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application, messages: list[str]):
        super().__init__(application=app, title=f"Roudix Config — {backend().label}",
                         default_width=1020, default_height=720, width_request=360, height_request=420)
        load_css()
        self.data = load_data()
        self.nix_text = ""
        self.pending = False          # something was saved since the last rebuild
        self._syncing = False         # guards sidebar/search feedback loops
        self._building = False
        self._live_ok = False         # the compositor's config was read (so "unknown" means "not set")
        self._before_search = ""
        self._set_rows: dict = {}     # setting id -> [(row, badge, undo)] on the category pages
        self._search_rows: dict = {}  # same, for the search-results page
        self._pages: dict = {}        # prefs page name -> (page, [groups])
        self._nav_rows: dict = {}
        self.overlay = Adw.ToastOverlay()

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, hexpand=True, vexpand=True)
        self.rules_list = self.make_list_page("rules", tr("Rules"))
        self.screens_page = ScreensPage(self)
        self.stack.add_titled(self.screens_page, "screens", tr("Screens"))
        self.binds_list = self.make_list_page("binds", tr("Shortcuts"), searchable=True,
                                              hint=self.binds_hint())
        if "pads" in backend().features:
            self.pads_list = self.make_list_page(
                "pads", tr("Special workspaces"),
                hint=tr("Scratchpads, or workspaces that only exist while you use them."))
        self.make_settings_pages()
        self.make_nix_page()

        # ── content side: header, “changes pending” banner, pages ──
        self.banner = Adw.Banner(title=tr("Changes saved. Rebuild to apply them."), button_label=tr("Rebuild"))
        self.banner.connect("button-clicked", lambda *_: self.on_rebuild())
        self.add_btn = Gtk.Button(icon_name="list-add-symbolic", tooltip_text=tr("Add"))
        self.add_btn.connect("clicked", lambda *_: self.on_add())
        self.reset_btn = Gtk.Button(label=tr("Reset everything"),
                                    tooltip_text=tr("Discards your changes on this page"))
        self.reset_btn.connect("clicked", lambda *_: self.on_reset())
        self.save_btn = Gtk.Button(label=tr("Save"))
        self.save_btn.add_css_class("suggested-action")
        self.save_btn.connect("clicked", lambda *_: self.save_nix())
        self.rebuild_btn = Gtk.Button(child=Adw.ButtonContent(icon_name="system-software-update-symbolic",
                                                              label=tr("Rebuild")),
                                      tooltip_text=tr("Runs `nh os switch` in a terminal (applies your changes)"))
        self.rebuild_btn.connect("clicked", lambda *_: self.on_rebuild())
        header = Adw.HeaderBar()
        header.pack_start(self.add_btn)
        header.pack_start(self.reset_btn)
        header.pack_end(self.rebuild_btn)
        header.pack_end(self.save_btn)
        content_view = Adw.ToolbarView(content=self.stack)
        content_view.add_top_bar(header)
        content_view.add_top_bar(self.banner)
        if backend().id != desktop_type():
            content_view.add_top_bar(Adw.Banner(revealed=True, title=tr(
                "You're on {t}: these settings will apply when you switch to {wm}.").format(
                    t=desktop_type(), wm=backend().label)))
        self.content_page = Adw.NavigationPage(title=tr("Settings"), child=content_view)

        # ── sidebar: search + categories ──
        self.search = Gtk.SearchEntry(placeholder_text=tr("Search settings…"), hexpand=True)
        self.search.connect("search-changed", self.on_search)
        self.search.connect("activate", lambda *_: self.split.set_show_content(True))
        self.search.connect("stop-search", lambda e: e.set_text(""))
        self.nav = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.nav.add_css_class("navigation-sidebar")
        self.nav.set_header_func(self._nav_header)
        self.build_nav()
        self.nav.connect("row-selected", self.on_nav_selected)
        side_head = Adw.HeaderBar(title_widget=Adw.WindowTitle(title="Roudix Config", subtitle=backend().label))
        search_box = Gtk.Box(margin_start=8, margin_end=8, margin_bottom=8)
        search_box.append(self.search)
        side_view = Adw.ToolbarView()
        side_view.add_top_bar(self.make_wm_picker())
        side_view.add_top_bar(side_head)
        side_view.add_top_bar(search_box)
        side_view.set_content(Gtk.ScrolledWindow(child=self.nav, hscrollbar_policy=Gtk.PolicyType.NEVER))
        sidebar_page = Adw.NavigationPage(title="Roudix Config", child=side_view)

        self.split = Adw.NavigationSplitView(sidebar=sidebar_page, content=self.content_page,
                                             min_sidebar_width=230, max_sidebar_width=300,
                                             sidebar_width_fraction=0.27)
        self.overlay.set_child(self.split)
        self.set_content(self.overlay)
        try:  # narrow window: the sidebar becomes a page of its own (libadwaita ≥ 1.4)
            bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 720sp"))
            bp.add_setter(self.split, "collapsed", True)
            self.add_breakpoint(bp)
        except Exception:  # noqa: BLE001 - older libadwaita: keep the wide layout
            pass
        ctl = Gtk.ShortcutController()
        ctl.add_shortcut(Gtk.Shortcut(trigger=Gtk.ShortcutTrigger.parse_string("<Control>f"),
                                      action=Gtk.CallbackAction.new(self._focus_search)))
        self.add_controller(ctl)

        self.render_all()
        self.refresh_nix()
        self.stack.connect("notify::visible-child-name", self.on_page)
        self.stack.set_visible_child_name(self._first_page)
        self.on_page()
        for m in messages:
            self.toast(m)

    # ── sidebar ──
    def build_nav(self) -> None:
        present = {sp.group for sp in settings_catalog()}
        desktop, windows, advanced = tr("Desktop"), tr("Windows and screens"), tr("Advanced")
        items = [("set-" + g, GROUPS.get(g, g), icon, desktop) for g, icon in CATEGORIES if g in present]
        items += [("screens", tr("Screens"), "video-display-symbolic", windows),
                  ("rules", tr("Rules"), "view-list-symbolic", windows),
                  ("binds", tr("Shortcuts"), "input-keyboard-symbolic", windows)]
        if "pads" in backend().features:
            items.insert(-1, ("pads", tr("Special workspaces"), "view-paged-symbolic", windows))
        if any(g == "other" or g.startswith("all:") for g in present):
            items.append(("advanced", tr("All options"), "preferences-other-symbolic", advanced))
        items.append(("nix", tr("File"), "text-x-generic-symbolic", advanced))
        for name, title, icon, section in items:
            box = Gtk.Box(spacing=12, margin_top=8, margin_bottom=8, margin_start=6, margin_end=6)
            box.append(Gtk.Image.new_from_icon_name(icon))
            box.append(Gtk.Label(label=title, xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END))
            count = Gtk.Label(visible=False, valign=Gtk.Align.CENTER, tooltip_text=tr("Settings you changed"))
            count.add_css_class("roudix-badge")
            box.append(count)
            row = Gtk.ListBoxRow(child=box)
            row.nav_name, row.nav_section, row.nav_count = name, section, count
            self.nav.append(row)
            self._nav_rows[name] = row
        self._first_page = items[0][0]

    def _nav_header(self, row, before) -> None:
        if before is None or before.nav_section != row.nav_section:
            lab = Gtk.Label(label=row.nav_section, xalign=0, margin_start=12, margin_bottom=4,
                            margin_top=14 if before is not None else 6)
            lab.add_css_class("dim-label")
            lab.add_css_class("caption-heading")
            row.set_header(lab)
        else:
            row.set_header(None)

    def _sync_nav(self) -> None:
        """Per-category count of the settings you changed."""
        mine = get_overrides(self.data).get("settings") or {}
        page_of = {sp.id: self._page_of(sp.group) for sp in settings_catalog()}
        counts: dict = {}
        for sid in mine:
            if sid in page_of:
                counts[page_of[sid]] = counts.get(page_of[sid], 0) + 1
        for name, row in self._nav_rows.items():
            n = counts.get(name, 0)
            row.nav_count.set_label(str(n))
            row.nav_count.set_visible(n > 0)

    def on_nav_selected(self, _lb, row) -> None:
        if row is None or self._syncing:
            return
        if self.search.get_text():
            self._syncing = True
            self.search.set_text("")
            self._syncing = False
        self.stack.set_visible_child_name(row.nav_name)
        self.split.set_show_content(True)

    def _focus_search(self, *_) -> bool:
        self.split.set_show_content(False)
        self.search.grab_focus()
        return True

    def on_search(self, entry) -> None:
        if self._syncing:
            return
        q = entry.get_text().strip()
        if q:
            if self.page_name() != "search":
                self._before_search = self.page_name()
                self._syncing = True
                self.nav.unselect_all()
                self._syncing = False
            self.render_search()
            self.stack.set_visible_child_name("search")
        elif self.page_name() == "search":
            self.stack.set_visible_child_name(self._before_search or self._first_page)

    @staticmethod
    def binds_hint() -> str:
        B = backend()
        if B.binds_mode == "keys":
            if B.binds_table_fallback:
                frozen = binds_frozen(get_overrides(load_data()))
                if frozen:
                    return tr("The shortcut table is frozen (a default shortcut was deleted or moved): new default "
                              "shortcuts added to the repo won't reach you any more (“Reset everything” to go back).")
                return tr("{label}: only the shortcuts you change or add are stored (✎ = changed by you), the rest keeps "
                          "following the repo. Deleting or moving a default shortcut freezes the whole table.").format(label=B.label)
            return tr("{label}: you can change a shortcut's action or add new ones (✎ = "
                    "changed by you). Moving or deleting a default shortcut is done in the File "
                    "tab.").format(label=B.label)
        return tr("Once you change anything, the shortcut table is frozen: new default shortcuts added to the repo "
                 "won't reach you any more (“Reset everything” to go back).")

    # ── pages ──
    def make_list_page(self, name: str, title: str, searchable: bool = False, hint: str = "") -> Gtk.ListBox:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                      margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        if hint:
            lab = Gtk.Label(label=hint, xalign=0, wrap=True)
            lab.add_css_class("dim-label")
            box.append(lab)
        if searchable:
            search = Gtk.SearchEntry(placeholder_text=tr("Filter shortcuts…"))
            search.connect("search-changed", lambda e: self.filter_binds(e.get_text()))
            box.append(search)
            self.bind_search = search
        lb = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        lb.add_css_class("boxed-list")
        scroll = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_child(Adw.Clamp(maximum_size=760, child=lb, valign=Gtk.Align.START))
        box.append(scroll)
        self.stack.add_titled(box, name, title)
        return lb

    def make_nix_page(self) -> None:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6,
                      margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        hint = Gtk.Label(xalign=0, wrap=True, label=tr("Your whole {custom_name} file. The “roudix-config” block is managed by "
                "the app; the rest is yours. Saving makes a .bak copy and checks the "
                "syntax.").format(custom_name=backend().custom_name))
        hint.add_css_class("dim-label")
        box.append(hint)
        self.nix_view = Gtk.TextView(monospace=True, top_margin=6, bottom_margin=6, left_margin=8, right_margin=8)
        scroll = Gtk.ScrolledWindow(vexpand=True)
        scroll.set_child(self.nix_view)
        box.append(scroll)
        self.stack.add_titled(box, "nix", tr("File"))

    # ── state helpers ──
    def toast(self, msg: str) -> None:
        # Adw.Toast titles are Pango markup: an unescaped "<" or "&" (error messages!) made the
        # toast render empty.
        self.overlay.add_toast(Adw.Toast(title=GLib.markup_escape_text(str(msg)), timeout=5))

    def page_name(self) -> str:
        return self.stack.get_visible_child_name() or "rules"

    def on_page(self, *_) -> None:
        p = self.page_name()
        child = self.stack.get_visible_child()
        if child is not None:
            self.content_page.set_title(self.stack.get_page(child).get_title() or "")
        self.add_btn.set_visible(p in ("rules", "binds", "pads"))
        self.reset_btn.set_visible(p in ("binds", "screens", "advanced") or p.startswith("set-"))
        self.save_btn.set_visible(p == "nix")
        if p == "nix":
            self.refresh_nix()
        row = self._nav_rows.get(p)
        if row is not None and self.nav.get_selected_row() is not row:
            self._syncing = True
            self.nav.select_row(row)
            self._syncing = False

    def set_pending(self, value: bool) -> None:
        self.pending = value
        self.banner.set_revealed(value)

    def reload(self) -> None:
        self.data = load_data()
        self.refresh_nix()
        self.set_pending(True)

    def rules(self) -> list[dict]:
        return self.data.setdefault("window_rule", [])

    def persist(self) -> None:
        save_data(self.data)
        self.refresh_nix()
        self.set_pending(True)

    def live(self) -> dict:
        return load_live()

    def binds(self) -> dict:
        return effective_binds(self.live(), get_overrides(self.data))

    def screen_names(self) -> list[str]:
        return screen_names(effective_outputs(self.live(), get_overrides(self.data)), list_outputs_full())

    # ── nix page ──
    def nix_buffer_text(self) -> str:
        b = self.nix_view.get_buffer()
        return b.get_text(b.get_start_iter(), b.get_end_iter(), True)

    def nix_dirty(self) -> bool:
        return self.nix_buffer_text() != self.nix_text

    def refresh_nix(self) -> None:
        if self.nix_dirty():
            return
        p = custom_path()
        txt = p.read_text(encoding="utf-8") if p.exists() else ""
        self.nix_view.get_buffer().set_text(txt)
        self.nix_text = self.nix_buffer_text()

    def blocked(self) -> bool:
        if self.page_name() != "nix" and self.nix_dirty():
            self.toast(tr("Unsaved changes in “File”: save them first."))
            return True
        return False

    def save_nix(self) -> None:
        text = self.nix_buffer_text()
        ok, msg = nix_parse_check(text)
        if not ok:
            self.toast(tr("Not saved — Nix error: {msg}").format(msg=msg))
            return
        p = custom_path()
        if p.exists():
            (p.with_name(p.name + ".bak")).write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
        p.write_text(text, encoding="utf-8")
        self.nix_text = text
        self.data = load_data()
        self.render_all()
        self.set_pending(True)
        self.toast(tr("Saved ({msg}). Rebuild required.").format(msg=msg))

    # ── settings pages ──
    def _page_of(self, gid: str) -> str:
        return "set-" + gid if gid in dict(CATEGORIES) else "advanced"

    def make_settings_pages(self) -> None:
        for gid, _icon in CATEGORIES:
            self._add_prefs_page("set-" + gid, GROUPS.get(gid, gid))
        self._add_prefs_page("advanced", tr("All options"))
        self._add_prefs_page("search", tr("Search results"))

    def _add_prefs_page(self, name: str, title: str) -> None:
        page = Adw.PreferencesPage()
        self.stack.add_titled(page, name, title)
        self._pages[name] = (page, [])

    def _empty_page(self, name: str):
        page, groups = self._pages[name]
        for g in groups:
            page.remove(g)
        groups.clear()
        return page, groups

    def render_settings(self) -> None:
        ov = get_overrides(self.data)
        mine = ov.get("settings") or {}
        live = self.live()
        self._live_ok = bool(live)
        eff = effective_settings(live, ov)
        self._set_rows = {}
        by_group: dict[str, list] = {}
        for sp in settings_catalog():
            by_group.setdefault(sp.group, []).append(sp)
        self._building = True
        try:
            for gid, _icon in CATEGORIES:
                page, groups = self._empty_page("set-" + gid)
                specs = by_group.get(gid, [])
                if not specs:
                    continue
                grp = Adw.PreferencesGroup(description=tr(GROUP_HINTS[gid]) if gid in GROUP_HINTS else "")
                for sp in specs:
                    grp.add(self.setting_row(sp, eff.get(sp.id), sp.id in mine, self._set_rows))
                page.add(grp)
                groups.append(grp)
            self.render_advanced(by_group, mine)
        finally:
            self._building = False
        self._sync_nav()
        if self.search.get_text().strip():
            self.render_search()

    def render_advanced(self, by_group: dict, mine: dict) -> None:
        """Detected / schema-only options: one collapsed section per group, rows built on first open."""
        page, groups = self._empty_page("advanced")
        adv = [g for g in by_group if g == "other" or g.startswith("all:")]
        if not adv:
            return
        intro = Adw.PreferencesGroup(description=tr(
            "These options are for advanced users. Each one says what kind of value it takes; "
            "the book icon opens the official documentation. Ctrl+F searches them all."))
        grp = Adw.PreferencesGroup()
        for g in (intro, grp):
            page.add(g)
            groups.append(g)
        for gid in adv:
            specs = by_group[gid]
            exp = Adw.ExpanderRow(title=GROUPS.get(gid, gid), subtitle=tr("{n} options").format(n=len(specs)))
            plain(exp)
            state = {"done": False}

            def fill(r, _p, specs=specs, state=state) -> None:
                if state["done"] or not r.get_expanded():
                    return
                state["done"] = True
                ov = get_overrides(self.data)
                now_mine = ov.get("settings") or {}
                live = self.live()
                self._live_ok = bool(live)
                eff = effective_settings(live, ov)
                for sp in specs:
                    r.add_row(self.setting_row(sp, eff.get(sp.id), sp.id in now_mine, self._set_rows))
            exp.connect("notify::expanded", fill)
            grp.add(exp)
            if any(sp.id in mine for sp in specs):
                exp.set_expanded(True)

    def render_search(self) -> None:
        q = self.search.get_text().strip().lower()
        self._search_rows = {}
        page, groups = self._empty_page("search")
        if not q:
            return
        ov = get_overrides(self.data)
        mine = ov.get("settings") or {}
        live = self.live()
        self._live_ok = bool(live)
        eff = effective_settings(live, ov)
        words = q.split()
        hits: dict[str, list] = {}
        n = 0
        for sp in settings_catalog():
            hay = " ".join([sp.title, sp.desc, sp.id, sp.path or "", GROUPS.get(sp.group, ""),
                            " ".join(value_label(c) for c in sp.choices or ())]).lower()
            if all(w in hay for w in words):
                hits.setdefault(sp.group, []).append(sp)
                n += 1
                if n >= SEARCH_LIMIT:
                    break
        if not hits:
            grp = Adw.PreferencesGroup()
            grp.add(Adw.ActionRow(title=tr("No matching setting"), subtitle=tr("Try another word.")))
            page.add(grp)
            groups.append(grp)
            return
        for gid, specs in hits.items():
            grp = Adw.PreferencesGroup(title=GROUPS.get(gid, gid))
            self._building = True
            try:
                for sp in specs:
                    grp.add(self.setting_row(sp, eff.get(sp.id), sp.id in mine, self._search_rows))
            finally:
                self._building = False
            page.add(grp)
            groups.append(grp)
        if n >= SEARCH_LIMIT:
            note = Adw.PreferencesGroup(description=tr("Only the first results are shown — refine your search."))
            page.add(note)
            groups.append(note)

    def setting_row(self, sp, value, changed: bool, bucket: dict):
        desc = sp.desc
        if sp.kind == "bool":
            row = Adw.SwitchRow(title=sp.title, subtitle=desc)
            row.set_active(bool(value))
            row.connect("notify::active", lambda r, *_: self.on_setting(sp, r.get_active()))
        elif sp.kind in ("int", "float"):
            start = value if value is not None else sp.lo
            adj = Gtk.Adjustment(value=start, lower=sp.lo, upper=sp.hi, step_increment=sp.step,
                                 page_increment=sp.step * 5)
            row = Adw.SpinRow(title=sp.title, subtitle=desc, adjustment=adj,
                              digits=2 if sp.kind == "float" else 0)
            row.connect("notify::value", lambda r, *_: self.on_setting(sp, r.get_value()))
        elif sp.kind == "choice":
            # Unknown current value: a leading "(unchanged)" entry, so the list doesn't pretend
            # that the first choice is what the compositor runs with.
            off = 1 if value not in sp.choices else 0
            row = combo(sp.title, ([UNSET] if off else []) + [value_label(c) for c in sp.choices], subtitle=desc)
            row.set_selected(sp.choices.index(value) if not off else 0)

            def picked(r, *_, off=off) -> None:
                i = r.get_selected() - off
                if 0 <= i < len(sp.choices):
                    self.on_setting(sp, sp.choices[i])
            row.connect("notify::selected", picked)
        else:
            row = Adw.EntryRow(title=sp.title)
            row.set_text(str(value or ""))
            row.set_show_apply_button(True)
            row.connect("apply", lambda r, *_: self.on_setting(sp, r.get_text()))
            if desc:
                row.set_tooltip_text(desc)
        plain(row)
        if hasattr(row, "set_subtitle_lines"):
            row.set_subtitle_lines(3)
        tip = "\n".join(x for x in ((desc if sp.kind == "text" else ""), sp.path) if x)
        if tip:  # technical key, for people who know the config file
            row.set_tooltip_text(tip)
        if value is None and sp.kind != "bool" and hasattr(row, "set_subtitle"):
            unknown = (tr("Not set in your config: the default applies.") if self._live_ok
                       else tr("current value unknown (compositor config not read)"))
            row.set_subtitle((desc + "\n" if desc else "") + unknown)
        badge = Gtk.Label(label=tr("Modified"), valign=Gtk.Align.CENTER, visible=changed)
        badge.add_css_class("roudix-badge")
        undo = icon_button("edit-undo-symbolic", tr("Restore the default value"),
                           lambda: self.on_setting_reset(sp))
        undo.set_visible(changed)
        if sp.doc_url and sp.id.startswith("x:"):  # the long tail: point to the official explanation
            row.add_suffix(icon_button("help-browser-symbolic", tr("Open the documentation"),
                                       lambda u=sp.doc_url: self.open_doc(u)))
        row.add_suffix(badge)
        row.add_suffix(undo)
        bucket.setdefault(sp.id, []).append((row, badge, undo))
        return row

    def open_doc(self, url: str) -> None:
        try:
            Gio.AppInfo.launch_default_for_uri(url, None)
        except GLib.Error as e:
            self.toast(str(e.message))

    def _sync_badges(self, sid: str, changed: bool) -> None:
        for bucket in (self._set_rows, self._search_rows):
            for _row, badge, undo in bucket.get(sid, []):
                badge.set_visible(changed)
                undo.set_visible(changed)

    def on_setting(self, sp, value) -> None:
        if self._building:
            return
        if self.blocked():
            self.render_settings()
            return
        try:
            set_setting_override(sp.id, value)
        except ValueError as e:
            self.toast(str(e))
            self.render_settings()
            return
        self.reload()
        self._sync_badges(sp.id, sp.id in (get_overrides(self.data).get("settings") or {}))
        self._sync_nav()

    def on_setting_reset(self, sp) -> None:
        if self.blocked():
            return
        reset_setting(sp.id)
        self.reload()
        self.render_settings()
        self.toast(tr("{title} restored — rebuild required.").format(title=sp.title))

    # ── rendering ──
    def render_all(self) -> None:
        self.render_rules()
        self.render_screens()
        self.render_binds()
        self.render_pads()
        self.render_settings()

    def row(self, title: str, subtitle: str, on_edit, on_delete=None) -> Adw.ActionRow:
        r = Adw.ActionRow(title=title, subtitle=subtitle, activatable=True,
                          tooltip_text=tr("Click to edit"))
        plain(r)
        r.set_subtitle_lines(2)
        r.connect("activated", lambda *_: on_edit())
        if on_delete:
            r.add_suffix(icon_button("user-trash-symbolic", tr("Delete"), on_delete))
        r.add_suffix(Gtk.Image.new_from_icon_name("go-next-symbolic"))
        return r

    def render_rules(self) -> None:
        clear(self.rules_list)
        rules = self.rules()
        if not rules:
            self.rules_list.append(Adw.ActionRow(title=tr("No rules"),
                                                 subtitle=tr("Add one with the + button")))
        for i, r in enumerate(rules):
            m = r["match"]
            title = m.get("app_id", "") or m.get("title", "")
            sub = rule_summary(r) + (tr("  ·  title: {m}").format(m=m['title'])
                                     if "app_id" in m and "title" in m else "")
            self.rules_list.append(self.row(title, sub, lambda i=i: self.edit_rule(i), lambda i=i: self.delete_rule(i)))

    def render_screens(self) -> None:
        self.screens_page.refresh()

    def render_binds(self) -> None:
        clear(self.binds_list)
        B = backend()
        self._bind_rows: list[tuple[str, Adw.ActionRow]] = []
        mine = changed_bind_keys(get_overrides(self.data))
        for k, v in self.binds().items():
            title = k + ("  ✎" if k in mine else "")
            r = self.row(title, bind_action(v), lambda k=k: self.edit_bind(k),
                         (lambda k=k: self.delete_bind(k)) if B.can_delete_binds else None)
            self.binds_list.append(r)
            self._bind_rows.append((f"{k} {bind_action(v)}".lower(), r))
        if hasattr(self, "bind_search"):
            self.filter_binds(self.bind_search.get_text())

    def filter_binds(self, q: str) -> None:
        q = q.strip().lower()
        for text, r in getattr(self, "_bind_rows", []):
            r.set_visible(q in text)

    def render_pads(self) -> None:
        if "pads" not in backend().features:
            return
        clear(self.pads_list)
        pads = self.data.get("scratchpad", [])
        if not pads:
            self.pads_list.append(Adw.ActionRow(title=tr("No special workspace"),
                                                subtitle=tr("Add one with the + button")))
        for i, p in enumerate(pads):
            self.pads_list.append(self.row(p["name"], pad_summary(p), lambda i=i: self.edit_pad(i),
                                           lambda i=i: self.delete_pad(i)))

    def edit_pad(self, index) -> None:
        if self.blocked():
            return
        windows = list_windows()
        remember_windows(windows)
        sources = build_sources(windows, load_seen(), list_desktop_apps())
        initial = self.data.get("scratchpad", [])[index] if index is not None else None

        def done(pad):
            save_pad(pad, index)
            self.reload()
            self.render_pads()
            self.toast(tr("Saved — rebuild required."))
        PadDialog(self, sources, list_outputs(), initial, index, done).present()

    def delete_pad(self, index) -> None:
        if self.blocked():
            return
        save_pad(None, index)
        self.reload()
        self.render_pads()
        self.toast(tr("Deleted — rebuild required."))

    # ── actions ──
    def on_add(self) -> None:
        if self.blocked():
            return
        {"rules": lambda: self.edit_rule(None), "binds": lambda: self.edit_bind(None),
         "pads": lambda: self.edit_pad(None)}.get(
            self.page_name(), lambda: None)()

    def on_reset(self) -> None:
        if self.blocked():
            return
        p = self.page_name()
        if p == "binds":
            reset_override("keybinds")
            self.reload()
            self.render_binds()
            self.toast(tr("Shortcuts reset — rebuild required."))
        elif p == "screens":
            self.screens_page.reset_all()
        elif p.startswith("set-") or p == "advanced":
            mine = get_overrides(self.data).get("settings") or {}
            ids = [sp.id for sp in settings_catalog() if self._page_of(sp.group) == p and sp.id in mine]
            if not ids:
                self.toast(tr("Nothing to reset on this page."))
                return
            for sid in ids:
                reset_setting(sid)
            self.reload()
            self.render_settings()
            self.toast(tr("Settings reset — rebuild required."))

    def on_rebuild(self) -> None:
        if self.blocked():
            return
        try:
            term = spawn_rebuild()
        except (ValueError, OSError) as e:
            self.toast(str(e))
            return
        self.set_pending(False)
        self.toast(tr("Rebuild started in {term}.").format(term=term))

    def edit_rule(self, index) -> None:
        if self.blocked():
            return
        windows = list_windows()
        remember_windows(windows)
        sources = build_sources(windows, load_seen(), list_desktop_apps())
        initial = self.rules()[index] if index is not None else None

        def done(rule):
            if index is None:
                self.rules().append(rule)
            else:
                self.rules()[index] = rule
            self.persist()
            self.render_rules()
            self.toast(tr("Rule saved — rebuild required."))
        RuleDialog(self, sources, list_outputs(), initial, done).present()

    def delete_rule(self, index) -> None:
        if self.blocked():
            return
        del self.rules()[index]
        self.persist()
        self.render_rules()
        self.toast(tr("Rule deleted — rebuild required."))

    def edit_bind(self, key) -> None:
        if self.blocked():
            return
        table = self.binds()
        known = sorted({bind_action(v) for v in table.values()})
        action = bind_action(table[key]) if key in table else ""
        B = backend()

        def done(res):
            k, a = res
            try:
                edit_bind_override(k, a, old_key=key)
            except ValueError as e:
                self.toast(str(e))
                return
            self.reload()
            self.render_binds()
            self.toast(tr("{k} → {a} saved — rebuild required.").format(k=k, a=a))
        BindDialog(self, key or "", action, known, done).present()

    def delete_bind(self, key) -> None:
        if self.blocked():
            return
        try:
            delete_bind_override(key)
        except ValueError as e:
            self.toast(str(e))
            return
        self.reload()
        self.render_binds()
        self.toast(tr("{key} deleted — rebuild required.").format(key=key))


# ───────────────────────── application ─────────────────────────

def _wm_picker(self) -> Gtk.DropDown:
    ids = list(BACKENDS)
    pick = Gtk.DropDown.new_from_strings([BACKENDS[i].label for i in ids])
    pick.set_selected(ids.index(backend().id))
    for side in ("start", "end", "bottom"):
        getattr(pick, f"set_margin_{side}")(8)

    def done(error):
        if error is None:  # restart so that every page reloads with the new backend
            os.execv(sys.executable, [sys.executable, *sys.argv])
        pick.set_sensitive(True)
        pick.set_selected(ids.index(backend().id))
        dialog = Adw.MessageDialog(transient_for=self, heading=tr("Couldn't load this compositor"), body=error)
        dialog.add_response("ok", "OK")
        dialog.present()

    def work(wm):
        try:
            use_wm(wm)
            GLib.idle_add(done, None)
        except Exception as e:  # noqa: BLE001 - shown in the dialog
            GLib.idle_add(done, str(e))

    def changed(*_):
        wm = ids[pick.get_selected()]
        if wm == backend().id:
            return
        pick.set_sensitive(False)
        self.overlay.add_toast(Adw.Toast(title=tr("Loading the configuration, please wait…")))
        threading.Thread(target=work, args=(wm,), daemon=True).start()

    pick.connect("notify::selected", changed)
    return pick


ConfigWindow.make_wm_picker = _wm_picker


class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.win = None

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        Gtk.Window.set_default_icon_name(APP_ID)  # io.roudix.config, from hicolor

    def do_activate(self) -> None:
        if self.win:
            self.win.present()
            return
        reason = availability()
        if reason:
            self.win = self.unavailable(reason)
        elif needs_wm():
            self.win = self.chooser()
        else:
            try:
                msgs = bootstrap()
            except Exception as e:  # noqa: BLE001 - show anything to the user, no terminal here
                self.win = self.unavailable(tr("Couldn't prepare {custom_name}: {e}").format(custom_name=backend().custom_name, e=e))
                self.win.present()
                return
            self.win = ConfigWindow(self, msgs)
            if desktop_type() in BACKENDS:  # on a DE, only build what is picked
                threading.Thread(target=prefetch_refs, daemon=True).start()
        self.win.present()

    def chooser(self) -> Adw.ApplicationWindow:
        """First screen on a desktop without a backend: pick what to set up."""
        win = Adw.ApplicationWindow(application=self, title="Roudix Config", default_width=520, default_height=480)
        page = Adw.StatusPage(
            icon_name=APP_ID, title=tr("Which compositor do you want to set up?"),
            description=tr("Your current desktop stays {t}. Your changes will apply when you "
                           "switch to the compositor you pick.").format(t=desktop_type()))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, halign=Gtk.Align.CENTER)

        def done(error):
            if error is None:  # ROUDIX_BACKEND is now set: restart on it
                os.execv(sys.executable, [sys.executable, *sys.argv])
            box.set_sensitive(True)
            page.set_description(GLib.markup_escape_text(error))

        def work(wm):
            try:
                use_wm(wm)
                GLib.idle_add(done, None)
            except Exception as e:  # noqa: BLE001 - shown on the page
                GLib.idle_add(done, str(e))

        def pick(_button, wm):
            box.set_sensitive(False)
            page.set_description(tr("Loading the configuration, please wait…"))
            threading.Thread(target=work, args=(wm,), daemon=True).start()

        for wm, b in BACKENDS.items():
            button = Gtk.Button(label=b.label, width_request=220)
            button.add_css_class("pill")
            button.connect("clicked", pick, wm)
            box.append(button)
        page.set_child(box)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        win.set_content(view)
        return win

    def unavailable(self, reason: str) -> Adw.ApplicationWindow:
        win = Adw.ApplicationWindow(application=self, title="Roudix Config", default_width=520, default_height=360)
        page = Adw.StatusPage(icon_name="dialog-information-symbolic",
                              title=tr("Not available"), description=reason)
        view = Adw.ToolbarView(content=page)
        view.add_top_bar(Adw.HeaderBar())
        win.set_content(view)
        return win


def main() -> int:
    return App().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
