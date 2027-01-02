# What roudix-welcome (GTK) and roudix-welcome-noctalia share: paths, translations,
# the catalogue of tiles and tasks, and the EAC state and local.nix writes.
import logging
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys

from roudix_common import write_text_atomic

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
        "id":       "roudix-hardware",
        "icon":     "io.roudix.hardware",
        "title":    tr("Hardware & Performance"),
        "subtitle": tr("Kernel, SCX scheduler and hardware sync"),
    },
]

# Second group, "System tools". Not every machine has all of them (roudix-config
# isn't installed on X11-only ones), so tiles whose binary is not on PATH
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
        "id":       "roudix-samba",
        "icon":     "io.roudix.samba",
        "title":    tr("Network Shares"),
        "subtitle": tr("Mount Samba shares"),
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
