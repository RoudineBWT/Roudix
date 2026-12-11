#!/usr/bin/env python3
# roudix-kernel-switcher — GTK4/Adwaita GUI for kernel switching.
# Writes hardware.myKernel directly into local.nix and runs nh os boot.
#
# SCX scheduler selection has been moved to its own app, roudix-scheduler
# (see roudix-scheduler.py), to avoid mixing the two responsibilities.

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib, Gio, GObject, Gdk, Pango

import os
import re
import shutil
import socket
import subprocess
import threading
import logging
import sys
import time
import stat
import tempfile

def write_text_atomic(path, text):
    """Replace `path` with `text` without ever leaving it truncated: write a temp
    file next to it, fsync, then os.replace(). A symlink is followed (the link
    survives, its target is replaced) and the original mode / owner are kept.
    If the directory is not writable but the file is, falls back to an in-place
    write rather than failing."""
    real = os.path.realpath(path)
    directory = os.path.dirname(real) or "."
    try:
        st = os.stat(real)
    except FileNotFoundError:
        st = None
    try:
        fd, tmp = tempfile.mkstemp(dir=directory, prefix="." + os.path.basename(real) + ".", suffix=".tmp")
    except OSError:
        with open(real, "w", encoding="utf-8") as f:
            f.write(text)
        return
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if st is not None:
            os.chmod(tmp, stat.S_IMODE(st.st_mode))
            try:
                os.chown(tmp, st.st_uid, st.st_gid)
            except OSError:
                pass
        else:
            umask = os.umask(0)
            os.umask(umask)
            os.chmod(tmp, 0o666 & ~umask)
        os.replace(tmp, real)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ── Paths ─────────────────────────────────────────────────────────────────────

NH_FLAKE    = os.environ.get("NH_FLAKE", os.path.expanduser("~/.config/roudix"))
# Multi-host: see roudix-switcher.py's ROUDIX_HOST comment — the machine's
# own hostname is also its hosts/<name>/ directory name.
ROUDIX_HOST = os.environ.get("ROUDIX_HOST") or socket.gethostname()
CONFIG_FILE = os.path.join(NH_FLAKE, "hosts", ROUDIX_HOST, "local.nix")

ANSI_ESCAPE = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')

# ── Logging ───────────────────────────────────────────────────────────────────

LOG_DIR  = os.path.expanduser("~/.local/share/roudix-kernel-switcher")
LOG_FILE = os.path.join(LOG_DIR, "switcher.log")
# Not in /tmp: a predictable world-writable path lets another local user plant a
# symlink there and make us truncate/overwrite one of our files. XDG_RUNTIME_DIR is
# private to the user (0700); fall back to the per-user log dir.
TMP_LOG = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or LOG_DIR, "roudix-kernel-switcher.log")

