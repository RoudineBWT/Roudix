#!/usr/bin/env python3
import gi
import os
import sys
import shutil
import subprocess
import threading

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Gdk, Adw, GLib, Gio


import sys as _sys, os as _os
_d = _os.path.dirname(_os.path.realpath(__file__))
_sys.path[:0] = [_os.path.join(_d, "..", "lib", "roudix-welcome"), _os.path.join(_d, "..", "roudix-common")]
from roudix_welcome_core import (
    DISABLED_MARKER,
    NH_FLAKE,
    CONFIG_FILE,
    ANSI_RE,
    setup_logging,
    log,
    tr,
    get_pretty_name,
    APPS,
    SYSTEM_APPS,
    LINKS,
    _SW,
    REBUILD_ARGV,
    TWEAKS,
    run_in_terminal,
    launch,
    SB_TOOL,
    EAC_REBOOT,
    EAC_CHECK,
    EAC_VENDORS,
    EAC_STEPS,
    EAC_WINDOWS_NOTE,
    EAC_STATE_ICONS,
    read_active_string_option,
    write_local_options,
    parse_eac_steps,
)


def open_uri(uri: str):
    log.info("Opening %s", uri)
    try:
        Gio.AppInfo.launch_default_for_uri(uri, None)
    except GLib.Error:
        log.exception("Could not open %s", uri)


CSS = """
/* Hero: soft accent gradient card behind the logo and title */
.roudix-hero {
    padding: 28px 20px 24px 20px;
    border-radius: 24px;
    background-image: linear-gradient(160deg,
        alpha(@accent_bg_color, 0.22),
        alpha(@accent_bg_color, 0.04));
}
.roudix-hero-title {
    font-size: 24pt;
    font-weight: 800;
}
.roudix-version-pill {
    padding: 3px 14px;
    border-radius: 999px;
    background-color: alpha(@accent_bg_color, 0.18);
    color: @accent_color;
    font-weight: bold;
}

/* Launcher tiles */
.roudix-tile {
    padding: 0;
    border-radius: 14px;
    transition: background-color 150ms ease;
}
.roudix-tile:hover {
    background-color: alpha(@accent_bg_color, 0.12);
}
.roudix-tile-icon {
    padding: 6px;
    border-radius: 10px;
    background-color: alpha(@window_fg_color, 0.06);
}

.roudix-term {
    font-family: monospace;
    font-size: 10pt;
}
"""


def icon_or_fallback(name: str, fallback: str = "application-x-executable-symbolic") -> str:
    display = Gdk.Display.get_default()
    if display is not None and not Gtk.IconTheme.get_for_display(display).has_icon(name):
        return fallback
    return name


