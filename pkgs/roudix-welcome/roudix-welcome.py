#!/usr/bin/env python3
import gi
import os
import sys
import logging
import re
import shlex
import shutil
import socket
import subprocess
import threading
import stat
import tempfile

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Gdk, Adw, GLib, Gio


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
LOG_DIR  = os.path.expanduser("~/.local/share/roudix-welcome")
LOG_FILE = os.path.join(LOG_DIR, "welcome.log")

# Read by the roudix-welcome.service ConditionPathExists=! check (see the
# roudix.welcome Home Manager module) — touching/removing this file is the
# only thing the "Show at startup" switch below does. It never touches
# systemd enablement itself, so the toggle survives `nh os switch` rebuilds
# instead of being fought by Home Manager re-linking the unit every time.
#
# NOTE: this must NOT live under ~/.config/roudix — that's the root of the
# git-cloned Roudix repo itself (the autoupdate/gitwatch "clone directly"
# model), so a marker there gets picked up and auto-committed by gitwatch.
# ~/.local/state is the correct XDG spot for this kind of per-user runtime
# state, and matches LOG_DIR above.
DISABLED_MARKER = os.path.expanduser("~/.local/state/roudix-welcome/disabled")

GITHUB_URL = "https://github.com/RoudineBWT/Roudix"
DOCS_URL   = GITHUB_URL + "#documentation"
ISSUES_URL = GITHUB_URL + "/issues"
RELEASES_URL = GITHUB_URL + "/releases"
# Optional community links: leave empty to hide the button.
YOUTUBE_URL = ""   # e.g. "https://www.youtube.com/@Roudine"
DISCORD_URL = ""   # e.g. "https://discord.gg/xxxx"

# Same default as roudix-kernel-switcher / roudix-scheduler.
NH_FLAKE = os.environ.get("NH_FLAKE", os.path.expanduser("~/.config/roudix"))

# The machine's own hostname doubles as its hosts/<name>/ directory (same rule as
# roudix-switcher): that is where the EAC page writes its options.
ROUDIX_HOST = os.environ.get("ROUDIX_HOST") or socket.gethostname()
CONFIG_FILE = os.path.join(NH_FLAKE, "hosts", ROUDIX_HOST, "local.nix")

ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")