def setup_logging():
    os.makedirs(LOG_DIR, exist_ok=True)
    logging.basicConfig(
        level=logging.DEBUG,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
            logging.FileHandler(TMP_LOG, mode="w", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )

log = logging.getLogger("roudix-kernel-switcher")


def reset_log():
    """Start the persistent log afresh. Called when a rebuild launched from the app
    begins, so switcher.log only holds the latest run instead of growing for ever."""
    for h in logging.getLogger().handlers:
        if isinstance(h, logging.FileHandler) and h.baseFilename == os.path.abspath(LOG_FILE):
            h.acquire()
            try:
                h.flush()
                if h.stream:
                    h.stream.truncate(0)
                    h.stream.seek(0)
            except OSError:
                pass  # a log we cannot truncate must never break the rebuild
            finally:
                h.release()

# ── translations (gettext) ───────────────────────────────────────────────────
# Messages are written in English: tr("…"). Catalogs live in po/<lang>.po and the Nix
# package compiles them to share/locale/<lang>/LC_MESSAGES/roudix-kernel-switcher.mo. The language
# comes from LANGUAGE / LC_ALL / LC_MESSAGES / LANG; a missing catalog falls back to English.
# Kernel names (cachyos-lto-v3, …) are never translated, only their descriptions.
import gettext as _gettext
import glob as _glob

_DOMAIN = "roudix-kernel-switcher"


def _find_localedir(domain):
    cands = [os.environ.get("ROUDIX_LOCALEDIR", "")]
    d = os.path.dirname(os.path.realpath(__file__))
    while True:
        cands += [os.path.join(d, "share", "locale"), os.path.join(d, "locale")]
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    for c in cands:
        if c and _glob.glob(os.path.join(c, "*", "LC_MESSAGES", domain + ".mo")):
            return c
    return None


_translation = _gettext.translation(_DOMAIN, _find_localedir(_DOMAIN), fallback=True)
tr = _translation.gettext          # tr("text")


# ── Kernel catalogue ──────────────────────────────────────────────────────────

KERNELS = {
    "Nixpkgs": [
        ("zen",             tr("linux-zen — mainline nixpkgs kernel, cached on cache.nixos.org, independent of the xddxdd overlay")),
        ("nixpkgs-lts",     tr("linux LTS — nixpkgs default kernel, cached on cache.nixos.org")),
        ("nixpkgs-latest",  tr("linux latest — newest mainline stable, cached on cache.nixos.org")),
        ("nixpkgs-testing", tr("linux_testing — mainline RC/testing kernel, cached on cache.nixos.org")),
        ("xanmod-lts",      tr("XanMod LTS — nixpkgs, performance governor + lazy preemption + BBRv3")),
        ("xanmod-latest",   tr("XanMod main branch — nixpkgs, newest XanMod")),
    ],
    "Latest": [
        ("cachyos-latest",          tr("Standard latest")),
        ("cachyos-latest-v3",       tr("x86_64-v3  —  recommended for modern CPUs")),
        ("cachyos-latest-v4",       "x86_64-v4  —  AVX-512"),
        ("cachyos-latest-zen4",     tr("AMD Zen 4 optimised")),
        ("cachyos-latest-lto",      "LTO"),
        ("cachyos-latest-lto-v3",   tr("LTO + v3  —  best perf on modern CPUs")),
        ("cachyos-latest-lto-v4",   "LTO + v4"),
        ("cachyos-latest-lto-zen4", "LTO + Zen 4"),
    ],
    "LTS": [
        ("cachyos-lts",             tr("Long-term support")),
        ("cachyos-lts-v3",          "LTS + v3"),
        ("cachyos-lts-v4",          "LTS + v4"),
        ("cachyos-lts-zen4",        "LTS + Zen 4"),
        ("cachyos-lts-lto",         "LTS + LTO"),
        ("cachyos-lts-lto-v3",      tr("LTS + LTO + v3  —  stable + performance")),
        ("cachyos-lts-lto-v4",      "LTS + LTO + v4"),
        ("cachyos-lts-lto-zen4",    "LTS + LTO + Zen 4"),
    ],
    "Variants": [
        ("cachyos-bore",            tr("BORE scheduler")),
        ("cachyos-bore-lto",        "BORE + LTO"),
        ("cachyos-bmq",             tr("BMQ scheduler")),
        ("cachyos-bmq-lto",         "BMQ + LTO"),
        ("cachyos-eevdf",           tr("EEVDF scheduler")),
        ("cachyos-eevdf-lto",       "EEVDF + LTO"),
        ("cachyos-hardened",        tr("Security hardened")),
        ("cachyos-hardened-lto",    tr("Hardened + LTO")),
        ("cachyos-rt-bore",         tr("Real-time + BORE")),
        ("cachyos-rt-bore-lto",     tr("Real-time + BORE + LTO")),
        ("cachyos-deckify",         tr("Steam Deck optimised")),
        ("cachyos-deckify-lto",     "Steam Deck + LTO"),
        ("cachyos-server",          tr("Server optimised")),
        ("cachyos-server-lto",      tr("Server + LTO")),
        ("cachyos-rc",              tr("Release candidate  —  unstable")),
        ("cachyos-rc-lto",          "RC + LTO"),
    ],
}

# Chaotic-Nyx — used only when hardware.myGpu == "nvidia" (ships
# nvidia_cachyos, the precompiled Nvidia driver matched to this kernel —
# deliberately no LTO here, more fragile on out-of-tree modules like nvidia)
KERNELS_CHAOTIC = {
    "Nixpkgs": [
        ("zen",             tr("linux-zen — nvidia module cached only with the open driver; "
                             "closed driver compiles locally on every bump")),
        ("nixpkgs-lts",     tr("linux LTS — same nvidia module caveat as zen")),
        ("nixpkgs-latest",  tr("linux latest — same nvidia module caveat as zen")),
        ("nixpkgs-testing", tr("linux_testing — mainline RC/testing kernel, same nvidia module caveat as zen")),
        ("xanmod-lts",      tr("XanMod LTS — same nvidia module caveat as zen")),
        ("xanmod-latest",   tr("XanMod main branch — same nvidia module caveat as zen")),
    ],
    "Chaotic-Nyx": [
        ("cachyos",          tr("Default  —  LTO + BORE, ships nvidia_cachyos")),
        ("cachyos-lts",      tr("Long-term support")),
        ("cachyos-server",   tr("Server optimised  —  no desktop tuning")),
        ("cachyos-hardened", tr("Security hardened")),
    ],
}


# Group headings (the dict keys above are identifiers and stay English)
GROUP_TITLES = {
    "Latest":   tr("Latest"),
    "Variants": tr("Variants"),
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def strip_ansi(text: str) -> str:
    return ANSI_ESCAPE.sub('', text)


def detect_current_gpu() -> str | None:
    try:
        text = open(CONFIG_FILE).read()
        m = re.search(r'hardware\.myGpu\s*=\s*"([^"]+)"', text)
        return m.group(1) if m else None
    except OSError:
        return None


def detect_nvidia_source() -> str:
    """hardware.nvidiaKernelSource: "chaotic" (default) or "xddxdd"."""
    try:
        text = open(CONFIG_FILE).read()
        m = re.search(r'^[ \t]*hardware\.nvidiaKernelSource\s*=\s*"([^"]+)"', text, re.M)
        return "xddxdd" if (m and m.group(1) == "xddxdd") else "chaotic"
    except OSError:
        return "chaotic"


def detect_nvidia_beta() -> bool:
    """hardware.nvidiaBeta (active line only, default false)."""
    try:
        text = open(CONFIG_FILE).read()
        m = re.search(r'^[ \t]*hardware\.nvidiaBeta\s*=\s*(true|false)', text, re.M)
        return bool(m and m.group(1) == "true")
    except OSError:
        return False


def detect_current_kernel(is_nvidia: bool) -> str | None:
    """is_nvidia = "reads the Chaotic-Nyx key" (nvidia and source == chaotic)."""
    key = "myKernelChaotic" if is_nvidia else "myKernel"
    try:
        with open(CONFIG_FILE) as f:
            text = f.read()
        m = re.search(rf'^[ \t]*hardware\.{key}\s*=\s*"([^"]+)"', text, re.M)
        return m.group(1) if m else None
    except OSError:
        return None


def _set_option_text(content: str, key: str, literal: str) -> str:
    """Set `hardware.<key> = <literal>;` in a local.nix text: replace the active
    line, else uncomment a commented one, else add it before the last `}`."""
    active = re.compile(rf'^([ \t]*hardware\.{key}[ \t]*=[ \t]*)[^;\n]*;', re.M)
    if active.search(content):
        return active.sub(lambda m: f"{m.group(1)}{literal};", content, count=1)
    commented = re.compile(rf'^([ \t]*)#[ \t]*(hardware\.{key}[ \t]*=[ \t]*)[^;\n]*;', re.M)
    if commented.search(content):
        return commented.sub(lambda m: f"{m.group(1)}{m.group(2)}{literal};", content, count=1)
    idx = content.rstrip().rfind("}")
    if idx == -1:
        return content
    return content[:idx] + f"  hardware.{key} = {literal};\n" + content[idx:]


def write_config(kernel: str | None, chaotic: bool, gpu_nvidia: bool,
                 source: str, beta: bool) -> bool | str:
    """One write for everything: the kernel key, and on nvidia hosts the
    kernel source and beta-driver options."""
    try:
        with open(CONFIG_FILE) as f:
            content = f.read()
        if gpu_nvidia:
            content = _set_option_text(content, "nvidiaKernelSource", f'"{source}"')
            content = _set_option_text(content, "nvidiaBeta", "true" if beta else "false")
            # Only one of myKernel / myKernelChaotic should be active at a time
            other = "myKernel" if chaotic else "myKernelChaotic"
            content = re.sub(rf'^([ \t]*)(hardware\.{other}[ \t]*=)',
                             lambda m: f"{m.group(1)}# {m.group(2)}", content, flags=re.M)
        if kernel:
            key = "myKernelChaotic" if chaotic else "myKernel"
            content = _set_option_text(content, key, f'"{kernel}"')
        write_text_atomic(CONFIG_FILE, content)
        log.info("Configuration updated: kernel=%s chaotic=%s source=%s beta=%s",
                 kernel, chaotic, source, beta)
        return True
    except Exception as e:
        log.error("Failed to write configuration: %s", e)
        return str(e)


# ── Styling ───────────────────────────────────────────────────────────────────

APP_VERSION = "2.0.0"
APP_WEBSITE = "https://github.com/RoudineBWT/Roudix"

APP_CSS = """
.roudix-pill {
  background-color: alpha(@success_bg_color, 0.2);
  color: @success_color;
  border-radius: 999px;
  padding: 2px 10px;
  font-size: 0.8em;
  font-weight: 700;
}
textview.roudix-term,
textview.roudix-term > text {
  background-color: transparent;
  color: @card_fg_color;
}
statuspage.roudix-ok image   { color: @success_color; opacity: 1; }
statuspage.roudix-fail image { color: @error_color;   opacity: 1; }
"""

# Log colours follow the GNOME palette and switch with the light/dark style.
LOG_COLORS = {
    "dark":  {"section": "#99c1f1", "ok": "#8ff0a4", "error": "#ff7b63", "warn": "#f8e45c"},
    "light": {"section": "#1c71d8", "ok": "#26a269", "error": "#c01c28", "warn": "#a2610a"},
}


def make_pill(text: str) -> Gtk.Label:
    pill = Gtk.Label(label=text)
    pill.add_css_class("roudix-pill")
    pill.set_valign(Gtk.Align.CENTER)
    return pill


# ── Kernel page ───────────────────────────────────────────────────────────────

class KernelPage(Adw.Bin):
    """Main view: a picker (AdwPreferencesPage) and, once applied, a build page
    pushed on an AdwNavigationView."""

    def __init__(self, window: "KernelSwitcher"):
        super().__init__()
        self._win      = window
        self._gpu_nvidia  = detect_current_gpu() == "nvidia"
        self._source      = detect_nvidia_source() if self._gpu_nvidia else "xddxdd"
        self._beta        = detect_nvidia_beta() if self._gpu_nvidia else False
        self._orig_source = self._source
        self._orig_beta   = self._beta
        # "_is_nvidia" = "uses the Chaotic-Nyx catalogue" (nvidia host that did
        # not opt into hardware.nvidiaKernelSource = "xddxdd")
        self._is_nvidia = self._gpu_nvidia and self._source == "chaotic"
        self._catalogue = KERNELS_CHAOTIC if self._is_nvidia else KERNELS
        self._active_kernel = detect_current_kernel(self._is_nvidia)
        self._current  = self._active_kernel
        self._selected = self._current
        self._anchor   = Gtk.CheckButton()
        self._rows        = []   # (variant, description, row, group)
        self._cat_groups  = []
        self._source_row  = None

        self._toasts = Adw.ToastOverlay()
        self._nav    = Adw.NavigationView()
        self._toasts.set_child(self._nav)
        self.set_child(self._toasts)

        self._nav.add(self._build_main_page())
        self._build_build_page()
        self._build_catalogue()
        self._refresh_apply()

    # ── Main page ─────────────────────────────────────────────────────────

    def _build_main_page(self) -> Adw.NavigationPage:
        self._toolbar = Adw.ToolbarView()

        # Header: search toggle + primary menu
        header = Adw.HeaderBar()
        self._search_btn = Gtk.ToggleButton(icon_name="system-search-symbolic")
        self._search_btn.set_tooltip_text(tr("Search kernels"))
        header.pack_start(self._search_btn)

        menu = Gio.Menu()
        menu.append(tr("About Kernel Switcher"), "app.about")
        menu.append(tr("Quit"), "app.quit")
        menu_btn = Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu)
        menu_btn.set_primary(True)
        header.pack_end(menu_btn)
        self._toolbar.add_top_bar(header)

        # Search bar (type anywhere or Ctrl+F)
        self._search_entry = Gtk.SearchEntry()
        self._search_entry.set_placeholder_text(tr("Search kernels"))
        self._search_entry.set_hexpand(True)
        self._search_entry.connect("search-changed", lambda *_: self._apply_filter())
        clamp = Adw.Clamp(maximum_size=420)
        clamp.set_child(self._search_entry)
        self._search_bar = Gtk.SearchBar()
        self._search_bar.set_child(clamp)
        self._search_bar.connect_entry(self._search_entry)
        self._search_bar.set_key_capture_widget(self._win)
        self._search_btn.bind_property(
            "active", self._search_bar, "search-mode-enabled",
            GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE)
        self._search_bar.connect("notify::search-mode-enabled", self._on_search_mode)
        self._toolbar.add_top_bar(self._search_bar)

        shortcuts = Gtk.ShortcutController()
        shortcuts.add_shortcut(Gtk.Shortcut.new(
            Gtk.ShortcutTrigger.parse_string("<Control>f"),
            Gtk.CallbackAction.new(self._on_ctrl_f)))
        self._win.add_controller(shortcuts)

        # Content
        self._page = Adw.PreferencesPage()
        self._toolbar.set_content(self._page)

        self._current_group = Adw.PreferencesGroup()
        self._active_row = Adw.ActionRow(title=tr("Active kernel"))
        self._active_row.set_use_markup(False)
        self._active_row.add_css_class("property")
        self._current_group.add(self._active_row)
        if not self._gpu_nvidia:
            self._source_row = Adw.ActionRow(title=tr("Kernel source"),
                                             subtitle=self._source_label())
            self._source_row.add_css_class("property")
            self._current_group.add(self._source_row)
        self._page.add(self._current_group)

        self._nvidia_group = None
        if self._gpu_nvidia:
            self._nvidia_group = Adw.PreferencesGroup(
                title=tr("Nvidia options"), description=self._nvidia_note_text())

            self._src_row = Adw.ComboRow()
            self._src_row.set_title(tr("Kernel source"))
            self._src_row.set_subtitle(
                tr("Chaotic-Nyx: precompiled Nvidia module. "
                   "xddxdd: more kernels, Nvidia module built locally."))
            self._src_row.set_model(Gtk.StringList.new(["Chaotic-Nyx", "xddxdd"]))
            self._src_row.set_selected(0 if self._source == "chaotic" else 1)
            self._src_row.connect("notify::selected", self._on_source_changed)
            self._nvidia_group.add(self._src_row)

            self._beta_row = Adw.SwitchRow()
            self._beta_row.set_title(tr("Beta driver"))
            self._beta_row.set_subtitle(
                tr("Test the beta Nvidia driver. Always built locally, "
                   "so rebuilds take longer."))
            self._beta_row.set_active(self._beta)
            self._beta_row.connect("notify::active", self._on_beta_toggled)
            self._nvidia_group.add(self._beta_row)
            self._page.add(self._nvidia_group)

        # Shown instead of the catalogue when the search matches nothing
        self._empty_group = Adw.PreferencesGroup()
        empty = Adw.StatusPage(icon_name="system-search-symbolic",
                               title=tr("No results"),
                               description=tr("No kernel matches your search."))
        empty.add_css_class("compact")
        self._empty_group.add(empty)
        self._empty_group.set_visible(False)
        self._page.add(self._empty_group)

        # Bottom bar: only revealed when there is something to apply
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        bar.add_css_class("toolbar")
        bar.set_margin_start(6)
        bar.set_margin_end(6)
        self._status_lbl = Gtk.Label()
        self._status_lbl.set_hexpand(True)
        self._status_lbl.set_halign(Gtk.Align.START)
        self._status_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        self._status_lbl.add_css_class("dim-label")
        bar.append(self._status_lbl)

        self._apply_btn = Gtk.Button(label=tr("Apply & Rebuild"))
        self._apply_btn.add_css_class("suggested-action")
        self._apply_btn.add_css_class("pill")
        self._apply_btn.set_sensitive(False)
        self._apply_btn.connect("clicked", self._on_apply)
        bar.append(self._apply_btn)
        self._toolbar.add_bottom_bar(bar)
        self._toolbar.set_reveal_bottom_bars(False)

        self._main_page = Adw.NavigationPage(title="Kernel Switcher")
        self._main_page.set_child(self._toolbar)
        return self._main_page

    # ── Build page (pushed while nh runs) ─────────────────────────────────

    def _build_build_page(self):
        tb = Adw.ToolbarView()
        tb.add_top_bar(Adw.HeaderBar())

        self._status_page = Adw.StatusPage()
        self._status_page.add_css_class("compact")

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)

        self._spinner = Gtk.Spinner()
        self._spinner.set_size_request(48, 48)
        self._spinner.set_halign(Gtk.Align.CENTER)
        box.append(self._spinner)

        self._last_line = Gtk.Label()
        self._last_line.set_ellipsize(Pango.EllipsizeMode.END)
        self._last_line.set_max_width_chars(60)
        self._last_line.add_css_class("dim-label")
        self._last_line.add_css_class("caption")
        box.append(self._last_line)

        self._done_btn = Gtk.Button(label=tr("Done"))
        self._done_btn.add_css_class("suggested-action")
        self._done_btn.add_css_class("pill")
        self._done_btn.set_halign(Gtk.Align.CENTER)
        self._done_btn.set_visible(False)
        self._done_btn.connect("clicked", lambda *_: self._nav.pop())
        box.append(self._done_btn)

        # Integrated terminal, tucked in a "Details" expander
        self._expander = Gtk.Expander(label=tr("Details"))
        term_scroll = Gtk.ScrolledWindow()
        term_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        term_scroll.set_min_content_height(260)
        term_scroll.set_margin_top(6)
        term_scroll.set_overflow(Gtk.Overflow.HIDDEN)
        term_scroll.add_css_class("card")
        self._term_scroll = term_scroll

        self._log_tv = Gtk.TextView()
        self._log_tv.set_editable(False)
        self._log_tv.set_cursor_visible(False)
        self._log_tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self._log_tv.set_monospace(True)
        self._log_tv.set_left_margin(12)
        self._log_tv.set_right_margin(12)
        self._log_tv.set_top_margin(10)
        self._log_tv.set_bottom_margin(10)
        self._log_tv.add_css_class("roudix-term")
        term_scroll.set_child(self._log_tv)
        self._expander.set_child(term_scroll)
        box.append(self._expander)

        self._log_buf = self._log_tv.get_buffer()
        self._log_buf.create_tag("section", weight=Pango.Weight.BOLD)
        self._log_buf.create_tag("info")
        self._log_buf.create_tag("ok")
        self._log_buf.create_tag("error")
        self._log_buf.create_tag("warn")
        self._log_buf.create_tag("dim", scale=0.85)
        self._apply_log_colors()
        Adw.StyleManager.get_default().connect("notify::dark", self._apply_log_colors)

        clamp = Adw.Clamp(maximum_size=560)
        clamp.set_child(box)
        self._status_page.set_child(clamp)
        tb.set_content(self._status_page)

        self._build_page = Adw.NavigationPage(title=tr("Building…"))
        self._build_page.set_child(tb)

    def _apply_log_colors(self, *_):
        dark = Adw.StyleManager.get_default().get_dark()
        table = self._log_buf.get_tag_table()
        for name, color in LOG_COLORS["dark" if dark else "light"].items():
            table.lookup(name).set_property("foreground", color)

    # ── Catalogue ─────────────────────────────────────────────────────────

    def _source_label(self) -> str:
        return tr("Chaotic-Nyx (GPU: nvidia)") if self._is_nvidia else "xddxdd"

    def _nvidia_note_text(self) -> str:
        if self._is_nvidia:
            return tr("Nvidia GPU detected — only Chaotic-Nyx variants are shown, "
                      "so nvidia_cachyos (precompiled driver) stays matched to your kernel.")
        return tr("Nvidia GPU detected — these kernels build the Nvidia module locally, "
                  "so rebuilds take longer.")

    def _build_catalogue(self):
        for group in self._cat_groups:
            self._page.remove(group)
        self._cat_groups.clear()
        self._rows.clear()
        self._anchor = Gtk.CheckButton()

        self._active_row.set_subtitle(self._current or "—")
        self._active_row.set_visible(bool(self._current))

        for group_name, entries in self._catalogue.items():
            group = Adw.PreferencesGroup(title=GROUP_TITLES.get(group_name, group_name))
            for variant, desc in entries:
                row = Adw.ActionRow(title=variant, subtitle=desc)
                row.set_use_markup(False)
                check = Gtk.CheckButton()
                check.set_group(self._anchor)
                check.set_valign(Gtk.Align.CENTER)
                if variant == self._selected:
                    check.set_active(True)
                check.connect("toggled", self._on_toggled, variant)
                row.add_prefix(check)
                row.set_activatable_widget(check)
                if variant == self._current:
                    row.add_suffix(make_pill(tr("Active")))
                group.add(row)
                self._rows.append((variant, desc, row, group))
            self._page.add(group)
            self._cat_groups.append(group)

        # keep the "no results" placeholder last
        self._page.remove(self._empty_group)
        self._page.add(self._empty_group)
        self._apply_filter()

    def _apply_filter(self):
        query = self._search_entry.get_text().strip().lower()
        shown = {}
        for variant, desc, row, group in self._rows:
            match = not query or query in variant.lower() or query in desc.lower()
            row.set_visible(match)
            shown[group] = shown.get(group, False) or match
        for group in self._cat_groups:
            group.set_visible(shown.get(group, False))
        self._empty_group.set_visible(bool(query) and not any(shown.values()))
        # status / options groups get out of the way while searching
        self._current_group.set_visible(
            not query and (bool(self._current) or self._source_row is not None))
        if self._nvidia_group is not None:
            self._nvidia_group.set_visible(not query)

    def _on_search_mode(self, bar, _pspec):
        if not bar.get_search_mode():
            self._search_entry.set_text("")

    def _on_ctrl_f(self, *_):
        if self._nav.get_visible_page() is self._main_page:
            self._search_btn.set_active(not self._search_btn.get_active())
        return True

    # ── Handlers ──────────────────────────────────────────────────────────

    def _on_source_changed(self, row, _pspec):
        self._source = "chaotic" if row.get_selected() == 0 else "xddxdd"
        self._is_nvidia = self._source == "chaotic"
        self._catalogue = KERNELS_CHAOTIC if self._is_nvidia else KERNELS
        # The "active kernel" only makes sense for the source in the config;
        # on the other source the user has to pick one.
        self._current = self._active_kernel if self._source == self._orig_source else None
        self._selected = self._current
        self._nvidia_group.set_description(self._nvidia_note_text())
        self._build_catalogue()
        self._refresh_apply()

    def _on_beta_toggled(self, row, _pspec):
        self._beta = row.get_active()
        self._refresh_apply()

    def _refresh_apply(self):
        source_changed = self._gpu_nvidia and self._source != self._orig_source
        beta_changed = self._gpu_nvidia and self._beta != self._orig_beta
        kernel_changed = bool(self._selected) and self._selected != self._current
        if source_changed and not self._selected:
            can, msg = False, tr("Select a kernel variant above.")
        elif kernel_changed:
            can, msg = True, tr("Will switch to: {variant}").format(variant=self._selected)
        elif source_changed or beta_changed:
            can, msg = True, tr("Nvidia options changed.")
        else:
            can, msg = False, ""
        self._apply_btn.set_sensitive(can)
        self._status_lbl.set_label(msg)
        # The bar only appears when there is something to apply (or to pick)
        self._toolbar.set_reveal_bottom_bars(can or bool(msg))

    def _on_toggled(self, check, variant):
        if check.get_active():
            self._selected = variant
            self._refresh_apply()

    def _on_apply(self, _btn):
        if not self._apply_btn.get_sensitive():
            return
        shown = self._selected or self._active_kernel or "?"
        body = tr("Kernel: <b>{current}</b> → <b>{selected}</b>").format(
            current=self._active_kernel or "?", selected=shown)
        if self._gpu_nvidia and (self._source != self._orig_source
                                 or self._beta != self._orig_beta):
            body += "\n" + tr("Nvidia options: {source}, beta driver: {beta}").format(
                source=self._source, beta="✓" if self._beta else "✗")
        dialog = Adw.AlertDialog()
        dialog.set_heading(tr("Apply changes?"))
        dialog.set_body(
            body + "\n\n" +
            tr("Your NixOS configuration will be rebuilt. This may take a few minutes.")
        )
        dialog.set_body_use_markup(True)
        dialog.add_response("cancel", tr("Cancel"))
        dialog.add_response("confirm", tr("Apply & Rebuild"))
        dialog.set_response_appearance("confirm", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("confirm")
        dialog.connect("response", self._on_confirm)
        dialog.present(self._win)

    def _on_confirm(self, dialog, response):
        if response != "confirm":
            return
        result = write_config(self._selected, self._is_nvidia, self._gpu_nvidia,
                              self._source, self._beta)
        if result is not True:
            toast = Adw.Toast(title=tr("✗ Error writing config: {error}").format(error=result))
            toast.set_use_markup(False)
            self._toasts.add_toast(toast)
            return
        self._apply_btn.set_sensitive(False)

        # Reset the build page and push it
        self._log_buf.set_text("")
        self._status_page.set_icon_name(None)
        self._status_page.remove_css_class("roudix-ok")
        self._status_page.remove_css_class("roudix-fail")
        self._build_page.set_title(tr("Building…"))
        self._status_page.set_title(tr("Building…"))
        self._status_page.set_description(
            tr("Your NixOS configuration is being rebuilt. This may take a few minutes."))
        self._spinner.set_visible(True)
        self._spinner.start()
        self._last_line.set_label("")
        self._last_line.set_visible(True)
        self._done_btn.set_visible(False)
        self._expander.set_expanded(False)
        self._build_page.set_can_pop(False)
        self._nav.push(self._build_page)

        self._term_line("=" * 50, "section")
        self._term_line(tr("Important Notices:"), "section")
        self._term_line("=" * 50, "section")
        self._term_line(tr("No issues currently reported."), "info")
        self._term_line("", "dim")
        self._term_line("=" * 50, "section")
        reset_log()
        threading.Thread(target=self._run_rebuild, daemon=True).start()

    # ── Rebuild ───────────────────────────────────────────────────────────

    def _run_rebuild(self):
        cmd = f"nh os boot --elevation-strategy pkexec --accept-flake-config {NH_FLAKE}"
        log.info("Running: %s", cmd)   # the log file stays in English
        GLib.idle_add(self._term_line, tr("Running: {cmd}").format(cmd=cmd), "dim")
        GLib.idle_add(self._term_line, tr("Checking repositories..."), "dim")
        try:
            proc = subprocess.Popen(
                ["nh", "os", "boot",
                 "--elevation-strategy", "pkexec",
                 "--accept-flake-config", f"path:{NH_FLAKE}"],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            )
            _buf = ""
            for ch in iter(lambda: proc.stdout.read(1), ""):
                if ch == "\r":
                    _buf = ""
                elif ch == "\n":
                    line = strip_ansi(_buf).strip()
                    _buf = ""
                    if line:
                        log.info(line)
                        GLib.idle_add(self._term_line, line, self._pick_tag(line))
                else:
                    _buf += ch
            if _buf.strip():
                line = strip_ansi(_buf).strip()
                if line:
                    log.info(line)
                    GLib.idle_add(self._term_line, line, self._pick_tag(line))
            proc.wait()
            rc = proc.returncode
        except FileNotFoundError:
            GLib.idle_add(self._term_line, tr("ERROR: 'nh' not found in PATH."), "error")
            rc = 127
        except Exception as e:
            GLib.idle_add(self._term_line, tr("ERROR: {error}").format(error=e), "error")
            rc = 1
        GLib.idle_add(self._finish_rebuild, self._selected, rc)

    def _term_line(self, text: str, tag_name: str = "info"):
        buf = self._log_buf
        end = buf.get_end_iter()
        tag = buf.get_tag_table().lookup(tag_name)
        if tag:
            buf.insert_with_tags(end, text + "\n", tag)
        else:
            buf.insert(end, text + "\n")
        adj = self._term_scroll.get_vadjustment()
        adj.set_value(adj.get_upper() - adj.get_page_size())
        if text.strip() and not text.startswith("="):
            self._last_line.set_label(text)

    def _pick_tag(self, line: str) -> str:
        lo = line.lower()
        if line.startswith("="):                                          return "section"
        if any(w in lo for w in ("error", "failed", "✗", "fail")):       return "error"
        if any(w in lo for w in ("warning", "warn")):                     return "warn"
        if any(w in lo for w in ("done", "success", "✓", "completed", "ok")): return "ok"
        if line.startswith(("Running", "Checking")):                      return "dim"
        return "info"

    def _finish_rebuild(self, kernel, rc):
        self._spinner.stop()
        self._spinner.set_visible(False)
        self._last_line.set_visible(False)
        self._done_btn.set_visible(True)
        self._build_page.set_can_pop(True)
        if rc == 0:
            if kernel:
                self._active_kernel = kernel
            self._orig_source = self._source
            self._orig_beta = self._beta
            self._current = self._active_kernel
            self._status_page.set_icon_name("object-select-symbolic")
            self._status_page.add_css_class("roudix-ok")
            self._build_page.set_title(tr("Kernel switched"))
            self._status_page.set_title(tr("Kernel switched"))
            self._status_page.set_description(
                tr("Reboot to start using {kernel}.").format(kernel=self._active_kernel or "?"))
            self._done_btn.set_label(tr("Done"))
            self._term_line("", "dim")
            self._term_line(tr("✓ Rebuild completed successfully. Reboot to apply changes."), "ok")
            self._build_catalogue()
        else:
            self._status_page.set_icon_name("dialog-error-symbolic")
            self._status_page.add_css_class("roudix-fail")
            self._build_page.set_title(tr("Build failed"))
            self._status_page.set_title(tr("Build failed"))
            self._status_page.set_description(
                tr("Exit code {rc}. See the details below.").format(rc=rc))
            self._done_btn.set_label(tr("Back"))
            self._expander.set_expanded(True)
            self._term_line("", "dim")
            self._term_line(tr("✗ Rebuild failed (exit code {rc}).").format(rc=rc), "error")
        self._refresh_apply()


# ── Main window ───────────────────────────────────────────────────────────────

class KernelSwitcher(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Kernel Switcher")
        self.set_default_size(600, 760)

        # SCX scheduler selection now lives in its own dedicated app,
        # roudix-scheduler (see scx.nix / roudix-scheduler.py).
        self.set_content(KernelPage(self))


# ── Application ───────────────────────────────────────────────────────────────

class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id="io.roudix.kernel-switcher",
                         flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.connect("activate", lambda app: KernelSwitcher(app).present())

    def do_startup(self):
        Adw.Application.do_startup(self)
        css = Gtk.CssProvider()
        css.load_from_string(APP_CSS)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        about = Gio.SimpleAction.new("about", None)
        about.connect("activate", self._on_about)
        self.add_action(about)

        quit_ = Gio.SimpleAction.new("quit", None)
        quit_.connect("activate", lambda *_: self.quit())
        self.add_action(quit_)
        self.set_accels_for_action("app.quit", ["<primary>q"])

    def _on_about(self, *_):
        dialog = Adw.AboutDialog(
            application_name="Kernel Switcher",
            application_icon="io.roudix.kernel-switcher",
            developer_name="Roudix",
            version=APP_VERSION,
            website=APP_WEBSITE,
            comments=tr("Switch between CachyOS kernel variants"),
            license_type=Gtk.License.MIT_X11,
        )
        dialog.present(self.get_active_window())


def main():
    setup_logging()
    log.info("=== Roudix Kernel Switcher started ===")
    log.info("NH_FLAKE: %s", NH_FLAKE)
    log.info("CONFIG_FILE: %s", CONFIG_FILE)
    App().run(sys.argv)

if __name__ == "__main__":
    main()