class RunDialog(Adw.Dialog):
    """Runs a command and streams its output (nh/flatpak) in a small log view."""

    def __init__(self, title: str, argv: list[str], on_done=None):
        super().__init__()
        self._argv = argv
        self._running = True
        self._on_done = on_done            # called with the exit code once closed
        self.rc = None
        self.connect("closed", self._on_closed)
        self.set_title(title)
        self.set_content_width(600)
        self.set_content_height(440)
        self.set_can_close(False)          # no closing mid-run

        toolbar = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.set_show_end_title_buttons(False)
        header.set_show_start_title_buttons(False)
        self._spinner = Gtk.Spinner(spinning=True)
        header.pack_start(self._spinner)
        self._close_btn = Gtk.Button(label=tr("Close"))
        self._close_btn.set_sensitive(False)
        self._close_btn.connect("clicked", lambda _b: self.force_close())
        header.pack_end(self._close_btn)
        toolbar.add_top_bar(header)

        self._buf = Gtk.TextBuffer()
        tv = Gtk.TextView(buffer=self._buf)
        tv.set_editable(False)
        tv.set_cursor_visible(False)
        tv.set_monospace(True)
        tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        tv.set_top_margin(8)
        tv.set_bottom_margin(8)
        tv.set_left_margin(12)
        tv.set_right_margin(12)
        tv.add_css_class("roudix-term")
        self._scroll = Gtk.ScrolledWindow()
        self._scroll.set_child(tv)
        self._scroll.set_vexpand(True)
        toolbar.set_content(self._scroll)

        self._status = Gtk.Label(label=tr("Running…"))
        self._status.add_css_class("dim-label")
        self._status.set_margin_top(6)
        self._status.set_margin_bottom(6)
        toolbar.add_bottom_bar(self._status)
        self.set_child(toolbar)

    def start(self):
        threading.Thread(target=self._worker, daemon=True).start()

    def _on_closed(self, _dlg):
        if self._on_done is not None:
            self._on_done(self.rc)

    def _append(self, line: str):
        self._buf.insert(self._buf.get_end_iter(), line + "\n")
        adj = self._scroll.get_vadjustment()
        adj.set_value(adj.get_upper() - adj.get_page_size())
        return False

    def _worker(self):
        cmd = " ".join(self._argv)
        log.info("Running: %s", cmd)
        GLib.idle_add(self._append, "$ " + cmd)
        rc = 1
        try:
            proc = subprocess.Popen(
                self._argv,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, errors="replace",
            )
            for raw in proc.stdout:
                # progress bars rewrite the line with \r: keep the last frame
                line = ANSI_RE.sub("", raw.rstrip("\n").split("\r")[-1]).rstrip()
                if line:
                    log.info(line)
                    GLib.idle_add(self._append, line)
            proc.wait()
            rc = proc.returncode
        except FileNotFoundError:
            GLib.idle_add(self._append, tr("ERROR: '{cmd}' not found in PATH.").format(cmd=self._argv[0]))
            rc = 127
        except Exception as e:                      # noqa: BLE001
            GLib.idle_add(self._append, tr("ERROR: {error}").format(error=e))
        GLib.idle_add(self._finish, rc)

    def _finish(self, rc: int):
        self.rc = rc
        self._running = False
        self._spinner.set_spinning(False)
        self._status.set_label(
            tr("✓ Done") if rc == 0 else tr("✗ Failed (exit code {rc})").format(rc=rc)
        )
        self.set_can_close(True)
        self._close_btn.set_sensitive(True)
        return False


class RoudixWelcomeWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app)
        self.set_title(tr("Welcome to Roudix"))
        self.set_default_size(680, 760)
        self.set_size_request(360, 480)
        self.set_resizable(True)

        css = Gtk.CssProvider()
        css.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self._css_ref = css

        # ── Pages (Welcome / Tweaks), CachyOS Hello style ────────────────────
        self.stack = Adw.ViewStack()
        self.stack.add_titled_with_icon(
            self._wrap(self._build_welcome_page()), "welcome",
            tr("Welcome"), "go-home-symbolic")
        self.stack.add_titled_with_icon(
            self._wrap(self._build_tweaks_page()), "tweaks",
            tr("Tweaks"), "emblem-system-symbolic")

        # Secure Boot and EAC only exist on UEFI machines.
        if os.path.isdir("/sys/firmware/efi"):
            self.stack.add_titled_with_icon(
                self._wrap(self._build_eac_page()), "eac",
                tr("EAC"), "applications-games-symbolic")

        switcher = Adw.ViewSwitcher()
        switcher.set_stack(self.stack)
        switcher.set_policy(Adw.ViewSwitcherPolicy.WIDE)

        header = Adw.HeaderBar()
        header.set_title_widget(switcher)

        bottom_bar = Adw.ViewSwitcherBar()
        bottom_bar.set_stack(self.stack)

        toolbar = Adw.ToolbarView()
        toolbar.add_top_bar(header)
        toolbar.set_content(self.stack)
        toolbar.add_bottom_bar(bottom_bar)
        self.set_content(toolbar)

        # Narrow window: header switcher → bottom bar
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 500sp"))
        bp.add_setter(header, "title-widget", None)
        bp.add_setter(bottom_bar, "reveal", True)
        self.add_breakpoint(bp)

    # ── helpers ──────────────────────────────────────────────────────────────
    @staticmethod
    def _wrap(child: Gtk.Widget) -> Gtk.Widget:
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        clamp = Adw.Clamp()
        clamp.set_maximum_size(600)
        clamp.set_tightening_threshold(480)
        clamp.set_child(child)
        scroll.set_child(clamp)
        return scroll

    @staticmethod
    def _page_box() -> Gtk.Box:
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        box.set_margin_top(18)
        box.set_margin_bottom(28)
        box.set_margin_start(20)
        box.set_margin_end(20)
        return box

    def _make_tile(self, entry: dict) -> Gtk.Button:
        """Horizontal tile: icon in a soft rounded square, then title + subtitle,
        everything left-aligned so rows of tiles read like a clean list."""
        btn = Gtk.Button()
        btn.add_css_class("card")
        btn.add_css_class("roudix-tile")
        btn.set_size_request(210, -1)          # below this the grid drops to 1 column
        btn.connect("clicked", lambda _b, aid=entry["id"]: launch(aid))

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        row.set_margin_top(9)
        row.set_margin_bottom(9)
        row.set_margin_start(10)
        row.set_margin_end(10)

        holder = Gtk.Box()
        holder.add_css_class("roudix-tile-icon")
        holder.set_valign(Gtk.Align.CENTER)
        img = Gtk.Image.new_from_icon_name(icon_or_fallback(entry["icon"]))
        img.set_pixel_size(28)
        holder.append(img)
        row.append(holder)

        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        text.set_valign(Gtk.Align.CENTER)
        text.set_hexpand(True)

        title = Gtk.Label(label=entry["title"], xalign=0)
        title.add_css_class("heading")
        title.set_wrap(True)
        text.append(title)

        sub = Gtk.Label(label=entry["subtitle"], xalign=0)
        sub.add_css_class("dim-label")
        sub.add_css_class("caption")
        sub.set_wrap(True)
        text.append(sub)

        row.append(text)
        btn.set_child(row)
        return btn

    def _make_grid(self, entries: list) -> Gtk.FlowBox:
        """Responsive 2-column grid (1 column on narrow windows)."""
        flow = Gtk.FlowBox()
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        flow.set_homogeneous(True)
        flow.set_min_children_per_line(1)
        flow.set_max_children_per_line(2)
        flow.set_column_spacing(10)
        flow.set_row_spacing(10)
        for entry in entries:
            flow.append(self._make_tile(entry))
            # The tile button is the focus target, not its FlowBoxChild wrapper
            # (otherwise every tile gets a double focus ring).
            flow.get_last_child().set_focusable(False)
        return flow

    # ── Welcome page ─────────────────────────────────────────────────────────
    def _build_welcome_page(self) -> Gtk.Widget:
        main = self._page_box()

        # Hero
        hero = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        hero.add_css_class("roudix-hero")
        logo = Gtk.Image.new_from_icon_name("roudix-logo")
        logo.set_pixel_size(96)
        logo.set_margin_bottom(6)
        hero.append(logo)

        title = Gtk.Label(label=tr("Welcome to Roudix"))
        title.add_css_class("roudix-hero-title")
        title.set_wrap(True)
        title.set_justify(Gtk.Justification.CENTER)
        hero.append(title)

        tagline = Gtk.Label(label=tr("NixOS, made simple. Made yours."))
        tagline.add_css_class("dim-label")
        tagline.set_wrap(True)
        tagline.set_justify(Gtk.Justification.CENTER)
        tagline.set_max_width_chars(36)
        hero.append(tagline)

        pill = Gtk.Label(label=get_pretty_name())
        pill.add_css_class("roudix-version-pill")
        pill.add_css_class("caption")
        pill.set_halign(Gtk.Align.CENTER)
        pill.set_margin_top(10)
        hero.append(pill)
        main.append(hero)

        # Tiles: Roudix apps, then system tools (only installed ones). Both use a
        # PreferencesGroup so section spacing and titles match the other groups.
        apps_group = Adw.PreferencesGroup()
        apps_group.add(self._make_grid(APPS))
        main.append(apps_group)

        tools = [e for e in SYSTEM_APPS if shutil.which(e["id"])]
        if tools:
            tools_group = Adw.PreferencesGroup()
            tools_group.set_title(tr("System tools"))
            tools_group.add(self._make_grid(tools))
            main.append(tools_group)

        # Quick links: one boxed list, same look as the startup switch below
        links = [(t, i, u) for (t, i, u) in LINKS if u]
        if links:
            group = Adw.PreferencesGroup()
            group.set_title(tr("Resources"))
            for text, icon, url in links:
                row = Adw.ActionRow()
                row.set_title(GLib.markup_escape_text(text))
                row.add_prefix(Gtk.Image.new_from_icon_name(icon))
                row.add_suffix(Gtk.Image.new_from_icon_name(
                    icon_or_fallback("adw-external-link-symbolic", "go-next-symbolic")))
                row.set_activatable(True)
                row.connect("activated", lambda _r, u=url: open_uri(u))
                group.add(row)
            main.append(group)

        # Startup toggle (same marker mechanism as before)
        startup_group = Adw.PreferencesGroup()
        startup_row = Adw.SwitchRow()
        startup_row.set_title(tr("Show at startup"))
        startup_row.set_subtitle(tr("Show this window again on every login"))
        startup_row.set_active(not os.path.exists(DISABLED_MARKER))
        startup_row.connect("notify::active", self.on_startup_toggled)
        startup_group.add(startup_row)
        main.append(startup_group)
        return main

    # ── Tweaks page ──────────────────────────────────────────────────────────
    def _build_tweaks_page(self) -> Gtk.Widget:
        main = self._page_box()

        maint = Adw.PreferencesGroup()
        maint.set_title(tr("Maintenance"))
        maint.set_description(tr("Common system tasks, one click away."))
        for entry in TWEAKS:
            row = Adw.ActionRow()
            row.set_title(entry["title"])
            row.set_subtitle(entry["subtitle"])
            row.add_prefix(Gtk.Image.new_from_icon_name(entry["icon"]))
            btn = Gtk.Button(label=tr("Run"))
            if entry.get("style"):
                btn.add_css_class(entry["style"])
            btn.set_size_request(72, -1)       # same width on every row
            btn.set_valign(Gtk.Align.CENTER)
            btn.connect("clicked", lambda _b, e=entry: self.on_tweak(e))
            row.add_suffix(btn)
            row.set_activatable_widget(btn)
            maint.add(row)
        main.append(maint)

        cfg = Adw.PreferencesGroup()
        cfg.set_title(tr("Configuration"))
        row = Adw.ActionRow()
        row.set_title(tr("Open configuration folder"))
        row.set_subtitle(NH_FLAKE)
        row.add_prefix(Gtk.Image.new_from_icon_name("folder-symbolic"))
        row.add_suffix(Gtk.Image.new_from_icon_name("go-next-symbolic"))
        row.set_activatable(True)
        row.connect("activated", lambda _r: open_uri(Gio.File.new_for_path(NH_FLAKE).get_uri()))
        cfg.add(row)
        main.append(cfg)
        return main

    def on_tweak(self, entry: dict):
        if not entry.get("confirm"):
            self._run(entry)
            return
        dlg = Adw.AlertDialog(heading=entry["title"], body=entry["confirm"])
        dlg.add_response("cancel", tr("Cancel"))
        dlg.add_response("run", tr("Run"))
        dlg.set_response_appearance("run", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("cancel")
        dlg.set_close_response("cancel")
        dlg.connect("response", lambda _d, r, e=entry: self._run(e) if r == "run" else None)
        dlg.present(self)

    def _run(self, entry: dict):
        if entry.get("mode") == "terminal":
            if not run_in_terminal(entry["argv"]):
                dlg = Adw.AlertDialog(
                    heading=tr("No terminal found"),
                    body=tr("Open a terminal yourself and run `update`."),
                )
                dlg.add_response("ok", tr("Close"))
                dlg.present(self)
            return
        dlg = RunDialog(entry["title"], entry["argv"])
        dlg.present(self)
        dlg.start()

    # ── EAC page ─────────────────────────────────────────────────────────────
    def _build_eac_page(self) -> Gtk.Widget:
        main = self._page_box()
        self._eac_rows = []

        intro = Gtk.Label(
            label=tr("Easy Anti-Cheat for Linux (v2) wants Secure Boot, a TPM 2.0 and a kernel signed by a "
                     "well-known vendor. Roudix adds a separate “NixOS EAC” boot entry for it; your normal "
                     "system is not touched. Epic has not confirmed yet that this setup is accepted."),
            xalign=0)
        intro.set_wrap(True)
        intro.add_css_class("dim-label")
        main.append(intro)

        vendor_group = Adw.PreferencesGroup()
        self._eac_vendor_row = Adw.ComboRow()
        self._eac_vendor_row.set_title(tr("Kernel for the EAC entry"))
        self._eac_vendor_row.set_subtitle(tr("Whose signed kernel the “NixOS EAC” entry boots. Pick it before enabling the entry."))
        self._eac_vendor_row.set_model(Gtk.StringList.new([name for _id, name in EAC_VENDORS]))
        ids = [vid for vid, _name in EAC_VENDORS]
        current = read_active_string_option("roudix.boot.eac.vendor", "opensuse")
        self._eac_vendor_row.set_selected(ids.index(current) if current in ids else 0)
        vendor_group.add(self._eac_vendor_row)
        main.append(vendor_group)

        self._eac_check_btn = Gtk.Button(label=tr("Check my setup"))
        self._eac_check_btn.add_css_class("suggested-action")
        self._eac_check_btn.add_css_class("pill")
        self._eac_check_btn.set_halign(Gtk.Align.CENTER)
        self._eac_check_btn.connect("clicked", lambda _b: self._eac_refresh())
        main.append(self._eac_check_btn)

        self._eac_status = Gtk.Label(label="", xalign=0.5)
        self._eac_status.set_wrap(True)
        self._eac_status.set_justify(Gtk.Justification.CENTER)
        self._eac_status.add_css_class("dim-label")
        self._eac_status.set_visible(False)
        main.append(self._eac_status)

        self._eac_group = Adw.PreferencesGroup()
        self._eac_group.set_title(tr("Setup steps"))
        self._eac_group.set_visible(False)
        main.append(self._eac_group)

        # Shown once every step is done.
        self._eac_ready = Adw.PreferencesGroup()
        self._eac_ready.set_title(tr("Ready"))
        self._eac_ready.set_visible(False)

        row = Adw.ActionRow()
        row.set_title(tr("Restart into EAC"))
        row.set_subtitle(tr("Restarts once into the “NixOS EAC” entry. The next restart goes back to your normal system."))
        row.add_prefix(Gtk.Image.new_from_icon_name("system-reboot-symbolic"))
        btn = Gtk.Button(label=tr("Restart"))
        btn.add_css_class("suggested-action")
        btn.set_valign(Gtk.Align.CENTER)
        btn.connect("clicked", lambda _b: self._eac_restart())
        row.add_suffix(btn)
        self._eac_ready.add(row)

        row = Adw.ActionRow()
        row.set_title(tr("Check the requirements"))
        row.set_subtitle(tr("Run it while the “NixOS EAC” entry is running. It tests that boot against Epic’s published requirements."))
        row.add_prefix(Gtk.Image.new_from_icon_name("emblem-system-symbolic"))
        btn = Gtk.Button(label=tr("Run"))
        btn.set_valign(Gtk.Align.CENTER)
        btn.connect("clicked", lambda _b: self._run_dialog(
            tr("Check the EAC requirements"),
            ["pkexec", f"{_SW}/env", f"PATH={_SW}:/run/wrappers/bin", EAC_CHECK]))
        row.add_suffix(btn)
        self._eac_ready.add(row)
        main.append(self._eac_ready)
        return main

    # Small dialog helpers (the Tweaks page keeps its own, older, copies).
    def _confirm(self, heading: str, body: str, label: str, callback):
        dlg = Adw.AlertDialog(heading=heading, body=body)
        dlg.add_response("cancel", tr("Cancel"))
        dlg.add_response("ok", label)
        dlg.set_response_appearance("ok", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("cancel")
        dlg.set_close_response("cancel")
        dlg.connect("response", lambda _d, r: callback() if r == "ok" else None)
        dlg.present(self)

    def _error(self, heading: str, body: str):
        dlg = Adw.AlertDialog(heading=heading, body=body)
        dlg.add_response("ok", tr("Close"))
        dlg.present(self)

    def _run_dialog(self, title: str, argv: list[str], on_done=None):
        dlg = RunDialog(title, argv, on_done)
        dlg.present(self)
        dlg.start()

    def _spawn(self, argv: list[str]):
        """Start a command detached (a restart: nothing to wait for)."""
        log.info("Running: %s", " ".join(argv))
        try:
            subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             start_new_session=True)
        except OSError as e:
            log.exception("Could not run %s", argv[0])
            self._error(tr("Could not run the command"), f"{argv[0]}: {e}")

    # State: ask roudix-secureboot (root: pkexec), then draw the steps.
    def _eac_refresh(self):
        self._eac_check_btn.set_sensitive(False)
        self._eac_status.set_label(tr("Checking… your password is needed to read the keys."))
        self._eac_status.set_visible(True)
        threading.Thread(target=self._eac_worker, daemon=True).start()

    def _eac_worker(self):
        argv = ["pkexec", SB_TOOL, "steps"]
        log.info("Running: %s", " ".join(argv))
        try:
            res = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=600)
        except FileNotFoundError:
            GLib.idle_add(self._eac_failed, tr("ERROR: '{cmd}' not found in PATH.").format(cmd="pkexec"))
            return
        except subprocess.TimeoutExpired:
            GLib.idle_add(self._eac_failed, tr("Timed out."))
            return
        if res.returncode in (126, 127):
            GLib.idle_add(self._eac_failed, tr("Authentication cancelled."))
            return
        steps, nxt = parse_eac_steps(res.stdout)
        if res.returncode != 0 or not nxt:
            err = (res.stderr or res.stdout).strip().splitlines()
            GLib.idle_add(self._eac_failed,
                          tr("Could not read the setup state: {error}").format(error=err[-1] if err else res.returncode))
            return
        GLib.idle_add(self._eac_render, steps, nxt)

    def _eac_failed(self, message: str):
        self._eac_status.set_label(message)
        self._eac_check_btn.set_sensitive(True)
        return False

    def _eac_render(self, steps: list, nxt: str):
        for row in self._eac_rows:
            self._eac_group.remove(row)
        self._eac_rows = []
        by_id = {sid: state for sid, state, _text in steps}
        blocked = any(state == "blocked" for _sid, state, _text in steps)
        # The kernel vendor can't change once the entry is on: its CA is enrolled with the keys.
        self._eac_vendor_row.set_sensitive(by_id.get("eac_config") != "ok" and not blocked)

        for sid, state, _text in steps:
            if sid == "windows":
                continue                      # a note on the enroll step, not a step
            meta = EAC_STEPS.get(sid, {})
            is_next = sid == nxt
            if state == "ok":
                kind, sub = "ok", tr("Done")
            elif state == "blocked":
                kind, sub = "blocked", meta.get("blocked", "")
            elif state == "info":
                kind, sub = "info", meta.get("info", "")
            elif is_next:
                kind, sub = "next", meta.get(state, "")
                if sid == "enroll" and "windows" in by_id:
                    sub = f"{sub}\n\n{EAC_WINDOWS_NOTE}"
            else:
                kind, sub = "pending", tr("Comes after the steps above.")

            row = Adw.ActionRow()
            row.set_title(GLib.markup_escape_text(meta.get("title", sid)))
            row.set_subtitle(GLib.markup_escape_text(sub))
            icon_name, css = EAC_STATE_ICONS[kind]
            icon = Gtk.Image.new_from_icon_name(icon_name)
            icon.add_css_class(css)
            row.add_prefix(icon)
            label = meta.get("action") if state == "todo" else meta.get("manual_action") if state == "manual" else None
            if is_next and label:
                btn = Gtk.Button(label=label)
                btn.add_css_class("suggested-action")
                btn.set_valign(Gtk.Align.CENTER)
                btn.connect("clicked", lambda _b, i=sid, st=state: self._eac_action(i, st))
                row.add_suffix(btn)
            self._eac_group.add(row)
            self._eac_rows.append(row)

        self._eac_group.set_visible(True)
        self._eac_ready.set_visible(nxt == "ready")
        if nxt == "ready":
            self._eac_status.set_label(tr("Everything is in place."))
        elif blocked:
            self._eac_status.set_label(tr("This PC cannot use EAC for now (see below)."))
        else:
            title = EAC_STEPS.get(nxt, {}).get("title", nxt)
            self._eac_status.set_label(tr("Next step: {step}").format(step=title))
        self._eac_status.set_visible(True)
        self._eac_check_btn.set_label(tr("Check again"))
        self._eac_check_btn.set_sensitive(True)
        return False

    # Actions of the "next" step.
    def _eac_action(self, sid: str, state: str):
        def refresh(_rc=None):
            self._eac_refresh()

        if sid == "keys":
            self._run_dialog(tr("Create keys"), ["pkexec", SB_TOOL, "-y", "create-keys"], refresh)
        elif sid == "eac_config":
            vendor = EAC_VENDORS[self._eac_vendor_row.get_selected()][0]
            self._confirm(
                tr("Enable the EAC boot entry"),
                tr("This turns on the “NixOS EAC” boot entry in your configuration and rebuilds the system. "
                   "Your normal boot entry stays as it is. Continue?"),
                tr("Enable and rebuild"),
                lambda: self._eac_apply({"roudix.boot.eac.enable": True,
                                         "roudix.boot.eac.vendor": vendor}))
        elif sid == "sign":
            self._confirm(
                tr("Sign the bootloader"),
                tr("This turns on Secure Boot signing in your configuration and rebuilds, so the bootloader is "
                   "signed with your keys. Secure Boot stays off in the firmware until you turn it on yourself. "
                   "Continue?"),
                tr("Enable and rebuild"),
                lambda: self._eac_apply({"roudix.boot.secureBoot.enable": True}))
        elif sid == "entry":
            self._confirm(tr("Apply configuration"), tr("Rebuild the system now? This can take a while."),
                          tr("Rebuild"), lambda: self._eac_apply({}))
        elif sid == "enroll" and state == "todo":
            self._run_dialog(tr("Enroll keys"), ["pkexec", SB_TOOL, "-y", "enroll"], refresh)
        elif state == "manual":               # enroll / secureboot: the firmware setup
            self._confirm(
                tr("Restart into firmware setup"),
                tr("Save your work first. The computer restarts straight into the firmware setup."),
                tr("Restart"),
                lambda: self._spawn(["pkexec", SB_TOOL, "-y", "firmware"]))

    def _eac_apply(self, options: dict):
        """Write the options to local.nix (if any), rebuild, then look again."""
        if options:
            err = write_local_options(options)
            if err:
                self._error(tr("Could not update your configuration"), f"{CONFIG_FILE}: {err}")
                return
        self._run_dialog(tr("Apply configuration"), REBUILD_ARGV, lambda _rc: self._eac_refresh())

    def _eac_restart(self):
        def go():
            if not os.access(EAC_REBOOT, os.X_OK):
                self._error(tr("EAC restart not available"),
                            tr("roudix-eac-reboot was not found. Run `sudo eac-reboot` in a terminal instead."))
                return
            self._spawn([EAC_REBOOT])
        self._confirm(
            tr("Restart into EAC"),
            tr("Save your work first. The computer restarts once into the “NixOS EAC” entry; "
               "the next restart goes back to your normal system."),
            tr("Restart"), go)

    def on_startup_toggled(self, row, _pspec):
        show_at_startup = row.get_active()
        try:
            if show_at_startup:
                if os.path.exists(DISABLED_MARKER):
                    os.remove(DISABLED_MARKER)
                    log.info("Startup re-enabled (marker removed)")
            else:
                os.makedirs(os.path.dirname(DISABLED_MARKER), exist_ok=True)
                open(DISABLED_MARKER, "a").close()
                log.info("Startup disabled (marker created)")
        except OSError:
            log.exception("Could not update startup marker at %s", DISABLED_MARKER)


class RoudixWelcomeApp(Adw.Application):
    def __init__(self):
        super().__init__(
            application_id="io.roudix.welcome",
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )
        self.connect("activate", self.on_activate)

    def on_activate(self, app):
        win = self.props.active_window or RoudixWelcomeWindow(app)
        win.present()


def main():
    setup_logging()
    log.info("=== Roudix Welcome started ===")
    app = RoudixWelcomeApp()
    sys.exit(app.run(sys.argv))


if __name__ == "__main__":
    main()