def setup_logging():
    os.makedirs(LOG_DIR, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(LOG_FILE, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


log = logging.getLogger("roudix-welcome")


# ── translations (gettext) ───────────────────────────────────────────────────
# Messages are written in English: tr("…"). Catalogs live in po/<lang>.po and the Nix
# package compiles them to share/locale/<lang>/LC_MESSAGES/roudix-welcome.mo. The language comes
# from LANGUAGE / LC_ALL / LC_MESSAGES / LANG; a missing catalog falls back to English.
import gettext as _gettext
import glob as _glob

_DOMAIN = "roudix-welcome"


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
tr = _translation.gettext        # tr("text")
trc = _translation.pgettext      # trc("context", "text")


def tr_noop(text):
    """Mark a string for extraction now, translate it later with tr()."""
    return text


def get_pretty_name() -> str:
    """Read PRETTY_NAME from /etc/os-release (set by version.nix) for the
    footer, e.g. 'Roudix 26.11'. Falls back to a plain 'Roudix' label if
    the file is missing or unreadable (e.g. running off-target for a
    quick UI check)."""
    try:
        with open("/etc/os-release", encoding="utf-8") as f:
            for line in f:
                if line.startswith("PRETTY_NAME="):
                    return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return "Roudix"


def open_uri(uri: str):
    log.info("Opening %s", uri)
    try:
        Gio.AppInfo.launch_default_for_uri(uri, None)
    except GLib.Error:
        log.exception("Could not open %s", uri)


# ── Launcher catalogue ────────────────────────────────────────────────────────
# Each entry launches an already-installed Roudix app as a fully detached
# process (own session, stdout/stderr dropped) so closing roudix-welcome
# never takes the launched app down with it.
APPS = [
    {
        "id":       "roudix-store",
        "icon":     "io.roudix.store",
        "title":    tr("Software Store"),
        "subtitle": tr("Install nixpkgs and Flatpak apps"),
    },
    {
        "id":       "roudix-switcher",
        "icon":     "io.roudix.switcher",
        "title":    tr("Customizer"),
        "subtitle": tr("Desktop, shell, apps and system tweaks"),
    },
    {
        "id":       "roudix-kernel-switcher",
        "icon":     "io.roudix.kernel-switcher",
        "title":    tr("Kernel Switcher"),
        "subtitle": tr("Pick your CachyOS kernel variant"),
    },
    {
        # Binary/desktop id is "roudix-scheduler" (see
        # pkgs/roudix-scheduler-switcher/default.nix) even though the Nix
        # attribute/module is roudix-scheduler-switcher.
        "id":       "roudix-scheduler",
        "icon":     "io.roudix.scheduler",
        "title":    tr("SCX Scheduler"),
        "subtitle": tr("Choose and apply an SCX scheduler"),
    },
]

# Second group, "System tools". Not every machine has all of them (roudix-config
# only exists for Umbriel/Niri/MangoWC), so tiles whose binary is not on PATH
# are hidden instead of failing on click.
SYSTEM_APPS = [
    {
        "id":       "roudix-disk",
        "icon":     "io.roudix.disk",
        "title":    tr("Disks"),
        "subtitle": tr("Mount, format and manage your extra disks"),
    },
    {
        "id":       "roudix-firewall",
        "icon":     "io.roudix.firewall",
        "title":    tr("Firewall"),
        "subtitle": tr("Open ports and trusted interfaces"),
    },
    {
        "id":       "roudix-hw-sync-gui",
        "icon":     "io.roudix.hw-sync",
        "title":    tr("Hardware Sync"),
        "subtitle": tr("Changed PC? Update your CPU/GPU settings"),
    },
    {
        "id":       "roudix-config",
        "icon":     "io.roudix.config",
        "title":    tr("Compositor Config"),
        "subtitle": tr("Window rules, screens and shortcuts"),
    },
]

# Quick links shown under the tiles (CachyOS Hello style). Entries whose URL is
# empty are skipped.
LINKS = [
    (tr("Documentation"), "help-browser-symbolic",         DOCS_URL),
    (tr("Source code"),   "system-software-install-symbolic", GITHUB_URL),
    (tr("Release notes"), "starred-symbolic",              RELEASES_URL),
    (tr("Report a bug"),  "dialog-warning-symbolic",       ISSUES_URL),
    (tr("YouTube"),       "camera-video-symbolic",         YOUTUBE_URL),
    (tr("Discord"),       "chat-bubble-text-symbolic",     DISCORD_URL),
]

# Maintenance actions ("Tweaks" page), mirroring the shell aliases from
# docs/aliases.md:
#   update  -> roudix-update   (git pull + nh os switch + Flatpaks; runs `sudo -v`,
#                               i.e. needs a real tty -> opened in a terminal)
#   rebuild -> nh os switch    (pkexec instead of sudo: there is no tty in a GUI)
#   cleanup -> delete system generations +3 + nix-collect-garbage (via pkexec)
# mode "dialog" streams the output in RunDialog, "terminal" opens a terminal.
_SW = "/run/current-system/sw/bin"
REBUILD_ARGV = ["nh", "os", "switch", "--elevation-strategy", "pkexec",
                "--accept-flake-config", f"path:{NH_FLAKE}"]
TWEAKS = [
    {
        "icon":     "software-update-available-symbolic",
        "title":    tr("Check for updates"),
        "subtitle": tr("See if new commits are available (nothing is changed)"),
        "confirm":  None,
        "mode":     "dialog",
        "argv":     ["roudix-update", "--check"],
    },
    {
        "icon":     "system-software-update-symbolic",
        "title":    tr("Update system"),
        "subtitle": tr("Pull, rebuild, switch and update Flatpaks (same as `update`)"),
        "confirm":  tr("Open a terminal and run the update? You will be asked for your password."),
        "mode":     "terminal",
        "argv":     ["roudix-update"],
        "style":    "suggested-action",
    },
    {
        "icon":     "view-refresh-symbolic",
        "title":    tr("Apply configuration"),
        "subtitle": tr("Rebuild and switch now (same as `rebuild`)"),
        "confirm":  tr("Rebuild the system now? This can take a while."),
        "mode":     "dialog",
        "argv":     REBUILD_ARGV,
    },
    {
        "icon":     "user-trash-symbolic",
        "title":    tr("Clean old generations"),
        "subtitle": tr("Keep the last 3 generations, then garbage-collect (same as `cleanup`)"),
        "confirm":  tr("Remove old system generations? You will not be able to roll back to them."),
        "mode":     "dialog",
        "argv":     ["pkexec", "sh", "-c",
                     f"{_SW}/nix-env --delete-generations +3 "
                     f"--profile /nix/var/nix/profiles/system && "
                     f"{_SW}/nix-collect-garbage"],
        "style":    "destructive-action",
    },
    {
        "icon":     "text-x-generic-symbolic",
        "title":    tr("Show last update log"),
        "subtitle": tr("Output of the last run of `update`"),
        "confirm":  None,
        "mode":     "dialog",
        "argv":     ["roudix-update", "--log"],
    },
]

# Terminal emulators Roudix can ship (roudix.terminal) -> how to run a command in them.
TERMINALS = {
    "ghostty":        lambda c: ["ghostty", "-e", *c],
    "kitty":          lambda c: ["kitty", *c],
    "alacritty":      lambda c: ["alacritty", "-e", *c],
    "foot":           lambda c: ["foot", *c],
    "wezterm":        lambda c: ["wezterm", "start", "--", *c],
    "konsole":        lambda c: ["konsole", "-e", *c],
    "ptyxis":         lambda c: ["ptyxis", "--", *c],
    "velocitty":      lambda c: ["velocitty", "-e", *c],
    "gnome-terminal": lambda c: ["gnome-terminal", "--", *c],
    "xterm":          lambda c: ["xterm", "-e", *c],
}


def find_terminal():
    """$TERMINAL (set by the compositor modules) first, then the first one installed."""
    pref = os.path.basename(os.environ.get("TERMINAL", ""))
    for name in ([pref] if pref in TERMINALS else []) + list(TERMINALS):
        if shutil.which(name):
            return name
    return None


def run_in_terminal(argv: list[str]) -> bool:
    name = find_terminal()
    if name is None:
        log.error("No terminal emulator found")
        return False
    # Keep the window open at the end so the output can be read.
    inner = " ".join(shlex.quote(a) for a in argv)
    script = f'{inner}; echo; read -rp {shlex.quote(tr("Press Enter to close…"))} _'
    cmd = TERMINALS[name](["bash", "-c", script])
    log.info("Opening %s: %s", name, inner)
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        return True
    except OSError:
        log.exception("Could not start %s", name)
        return False


def launch(app_id: str):
    log.info("Launching %s", app_id)
    try:
        subprocess.Popen(
            [app_id],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except FileNotFoundError:
        log.exception("Could not find %s on PATH", app_id)


# ── EAC Linux v2 setup (roudix.boot.secureBoot / roudix.boot.eac) ─────────────
# The "EAC" page walks through docs/secure-boot-eac.md. The state comes from
# `roudix-secureboot steps` (it needs root to read the sbctl keys: pkexec), which
# prints one "<id>\t<state>\t<text>" line per step and a "next\t<id>" line.
# The ids are the contract: the texts below are what the page shows for them.
SB_TOOL    = f"{_SW}/roudix-secureboot"
EAC_REBOOT = f"{_SW}/roudix-eac-reboot"
EAC_CHECK  = f"{_SW}/eacnix-check"

# roudix.boot.eac.vendor: (id, name). Names are brands, not translated.
EAC_VENDORS = [("opensuse", "openSUSE"), ("cachyos", "CachyOS")]

# "todo" = the page can do it, "manual" = needs the firmware setup, "blocked" = this PC
# can't do EAC, "info" = nothing to do. "action" / "manual_action" label the button.
EAC_STEPS = {
    "uefi": {
        "title":   tr("UEFI firmware"),
        "blocked": tr("This PC started in legacy BIOS mode. Secure Boot and EAC need UEFI."),
    },
    "tpm": {
        "title":   tr("TPM 2.0"),
        "blocked": tr("No TPM 2.0 found. EAC needs one: look for fTPM (AMD) or PTT (Intel) in the firmware setup and turn it on."),
    },
    "bootloader": {
        "title":   tr("Limine bootloader"),
        "blocked": tr("The EAC entry needs the Limine bootloader. Switch to it in the Customizer first."),
    },
    "keys": {
        "title":  tr("Signing keys"),
        "todo":   tr("Create the keys Roudix signs its bootloader with. Back up /var/lib/sbctl afterwards."),
        "action": tr("Create keys"),
    },
    "eac_config": {
        "title":  tr("EAC boot entry"),
        "todo":   tr("Turn on the “NixOS EAC” entry and rebuild. This also puts the kernel vendor’s certificate next to your keys, so both can be enrolled in one go."),
        "action": tr("Enable and rebuild"),
    },
    "enroll": {
        "title":         tr("Keys in the firmware"),
        "todo":          tr("The firmware is in Setup Mode: enroll your keys now. Microsoft’s are kept."),
        "action":        tr("Enroll keys"),
        "manual":        tr("The firmware has to be in Setup Mode first. In its setup, clear (do not restore) the Secure Boot keys and leave Secure Boot off. Then start Roudix again and come back here."),
        "manual_action": tr("Restart into firmware setup"),
    },
    "sign": {
        "title":  tr("Signed bootloader"),
        "todo":   tr("Turn on Secure Boot signing and rebuild, so the bootloader is signed with your keys."),
        "action": tr("Enable and rebuild"),
    },
    "secureboot": {
        "title":         tr("Secure Boot"),
        "manual":        tr("Restart once with Secure Boot still off to check that Roudix starts normally. Then turn Secure Boot on in the firmware setup."),
        "manual_action": tr("Restart into firmware setup"),
    },
    "entry": {
        "title":  tr("“NixOS EAC” boot entry"),
        "todo":   tr("The entry is not in the firmware yet. Rebuild, and look for an eacnix warning in the build log."),
        "action": tr("Rebuild"),
    },
    "service": {
        "title": tr("EAC service"),
        "info":  tr("Epic installs it the first time a protected game starts. Start the game from a graphical session: it asks for your password."),
    },
}
EAC_WINDOWS_NOTE = tr("Windows is installed: if it uses BitLocker, have its recovery key ready (aka.ms/myrecoverykey). Changing the Secure Boot keys can make it ask for it.")

# (icon, css class) per row state
EAC_STATE_ICONS = {
    "ok":      ("object-select-symbolic",       "success"),
    "next":    ("go-next-symbolic",             "accent"),
    "pending": ("view-more-symbolic",           "dim-label"),
    "blocked": ("dialog-error-symbolic",        "error"),
    "info":    ("dialog-information-symbolic",  "dim-label"),
}


def _insert_before_closing_brace(content: str, line: str) -> str:
    """Append a line just before the final closing brace (or at EOF)."""
    new = content.rstrip()
    if new.endswith("}"):
        return new[:-1] + f"  {line}\n}}"
    return content + f"\n{line}\n"


def read_active_string_option(key: str, default: str) -> str:
    """Value of an ACTIVE `key = "value";` line in the host's local.nix
    (commented-out examples are ignored), or `default`."""
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            for line in f:
                if line.lstrip().startswith("#"):
                    continue
                m = re.search(r"(?<![\w.\-])" + re.escape(key) + r'\s*=\s*"([^"]*)"', line)
                if m:
                    return m.group(1)
    except OSError:
        pass
    return default


def write_local_options(options: dict):
    """Set `key = true;` / `key = "value";` lines in the host's local.nix, updating
    an active line in place or adding one (a commented-out example is left alone).
    Returns None, or an error message."""
    try:
        with open(CONFIG_FILE, encoding="utf-8") as f:
            content = f.read()
    except OSError as e:
        return str(e)
    for key, value in options.items():
        if isinstance(value, bool):
            lit = "true" if value else "false"
            pattern = re.compile(r"^([ \t]*)" + re.escape(key) + r"\s*=\s*(?:true|false)", re.MULTILINE)
        else:
            lit = f'"{value}"'
            pattern = re.compile(r'^([ \t]*)' + re.escape(key) + r'\s*=\s*"[^"]*"', re.MULTILINE)
        if pattern.search(content):
            content = pattern.sub(lambda m, k=key, v=lit: f"{m.group(1)}{k} = {v}", content)
        else:
            content = _insert_before_closing_brace(content, f"{key} = {lit};")
        log.info("Configuration updated: %s set to %s.", key, lit)
    try:
        write_text_atomic(CONFIG_FILE, content)
    except OSError as e:
        return str(e)
    return None


def parse_eac_steps(text: str):
    """Parse `roudix-secureboot steps`: ([(id, state, text), …], next_id)."""
    steps, nxt = [], ""
    for line in text.splitlines():
        parts = line.split("\t")
        if parts[0] == "next" and len(parts) >= 2:
            nxt = parts[1]
        elif len(parts) >= 3:
            steps.append((parts[0], parts[1], parts[2]))
    return steps, nxt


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
