#!/usr/bin/env python3
import gi
import json
import os
import re
import socket
import subprocess
import sys
import logging
import configparser
import stat
import tempfile
import unicodedata
import html as _html

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Gtk, Adw, GLib, Pango, Gdk, Gio, GObject

import sys as _sys, os as _os
_d = _os.path.dirname(_os.path.realpath(__file__))
_sys.path[:0] = [_os.path.join(_d, "..", "lib", "roudix-switcher"), _os.path.join(_d, "..", "roudix-common")]
from roudix_common import write_text_atomic


# Multi-host: the machine's own hostname doubles as its hosts/<name>/
# directory and its `nixosConfigurations.<name>` flake attribute (both
# hosts/roudix and hosts/nixie set networking.hostName to match
# their directory name — see flake.nix's automatic host discovery).
# ROUDIX_HOST lets you override this (e.g. testing against another
# host's local.nix without renaming the machine).
ROUDIX_HOST = os.environ.get("ROUDIX_HOST") or socket.gethostname()
CONFIG_FILE = os.path.expanduser(f"~/.config/roudix/hosts/{ROUDIX_HOST}/local.nix")
# roudix.fastfetch.useNix (and any future Home Manager option) doesn't
# live in the system config — it must be written here, or the rebuild
# fails with "The option `roudix.fastfetch' does not exist".
HOME_CONFIG_FILE = os.path.expanduser("~/.config/roudix/modules/home/local.nix")
NH_FLAKE    = os.path.expanduser("~/.config/roudix")

SCRIPT_DIR  = os.path.dirname(os.path.abspath(__file__))
ICONS_DIR   = os.path.join(SCRIPT_DIR, "../share/roudix-switcher/icons")

# ── Per-host option filter ────────────────────────────────────────────────
# Same contract as roudix-installer (iso/roudix-installer/src/roudix_installer/
# host_profile.py): a host opts in by putting `# roudix-installer: only-listed`
# on a line of hosts/<n>/local.nix.example. Then only the options that appear
# in that file (commented or not) are shown here; everything else is hidden
# and never written. A line tagged `# roudix-installer: fixed` is specific to
# that machine and is never offered either. Without the marker (hosts/roudix)
# or without the example file, everything is shown (fail open).
HOST_ONLY_LISTED_MARKER = "# roudix-installer: only-listed"
HOST_FIXED_TAG          = "roudix-installer: fixed"
_HOST_KEY_RE            = re.compile(r"^\s*#?\s*([A-Za-z_][\w.\-]*)\s*=")


def host_listed_options():
    """Set of option names listed for this host, or None = show everything."""
    if not ROUDIX_HOST or "/" in ROUDIX_HOST or ROUDIX_HOST.startswith("."):
        return None
    example = os.path.join(NH_FLAKE, "hosts", ROUDIX_HOST, "local.nix.example")
    try:
        with open(example, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except OSError:
        return None
    if not any(l.startswith(HOST_ONLY_LISTED_MARKER) for l in lines):
        return None
    return {m.group(1) for l in lines if HOST_FIXED_TAG not in l and (m := _HOST_KEY_RE.match(l))}


HOST_LISTED = host_listed_options()


def host_lists(*keys) -> bool:
    """True if at least one of `keys` should be shown for this host."""
    return HOST_LISTED is None or any(k in HOST_LISTED for k in keys)


def host_filter_items(items: list) -> list:
    """Checklist items to show. Home Manager options (item[\"file\"] other than
    the host's local.nix) aren't described by hosts/<n>/local.nix.example, so
    they are always kept."""
    return [i for i in items if i.get("file", CONFIG_FILE) != CONFIG_FILE or host_lists(i["key"])]

LOG_DIR     = os.path.expanduser("~/.local/share/roudix-switcher")
LOG_FILE    = os.path.join(LOG_DIR, "switcher.log")
# Not in /tmp: a predictable world-writable path lets another local user plant a
# symlink there and make us truncate/overwrite one of our files. XDG_RUNTIME_DIR is
# private to the user (0700); fall back to the per-user log dir.
TMP_LOG = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or LOG_DIR, "roudix-switcher.log")

ANSI_ESCAPE = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])')


# ── translations (gettext) ───────────────────────────────────────────────────
# Messages are written in English: tr("…"). Catalogs live in po/<lang>.po and the Nix
# package compiles them to share/locale/<lang>/LC_MESSAGES/roudix-switcher.mo. The language comes
# from LANGUAGE / LC_ALL / LC_MESSAGES / LANG; a missing catalog falls back to English.
import gettext as _gettext
import glob as _glob

_DOMAIN = "roudix-switcher"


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


# ── UX helpers ────────────────────────────────────────────────────────────
# Terminal colours per theme: the log view follows the libadwaita card
# background, so a single fixed palette is unreadable in either light or dark.
TERM_COLORS = {
    "dark": {
        "section": "#81a1c1", "info": "#d8dee9", "ok": "#a3be8c",
        "error": "#e5848d",   "warn": "#ebcb8b", "dim": "#8a93a6",
    },
    "light": {
        "section": "#3b5f8f", "info": "#2e3440", "ok": "#3f7d2d",
        "error": "#b3202f",   "warn": "#8a6100", "dim": "#6b7280",
    },
}

SEARCH_MAX_RESULTS = 60


def _plain(text) -> str:
    """Row titles/subtitles may carry Pango markup: reduce them to plain text."""
    if not text:
        return ""
    return _html.unescape(re.sub(r"<[^>]*>", "", text)).strip()


def _fold(text: str) -> str:
    """Case- and accent-insensitive form used for search matching."""
    text = unicodedata.normalize("NFKD", text.casefold())
    return "".join(c for c in text if not unicodedata.combining(c))


def _iter_descendants(widget):
    child = widget.get_first_child()
    while child is not None:
        yield child
        yield from _iter_descendants(child)
        child = child.get_next_sibling()


ENVIRONMENTS = [
    {
        "id":       "niri",
        "name":     "Niri",
        "subtitle": tr("Scrollable tiling Wayland compositor"),
        "icon":     "niri.svg",
    },
    {
        "id":       "hyprland",
        "name":     "Hyprland",
        "subtitle": tr("Dynamic tiling Wayland compositor"),
        "icon":     "hyprland.svg",
    },
    {
        "id":       "gnome",
        "name":     "GNOME",
        "subtitle": tr("GNOME — modern and user-friendly desktop"),
        "icon":     "gnome.svg",
    },
    {
        "id":       "kde",
        "name":     "KDE Plasma",
        "subtitle": tr("KDE Plasma — Highly customizable and feature-rich desktop environment"),
        "icon":     "kde.svg",
    },
    {
        "id":       "cinnamon",
        "name":     "Cinnamon",
        "subtitle": tr("Cinnamon — classic X11 desktop, ideal for older PCs"),
        "icon":     "cinnamon.svg",
    },
    {
        "id":       "xfce",
        "name":     "Xfce",
        "subtitle": tr("Xfce — lightweight X11 desktop for old PCs"),
        "icon":     "xfce.svg",
    },
    {
        "id":       "cosmic",
        "name":     "COSMIC",
        "subtitle": tr("COSMIC — modern Wayland desktop by System76, written in Rust"),
        "icon":     "cosmic.svg",
    },
    {
        "id":       "mangowc",
        "name":     "MangoWC",
        "subtitle": tr("Lightweight dynamic tiling Wayland compositor"),
        "icon":     "mangowc.svg",
    },

     {
         "id":       "umbriel",
         "name":     "Umbriel",
         "subtitle": tr("a Wayland compositor designed for daily use, with scrolling, dwindle, and master layouts, per-output workspaces, window rules, blur, shadows, and fluid animations."),
         "icon":     "umbriel.svg",
     },
]

# Graphical shells — niri, hyprland, mangowc and umbriel (Caelestia: hyprland only)
SHELLS = [
    {
        "id":       "noctalia",
        "name":     "Noctalia",
        "subtitle": tr("Roudix default shell — sleek and feature-complete"),
        "icon":     "noctalia.svg",
    },
    {
        "id":       "dms",
        "name":     "DMS",
        "subtitle": tr("Minimal and lightweight Roudix shell"),
        "icon":     "dms.svg",
    },
]

CAELESTIA = [
    {
        "id":       "caelestia",
        "name":     "Caelestia",
        "subtitle": tr("Elegant Roudix shell with a focus on aesthetics"),
        "icon":     "caelestia.svg",
    },
]

POLLEN = [
    {
        "id":       "pollen",
        "name":     "Pollen",
        "subtitle": tr("Pollen desktop, with its own Umbriel (built from source)"),
        "icon":     "pollen.svg",
    },
]

# roudix.desktop.appStyle: look of the Roudix apps, only with these shells.
APP_STYLE_SHELLS = {"noctalia", "pollen"}
APP_STYLES = [
    {"id": "gtk",      "name": "GTK",      "subtitle": tr("GTK4/libadwaita apps (default)")},
    {"id": "noctalia", "name": "Noctalia", "subtitle": tr("Same look and colors as Noctalia and Pollen (beta, built from source)")},
]

# Compositors that support choosing a graphical shell
SHELL_SUPPORTED_DE    = {"niri", "hyprland", "mangowc", "umbriel"}
CAELESTIA_SUPPORTED_DE = {"hyprland"}
POLLEN_SUPPORTED_DE    = {"umbriel"}

# roudix.<de>.scratchpadApps (modules/system/desktop/{mangowc,umbriel}.nix) —
# each of these compositors has its own independent scratchpadApps option,
# so the toggle below is shown for either and reads/writes whichever key
# matches the DE currently selected in the picker.
SCRATCHPAD_SUPPORTED_DE = {"mangowc", "umbriel"}

SCRATCHPAD_NOTE = {
    "mangowc": tr("MangoWC only — Discord/Telegram/Element and Spotify live in named "
        "scratchpads (each with its own shortcut) instead of staying tiled "
        "on a fixed tag."),
    "umbriel": tr("Umbriel only — Discord/Telegram and Spotify live in named "
        "scratchpads (shown/hidden with a shortcut) instead of "
        "staying tiled on a fixed output/workspace."),
}

SCRATCHPAD_DE_LABEL = {"mangowc": "MangoWC", "umbriel": "Umbriel"}

# roudix.desktop.latest.<id> (modules/system/desktop/default.nix) — false
# (default) = the nixpkgs version, true = the latest version built from the
# project's own flake. One switch for the chosen compositor and one for the
# chosen shell, each shown only while that compositor / shell is selected.
# Hyprland has no flake version in Roudix (always nixpkgs): no switch.
LATEST_DE_IDS    = set()  # niri / MangoWC / Umbriel: always the flake version
LATEST_SHELL_IDS = {"noctalia", "dms", "caelestia"}
LATEST_LABEL = {
    "niri": "Niri", "mangowc": "MangoWC", "umbriel": "Umbriel",
    "noctalia": "Noctalia", "dms": "DMS", "caelestia": "Caelestia",
}

LATEST_NOTE = tr("Off (default): nixpkgs version. On: the very latest version, built from the "
    "project's own flake. ⚠ Roudix configurations are written for the flake "
    "versions first: on the nixpkgs version, a configuration error saying that "
    "an option, a setting or a key \"does not exist\" is normal (it was added "
    "after the nixpkgs version). Wait for nixpkgs to catch up, or turn the "
    "latest version on.")


def latest_option_key(component: str) -> str:
    """roudix.desktop.latest.<component> — see LATEST_DE_IDS / LATEST_SHELL_IDS."""
    return f"roudix.desktop.latest.{component}"


def latest_switch_label(component: str) -> str:
    name = LATEST_LABEL[component]
    return tr("{name} — latest version (flake)").format(name=name)


# roudix.<de>.roudixTheme (modules/system/desktop/{cinnamon,gnome}.nix), on by default.
ROUDIX_THEME_KEYS = {
    "cinnamon": "roudix.desktop.cinnamon.roudixTheme",
    "gnome":    "roudix.gnome.roudixTheme",
}


def scratchpad_option_key(de_id: str) -> str:
    """roudix.<de>.scratchpadApps — only meaningful for SCRATCHPAD_SUPPORTED_DE."""
    return f"roudix.{de_id}.scratchpadApps"

# ── Tweaks: editor, keyring/portal, gaming apps ───────────────────────────
# These three categories follow the same principle as DE/shell: a value
# chosen among several (enum, written as a string in local.nix), or a set
# of independent booleans. See roudix.editor, roudix.desktopIntegration
# and roudix.gaming.apps.* on the Nix side.

EDITORS = [
    {"id": "zed",    "name": "Zed",     "subtitle": tr("Fast GPU-accelerated editor"), "icon": "zed.svg"},
    {"id": "vscode", "name": "VS Code", "subtitle": tr("Microsoft's editor, huge extension ecosystem"),  "icon": "vscode.svg"},
    {"id": "neovim", "name": "Neovim",  "subtitle": tr("Terminal-based, keyboard-driven"),                "icon": "neovim.svg"},
    {"id": "none",   "name": tr("None"),    "subtitle": tr("Don't install a default editor"),                 "icon": "none.svg"},
]

DESKTOP_INTEGRATIONS = [
    {
        "id": "gnome",
        "name": "GNOME",
        "subtitle": tr("gnome-keyring + xdg-desktop-portal-gtk/-gnome (default)"),
        "icon": "gnome.svg",
    },
    {
        "id": "kde",
        "name": "KDE",
        "subtitle": "KWallet + xdg-desktop-portal-kde",
        "icon": "kde.svg",
    },
]
# Only "bare" compositors respect this choice — gnome/kde always keep
# their own native stack.
DESKTOP_INTEGRATION_SUPPORTED_DE = {"niri", "hyprland", "mangowc", "umbriel"}


# roudix.iconTheme (modules/system/desktop/icon-theme.nix) — same "bare compositors
# only" scope as desktop integration above: GNOME/KDE always keep their own
# native icon picker (GNOME Settings / System Settings), and Papirus/Tela
# there is whatever the user already chose that way, independent of this.
ICON_THEMES = [
    {
        "id": "roudix",
        "name": "Roudix",
        "subtitle": tr("Made for Roudix: orange glyphs on dark tiles, Roudix folders"),
        "icon": "icon-theme-roudix.svg",
    },
    {
        "id": "roudix-light",
        "name": "Roudix Light",
        "subtitle": tr("Made for Roudix, on light tiles"),
        "icon": "icon-theme-roudix.svg",
    },
    {
        "id": "papirus",
        "name": "Papirus",
        "subtitle": tr("Fixed theme, Papirus' own blue accent"),
        "icon": "icon-theme-papirus.svg",
    },
    {
        "id": "tela",
        "name": "Tela",
        "subtitle": tr("Auto-recolored to the current Noctalia accent if roudix.desktop.shell = \"noctalia\"; plain Tela otherwise"),
        "icon": "icon-theme-tela.svg",
    },
    {
        "id": "qogir",
        "name": "Qogir",
        "subtitle": tr("Flat, colorful Material-style set (pkgs.qogir-icon-theme)"),
        "icon": "icon-theme-qogir.svg",
    },
    {
        "id": "whitesur",
        "name": "WhiteSur",
        "subtitle": tr("macOS Big Sur-inspired (pkgs.whitesur-icon-theme)"),
        "icon": "icon-theme-whitesur.svg",
    },
    {
        "id": "colloid",
        "name": "Colloid",
        "subtitle": tr("Flat, soft-toned set (pkgs.colloid-icon-theme)"),
        "icon": "icon-theme-colloid.svg",
    },
]

# On GNOME / KDE / Cinnamon / XFCE / COSMIC, "papirus" and "tela" install the
# Roudix-recolored variants (modules/system/desktop/icon-theme.nix), not the
# Noctalia-synced ones the compositor tiles above describe.
ICON_THEME_INSTALL_SUBTITLES = {
    "papirus": tr("Papirus with the Roudix orange folders"),
    "tela":    tr("Tela with the Roudix orange folders"),
}

# On-disk folder names already covered by the curated tiles above — used to
# de-duplicate roudix-switcher's icon-theme scan (see scan_icon_themes())
# so e.g. a scanned "Papirus-Dark" doesn't show up twice next to "Papirus".
KNOWN_ICON_THEME_IDS = {
    "Roudix", "Roudix-Light",
    "Papirus", "Papirus-Dark", "Papirus-Light",
    "Tela", "Tela-dark", "Tela-light",
    "Tela-dark-noctalia", "Tela-light-noctalia", "Tela-noctalia",
    "Qogir", "Qogir-dark", "Qogir-light", "Qogir-manjaro", "Qogir-manjaro-dark",
    "WhiteSur", "WhiteSur-dark", "WhiteSur-light",
    "Colloid", "Colloid-dark", "Colloid-light",
}

# name -> Nix option (roudix.gaming.apps.<id>.enable), all true by default
GAMING_APPS = [
    {"id": "lutris",        "name": "Lutris",         "key": "roudix.gaming.apps.lutris.enable",        "default": False},
    {"id": "heroic",        "name": "Heroic",         "key": "roudix.gaming.apps.heroic.enable",        "default": False},
    {"id": "faugus",        "name": "Faugus Launcher","key": "roudix.gaming.apps.faugus.enable",        "default": False},
    {"id": "epic",          "name": "Epic Games Launcher", "key": "roudix.gaming.apps.epic.enable",     "default": False},
    {"id": "openbnet",      "name": "OpenBattlenet", "key": "roudix.gaming.apps.openbnet.enable",   "default": False},
    {"id": "prismlauncher", "name": "Prism Launcher", "key": "roudix.gaming.apps.prismlauncher.enable", "default": False},
    {"id": "modrinth",      "name": "Modrinth",       "key": "roudix.gaming.apps.modrinth.enable",      "default": False},
    {"id": "vintagestory",  "name": "Vintage Story",  "key": "roudix.gaming.apps.vintagestory.enable",  "default": False},
    {"id": "bedrock",       "name": "Minecraft Bedrock", "key": "roudix.gaming.apps.bedrock.enable",    "default": False},
    {"id": "mangohud",      "name": "MangoHud",       "key": "roudix.gaming.apps.mangohud.enable",      "default": False},
    {"id": "goverlay",      "name": tr("GOverlay (GUI to configure MangoHud / vkBasalt)"), "key": "roudix.gaming.apps.goverlay.enable", "default": False},
    {"id": "oversteer",     "name": tr("Oversteer (racing wheel configuration)"),           "key": "roudix.gaming.apps.oversteer.enable", "default": False},
]

TERMINALS = [
    {"id": "ghostty",   "name": "Ghostty",   "subtitle": tr("GPU-accelerated, Roudix default"), "icon": "ghostty.svg"},
    {"id": "kitty",     "name": "Kitty",     "subtitle": tr("GPU-accelerated, feature-rich"),     "icon": "kitty.svg"},
    {"id": "alacritty", "name": "Alacritty", "subtitle": tr("Minimal, GPU-accelerated"),          "icon": "alacritty.svg"},
    {"id": "foot",      "name": "Foot",      "subtitle": tr("Lightweight, Wayland-native"),       "icon": "foot.svg"},
    {"id": "wezterm",   "name": "WezTerm",   "subtitle": tr("Cross-platform, Lua-configurable"),  "icon": "wezterm.svg"},
    {"id": "ptyxis",    "name": "Ptyxis",    "subtitle": tr("GNOME's container-aware terminal"),  "icon": "ptyxis.svg"},
    {"id": "konsole",   "name": "Konsole",   "subtitle": tr("KDE's terminal emulator"),           "icon": "konsole.svg"},
    {"id": "velocitty", "name": "Velocitty", "subtitle": tr("Linux Mint's XApp terminal"),       "icon": "velocitty.svg"},
]

# roudix.browsers is a LIST (not an enum): several browsers can be
# installed at once. Exposed as a checklist rather than an exclusive
# selector. The first checked entry becomes the default (niri MOD+B
# shortcut) — the same logic already used on the Nix side
# (roudix.browser.default = lib.head cfg.browsers).
BROWSERS = [
    {"id": "brave",                 "name": "Brave"},
    {"id": "brave-beta",            "name": "Brave Beta"},
    {"id": "brave-nightly",         "name": "Brave Nightly"},
    {"id": "brave-origin",          "name": "Brave (Origin)"},
    {"id": "brave-origin-beta",     "name": "Brave (Origin) Beta"},
    {"id": "brave-origin-nightly",  "name": "Brave (Origin) Nightly"},
    {"id": "helium",                "name": "Helium"},
    {"id": "ardia",                 "name": "Ardia"},
    {"id": "ardia-nightly",         "name": "Ardia Nightly"},
    {"id": "vivaldi",                "name": "Vivaldi"},
    {"id": "vivaldi-snapshot",       "name": "Vivaldi Snapshot"},
    {"id": "chromium",              "name": "Chromium"},
    {"id": "firefox",               "name": "Firefox"},
    {"id": "librewolf",             "name": "LibreWolf"},
    {"id": "google-chrome",         "name": "Google Chrome"},
    {"id": "microsoft-edge",        "name": "Microsoft Edge"},
    {"id": "ungoogled-chromium",    "name": "Ungoogled Chromium"},
]

# roudix.shell: the LOGIN shell (fish/bash) — not to be confused with the
# graphical "shell" (noctalia/dms/caelestia) on the Desktop page.
LOGIN_SHELLS = [
    {"id": "fish", "name": "fish", "subtitle": tr("Friendly interactive shell (Roudix default)"), "icon": "fish.svg"},
    {"id": "bash", "name": "bash", "subtitle": tr("The classic POSIX shell"),                    "icon": "bash.svg"},
]

FILE_MANAGERS = [
    {"id": "nautilus",   "name": "Nautilus (Files)", "subtitle": tr("GNOME's file manager"),   "icon": "nautilus.svg"},
    {"id": "dolphin",    "name": "Dolphin",           "subtitle": tr("KDE's file manager"),     "icon": "dolphin.svg"},
    {"id": "nemo",       "name": "Nemo",              "subtitle": tr("Cinnamon's file manager"),"icon": "nemo.svg"},
    {"id": "thunar",     "name": "Thunar",            "subtitle": tr("Lightweight, XFCE's file manager"),                "icon": "thunar.svg"},
    {"id": "pcmanfm-qt", "name": "PCManFM-Qt",        "subtitle": tr("Lightweight, Qt-based"),                        "icon": "pcmanfm-qt.svg"},
]
# Like Integration: no effect on gnome/kde, which keep their native manager.
FILE_MANAGER_SUPPORTED_DE = {"niri", "hyprland", "mangowc", "umbriel"}

# Only offered while the graphical shell is Noctalia or Pollen (the NixOS module
# asserts the same thing).
FILE_MANAGER_LUCIOLE = [
    {"id": "luciole", "name": "Luciole", "subtitle": tr("Noctalia's native Wayland file manager"), "icon": "luciole.svg"},
]


# Same idea for Dux Files, only offered with the DMS shell.
FILE_MANAGER_DUX = [
    {"id": "dux-files", "name": "Dux Files", "subtitle": tr("Dux Shell's file manager"), "icon": "dux-files.svg"},
]


def file_managers_for_shell(shell_id: str) -> list:
    """Return the file manager list appropriate for the given graphical shell."""
    extra = {"noctalia": FILE_MANAGER_LUCIOLE, "pollen": FILE_MANAGER_LUCIOLE,
             "dms": FILE_MANAGER_DUX}
    return FILE_MANAGERS + extra.get(shell_id, [])

# ── Default apps (xdg mime associations) ──────────────────────────────────────
# roudix.defaultApps.* (modules/system/apps/default-apps.nix). Only meaningful on
# the bare compositors: GNOME / KDE / Cinnamon / COSMIC have their own
# "Default applications" panel. The file manager, video player, mail and torrent
# clients are not repeated here: they follow the choice of their own page.
DEFAULT_APPS_SUPPORTED_DE = FILE_MANAGER_SUPPORTED_DE
DEFAULT_APP_AUTO = "auto"   # written as `null`

DEFAULT_TEXT_EDITORS = [
    {"id": "text-editor", "name": tr("Text editor"),
     "subtitle": tr("GNOME Text Editor (Kate with the KDE integration)")},
    {"id": "code-editor", "name": tr("Code editor"),
     "subtitle": tr("The editor picked on the Editor page")},
]

MATRIX_CLIENTS = [
    {"id": "element", "name": "Element", "subtitle": tr("Full-featured Matrix client"),      "icon": "element.svg"},
    {"id": "cinny",   "name": "Cinny",   "subtitle": tr("Lightweight Matrix client"),                 "icon": "cinny.svg"},
    {"id": "none",    "name": tr("None"),    "subtitle": tr("Don't install a Matrix client"),     "icon": "none.svg"},
]

DISCORD_OPTIONS = [
    {"id": "vencord", "name": "Vencord", "subtitle": tr("Discord with Vencord already patched in"), "icon": "vencord.svg"},
    {"id": "vanilla", "name": "Vanilla", "subtitle": tr("Discord with no client patches"),            "icon": "discord.svg"},
    {"id": "vesktop", "name": "Vesktop", "subtitle": tr("Standalone Vencord client, native Wayland"), "icon": "vesktop.svg"},
    {"id": "none",    "name": tr("None"),    "subtitle": tr("Don't install a Discord client"),           "icon": "none.svg"},
]

TELEGRAM_OPTIONS = [
    {"id": "telegram", "name": "Telegram", "subtitle": tr("Official Telegram Desktop client"), "icon": "telegram.svg"},
    {"id": "ayugram",  "name": "AyuGram",  "subtitle": tr("Unofficial fork: ghost mode, anti-recall..."), "icon": "ayugram.svg"},
    {"id": "none",     "name": tr("None"), "subtitle": tr("Don't install a Telegram client"), "icon": "none.svg"},
]

VIDEO_PLAYERS = [
    {"id": "vlc",       "name": "VLC",       "subtitle": tr("Widest format/codec support"), "icon": "vlc.svg"},
    {"id": "clapper",   "name": "Clapper",   "subtitle": tr("Modern GTK4 player"), "icon": "clapper.svg"},
    {"id": "mpv",       "name": "mpv",       "subtitle": tr("+ yt-dlp — minimal, URL/streaming support"), "icon": "mpv.svg"},
    {"id": "celluloid", "name": "Celluloid", "subtitle": tr("GTK front-end for mpv"), "icon": "celluloid.svg"},
    {"id": "none",      "name": tr("None"), "subtitle": tr("Don't install a video player"), "icon": "none.svg"},
]

TORRENT_CLIENTS = [
    {"id": "qbittorrent", "name": "qBittorrent", "subtitle": tr("Feature-rich, Qt-based"), "icon": "qbittorrent.svg"},
    {"id": "fragments",   "name": "Fragments",   "subtitle": tr("Minimal GNOME/libadwaita client"), "icon": "fragments.svg"},
    {"id": "deluge",      "name": "Deluge",      "subtitle": tr("Plugin-based, lightweight"), "icon": "deluge.svg"},
    {"id": "none",        "name": tr("None"), "subtitle": tr("Don't install a torrent client"), "icon": "none.svg"},
]

# roudix.autoupdate.branch — git branch this machine follows (auto-update +
# what the local ~/.config/roudix checkout is switched to on apply).
# Reuses the SelectorGroup pattern; "none.svg" is just the neutral icon.
BRANCHES = [
    {"id": "main",    "name": "main",    "subtitle": tr("Stable — updated about every 2 weeks (default)"), "icon": "none.svg"},
    {"id": "testing", "name": "testing", "subtitle": tr("Testing — updated about every 2 days, may occasionally break"), "icon": "none.svg"},
    {"id": "dev",     "name": "dev",     "subtitle": tr("Dev — latest changes, least stable"), "icon": "none.svg"},
]

# roudix.boot.wallpaperAspect (modules/system/boot/boot.nix) — format of the Limine
# boot wallpaper. It is stretched to the screen, so it has to match the ratio of
# the MAIN screen: the connected one with the highest resolution. Same detection
# as scripts/detect-boot-aspect.sh and both installers (keep them in sync).
BOOT_ASPECTS = [
    {"id": "16x9",  "name": "16:9",  "subtitle": "1280x720, 1920x1080, 2560x1440, 3840x2160"},
    {"id": "16x10", "name": "16:10", "subtitle": "1920x1200, 2560x1600, 2880x1800"},
    {"id": "21x9",  "name": "21:9",  "subtitle": "2560x1080, 3440x1440 (ultrawide)"},
    {"id": "4x3",   "name": "4:3",   "subtitle": "1024x768, 1280x1024 (5:4)"},
]
_ASPECT_RATIOS = {"16x9": 16 / 9, "16x10": 16 / 10, "21x9": 21 / 9, "4x3": 4 / 3}
DRM_ROOT = "/sys/class/drm"                          # module-level so tests can point elsewhere
FB_SIZE  = "/sys/class/graphics/fb0/virtual_size"


def _connected_screens() -> list:
    """[(width, height)] of every connected screen: first listed DRM mode
    (= preferred / native), else the framebuffer size, else Gdk's monitors."""
    screens = []
    try:
        for name in sorted(os.listdir(DRM_ROOT)):
            if not re.match(r"card\d+-", name):
                continue
            base = os.path.join(DRM_ROOT, name)
            try:
                with open(os.path.join(base, "status")) as f:
                    if f.read().strip() != "connected":
                        continue
                with open(os.path.join(base, "modes")) as f:
                    first = f.readline()
            except OSError:
                continue
            m = re.match(r"(\d+)x(\d+)", first)
            if m:
                screens.append((int(m.group(1)), int(m.group(2))))
    except OSError:
        pass
    if not screens:
        try:
            with open(FB_SIZE) as f:
                w, h = f.read().strip().split(",")
            screens.append((int(w), int(h)))
        except (OSError, ValueError):
            pass
    if not screens:
        try:
            monitors = Gdk.Display.get_default().get_monitors()
            for i in range(monitors.get_n_items()):
                mon = monitors.get_item(i)
                geo, scale = mon.get_geometry(), mon.get_scale_factor()
                screens.append((geo.width * scale, geo.height * scale))
        except Exception:
            pass
    return screens


def aspect_of(width: int, height: int) -> str:
    """The roudix.boot.wallpaperAspect value closest to width:height."""
    ratio = width / height
    return min(_ASPECT_RATIOS, key=lambda k: abs(ratio - _ASPECT_RATIOS[k]))


def detect_main_screen():
    """("2560x1600", "16x10") for the main screen = highest resolution among the
    connected ones (first wins a tie), or (None, None) if nothing could be read."""
    screens = _connected_screens()
    if not screens:
        return None, None
    width, height = max(screens, key=lambda wh: wh[0] * wh[1])
    return f"{width}x{height}", aspect_of(width, height)


def boot_aspect_items(detected_aspect, detected_res) -> list:
    """BOOT_ASPECTS, the entry matching the main screen flagged in its subtitle."""
    items = []
    for item in BOOT_ASPECTS:
        item = dict(item)
        if detected_aspect and item["id"] == detected_aspect:
            item["subtitle"] += " — " + tr("matches your main screen ({res})").format(res=detected_res)
        items.append(item)
    return items


def screen_count() -> int:
    """How many screens are connected (0 when none could be read)."""
    return len(_connected_screens())


def boot_resolution_items(main_res, current) -> list:
    """roudix.boot.menuResolution choices: automatic, the main screen's resolution
    (what to force when several screens make Limine pick the smaller one), and the
    value already in local.nix if it is neither."""
    items = [{"id": "auto", "name": tr("Automatic"), "subtitle": tr("Limine decides")}]
    if main_res:
        items.append({"id": main_res, "name": main_res, "subtitle": tr("Your main screen")})
    if current not in ("auto", main_res):
        items.append({"id": current, "name": current, "subtitle": tr("Current setting")})
    return items


def current_repo_branch() -> str:
    """Branch the local checkout is actually on (what the machine really
    follows), falling back to roudix.autoupdate.branch when NH_FLAKE isn't a
    git repo or HEAD is detached / on an unknown branch. Reading the checkout
    rather than local.nix means a commented-out or missing option can't make
    the selector show \"main\" while the machine is really on dev."""
    try:
        r = subprocess.run(["git", "-C", NH_FLAKE, "rev-parse", "--abbrev-ref", "HEAD"],
                           capture_output=True, text=True)
        name = r.stdout.strip()
        if r.returncode == 0 and name in {b["id"] for b in BRANCHES}:
            return name
    except Exception:
        pass
    return get_string_option("roudix.autoupdate.branch", "main")


def write_branch_option(branch: str):
    """set_string_option() + uncomment the line if local.nix ships it as
    `# roudix.autoupdate.branch = ...` (set_string_option alone would keep
    the leading '#', so the option would silently stay at its default)."""
    result = set_string_option("roudix.autoupdate.branch", branch)
    if result is not True:
        return result
    try:
        with open(CONFIG_FILE) as f:
            content = f.read()
        new = re.sub(r'(?m)^(\s*)#\s*(roudix\.autoupdate\.branch\s*=)', r'\1\2', content)
        if new != content:
            write_text_atomic(CONFIG_FILE, new)
    except Exception as e:
        return str(e)
    return True


def switch_repo_branch(branch: str):
    """Move the local Roudix checkout (NH_FLAKE) to `branch` WITHOUT ever
    discarding local work (this machine may be the one committing/pushing).
    Returns (ok, message); when ok, a non-empty message is a warning.
    - no `--force`, no `reset --hard`: a tracked local modification that
      would be overwritten aborts the switch instead of being lost;
    - if the local branch already exists it is only fast-forwarded to
      origin; if it has commits origin doesn't have (unpushed / diverged) it
      is left exactly as is, with a warning;
    - untracked/ignored files (local.nix, username.nix,
      hardware-configuration.nix) are never touched."""
    if not os.path.isdir(os.path.join(NH_FLAKE, ".git")):
        return False, tr("~/.config/roudix is not a git repository — the branch cannot be switched.")

    def git(*args):
        return subprocess.run(["git", "-C", NH_FLAKE, *args], capture_output=True, text=True)

    def err(r, fallback):
        return (r.stderr or r.stdout).strip() or fallback

    r = git("fetch", "origin", branch)
    if r.returncode != 0:
        return False, err(r, "git fetch failed")

    if git("rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0:
        r = git("checkout", branch)
        if r.returncode != 0:
            return False, err(r, "git checkout failed")
        r = git("merge", "--ff-only", "FETCH_HEAD")
        if r.returncode != 0:
            return True, tr("Local branch '{branch}' has commits origin doesn't have (unpushed?) — "
                    "kept as is, not updated.").format(branch=branch)
        return True, ""

    r = git("checkout", "-b", branch, "FETCH_HEAD")
    if r.returncode != 0:
        return False, err(r, "git checkout failed")
    return True, ""


MUSIC_PLAYERS = [
    {"id": "spotify",    "name": "Spotify",              "subtitle": tr("+ Spicetify"), "icon": "spotify.svg"},
    {"id": "ytmdesktop", "name": "YouTube Music Desktop", "subtitle": tr("Unofficial YouTube Music client"), "icon": "youtube-music-desktop-app.svg"},
    {"id": "sonora", "name": "Sonora", "subtitle": tr("A native music streaming client, built with Rust and GPUI"), "icon": "sonora.svg"},
    {"id": "none",       "name": tr("None"),      "subtitle": tr("Don't install a music player"), "icon": "none.svg"},
]

# roudix.mailClient — enum, exposed as a SelectorGroup (like
# VIDEO_PLAYERS/TORRENT_CLIENTS/MUSIC_PLAYERS). "betterbird" has no
# dedicated art yet and isn't in any mainstream icon theme either, so it
# falls back to a generic icon until real art is made (same situation as
# ytmdesktop above).
MAIL_CLIENTS = [
    {"id": "thunderbird", "name": "Thunderbird", "subtitle": tr("Full-featured — mail, calendar, RSS, add-ons"), "icon": "thunderbird.svg"},
    {"id": "betterbird",  "name": "Betterbird",   "subtitle": tr("Fine-tuned Thunderbird fork"), "icon": "betterbird.svg"},
    {"id": "geary",       "name": "Geary",        "subtitle": tr("Lightweight GNOME/libadwaita client"), "icon": "geary.svg"},
    {"id": "none",        "name": tr("None"), "subtitle": tr("Don't install a mail client"), "icon": "none.svg"},
]

# roudix.passwordManager (modules/system/apps/utilities/password-manager.nix)
# — enum, exposed as a SelectorGroup. No bundled art for these: the active
# icon theme's own icon is used when it ships one (APP_ICON_THEME_NAMES),
# else the generic "password" icon.
PASSWORD_MANAGERS = [
    {"id": "bitwarden",  "name": "Bitwarden",  "subtitle": tr("Cloud-synced vault"),                         "icon": "dialog-password-symbolic"},
    {"id": "keepassxc",  "name": "KeePassXC",  "subtitle": tr("Local, offline vault file, no account"),      "icon": "dialog-password-symbolic"},
    {"id": "protonpass", "name": "Proton Pass","subtitle": tr("Cloud vault tied to a Proton account"),       "icon": "dialog-password-symbolic"},
    {"id": "none",       "name": tr("None"),    "subtitle": tr("Don't install a password manager"),          "icon": "none.svg"},
]

# roudix.office (modules/system/apps/utilities/office.nix) — enum, exposed as
# a SelectorGroup. Bundled art: icons/{dark,light}/libreoffice.svg and
# onlyoffice.svg (both from the Papirus icon theme, GPL-3.0).
OFFICE_SUITES = [
    {"id": "libreoffice", "name": "LibreOffice", "subtitle": tr("Writer, Calc, Impress"), "icon": "libreoffice.svg"},
    {"id": "onlyoffice",  "name": "ONLYOFFICE",  "subtitle": tr("Word-style editors built around .docx / .xlsx / .pptx"), "icon": "onlyoffice.svg"},
    {"id": "none",        "name": tr("None"),    "subtitle": tr("Don't install an office suite"), "icon": "none.svg"},
]

# roudix.officeDictionaries (same file) — list option, one switch per allowed
# value. Without a dictionary LibreOffice has no spell-check on NixOS.
OFFICE_DICTIONARIES = [
    {"id": "en", "name": tr("English")},
    {"id": "fr", "name": tr("French")},
    {"id": "es", "name": tr("Spanish")},
    {"id": "de", "name": tr("German")},
    {"id": "it", "name": tr("Italian")},
    {"id": "pt", "name": tr("Portuguese")},
]

# roudix.umbriel.effects (modules/system/desktop/umbriel.nix) — shader /
# animation setup, Umbriel only. roudix-logo* and roudix-full use the fixed
# Roudix palette (the logo needs it), the others follow the Noctalia palette. No icons: plain text rows.
UMBRIEL_EFFECTS = [
    {"id": "none",                 "name": tr("None"),             "subtitle": tr("Clean: no shaders, no animated effects")},
    {"id": "roudix",               "name": "roudix",               "subtitle": tr("Subtle window in/out + scratchpad shaders (default)")},
    {"id": "roudix-plus",          "name": "roudix-plus",          "subtitle": tr("+ accent border, cursor halo, transitions (Noctalia palette)")},
    {"id": "roudix-aurora",        "name": "roudix-aurora",        "subtitle": tr("+ flowing light around the border (Noctalia palette)")},
    {"id": "roudix-wobbly",        "name": "roudix-wobbly",        "subtitle": tr("+ jelly wobble on window move (Noctalia palette)")},
    {"id": "roudix-logo",          "name": "roudix-logo",          "subtitle": tr("Windows open/close through the Roudix logo shape")},
    {"id": "roudix-logo-wobbly",   "name": "roudix-logo-wobbly",   "subtitle": tr("Same + jelly wobble and drag physics")},
    {"id": "roudix-orbit",         "name": "roudix-orbit",         "subtitle": tr("\"Snowflake braid\" border + comet (Noctalia palette)")},
    {"id": "roudix-full",          "name": "roudix-full",          "subtitle": tr("Everything: logo, wobble, aurora (fixed Roudix palette)")},
    {"id": "roudix-full-noctalia", "name": "roudix-full-noctalia", "subtitle": tr("Like roudix-full, Noctalia colors")},
    {"id": "roudix-supernova",     "name": "roudix-supernova",     "subtitle": tr("Star blasts, embers and shockwaves (fixed Roudix palette)")},
    {"id": "roudix-supernova-noctalia", "name": "roudix-supernova-noctalia", "subtitle": tr("Like roudix-supernova, Noctalia colors")},
    {"id": "sakura-overdrive",     "name": "sakura-overdrive",     "subtitle": tr("Ly-sec's sakura suite — Noctalia colors")},
]

# roudix.umbriel.disabledEffects (umbriel.nix) — parts of the chosen effects
# setup to switch off without changing the setup itself. A LIST option: one
# checkbox per allowed value.
UMBRIEL_DISABLED_EFFECTS = [
    {"id": "border",        "name": tr("Border (animated border effect)")},
    {"id": "window",        "name": tr("Window (per-window overlay effect)")},
    {"id": "screen",        "name": tr("Screen (full-screen effect)")},
    {"id": "cursor",        "name": tr("Cursor (halo around the pointer)")},
    {"id": "transitions",   "name": tr("Transitions (workspace, layer and focus-border animations)")},
    {"id": "window-motion", "name": tr("Window motion (open/close/move shaders, drag physics)")},
    {"id": "scratchpad",    "name": tr("Scratchpad (show/hide shader)")},
]

# roudix.autoupdate.interval (modules/system/nix/autoupdate.nix) — free
# string on the Nix side (systemd OnUnitActiveSec), offered as a few presets.
AUTOUPDATE_INTERVALS = [
    {"id": "1h",  "name": tr("Every hour"),     "subtitle": tr("Default")},
    {"id": "6h",  "name": tr("Every 6 hours"),  "subtitle": ""},
    {"id": "12h", "name": tr("Every 12 hours"), "subtitle": ""},
    {"id": "24h", "name": tr("Every day"),      "subtitle": ""},
]

# roudix.boot.plymouth.theme (modules/system/boot/plymouth.nix, pkgs/roudix-plymouth)
# — boot splash. "preview" is a static mock-up (plymouth-previews/<id>.png).
PLYMOUTH_PREVIEW_DIR = os.path.join(SCRIPT_DIR, "../share/roudix-switcher/plymouth-previews")
PLYMOUTH_THEMES = [
    {"id": "roudix",          "name": tr("Roudix"),          "subtitle": tr("Logo with a gentle pulse (default)"),
     "preview": "roudix.png"},
    {"id": "roudix-spin",     "name": tr("Roudix — spin"),   "subtitle": tr("Logo turning slowly"),
     "preview": "roudix-spin.png"},
    {"id": "roudix-gradient", "name": tr("Roudix — glow"),   "subtitle": tr("Warm gradient, glow pulsing behind the logo"),
     "preview": "roudix-gradient.png"},
    {"id": "roudix-ember",    "name": tr("Roudix — ember"),  "subtitle": tr("Rising embers, a progress ring, logo in a growing glow"),
     "preview": "roudix-ember.png"},
    {"id": "roudix-panda",    "name": tr("Pandoudix"),       "subtitle": tr("The mascot: waves on boot, sleeps on shutdown"),
     "preview": "roudix-panda.png"},
    {"id": "roudix-dots",     "name": tr("Roudix — dots"),   "subtitle": tr("Logo with five bouncing dots"),
     "preview": "roudix-dots.png"},
    {"id": "roudix-orbit",    "name": tr("Roudix — orbit"),  "subtitle": tr("Logo inside a ring of dots, a comet running around it"),
     "preview": "roudix-orbit.png"},
    {"id": "roudix-sonar",    "name": tr("Roudix — sonar"),  "subtitle": tr("Rings spreading from the logo, thin progress bar"),
     "preview": "roudix-sonar.png"},
    {"id": "roudix-light",    "name": tr("Roudix — light"),  "subtitle": tr("Cream background, progress line along the bottom"),
     "preview": "roudix-light.png"},
    {"id": "roudix-supernova", "name": tr("Roudix — supernova"), "subtitle": tr("A star ignites into the logo, shock wave and sparks"),
     "preview": "roudix-supernova.png"},
]

# roudix.gaming.mangohud.defaultPreset (modules/system/gaming/gaming.nix) — niveau
# d'overlay MangoHud par défaut. Mêmes 5 niveaux que le réglage « Performance
# overlay » de Steam en Gaming Mode. "preview" = mock-up statique (mangohud-previews/).
MANGOHUD_PREVIEW_DIR = os.path.join(SCRIPT_DIR, "../share/roudix-switcher/mangohud-previews")
MANGOHUD_PRESETS = [
    {"id": "off",      "name": tr("Hidden"),   "subtitle": tr("Level 0 — overlay hidden"),
     "preview": "off.png",      "preview_dir": MANGOHUD_PREVIEW_DIR},
    {"id": "fps",      "name": tr("FPS only"), "subtitle": tr("Level 1 — just the frame rate"),
     "preview": "fps.png",      "preview_dir": MANGOHUD_PREVIEW_DIR},
    {"id": "compact",  "name": tr("Compact"),  "subtitle": tr("Level 2 — horizontal bar: CPU, GPU, RAM, frame time"),
     "preview": "compact.png",  "preview_dir": MANGOHUD_PREVIEW_DIR},
    {"id": "extended", "name": tr("Extended"), "subtitle": tr("Level 3 — adds temperatures, power and clocks"),
     "preview": "extended.png", "preview_dir": MANGOHUD_PREVIEW_DIR},
    {"id": "full",     "name": tr("Full"),     "subtitle": tr("Level 4 — everything (default)"),
     "preview": "full.png",     "preview_dir": MANGOHUD_PREVIEW_DIR},
]

# roudix.apps.fluxer.channel (modules/system/apps/apps.nix) — enum, only
# meaningful while Fluxer is enabled (no icons: plain text rows).
FLUXER_CHANNELS = [
    {"id": "stable", "name": tr("Stable"), "subtitle": tr("Default")},
    {"id": "canary", "name": tr("Canary"), "subtitle": tr("Fresher builds, more likely to break")},
]

# roudix.boot.secureBoot / roudix.boot.eac (modules/system/boot/secure-boot.nix) —
# Secure Boot works with Limine and systemd-boot (lanzaboote), the EAC entry is
# Limine only. Experimental, off by default. The sbctl keys must exist and be
# enrolled in the firmware BEFORE Secure Boot is switched on there:
# docs/secure-boot-eac.md.
BOOT_SECURITY_TOGGLES = [
    {"id": "secureBoot", "name": tr("Secure Boot — sign the bootloader with sbctl (the keys must exist: roudix-secureboot create-keys)"),
     "key": "roudix.boot.secureBoot.enable", "default": False},
    {"id": "autoKeys",   "name": tr("Create the sbctl keys at install time if missing (enrolling them stays manual)"),
     "key": "roudix.boot.secureBoot.autoGenerateKeys", "default": False},
    {"id": "eac",        "name": tr("EAC Linux v2 — separate “NixOS EAC” boot entry (experimental)"),
     "key": "roudix.boot.eac.enable",        "default": False},
    {"id": "eacBootOrder", "name": tr("List “NixOS EAC” in the firmware boot menu (otherwise: sudo eac-reboot)"),
     "key": "roudix.boot.eac.addToBootOrder", "default": False},
]
# roudix.boot.eac.vendor — whose signed kernel the “NixOS EAC” entry boots.
EAC_VENDORS = [
    {"id": "opensuse", "name": "openSUSE", "subtitle": tr("openSUSE kernel — no MOK, but openSUSE's CA goes in the firmware db (see docs/secure-boot-eac.md)"), "icon": "opensuse.svg"},
    {"id": "cachyos", "name": "CachyOS", "subtitle": tr("CachyOS EAC kernel — no MOK, but the CachyOS EAC CA goes in the firmware db (see docs/secure-boot-eac.md)"), "icon": "cachyos.svg"},
]

# "Drivers" page. roudix.mesa.useGit (on/off) + roudix.mesa.gitSource (which
# mesa-git) and hardware.nvidiaDriverSource / hardware.nvidiaBeta
# (modules/system/gpu/*.nix).
DRIVERS_MESA_TOGGLES = [
    {"id": "mesaGit", "name": tr("Mesa-git (bleeding-edge GPU drivers)"), "key": "roudix.mesa.useGit", "default": False},
]
MESA_GIT_SOURCES = [
    {"id": "chaotic",     "name": "Chaotic-Nyx",     "subtitle": tr("mesa-git built and cached by Chaotic-Nyx")},
    {"id": "gaming-edge", "name": "nix-gaming-edge", "subtitle": tr("mesa-git from nix-gaming-edge, with a stable-mesa fallback boot entry")},
]
DRIVERS_NVIDIA_TOGGLES = [
    {"id": "nvidiaLegacy", "name": tr("Legacy driver (GTX 4xx - 10xx, Titan V) — branch below"), "key": "hardware.nvidiaLegacy", "default": False},
    {"id": "nvidiaOpen", "name": tr("Open kernel modules (GTX 16xx / RTX 20xx and newer)"), "key": "hardware.nvidiaOpen", "default": True},
    {"id": "nvidiaBeta", "name": tr("Beta driver (always built locally)"), "key": "hardware.nvidiaBeta", "default": False},
]
# hardware.nvidiaLegacyBranch: which closed-source driver "Legacy driver" selects
NVIDIA_LEGACY_BRANCHES = [
    {"id": "580", "name": "580", "subtitle": tr("Maxwell / Pascal / Volta (GTX 750 Ti, 9xx, 10xx, Titan V)")},
    {"id": "470", "name": "470", "subtitle": tr("Kepler (GTX 6xx / 7xx), X11 recommended")},
    {"id": "390", "name": "390", "subtitle": tr("Fermi (GTX 4xx / 5xx), X11 only, broken on kernel 7.2 and newer")},
]
NVIDIA_DRIVER_SOURCES = [
    {"id": "chaotic", "name": "Chaotic-Nyx", "subtitle": tr("Precompiled nvidia_cachyos on a Chaotic-Nyx kernel, no local build")},
    {"id": "nixpkgs", "name": "nixpkgs",      "subtitle": tr("Always the nixpkgs driver, built locally against your kernel")},
]

# roudix.pipewire.* (modules/system/audio/pipewire.nix) — all off by default:
# PipeWire runs with its upstream defaults unless one of these is turned on.
PIPEWIRE_TOGGLES = [
    {"id": "lowLatency",       "name": tr("Low latency (48 kHz, quantum 128) — audio work, rhythm games"),
     "key": "roudix.pipewire.lowLatency.enable",       "default": False},
    {"id": "realtimeTweaks",   "name": tr("Realtime tweaks (rtprio/nice for the “audio” group — you must be in it)"),
     "key": "roudix.pipewire.realtimeTweaks.enable",   "default": False},
    {"id": "usbNoAutosuspend", "name": tr("Never autosuspend USB devices (fixes USB audio dropouts, costs laptop battery)"),
     "key": "roudix.pipewire.usbNoAutosuspend.enable", "default": False},
    {"id": "elgatoWave3Fix",   "name": tr("Elgato Wave:3 mic fix (mic silent when playback starts first; renames its devices)"),
     "key": "roudix.pipewire.elgatoWave3Fix.enable",   "default": False},
]

# roudix.boot.plymouth.enable / .quiet (modules/system/boot/plymouth.nix) — both
# ON by default. "quiet" only matters while the splash is enabled.
PLYMOUTH_TOGGLES = [
    {"id": "enable", "name": tr("Boot splash (Plymouth) — off = plain text boot"),
     "key": "roudix.boot.plymouth.enable", "default": True},
    {"id": "quiet",  "name": tr("Hide kernel / initrd messages during boot (turn off to debug a boot problem)"),
     "key": "roudix.boot.plymouth.quiet",  "default": True},
]

# roudix.laptop.backend (modules/system/power/laptop.nix) — only used when
# roudix.laptop.enable is on.
LAPTOP_BACKENDS = [
    {"id": "tlp",   "name": "TLP",   "subtitle": tr("Best battery life (default) — disables tuned, so game-performance does nothing")},
    {"id": "tuned", "name": "tuned", "subtitle": tr("Gaming laptop: keeps game-performance and the desktop power-mode selector")},
]

# roudix.tuning.* (modules/system/core/tuning.nix) — CachyOS-Settings-style
# tuning, ON by default. One master switch, and one switch per block (only
# meaningful while the master is on).
TUNING_MASTER = [
    {"id": "enable", "name": tr("CachyOS-style system tuning"), "key": "roudix.tuning.enable", "default": True},
]
TUNING_TOGGLES = [
    {"id": "oomd",          "name": tr("systemd-oomd watches the system and user slices (kills an app instead of freezing)"),
     "key": "roudix.tuning.oomd.enable",          "default": True},
    {"id": "ioSchedulers",  "name": tr("Per-device I/O schedulers (bfq / mq-deadline / none)"),
     "key": "roudix.tuning.ioSchedulers.enable",  "default": True},
    {"id": "writebackLimits", "name": tr("Limit the write cache of slow disks (USB, HDD, SD card) for faster ejecting"),
     "key": "roudix.tuning.writebackLimits.enable", "default": True},
    {"id": "shortTimeouts", "name": tr("Short service stop timeout (10 s) and higher open-files limit"),
     "key": "roudix.tuning.shortTimeouts.enable", "default": True},
]

# roudix.spicetify.* (modules/system/apps/media/spicetify.nix) — only used
# when roudix.musicPlayer = "spotify".
SPICETIFY_THEMES = [
    {"id": "colorful", "name": "Colorful", "subtitle": tr("Many color schemes, follows Noctalia by default (default)")},
    {"id": "comfy",    "name": "Comfy",    "subtitle": tr("The bundled Comfy theme")},
]
SPICETIFY_TOGGLES = [
    {"id": "marketplace",  "name": tr("Marketplace (browse extensions and themes inside Spotify)"),
     "key": "roudix.spicetify.marketplace.enable",            "default": True},
    {"id": "adblock",      "name": tr("Ad blocker extension"),
     "key": "roudix.spicetify.extensions.adblock.enable",     "default": True},
    {"id": "hidePodcasts", "name": tr("Hide podcasts extension"),
     "key": "roudix.spicetify.extensions.hidePodcasts.enable", "default": True},
]

# roudix.zen.tweaks.* (modules/system/apps/browser/browser.nix) — only used
# when Zen is enabled. "tweaks" is the master switch, the others only matter
# once it is on (all default true on the Nix side).
ZEN_TWEAKS = [
    {"id": "tweaks",              "name": tr("Roudix Zen tweaks (user.js + policies.json)"),     "key": "roudix.zen.tweaks.enable",              "default": False},
    {"id": "performance",         "name": tr("Performance (HW decoding, GPU, caches)"),          "key": "roudix.zen.tweaks.performance",         "default": True},
    {"id": "lowMemory",           "name": tr("Low memory (smaller caches, fewer processes)"),    "key": "roudix.zen.tweaks.lowMemory",           "default": False},
    {"id": "privacy",             "name": tr("Privacy (no telemetry or Mozilla extras)"),        "key": "roudix.zen.tweaks.privacy",             "default": True},
    {"id": "disableSafeBrowsing", "name": tr("Disable Google Safe Browsing"),                    "key": "roudix.zen.tweaks.disableSafeBrowsing", "default": True},
    {"id": "ui",                  "name": tr("UI (smooth scrolling, masonry)"),                  "key": "roudix.zen.tweaks.ui",                  "default": True},
    {"id": "policies",            "name": tr("Install policies.json (uBlock, DoH...)"),          "key": "roudix.zen.tweaks.policies",            "default": True},
]

# ── Browser profiles (Zen / Firefox) ──────────────────────────────────────
# Both browsers keep their profiles in a directory listed by a profiles.ini.
# The location depends on the version/packaging, so every known one is read
# (paths are relative to $HOME).
ZEN_PROFILE_BASES     = [".zen", ".config/zen"]
FIREFOX_PROFILE_BASES = [".mozilla/firefox", ".config/mozilla/firefox"]

# Sentinel id = "no profile chosen" (Nix side: `profile = null;`).
PROFILE_AUTO = "auto"


def scan_browser_profiles(bases: list) -> list:
    """Profiles found in the profiles.ini of each base dir, as selector items.
    id = profile directory relative to $HOME (what roudix.*.tweaks.profile
    stores). Missing/unreadable files and unsafe paths are skipped."""
    home = os.path.expanduser("~")
    items, seen = [], set()
    for base in bases:
        ini = os.path.join(home, base, "profiles.ini")
        if not os.path.isfile(ini):
            continue
        cp = configparser.ConfigParser(interpolation=None)
        try:
            cp.read(ini, encoding="utf-8")
        except Exception as e:
            log.warning("Could not read %s: %s", ini, e)
            continue
        for section in cp.sections():
            if not section.startswith("Profile"):
                continue
            path = cp.get(section, "path", fallback="").strip()
            if not path:
                continue
            if cp.get(section, "isrelative", fallback="1").strip() == "1":
                full = os.path.join(home, base, path)
            else:
                full = path
            rel = os.path.relpath(full, home)
            if rel.startswith("..") or any(c in rel for c in '"\\$\n') or not os.path.isdir(full):
                continue
            if rel in seen:
                continue
            seen.add(rel)
            items.append({
                "id": rel,
                "name": cp.get(section, "name", fallback=os.path.basename(rel)),
                "subtitle": f"~/{rel}",
            })
    return items


def profile_selector_items(bases: list, current: str, auto_subtitle: str) -> list:
    """[auto] + the profiles found on disk (+ the configured one if it is gone)."""
    items = [{"id": PROFILE_AUTO, "name": tr("No profile chosen (default)"), "subtitle": auto_subtitle}]
    items += scan_browser_profiles(bases)
    if current != PROFILE_AUTO and current not in {i["id"] for i in items}:
        items.append({"id": current, "name": os.path.basename(current),
                      "subtitle": tr("~/{path} — not found on disk").format(path=current)})
    return items


# roudix.firefox.tweaks.* — same categories as the Zen tweaks, written as a
# user.js in the chosen Firefox profile (no policies.json: Firefox's is
# install-wide, not per profile).
FIREFOX_TWEAKS = [
    {"id": "ff_tweaks",              "name": tr("Firefox — Roudix tweaks (user.js of the chosen profile)"), "key": "roudix.firefox.tweaks.enable",              "default": False},
    {"id": "ff_performance",         "name": tr("Firefox — Performance"),                                    "key": "roudix.firefox.tweaks.performance",         "default": True},
    {"id": "ff_privacy",             "name": tr("Firefox — Privacy"),                                        "key": "roudix.firefox.tweaks.privacy",             "default": True},
    {"id": "ff_disableSafeBrowsing", "name": tr("Firefox — Disable Google Safe Browsing"),                   "key": "roudix.firefox.tweaks.disableSafeBrowsing", "default": True},
    {"id": "ff_ui",                  "name": tr("Firefox — UI (smooth scrolling)"),                          "key": "roudix.firefox.tweaks.ui",                  "default": True},
]

RGB_BACKENDS = [
    {"id": "openlinkhub", "name": "OpenLinkHub", "subtitle": tr("For Corsair iCUE-compatible devices"), "icon": "openlinkhub.svg"},
    {"id": "openrgb",     "name": "OpenRGB",      "subtitle": tr("Multi-brand RGB support"),                   "icon": "openrgb.svg"},
    {"id": "none",        "name": tr("None"),         "subtitle": tr("No RGB backend"),                           "icon": "none.svg"},
]

# TODO: fill in with the IDs of the Zen mods actually in use (native
# store https://zen-browser.app/mods or Sine — same ID list either way,
# only the Nix target changes based on roudix.zen.sine.enable). Once
# filled in, each mod becomes toggleable like the browsers.
# Example: {"id": "zen-internet", "name": "Zen Internet"},
ZEN_MODS = [
    # Confirmed (chrome/sine-mods/): UUID folder = the official theme-store one
    {"id": "ad97bb70-0066-4e42-9b5f-173a5e42c6fc", "name": "SuperPins"},
    # Confirmed directly from the chrome/sine-mods/ listing — these are
    # literally folder names, not UUIDs.
    {"id": "Arc-2.0", "name": "Arc 2.0"},
    {"id": "context-menu-icons", "name": "Context Menu Icons"},
    {"id": "floating-statusbar", "name": "Floating Statusbar"},
    {"id": "unloaded-tabs", "name": "Unloaded Tabs"},
    {"id": "new-icons", "name": "New Icons"},
    {"id": "Nebula", "name": "Nebula"},
    # Confirmed (identified from chrome/sine-mods/)
    {"id": "3c8ebf69-1042-49b1-8f08-9178f9490659", "name": "Better Music Bar"},
    {"id": "jvynuz3kn-hjd9pvfmg-vonasfop9", "name": "zen-container-halo"},
]

# Extra gaming tweaks (alongside the launchers) — same boolean keys as
# GAMING_APPS but shown in a separate group on the Gaming page.
GAMING_EXTRAS = [
    {"id": "ananicy", "name": tr("Ananicy (process scheduler)"), "key": "roudix.gaming.ananicy.enable", "default": False},
    {"id": "gtaFix",  "name": tr("GTA Online hosts fix"),     "key": "roudix.hosts.gtaFix.enable",   "default": False},
    {"id": "millennium", "name": tr("Millennium (modded Steam client: themes and plugins)"), "key": "roudix.gaming.steam.millennium.enable", "default": False},
    {"id": "gamescopeSession", "name": tr("“Steam (Gaming Mode)” session (gamescope, niri/umbriel/gnome/kde)"), "key": "roudix.gaming.gamescopeSession.enable", "default": False},
    {"id": "gamescopeAutoStart", "name": tr("Boot straight into Gaming Mode (Steam Deck style, no login screen)"), "key": "roudix.gaming.gamescopeSession.autoStart", "default": False},
    {"id": "decky", "name": tr("Decky Loader (Steam plugins, compiled on first rebuild)"), "key": "roudix.gaming.gamescopeSession.decky.enable", "default": False},
    {"id": "gamescopeHdr", "name": tr("HDR in the Gaming Mode session (turn off without an HDR display, or if games misbehave)"), "key": "roudix.gaming.gamescopeSession.hdr.enable", "default": True},
]

# roudix.zen.variant — enum, exposed as a SelectorGroup (like EDITORS).
ZEN_VARIANTS = [
    {"id": "twilight",          "name": "Twilight",             "subtitle": tr("Nightly build of Zen Beta, mirrored by the flake maintainer (Roudix default)"), "icon": "zen-twilight.svg"},
    {"id": "beta",               "name": "Beta",                 "subtitle": tr("Firefox-based (regular release), slower-moving, most stable"),               "icon": "zen.svg"},
]

# roudix.contentCreation.videoEditor — enum, exposed as a SelectorGroup.
VIDEO_EDITORS = [
    {"id": "kdenlive",              "name": "Kdenlive",              "subtitle": tr("Free KDE-based editor"),                    "icon": "kdenlive.svg"},
    {"id": "davinci-resolve",        "name": "DaVinci Resolve",       "subtitle": tr("Free edition — color grading, VFX, pro-grade"),                 "icon": "davinci-resolve.svg"},
    {"id": "davinci-resolve-studio", "name": "DaVinci Resolve Studio","subtitle": tr("Paid edition of the above — requires a Blackmagic license"),"icon": "davinci-resolve.svg"},
    {"id": "shotcut",                 "name": "Shotcut",               "subtitle": tr("Lightweight, cross-platform, FFmpeg-based"),                        "icon": "shotcut.svg"},
    {"id": "none",                    "name": tr("None"),                  "subtitle": tr("Don't install a default video editor"),                                "icon": "none.svg"},
]

# roudix.contentCreation.obs.plugins.<id>.enable — one boolean per plugin
# (like GAMING_APPS), so ToggleListGroup + _diff_bool_items like the rest
# rather than a list. Aitum Multistream replaces obs-multi-rtmp: it's the
# multistreaming plugin actively maintained by the Aitum team (already
# known for obs-vertical-canvas), with independent encoders/bitrate per
# platform.
OBS_PLUGINS = [
    {"id": "vkcapture",              "name": tr("VKCapture (Vulkan/OpenGL game capture)"),              "key": "roudix.contentCreation.obs.plugins.vkcapture.enable",              "default": False},
    {"id": "pipewireAudioCapture",   "name": tr("Pipewire Audio Capture (per-app audio)"),      "key": "roudix.contentCreation.obs.plugins.pipewireAudioCapture.enable",   "default": False},
    {"id": "backgroundRemoval",      "name": tr("Background Removal (AI virtual background)"),                "key": "roudix.contentCreation.obs.plugins.backgroundRemoval.enable",      "default": False},
    {"id": "moveTransition",         "name": tr("Move Transition (source animations)"),             "key": "roudix.contentCreation.obs.plugins.moveTransition.enable",         "default": False},
    {"id": "aitumMultistream",       "name": tr("Aitum Multistream (multi-platform streaming)"),        "key": "roudix.contentCreation.obs.plugins.aitumMultistream.enable",       "default": False},
    {"id": "gstreamer",              "name": tr("GStreamer (extra sources/outputs)"),         "key": "roudix.contentCreation.obs.plugins.gstreamer.enable",              "default": False},
    {"id": "compositeBlur",          "name": tr("Composite Blur (blur/glass filters)"),                  "key": "roudix.contentCreation.obs.plugins.compositeBlur.enable",          "default": False},
    {"id": "advancedSceneSwitcher",  "name": tr("Advanced Scene Switcher (automated scene switching)"),  "key": "roudix.contentCreation.obs.plugins.advancedSceneSwitcher.enable",  "default": False},
    {"id": "inputOverlay",           "name": tr("Input Overlay (on-screen keyboard/mouse/gamepad)"),    "key": "roudix.contentCreation.obs.plugins.inputOverlay.enable",           "default": False},
    {"id": "waveform",                "name": tr("Waveform (audio waveform/spectrum)"),                   "key": "roudix.contentCreation.obs.plugins.waveform.enable",                "default": False},
]

# Independent toggles on the Content Creation page (like SYSTEM_TOGGLES).
CONTENT_CREATION_TOGGLES = [
    {"id": "obs",           "name": "OBS Studio",                       "key": "roudix.contentCreation.obs.enable",                    "default": False},
    {"id": "virtualCamera", "name": tr("Virtual camera (v4l2loopback)"),   "key": "roudix.contentCreation.virtualCamera.enable",          "default": False},
    {"id": "chatterino",    "name": tr("Chatterino2 (third-party Twitch chat)"),   "key": "roudix.contentCreation.streaming.chatterino.enable",   "default": False},
]


# Optional common apps (roudix.apps.*, modules/system/apps/apps.nix) — all
# true by default, shown as a toggle group on the "System" page.
# (spotify/ytmdesktop used to live here too — they're now
# roudix.musicPlayer, a SelectorGroup like VIDEO_PLAYERS/TORRENT_CLIENTS,
# since they became a real alternative instead of two independent on/offs.)
APPS_TOGGLES = [
    {"id": "gimp",        "name": "GIMP",                             "key": "roudix.apps.gimp.enable",       "default": False},
    {"id": "inkscape",    "name": "Inkscape",                         "key": "roudix.apps.inkscape.enable",   "default": False},
    {"id": "songrec",     "name": "SongRec",                          "key": "roudix.apps.songrec.enable",    "default": False},
    {"id": "easyeffects", "name": "EasyEffects",                      "key": "roudix.apps.easyeffects.enable","default": False},
    {"id": "signal",      "name": "Signal",                           "key": "roudix.apps.signal.enable",     "default": False},
    {"id": "zapzap",      "name": tr("ZapZap (unofficial WhatsApp client)"), "key": "roudix.apps.zapzap.enable", "default": False},
    {"id": "fluxer",      "name": tr("Fluxer (self-hostable Discord alternative)"), "key": "roudix.apps.fluxer.enable", "default": False},
    {"id": "cressida",    "name": tr("Cressida (native Discord client, unofficial)"), "key": "roudix.apps.cressida.enable", "default": False},
]


# Independent system toggles, unrelated to each other — grouped into a
# "System" page rather than creating one category per option.
SYSTEM_TOGGLES = [
    {"id": "flatpak",        "name": "Flatpak",                          "key": "roudix.flatpak.enable",        "default": False},
    {"id": "virtualization", "name": tr("Virtualization (QEMU/KVM)"),        "key": "roudix.virtualization.enable",  "default": False},
    {"id": "vmCurator",      "name": tr("vm-curator (libvirt-free QEMU TUI)"), "key": "roudix.virtualization.vmCurator.enable", "default": False},
    {"id": "waydroid",       "name": tr("Waydroid (Android apps)"),          "key": "roudix.waydroid.enable",        "default": False},
    {"id": "printing",       "name": tr("Printing (CUPS + network printers)"), "key": "roudix.printing.enable",        "default": False},
    {"id": "scanners",       "name": tr("Scanners (SANE: network + HP)"),    "key": "roudix.printing.scanners.enable", "default": False},
    {"id": "openvpn",        "name": tr("OpenVPN (NetworkManager plugin)"),  "key": "roudix.vpn.openvpn.enable",     "default": False},
    {"id": "autoupdate",     "name": tr("Auto-update (scheduled git pull + rebuild)"), "key": "roudix.autoupdate.enable", "default": False},
    {"id": "laptop",         "name": tr("Laptop — TLP (disables tuned)"), "key": "roudix.laptop.enable", "default": False},
    # xgettext:no-python-format
    {"id": "laptopThinkpad", "name": tr("ThinkPad — 40/80% charge thresholds"), "key": "roudix.laptop.thinkpad", "default": False},
    {"id": "undervoltAmd",   "name": tr("AMD GPU undervolt (LACT)"),         "key": "roudix.undervolt.only-amd.enable", "default": False},
    # roudix.welcome.enable (modules/home/roudix-welcome.nix) is a Home
    # Manager option: it must be written to HOME_CONFIG_FILE ("file"), not
    # CONFIG_FILE. The fastfetch options have their own page (FASTFETCH_*).
    {"id": "welcome",        "name": tr("Roudix Welcome (shown at session start)"), "key": "roudix.welcome.enable", "default": True, "file": HOME_CONFIG_FILE},
    {"id": "fstrim",         "name": tr("Fstrim (automatic TRIM for SSD/NVMe)"), "key": "roudix.fstrim.enable",          "default": True},
    {"id": "btrfsScrub",     "name": tr("Monthly btrfs scrub"),               "key": "roudix.btrfs.autoScrub",        "default": True},
    {"id": "mitigations",    "name": tr("Kernel CVE mitigations (module blacklists)"), "key": "roudix.security.mitigations.enable", "default": True},
    {"id": "blacklistCopyFail",  "name": tr("  ↳ Blacklist algif_aead (“Copy Fail”)"),
     "key": "roudix.security.mitigations.blacklistCopyFail", "default": True},
    {"id": "blacklistDirtyFrag", "name": tr("  ↳ Blacklist esp4/esp6/rxrpc (“Dirty Frag”) — turn off ONLY with IPsec or AFS/Kerberos"),
     "key": "roudix.security.mitigations.blacklistDirtyFrag", "default": True},
    {"id": "hibernation",    "name": tr("Hibernation (needs swap, off by default)"), "key": "roudix.boot.hibernation.enable", "default": False},
    {"id": "vmGuest",        "name": tr("VM guest (QEMU/Spice agent)"),     "key": "roudix.vmGuest.enable",         "default": False},
    {"id": "podman",         "name": "Podman",                          "key": "roudix.podman.enable",          "default": False},
    {"id": "distrobox",      "name": "Distrobox",                       "key": "roudix.distrobox.enable",       "default": False},
]


# ── Noctalia page (modules/home/desktop/noctalia) ────────────────────────────
# roudix.noctalia.* are Home Manager options (modules/home/local.nix). Theme and
# wallpapers are deliberately not here: they are changed live in Noctalia's
# Settings and a rebuild never overwrites them.
NOCTALIA_TEMPLATES_DIR = os.path.join(NH_FLAKE, "modules", "home", "desktop", "noctalia", "templates")
NOCTALIA_USER_TEMPLATES_DIR = os.path.join(NH_FLAKE, "modules", "home", "noctalia-templates")
NOCTALIA_SUPPORTED_DE = {"niri", "hyprland", "mangowc", "umbriel"}

# Known templates; any other folder in templates/ is still offered (generic text).
NOCTALIA_TEMPLATE_INFO = {
    "roudix":  ("Roudix",  tr("Roudix bar, dock and panels (default)")),
    "lysec":   ("Ly-sec",  tr("Ly-sec's setup: bar, desktop widgets and lock screen (enables a few Noctalia plugins)")),
    "minimal": (tr("Minimal"), tr("A small bar, Noctalia defaults for the rest")),
    "none":    (tr("None"),    tr("No template, only your own roudix.noctalia.settings")),
}


def noctalia_template_items() -> list:
    """One entry per folder of templates/ (so a new template shows up here by
    itself), plus \"none\"."""
    def folders(root):
        try:
            return {n for n in os.listdir(root) if os.path.isdir(os.path.join(root, n))}
        except OSError:
            return set()
    mine = folders(NOCTALIA_USER_TEMPLATES_DIR)
    names = folders(NOCTALIA_TEMPLATES_DIR) or {n for n in NOCTALIA_TEMPLATE_INFO if n != "none"}
    items = []
    for n in sorted(names | mine) + ["none"]:
        name, subtitle = NOCTALIA_TEMPLATE_INFO.get(n, (n, tr("Settings template")))
        if n in mine:
            name, subtitle = n, tr("Your own template (modules/home/noctalia-templates)")
        items.append({"id": n, "name": name, "subtitle": subtitle})
    return items


NOCTALIA_MODES = [
    {"id": "home-manager", "name": tr("Managed by Home Manager"),
     "subtitle": tr("The template is your config. Applying a new template or mode replaces your Noctalia "
                    "settings (theme and wallpapers are kept). Your own config is backed up first.")},
    {"id": "unmanaged", "name": tr("Traditional (not managed)"),
     "subtitle": tr("The template is copied once as normal files you edit yourself. "
                    "The config backed up earlier comes back if you had one.")},
]

# ── Fastfetch page (modules/home/shell/fastfetch.nix) ────────────────────────
# Every roudix.fastfetch.* option is a Home Manager option: it is read from and
# written to HOME_CONFIG_FILE (the "file" key of the toggles / selectors below).
# Logo thumbnails come from the user's checkout, i.e. the very files the module
# installs, so a logo added to the repo shows up here without repackaging.
FASTFETCH_DIR = os.path.join(NH_FLAKE, "dotfiles", "fastfetch")

FASTFETCH_MAIN_TOGGLES = [
    {"id": "fastfetchNix", "name": tr("Roudix fastfetch config"), "key": "roudix.fastfetch.useNix",
     "default": True, "file": HOME_CONFIG_FILE},
]

FASTFETCH_RANDOM_TOGGLES = [
    {"id": "fastfetchRandom", "name": tr("Random logo at each run"),
     "key": "roudix.fastfetch.logo.random.enable", "default": False, "file": HOME_CONFIG_FILE},
    {"id": "fastfetchAnimation", "name": tr("Animate the Roudix Orbit logo"),
     "key": "roudix.fastfetch.logo.animation.enable", "default": True, "file": HOME_CONFIG_FILE},
]

# Default of roudix.fastfetch.footer.text in fastfetch.nix.
FASTFETCH_FOOTER_TEXT_KEY = "roudix.fastfetch.footer.text"
FASTFETCH_FOOTER_TEXT_DEFAULT = "Romeo, Oscar, Uniform, Delta, India, X-ray!"

FASTFETCH_FOOTER_TOGGLES = [
    {"id": "footer", "name": tr("Footer line (separator + text)"), "key": "roudix.fastfetch.footer.enable",
     "default": True, "file": HOME_CONFIG_FILE},
]

# Whole fastfetch layouts (modules + style). Mirrors `presets` in fastfetch.nix:
# add the entry here when a preset is added there.
FASTFETCH_PRESETS = [
    {"id": "roudix", "name": "Roudix", "subtitle": tr("System, Hardware and Software sections")},
    {"id": "panda-head", "name": tr("Panda (head)"),
     "subtitle": tr("Same layout, with nix + flatpak package counts")},
    {"id": "minimal", "name": tr("Minimal"), "subtitle": tr("Icons only, with a row of colour dots")},
    {"id": "tree", "name": tr("Tree"), "subtitle": tr("Tree layout, one colour per group")},
    {"id": "boxed", "name": tr("Boxed"), "subtitle": tr("Framed System, Hardware and Software blocks")},
    {"id": "compact", "name": tr("Compact"), "subtitle": tr("A few short lines, for small terminals")},
    {"id": "specs", "name": tr("Specs"), "subtitle": tr("Hardware sheet: machine, components and screen")},
    {"id": "nix", "name": "Nix", "subtitle": tr("Generation, Nix version, last build and packages")},
    {"id": "bars", "name": tr("Bars"), "subtitle": tr("Usage bars for memory, swap and disk")},
]

FASTFETCH_TRACKERS = [
    {"id": "challenge", "name": tr("Challenge"), "subtitle": tr("730-day challenge with a progress bar")},
    {"id": "osAge",     "name": tr("OS Age"),    "subtitle": tr("Days since the system was installed")},
    {"id": "none",      "name": tr("None"),      "subtitle": tr("No install-age line")},
]

FASTFETCH_LOGO_TYPES = [
    {"id": "ascii", "name": "ASCII", "subtitle": tr("Text logo, coloured with the Roudix colour")},
    {"id": "png",   "name": "PNG",   "subtitle": tr("Image logo (needs a terminal that can display images)")},
]

# Mirror `asciiLogos` / `pngLogos` in fastfetch.nix.
# "ascii_preview": the .txt shipped in dotfiles/fastfetch/, drawn as a small
# coloured thumbnail. `$1` is the Roudix colour; "ascii_colors" gives the
# other `$N` colours. A logo's colours belong to the logo, not to the layout
# preset: these tables mirror `asciiLogos` in fastfetch.nix (keep both in sync).
FASTFETCH_PANDA_COLORS = {
    "1": "#2F0301", "2": "#951A08", "3": "#C33714", "4": "#F45F20",
    "5": "#F8A061", "6": "#FCD89F", "7": "#FCE7B4",
}

# roudix-ascii.txt is multi-colour: $1 is the Roudix primary, $2-$5 below.
FASTFETCH_ROUDIX_COLORS = {"2": "#ffc878", "3": "#f2b05e", "4": "#f5ebdd", "5": "#5c2a12"}

FASTFETCH_BUTTERFLY_COLORS = {
    "2": "#f2b05e", "3": "#f5ebdd", "4": "#ffc878",
}

FASTFETCH_NIXOS_COLORS = {
    "2": "#ffc878", "3": "#FF8C42", "4": "#ffc878", "5": "#FF8C42", "6": "#ffc878",
}

FASTFETCH_ASCII_LOGOS = [
    {"id": "roudix", "name": "Roudix", "subtitle": tr("Roudix emblem"),
     "ascii_preview": "roudix-ascii.txt", "preview_dir": FASTFETCH_DIR,
     "ascii_colors": FASTFETCH_ROUDIX_COLORS},
    {"id": "roudix-small", "name": "Roudix Small", "subtitle": tr("Compact Roudix emblem"),
     "ascii_preview": "roudix-small-ascii.txt", "preview_dir": FASTFETCH_DIR,
     "ascii_colors": FASTFETCH_ROUDIX_COLORS},
    {"id": "roudix-pixel", "name": "Roudix Pixel", "subtitle": tr("Pixel-art Roudix emblem"),
     "ascii_preview": "roudix-pixel-ascii.txt", "preview_dir": FASTFETCH_DIR,
     "ascii_colors": FASTFETCH_ROUDIX_COLORS},
    {"id": "roudix-braille", "name": "Roudix Braille", "subtitle": tr("Roudix emblem in braille dots"),
     "ascii_preview": "roudix-braille-ascii.txt", "preview_dir": FASTFETCH_DIR,
     "ascii_colors": FASTFETCH_ROUDIX_COLORS},
    {"id": "roudix-badge", "name": "Roudix Badge", "subtitle": tr("Roudix emblem in a hexagon"),
     "ascii_preview": "roudix-badge-ascii.txt", "preview_dir": FASTFETCH_DIR,
     "ascii_colors": FASTFETCH_ROUDIX_COLORS},
    {"id": "roudix-orbit", "name": "Roudix Orbit", "subtitle": tr("Roudix emblem with orbits"),
     "ascii_preview": "roudix-orbit-ascii.txt", "preview_dir": FASTFETCH_DIR,
     "ascii_colors": FASTFETCH_ROUDIX_COLORS},
    {"id": "supernova", "name": "Supernova",
     "subtitle": tr("Roudix emblem with a shockwave"),
     "ascii_preview": "supernova-ascii.txt", "preview_dir": FASTFETCH_DIR,
     "ascii_colors": FASTFETCH_ROUDIX_COLORS},
    {"id": "panda-head", "name": tr("Panda (head)"),
     "subtitle": tr("Red panda head, multi-colour"),
     "ascii_preview": "panda-head.txt", "preview_dir": FASTFETCH_DIR,
     "ascii_colors": FASTFETCH_PANDA_COLORS},
    {"id": "butterfly", "name": tr("Butterfly"),
     "subtitle": tr("Butterfly, multi-colour"),
     "ascii_preview": "butterfly.txt", "preview_dir": FASTFETCH_DIR,
     "ascii_colors": FASTFETCH_BUTTERFLY_COLORS},
    {"id": "nixos", "name": "NixOS",
     "subtitle": tr("NixOS snowflake, Roudix colours"),
     "ascii_preview": "nixos-ascii.txt", "preview_dir": FASTFETCH_DIR,
     "ascii_colors": FASTFETCH_NIXOS_COLORS},
]

FASTFETCH_PNG_LOGOS = [
    {"id": "nixos",        "name": "NixOS",            "subtitle": tr("NixOS snowflake, Roudix colours"),
     "preview": "nixos-logo.png",    "preview_dir": FASTFETCH_DIR, "preview_contain": True},
    {"id": "roudix",       "name": "Roudix",           "subtitle": tr("Roudix emblem"),
     "preview": "roudix-logo.png",   "preview_dir": FASTFETCH_DIR, "preview_contain": True},
    {"id": "roudix-badge", "name": "Roudix Badge", "subtitle": tr("Roudix emblem in a hexagon"),
     "preview": "roudix-badge.png", "preview_dir": FASTFETCH_DIR, "preview_contain": True},
    {"id": "roudix-orbit", "name": "Roudix Orbit", "subtitle": tr("Roudix emblem with orbits"),
     "preview": "roudix-orbit.png", "preview_dir": FASTFETCH_DIR, "preview_contain": True},
    {"id": "roudix-outline", "name": "Roudix Outline", "subtitle": tr("Line-art Roudix emblem"),
     "preview": "roudix-outline.png", "preview_dir": FASTFETCH_DIR, "preview_contain": True},
    {"id": "roudix-pixel", "name": "Roudix Pixel", "subtitle": tr("Pixel-art Roudix emblem"),
     "preview": "roudix-pixel.png", "preview_dir": FASTFETCH_DIR, "preview_contain": True},
    {"id": "supernova", "name": "Supernova", "subtitle": tr("Roudix emblem with a shockwave"),
     "preview": "supernova-logo.png", "preview_dir": FASTFETCH_DIR, "preview_contain": True},
    {"id": "panda-hoodie", "name": tr("Panda (hoodie)"),   "subtitle": tr("Red panda wearing the Roudix hoodie"),
     "preview": "panda-hoodie.png",  "preview_dir": FASTFETCH_DIR, "preview_contain": True},
    {"id": "panda-head",   "name": tr("Panda (head)"),     "subtitle": tr("Red panda, head only"),
     "preview": "panda-head.png",    "preview_dir": FASTFETCH_DIR, "preview_contain": True},
    {"id": "panda-ascii",  "name": tr("Panda (ASCII art)"), "subtitle": tr("Red panda head, ASCII-art style"),
     "preview": "panda-ascii.png",   "preview_dir": FASTFETCH_DIR, "preview_contain": True},
]

FASTFETCH_IMAGE_PROTOCOLS = [
    {"id": "kitty-direct", "name": "Kitty (direct)", "subtitle": tr("Kitty graphics protocol: kitty, ghostty")},
    {"id": "kitty",        "name": "Kitty",          "subtitle": tr("Kitty graphics protocol, alternative mode")},
    {"id": "sixel",        "name": "Sixel",          "subtitle": tr("Sixel graphics: foot, WezTerm, xterm...")},
    {"id": "iterm",        "name": "iTerm2",         "subtitle": tr("iTerm2 graphics protocol")},
    {"id": "chafa",        "name": "Chafa",          "subtitle": tr("Rendered by chafa (symbols or pixels, depending on the terminal)")},
    {"id": "auto",         "name": tr("Automatic"),  "subtitle": tr("Let fastfetch pick")},
]


def shells_for_de(de_id: str) -> list:
    """Return the shell list appropriate for the given DE."""
    return (SHELLS
            + (CAELESTIA if de_id in CAELESTIA_SUPPORTED_DE else [])
            + (POLLEN if de_id in POLLEN_SUPPORTED_DE else []))


# ── Logging setup ─────────────────────────────────────────────────────────────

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

log = logging.getLogger("roudix-switcher")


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


# ── Helpers ───────────────────────────────────────────────────────────────────

def strip_ansi(text):
    return ANSI_ESCAPE.sub('', text)


def wayland_poor_gpu_now() -> bool:
    """True when this host's GPU runs Wayland compositors poorly or not at all (TeraScale, nouveau,
    NVIDIA legacy 470 / 390): the system then only allows Cinnamon and Xfce (modules/system/desktop/legacy-gpu.nix),
    unless roudix.desktop.forceCinnamonOnLegacyGpu = false. Same list as the installer."""
    if not get_bool_option("roudix.desktop.forceCinnamonOnLegacyGpu", True):
        return False
    gpu = get_string_option("hardware.myGpu", "amd")
    if gpu in ("amd-terascale", "nouveau"):
        return True
    return (gpu == "nvidia" and get_bool_option("hardware.nvidiaLegacy", False)
            and get_active_string_option("hardware.nvidiaLegacyBranch", "580") != "580")


def switcher_desktops() -> set:
    """roudix.desktop.switcherChoices of this host (empty set = not limited)."""
    try:
        with open("/etc/roudix/switcher-desktops") as f:
            return set(f.read().split())
    except OSError:
        return set()


def offered_environments(current_de):
    """ENVIRONMENTS, limited to roudix.desktop.switcherChoices when the host sets it."""
    allowed = switcher_desktops()
    if not allowed:
        return ENVIRONMENTS
    # The desktop in use stays listed, so the selection is always shown.
    return [e for e in ENVIRONMENTS if e["id"] in allowed or e["id"] == current_de]


def get_current_de():
    de = get_configured_de()
    if wayland_poor_gpu_now() and de not in ("cinnamon", "xfce"):
        return "cinnamon"
    return de


def get_configured_de():
    # local.nix first, then the host's own default (hosts/<host>/configuration.nix,
    # e.g. `roudix.desktop.type = lib.mkDefault "cinnamon";` on nixie, which has
    # no desktop line in its local.nix), then niri.
    host_default = os.path.join(NH_FLAKE, "hosts", ROUDIX_HOST, "configuration.nix")
    for path in (CONFIG_FILE, host_default):
        try:
            with open(path) as f:
                for line in f:
                    m = re.match(r'\s*roudix\.desktop\.type\s*=\s*(?:lib\.mkDefault\s+)?"(\w+)"', line)
                    if m:
                        return m.group(1)
        except Exception:
            pass
    return "niri"


def get_current_shell():
    try:
        with open(CONFIG_FILE) as f:
            for line in f:
                m = re.match(r'\s*roudix\.desktop\.shell\s*=\s*(?:lib\.mkDefault\s+)?"(\w+)"', line)
                if m:
                    return m.group(1)
    except Exception:
        pass
    return "noctalia"


def _insert_before_closing_brace(content: str, line: str) -> str:
    """Same insert-if-absent strategy as set_shell: append just before the
    final closing brace, or at EOF if the file doesn't end with one."""
    new = content.rstrip()
    if new.endswith("}"):
        return new[:-1] + f"  {line}\n}}"
    return content + f"\n{line}\n"


def get_string_option(key: str, default: str) -> str:
    """Read a `key = "value";` line (roudix.editor, roudix.desktopIntegration...)."""
    try:
        with open(CONFIG_FILE) as f:
            for line in f:
                if key in line:
                    m = re.search(re.escape(key) + r'\s*=\s*"([^"]*)"', line)
                    if m:
                        return m.group(1)
    except Exception:
        pass
    return default


def set_string_option(key: str, value: str):
    try:
        with open(CONFIG_FILE) as f:
            content = f.read()
        pattern = re.escape(key) + r'\s*=\s*"[^"]*"'
        if re.search(pattern, content):
            new = re.sub(pattern, lambda _m: f'{key} = "{value}"', content)
        else:
            new = _insert_before_closing_brace(content, f'{key} = "{value}";')
        write_text_atomic(CONFIG_FILE, new)
        log.info("Configuration updated: %s set to '%s'.", key, value)
        return True
    except Exception as e:
        log.error("Failed to write configuration: %s", e)
        return str(e)


def get_active_string_option(key: str, default: str, path: str = None) -> str:
    """Like get_string_option(), but ignores commented-out lines. Needed for
    options that local.nix.example ships as a `# key = "value";` example
    (roudix.umbriel.effects...): reading the comment would show a value the
    machine doesn't actually use. `path` targets another config file (e.g.
    HOME_CONFIG_FILE for Home Manager options)."""
    try:
        with open(path or CONFIG_FILE) as f:
            for line in f:
                if line.lstrip().startswith("#"):
                    continue
                m = re.search(r"(?<![\w.\-])" + re.escape(key) + r'\s*=\s*"([^"]*)"', line)
                if m:
                    return m.group(1)
    except Exception:
        pass
    return default


def set_active_string_option(key: str, value, path: str = None):
    """Like set_string_option(), but anchored to an ACTIVE line: a
    commented-out `# key = "..."` example is left alone and a real line is
    added instead (updating the comment in place would silently do nothing).
    value=None writes `key = null;` (nullOr options such as the browser profile)."""
    path = path or CONFIG_FILE
    try:
        with open(path) as f:
            content = f.read()
        literal = "null" if value is None else f'"{value}"'
        pattern = re.compile(r'^([ \t]*)' + re.escape(key) + r'\s*=\s*(?:null|"[^"]*")', re.MULTILINE)
        if pattern.search(content):
            new = pattern.sub(lambda m: f'{m.group(1)}{key} = {literal}', content)
        else:
            new = _insert_before_closing_brace(content, f'{key} = {literal};')
        write_text_atomic(path, new)
        log.info("Configuration updated: %s set to %s.", key, literal)
        return True
    except Exception as e:
        log.error("Failed to write configuration: %s", e)
        return str(e)


# Free-text options (fastfetch footer text...): unlike the id-like values above,
# the user can type anything, so the value goes through Nix string escaping on
# the way out and is un-escaped on the way back in.
_NIX_STR_BODY = r'((?:[^"\\]|\\.)*)'


def _nix_str_escape(value: str) -> str:
    """Escape a value for a Nix "..." literal: backslash, double quote, the
    ${ interpolation opener and control characters."""
    value = value.replace("\r", "").replace("\n", " ")
    return (value.replace("\\", "\\\\").replace('"', '\\"')
                 .replace("${", "\\${").replace("\t", "\\t"))


def _nix_str_unescape(body: str) -> str:
    return re.sub(
        r"\\(.)",
        lambda m: {"n": "\n", "t": "\t", "r": "\r"}.get(m.group(1), m.group(1)),
        body,
    )


def get_active_text_option(key: str, default: str, path: str = None) -> str:
    """Read an ACTIVE `key = "free text";` line (commented-out lines ignored),
    handling escaped quotes / backslashes inside the string."""
    try:
        with open(path or CONFIG_FILE) as f:
            for line in f:
                if line.lstrip().startswith("#"):
                    continue
                m = re.search(r"(?<![\w.\-])" + re.escape(key) + r'\s*=\s*"' + _NIX_STR_BODY + '"', line)
                if m:
                    return _nix_str_unescape(m.group(1))
    except Exception:
        pass
    return default


def set_active_text_option(key: str, value: str, path: str = None):
    """Write `key = "free text";` (value escaped for Nix), updating an active
    line in place or adding one; a commented-out example is left alone."""
    path = path or CONFIG_FILE
    try:
        with open(path) as f:
            content = f.read()
        literal = f'"{_nix_str_escape(value)}"'
        pattern = re.compile(r'^([ \t]*)' + re.escape(key) + r'\s*=\s*"' + _NIX_STR_BODY + '"', re.MULTILINE)
        if pattern.search(content):
            new = pattern.sub(lambda m: f'{m.group(1)}{key} = {literal}', content)
        else:
            new = _insert_before_closing_brace(content, f'{key} = {literal};')
        write_text_atomic(path, new)
        log.info("Configuration updated: %s set to %s.", key, literal)
        return True
    except Exception as e:
        log.error("Failed to write configuration: %s", e)
        return str(e)


def get_active_list_option(key: str, default: list, path: str = None) -> list:
    """Like get_list_option(), but anchored to an ACTIVE line (a commented-out
    `# key = [ ... ];` example in local.nix is ignored)."""
    try:
        with open(path or CONFIG_FILE) as f:
            content = f.read()
        m = re.search(r"(?m)^[ \t]*" + re.escape(key) + r"\s*=\s*\[([^\]]*)\]", content)
        if m:
            return re.findall(r'"([^"]*)"', m.group(1))
    except Exception:
        pass
    return default


def set_active_list_option(key: str, values: list, path: str = None):
    """Like set_list_option(), but anchored to an ACTIVE line: a commented-out
    example is left alone and a real line is added instead."""
    try:
        path = path or CONFIG_FILE
        with open(path) as f:
            content = f.read()
        rendered = "[ " + " ".join(f'"{v}"' for v in values) + " ]" if values else "[ ]"
        pattern = re.compile(r"^([ \t]*)" + re.escape(key) + r"\s*=\s*\[[^\]]*\]", re.MULTILINE)
        if pattern.search(content):
            new = pattern.sub(lambda m: f"{m.group(1)}{key} = {rendered}", content)
        else:
            new = _insert_before_closing_brace(content, f"{key} = {rendered};")
        write_text_atomic(path, new)
        log.info("Configuration updated: %s set to %s.", key, rendered)
        return True
    except Exception as e:
        log.error("Failed to write configuration: %s", e)
        return str(e)


# MangoHud FPS limits (roudix.gaming.mangohud.fpsLimits): a Nix list of integers,
# edited in the UI as "240, 165, 120" text.
MANGOHUD_FPS_LIMITS_KEY     = "roudix.gaming.mangohud.fpsLimits"
MANGOHUD_FPS_LIMITS_DEFAULT = "240, 165, 120, 60, 30"
MANGOHUD_GPU_TEXT_KEY       = "roudix.gaming.mangohud.gpuText"
MANGOHUD_CPU_TEXT_KEY       = "roudix.gaming.mangohud.cpuText"


def parse_fps_limits(text: str):
    """'240, 165 120' -> [240, 165, 120]. Empty -> []. None if invalid."""
    parts = [p for p in re.split(r"[,;\s]+", text.strip()) if p]
    try:
        values = [int(p) for p in parts]
    except ValueError:
        return None
    if any(v < 0 or v > 9999 for v in values):
        return None
    return values


def normalize_fps_limits(text: str) -> str:
    values = parse_fps_limits(text)
    return ", ".join(str(v) for v in values) if values is not None else text.strip()


def get_mangohud_fps_limits(path: str = None) -> str:
    """Active `roudix.gaming.mangohud.fpsLimits = [ 240 165 ];` line as '240, 165'
    (a commented-out example is ignored); the module default otherwise."""
    try:
        with open(path or CONFIG_FILE, encoding="utf-8") as f:
            content = f.read()
        m = re.search(r"(?m)^[ \t]*" + re.escape(MANGOHUD_FPS_LIMITS_KEY) + r"\s*=\s*\[([^\]]*)\]", content)
        if m:
            return ", ".join(re.findall(r"\d+", m.group(1)))
    except Exception:
        pass
    return MANGOHUD_FPS_LIMITS_DEFAULT


def set_mangohud_fps_limits(text: str, path: str = None):
    values = parse_fps_limits(text)
    if values is None:
        return tr("Invalid FPS limits: use whole numbers separated by commas, for example 144, 60.")
    path = path or CONFIG_FILE
    try:
        with open(path, encoding="utf-8") as f:
            content = f.read()
        rendered = "[ " + " ".join(str(v) for v in values) + " ]" if values else "[ ]"
        key = MANGOHUD_FPS_LIMITS_KEY
        pattern = re.compile(r"^([ \t]*)" + re.escape(key) + r"\s*=\s*\[[^\]]*\]", re.MULTILINE)
        if pattern.search(content):
            new = pattern.sub(lambda m: f"{m.group(1)}{key} = {rendered}", content)
        else:
            new = _insert_before_closing_brace(content, f"{key} = {rendered};")
        write_text_atomic(path, new)
        log.info("Configuration updated: %s set to %s.", key, rendered)
        return True
    except Exception as e:
        log.error("Failed to write configuration: %s", e)
        return str(e)


def get_bool_option(key: str, default: bool, path: str = None) -> bool:
    """Read a `key = true;`/`key = false;` line (roudix.gaming.apps.*.enable...).
    `path` lets callers target a config file other than the system
    CONFIG_FILE — e.g. HOME_CONFIG_FILE for Home Manager options."""
    path = path or CONFIG_FILE
    try:
        with open(path) as f:
            for line in f:
                if line.lstrip().startswith("#"):
                    continue  # commented-out example (local.nix.example), not a value
                if key in line:
                    m = re.search(re.escape(key) + r"\s*=\s*(true|false)", line)
                    if m:
                        return m.group(1) == "true"
    except Exception:
        pass
    return default


def set_bool_option(key: str, value: bool, path: str = None):
    """Write a `key = true;`/`key = false;` line. `path` lets callers target
    a config file other than the system CONFIG_FILE (see get_bool_option)."""
    path = path or CONFIG_FILE
    try:
        with open(path) as f:
            content = f.read()
        val = "true" if value else "false"
        # Anchored to an active line: a commented-out `# key = true;` example
        # must not be "updated" in place (it would stay commented, so the
        # change would silently do nothing) — in that case the else branch
        # adds a real line and leaves the example alone.
        pattern = re.compile(r"^([ \t]*)" + re.escape(key) + r"\s*=\s*(true|false)", re.MULTILINE)
        if pattern.search(content):
            new = pattern.sub(lambda m: f"{m.group(1)}{key} = {val}", content)
        else:
            new = _insert_before_closing_brace(content, f"{key} = {val};")
        write_text_atomic(path, new)
        log.info("Configuration updated: %s set to %s.", key, val)
        return True
    except Exception as e:
        log.error("Failed to write configuration: %s", e)
        return str(e)


def get_list_option(key: str, default: list) -> list:
    """Read a `key = [ "a" "b" ];` line (roudix.browsers...)."""
    try:
        with open(CONFIG_FILE) as f:
            content = f.read()
        m = re.search(re.escape(key) + r"\s*=\s*\[([^\]]*)\]", content)
        if m:
            return re.findall(r'"([^"]*)"', m.group(1))
    except Exception:
        pass
    return default


def set_list_option(key: str, values: list):
    try:
        with open(CONFIG_FILE) as f:
            content = f.read()
        rendered = "[ " + " ".join(f'"{v}"' for v in values) + " ]" if values else "[ ]"
        pattern = re.escape(key) + r"\s*=\s*\[[^\]]*\]"
        if re.search(pattern, content):
            new = re.sub(pattern, f"{key} = {rendered}", content)
        else:
            new = _insert_before_closing_brace(content, f"{key} = {rendered};")
        write_text_atomic(CONFIG_FILE, new)
        log.info("Configuration updated: %s set to %s.", key, rendered)
        return True
    except Exception as e:
        log.error("Failed to write configuration: %s", e)
        return str(e)


def _diff_bool_items(items: list, states: dict) -> dict:
    """Compare each item's current Nix value to its widget state; return
    {id: (key, new_val, name, file)} for the ones that changed. Shared by
    every checklist group (gaming apps, gaming extras, system toggles).
    Each item carries its own Nix default under "default", and may carry
    an explicit target config file under "file" (defaults to CONFIG_FILE —
    see HOME_CONFIG_FILE for Home Manager-only options like fastfetch)."""
    changes = {}
    for item in items:
        file = item.get("file", CONFIG_FILE)
        cur_val = get_bool_option(item["key"], item.get("default", False), path=file)
        new_val = states[item["id"]]
        if new_val != cur_val:
            changes[item["id"]] = (item["key"], new_val, item["name"], file)
    return changes


def set_de(de_id):
    try:
        with open(CONFIG_FILE) as f:
            content = f.read()
        # Only a real (uncommented) line counts. A local.nix without one (the
        # host's configuration.nix gives the default, e.g. nixie) gets it added.
        new, found = re.subn(
            r'^([ \t]*roudix\.desktop\.type[ \t]*=[ \t]*)"[^"]*"',
            lambda m: f'{m.group(1)}"{de_id}"',
            content,
            flags=re.M,
        )
        if not found:
            head, brace, tail = content.rpartition("}")
            if not brace:
                raise ValueError(f"no closing brace in {CONFIG_FILE}")
            new = f'{head.rstrip()}\n  roudix.desktop.type = "{de_id}";\n{brace}{tail}'
        write_text_atomic(CONFIG_FILE, new)
        log.info("Configuration updated: desktop type set to '%s'.", de_id)
        return True
    except Exception as e:
        log.error("Failed to write configuration: %s", e)
        return str(e)


def set_shell(shell_id):
    """Write roudix.desktop.shell to config, adding the line if absent."""
    try:
        with open(CONFIG_FILE) as f:
            content = f.read()

        if re.search(r'roudix\.desktop\.shell\s*=\s*"[^"]*"', content):
            new = re.sub(
                r'roudix\.desktop\.shell\s*=\s*"[^"]*"',
                f'roudix.desktop.shell = "{shell_id}"',
                content,
            )
        else:
            # Insert after roudix.desktop.type line if present
            de_line = re.search(r'(roudix\.desktop\.type\s*=\s*"[^"]*";)', content)
            if de_line:
                new = content[:de_line.end()] + f'\n  roudix.desktop.shell = "{shell_id}";' + content[de_line.end():]
            else:
                new = content.rstrip()
                if new.endswith("}"):
                    new = new[:-1] + f'  roudix.desktop.shell = "{shell_id}";\n}}'
                else:
                    new = content + f'\n  roudix.desktop.shell = "{shell_id}";\n'

        write_text_atomic(CONFIG_FILE, new)
        log.info("Configuration updated: desktop shell set to '%s'.", shell_id)
        return True
    except Exception as e:
        log.error("Failed to write configuration: %s", e)
        return str(e)


# id (as used in EDITORS/TERMINALS/FILE_MANAGERS/etc.) -> icon-theme name(s)
# for that app: the `Icon=` value of its .desktop file, plus the aliases
# the common themes use (Papirus, Tela, Qogir, Colloid, WhiteSur, Roudix...).
# A str or a list; the first name the theme has wins.
#
# Lookup order in load_icon(): 1) the icon theme *actually active* on this
# session (read live via Gtk.IconTheme, whichever one roudix.iconTheme
# selected), 2) roudix-icon-theme, 3) roudix-switcher's own bundled SVG in
# icons/. So the switcher follows the user's theme, and only falls back to
# its own art for what neither theme ships (niri, Umbriel, Noctalia, ...).
#
# Deliberately left out, so they always show the bundled art:
#   - desktops (niri, hyprland, gnome, kde, cinnamon, cosmic, mangowc,
#     umbriel) and base systems (fedora, bazzite, opensuse): Roudix's own
#     artwork on purpose, whatever the icon theme;
#   - "nautilus" and "vencord": custom artwork on purpose (see below);
#   - apps no theme ships (noctalia, caelestia, dms, luciole, sonora,
#     openlinkhub).
# Safe to extend: a name that doesn't exist in a theme just falls through.
APP_ICON_THEME_NAMES = {
    # Editors
    "vscode":     ["code", "visual-studio-code", "com.visualstudio.code"],
    "neovim":     ["nvim", "neovim"],
    "zed":        ["zed", "dev.zed.Zed"],
    # Terminals
    "ghostty":    ["com.mitchellh.ghostty", "ghostty"],
    "kitty":      ["kitty", "net.kovidgoyal.kitty"],
    "alacritty":  ["Alacritty", "alacritty", "org.alacritty.Alacritty"],
    "foot":       ["foot", "org.codeberg.dnkl.foot"],
    "wezterm":    ["org.wezfurlong.wezterm", "wezterm"],
    "ptyxis":     ["org.gnome.Ptyxis", "ptyxis"],
    "konsole":    ["org.kde.konsole", "konsole"],
    "velocitty":  ["org.x.velocitty", "velocitty"],
    # Login shells
    "fish":       ["fish", "org.fishshell.fish"],
    "bash":       "bash",
    # File managers
    # "nautilus" deliberately excluded: custom bundled icon on purpose,
    # always shown regardless of the active theme's own Nautilus icon.
    "dolphin":    ["org.kde.dolphin", "dolphin"],
    "nemo":       "nemo",
    "thunar":     ["org.xfce.thunar", "thunar"],
    "pcmanfm-qt": "pcmanfm-qt",
    # Matrix / chat
    "element":    ["im.riot.Riot", "element", "io.element.Element"],
    "cinny":      ["cinny", "in.cinny.Cinny"],
    # "vencord" deliberately excluded: custom bundled icon on purpose (kept
    # visually distinct from vanilla Discord), always shown regardless of
    # the active theme's own Discord icon.
    "vanilla":    ["discord", "com.discordapp.Discord"],
    "vesktop":    ["vesktop", "dev.vencord.Vesktop"],
    "telegram":   ["org.telegram.desktop", "telegram", "telegram-desktop"],
    "ayugram":    ["com.ayugram.desktop", "ayugram", "ayugram-desktop"],
    # Video players
    "vlc":        ["vlc", "org.videolan.VLC"],
    "clapper":    ["com.github.rafostar.Clapper", "clapper"],
    "mpv":        ["mpv", "io.mpv.Mpv"],
    "celluloid":  ["io.github.celluloid_player.Celluloid", "celluloid"],
    # Torrent clients
    "qbittorrent": ["qbittorrent", "org.qbittorrent.qBittorrent"],
    "fragments":   ["de.haeckerfelix.Fragments", "fragments"],
    "deluge":      "deluge",
    # Music players
    "spotify":    ["spotify", "spotify-client", "com.spotify.Client"],
    "ytmdesktop": ["youtube-music-desktop-app", "youtube-music", "ytmdesktop"],
    # Mail clients
    "thunderbird": ["thunderbird", "org.mozilla.Thunderbird"],
    "betterbird":  ["eu.betterbird.Betterbird", "betterbird"],
    "geary":       ["org.gnome.Geary", "geary"],
    # Password managers (generic "password" icon when the theme lacks them)
    "bitwarden":   ["bitwarden", "com.bitwarden.desktop"],
    "keepassxc":   ["keepassxc", "org.keepassxc.KeePassXC"],
    "protonpass":  ["proton-pass", "me.proton.Pass"],
    # Office
    "libreoffice": ["libreoffice-startcenter", "libreoffice-main", "libreoffice"],
    "onlyoffice":  ["onlyoffice-desktopeditors", "org.onlyoffice.desktopeditors", "onlyoffice"],
    # Peripherals
    "openrgb":     ["org.openrgb.OpenRGB", "openrgb"],
    # Video editors
    "kdenlive":    ["org.kde.kdenlive", "kdenlive"],
    "davinci-resolve":        ["davinci-resolve"],
    "davinci-resolve-studio": ["davinci-resolve-studio", "davinci-resolve"],
    "shotcut":     ["org.shotcut.Shotcut", "shotcut"],
    # Zen Browser channels
    "beta":        ["zen-browser", "zen", "app.zen_browser.zen"],
    "twilight":    "zen-twilight",
}


_ROUDIX_THEME_UNSET = object()
_roudix_icon_theme_cache = _ROUDIX_THEME_UNSET


def _roudix_icon_theme():
    """roudix-icon-theme as a standalone Gtk.IconTheme, independent of the
    theme the session uses: second stop of load_icon(), after the active
    theme and before the bundled art. Found through
    ROUDIX_ICON_THEME_PREVIEW_PATH (set by default.nix); None when it isn't
    there (e.g. running the script outside the Nix build)."""
    global _roudix_icon_theme_cache
    if _roudix_icon_theme_cache is _ROUDIX_THEME_UNSET:
        theme = None
        dirs = [
            d for d in os.environ.get("ROUDIX_ICON_THEME_PREVIEW_PATH", "").split(":")
            if d and os.path.isdir(os.path.join(d, "Roudix"))
        ]
        if dirs:
            theme = Gtk.IconTheme()
            theme.set_search_path(dirs)
            theme.set_theme_name("Roudix")
        _roudix_icon_theme_cache = theme
    return _roudix_icon_theme_cache


def load_icon(icon_filename, dark, icon_theme_name=None):
    """Load icon from dark/ or light/ subfolder, fallback to theme icon.

    icon_theme_name (a name or a list of names, see APP_ICON_THEME_NAMES),
    when given, is tried FIRST against whatever GTK icon
    theme is actually active on this session — if that theme (Papirus,
    Tela, ...) really ships this app's icon, that's what gets shown, so the
    switcher's own icons track the user's chosen theme instead of staying
    fixed art forever. Falls through to icon_filename (bundled art) the
    moment neither the active theme nor roudix-icon-theme (tried
    second) has it, silently and safely — this is
    exactly the fallback that avoids ever needing to hand-copy a theme's
    icon file into roudix-switcher for apps that DO exist in the theme
    (Brave, VLC, Dolphin, ...); only apps genuinely missing from every
    mainstream theme (Zen Twilight, AyuGram, Helium, ...) still need real,
    hand-drawn art of their own.

    If icon_filename isn't a bundled SVG (no .svg extension) and no theme
    icon matched, it's treated as a literal GTK icon-theme name instead —
    used for entries built at runtime with no dedicated artwork shipped in
    icons/, e.g. icon themes found by scan_icon_themes()."""
    if icon_theme_name:
        names = [icon_theme_name] if isinstance(icon_theme_name, str) else list(icon_theme_name)
        display = Gdk.Display.get_default()
        if display is not None:
            gtk_icon_theme = Gtk.IconTheme.get_for_display(display)
            for name in names:
                if gtk_icon_theme.has_icon(name):
                    img = Gtk.Image.new_from_icon_name(name)
                    img.set_pixel_size(32)
                    img._roudix_themed = True   # see SelectorGroup.update_icons()
                    return img
        roudix_theme = _roudix_icon_theme()
        if roudix_theme is not None:
            for name in names:
                if roudix_theme.has_icon(name):
                    paintable = roudix_theme.lookup_icon(
                        name, None, 32, 2, Gtk.TextDirection.NONE,
                        Gtk.IconLookupFlags.FORCE_REGULAR)
                    img = Gtk.Image.new_from_paintable(paintable)
                    img.set_pixel_size(32)
                    img._roudix_themed = True
                    return img
    if os.path.isabs(icon_filename) and os.path.isfile(icon_filename):
        img = Gtk.Image.new_from_file(icon_filename)
        img.set_pixel_size(32)
        return img
    if not icon_filename.endswith(".svg"):
        img = Gtk.Image.new_from_icon_name(icon_filename)
        img.set_pixel_size(32)
        return img
    theme = "dark" if dark else "light"
    path = os.path.join(ICONS_DIR, theme, icon_filename)
    if os.path.exists(path):
        img = Gtk.Image.new_from_file(path)
    else:
        fallback = os.path.join(ICONS_DIR, icon_filename)
        if os.path.exists(fallback):
            img = Gtk.Image.new_from_file(fallback)
        else:
            # Use a generic terminal icon for shells when no dedicated icon exists
            img = Gtk.Image.new_from_icon_name("utilities-terminal-symbolic")
    img.set_pixel_size(32)
    return img


# roudix.iconTheme id -> the on-disk variant folder name we look for
# (case-insensitive prefix match, see _find_theme_variant_dir) under each
# nixpkgs preview package's share/icons/. Kept loose on purpose — exact
# capitalization/suffixing varies by package and isn't worth hardcoding
# precisely when a prefix match finds it just as well.
ICON_THEME_PREVIEW_FOLDERS = {
    "roudix":       "roudix",
    "roudix-light": "roudix-light",
    "papirus":  "papirus-dark",
    "tela":     "tela-dark",
    "qogir":    "qogir-dark",
    "whitesur": "whitesur-dark",
    "colloid":  "colloid-dark",
}

# Fixed fallback guesses, tried only if a theme's own index.theme couldn't
# be read at all (rare/malformed theme) — most themes are now handled by
# reading their real Directories= instead, see _theme_preview_icon below.
_FOLDER_ICON_CANDIDATES = (
    "scalable/places/folder.svg",
    "scalable/places/folder-symbolic.svg",
    "48/places/folder.svg",
    "48x48/places/folder.svg",
    "32/places/folder.svg",
    "48/places/folder.png",
    # KDE's Breeze (and some other Qt-oriented themes) reverse the usual
    # <size>/<context> layout to <context>/<size>.
    "places/48/folder.svg",
    "places/48x48/folder.svg",
    "places/32/folder.svg",
    "places/scalable/folder.svg",
)


def _find_theme_variant_dir(icons_root, name_prefix):
    """A theme's on-disk folder name isn't always the exact capitalization
    we'd guess (Qogir-dark vs Qogir-Dark vs Qogir-dark-1.0, ...) — list
    icons_root and prefix-match case-insensitively instead of assuming.
    Prefers a name containing 'dark', then the shortest match (closest to
    the base theme name, least likely to be an odd extra variant)."""
    try:
        entries = os.listdir(icons_root)
    except OSError:
        return None
    matches = [e for e in entries if e.lower().startswith(name_prefix.lower())]
    if not matches:
        return None
    matches.sort(key=lambda e: (0 if "dark" in e.lower() else 1, len(e)))
    return matches[0]


def _theme_preview_icon(theme_dir):
    """The theme's own 'folder' icon — a live, always-accurate preview
    instead of hand-drawn placeholder art.

    Reads the theme's actual index.theme Directories= list rather than
    guessing a layout: most themes are <size>/<context> (e.g. Qogir,
    WhiteSur, Colloid, Papirus, Tela), but some — KDE's Breeze notably —
    are <context>/<size> instead. Reading the real list handles both
    without needing to know which convention a given theme follows.
    Falls back to _FOLDER_ICON_CANDIDATES only if index.theme itself can't
    be read. Returns None if no folder icon is found either way."""
    directories = []
    index_path = os.path.join(theme_dir, "index.theme")
    if os.path.isfile(index_path):
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            parser.read(index_path, encoding="utf-8")
            raw = parser.get("Icon Theme", "Directories", fallback="")
            directories = [d.strip() for d in raw.split(",") if d.strip()]
        except (OSError, configparser.Error, UnicodeDecodeError):
            directories = []

    def _rank(d):
        lower = d.lower()
        is_places = "places" in lower
        is_scalable = "scalable" in lower
        digits = "".join(ch for ch in d if ch.isdigit())
        size = int(digits) if digits else (256 if is_scalable else 0)
        # Places dirs first, scalable before fixed sizes, largest fixed
        # size before smaller ones (crisper preview).
        return (not is_places, not is_scalable, -size)

    for d in sorted(directories, key=_rank):
        for ext in ("svg", "png"):
            path = os.path.join(theme_dir, d, f"folder.{ext}")
            if os.path.isfile(path):
                return path

    for rel in _FOLDER_ICON_CANDIDATES:
        path = os.path.join(theme_dir, rel)
        if os.path.isfile(path):
            return path
    return None


def curated_icon_theme_preview(theme_id):
    """Real preview for one of Roudix's curated ids (ICON_THEME_PREVIEW_FOLDERS),
    searched across ROUDIX_ICON_THEME_PREVIEW_PATH (set by default.nix from
    the actual nixpkgs icon-theme packages). None outside the Nix build —
    e.g. running this script directly for testing — where callers keep
    ICON_THEMES' bundled placeholder SVG instead."""
    prefix = ICON_THEME_PREVIEW_FOLDERS.get(theme_id)
    if not prefix:
        return None
    for root in os.environ.get("ROUDIX_ICON_THEME_PREVIEW_PATH", "").split(":"):
        if not root or not os.path.isdir(root):
            continue
        variant_dir = _find_theme_variant_dir(root, prefix)
        if not variant_dir:
            continue
        preview = _theme_preview_icon(os.path.join(root, variant_dir))
        if preview:
            return preview
    return None


def _icon_theme_search_dirs():
    """Where GTK/dconf-consuming apps actually look for icon themes:
    every icons/ dir on XDG_DATA_DIRS (covers the system profile and the
    home-manager per-user profile on NixOS) plus ~/.local/share/icons and
    ~/.icons — the latter isn't always on XDG_DATA_DIRS but GTK always
    checks it directly, and it's where tela-icon.nix drops its
    Noctalia-recolored variants."""
    dirs = []
    xdg_data_dirs = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
    for base in xdg_data_dirs.split(":"):
        if base:
            dirs.append(os.path.join(base, "icons"))
    xdg_data_home = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
    dirs.append(os.path.join(xdg_data_home, "icons"))
    dirs.append(os.path.expanduser("~/.icons"))
    return dirs


def scan_icon_themes():
    """Find icon themes installed beyond Roudix's curated set (ICON_THEMES)
    — a nixpkgs package the user added themselves in modules/home/local.nix,
    or a theme dropped by hand into ~/.icons.

    Safety: this only ever returns a plain theme *name* (the folder's own
    name) for display and, if picked, for roudix.iconTheme — never a Nix
    package reference. gtk-theme.nix treats any name outside its curated
    ids as a literal string with no package to install, so a scanned pick
    can't inject anything into local.nix or break a rebuild — an
    invalid/incomplete theme just falls back to hicolor icons at runtime,
    exactly like a typo in a manual mkForce override would.
    """
    found = {}
    for base in _icon_theme_search_dirs():
        if not os.path.isdir(base):
            continue
        try:
            entries = sorted(os.listdir(base))
        except OSError:
            continue
        for entry in entries:
            if entry in found or entry in KNOWN_ICON_THEME_IDS:
                continue
            if entry.lower() in ("hicolor", "default", "locolor"):
                continue
            # A raw " or newline in a folder name would break the Nix
            # string literal roudix-switcher writes — reject rather than
            # risk it, even though real icon themes never do this.
            if '"' in entry or "\n" in entry:
                continue
            index_path = os.path.join(base, entry, "index.theme")
            if not os.path.isfile(index_path):
                continue
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                parser.read(index_path, encoding="utf-8")
            except (OSError, configparser.Error, UnicodeDecodeError):
                continue
            if not parser.has_section("Icon Theme"):
                continue
            # No app-icon directories declared: it's a cursor theme or
            # similarly unusable as a GTK icon theme, not a real pick.
            if not parser.get("Icon Theme", "Directories", fallback="").strip():
                continue
            display_name = parser.get("Icon Theme", "Name", fallback=entry).strip() or entry
            theme_dir = os.path.join(base, entry)
            preview = _theme_preview_icon(theme_dir)
            found[entry] = {
                "id": entry,
                "name": display_name,
                "subtitle": base,
                "icon": preview or "preferences-desktop-theme-symbolic",
            }
    return sorted(found.values(), key=lambda t: t["name"].lower())


class _RowTitle:
    """Adapter: code that used a Gtk.Label next to a Gtk.Switch keeps calling
    set_label(); the text now lives in an Adw.ActionRow title."""
    def __init__(self, row):
        self._row = row

    def set_label(self, text):
        self._row.set_title(GLib.markup_escape_text(text))


class _GroupNote:
    """Adapter: a former dim Gtk.Label note, now the description of an
    Adw.PreferencesGroup (visibility follows the group's own)."""
    def __init__(self, group):
        self._group = group

    def set_label(self, text):
        self._group.set_description(GLib.markup_escape_text(text))

    def set_visible(self, visible):
        pass


def _switch_row(title, active=False, subtitle=None):
    """A one-row Adw.PreferencesGroup holding a titled Gtk.Switch.
    Returns (group, row, switch)."""
    group = Adw.PreferencesGroup()
    row = Adw.ActionRow(title=GLib.markup_escape_text(title))
    if subtitle:
        row.set_subtitle(GLib.markup_escape_text(subtitle))
    sw = Gtk.Switch(valign=Gtk.Align.CENTER)
    sw.set_active(active)
    row.add_suffix(sw)
    row.set_activatable_widget(sw)
    group.add(row)
    return group, row, sw


# ── ASCII logo thumbnails (fastfetch page) ───────────────────────────────────

def roudix_primary_color() -> str:
    """Primary colour fastfetch paints the ASCII logo with (dark palette)."""
    for pal in (os.path.expanduser("~/.config/roudix/palette.json"),
                os.path.join(NH_FLAKE, "assets", "palette", "Roudix.json")):
        try:
            with open(pal) as f:
                col = json.load(f)["dark"]["mPrimary"]
            if re.fullmatch(r"#[0-9a-fA-F]{6}", col):
                return col
        except Exception:
            continue
    return "#FF8C42"


def ascii_preview_markup(path: str, colors: dict = None):
    """Pango markup for a fastfetch ASCII logo file: `$N` switches to colour N
    (`$$` is a literal dollar), like fastfetch does. None if unreadable."""
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read().rstrip("\n")
    except OSError:
        return None
    palette = {"1": roudix_primary_color()}
    palette.update(colors or {})
    out, span_open = [], False
    for tok in re.split(r"(\$[0-9$])", text):
        if not tok:
            continue
        m = re.fullmatch(r"\$([0-9])", tok)
        if m:
            if span_open:
                out.append("</span>")
                span_open = False
            col = palette.get(m.group(1))
            if col:
                out.append(f'<span foreground="{col}">')
                span_open = True
            continue
        out.append(GLib.markup_escape_text("$" if tok == "$$" else tok))
    if span_open:
        out.append("</span>")
    return "".join(out)


_ascii_preview_css_loaded = False


def ascii_preview_widget(path: str, colors: dict = None):
    """Small monospace thumbnail of an ASCII logo on a terminal-dark card
    (the logo colours were made for a dark terminal)."""
    global _ascii_preview_css_loaded
    markup = ascii_preview_markup(path, colors)
    if markup is None:
        return None
    if not _ascii_preview_css_loaded:
        css = Gtk.CssProvider()
        css.load_from_data(
            b".roudix-ascii-preview { background-color: #1e1e2e; border-radius: 8px; padding: 6px 8px; }"
        )
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )
        _ascii_preview_css_loaded = True
    lbl = Gtk.Label()
    lbl.set_use_markup(True)
    lbl.set_markup(f'<span font_family="monospace" font_size="2560" line_height="1.0">{markup}</span>')
    lbl.set_xalign(0.0)
    lbl.set_selectable(False)
    lbl.add_css_class("roudix-ascii-preview")
    lbl.set_margin_top(6)
    lbl.set_margin_bottom(6)
    lbl.set_valign(Gtk.Align.CENTER)
    return lbl


# ── Reusable selector widget ──────────────────────────────────────────────────

class SelectorGroup(Gtk.Box):
    """
    A labelled ListBox of radio-like rows.
    items   — list of dicts with keys: id, name, subtitle, icon
    current — currently selected id
    dark    — whether the theme is dark (for icon loading)
    """

    def __init__(self, title: str, items: list, current: str, dark: bool):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        self.group = Adw.PreferencesGroup()
        if title:
            self.group.set_title(GLib.markup_escape_text(title))
        self.append(self.group)

        self.selected_id = current
        # Optional callback(item_id), called after the selection changed
        # (user click or programmatic reconciliation).
        self.on_selected = None
        self.icon_widgets: dict[str, tuple] = {}
        self.rows: dict[str, Gtk.CheckButton] = {}
        self._dark = dark
        self._row_widgets: dict[str, Adw.ActionRow] = {}

        for item in items:
            self._append_item(item)

    def _append_item(self, item: dict):
        row = Adw.ActionRow()
        row.set_title(item["name"])
        row.set_subtitle(item["subtitle"])

        # "icon" is optional: rows without one (Umbriel effects, profiles,
        # bootloader...) are plain text rows.
        if item.get("icon"):
            icon = load_icon(item["icon"], self._dark, APP_ICON_THEME_NAMES.get(item["id"]))
            self.icon_widgets[item["id"]] = (icon, item["icon"])
            row.add_prefix(icon)

        # "preview" (optional): a picture file name inside PLYMOUTH_PREVIEW_DIR
        # (or item["preview_dir"]), shown as a thumbnail (boot splash and
        # MangoHud level selectors).
        if item.get("preview"):
            ppath = os.path.join(item.get("preview_dir", PLYMOUTH_PREVIEW_DIR), item["preview"])
            if os.path.isfile(ppath):
                pic = Gtk.Picture.new_for_filename(ppath)
                # "preview_contain": logos are shown whole in a square, not
                # cropped to fill a 16:9 thumbnail like the wallpapers.
                contain = item.get("preview_contain", False)
                pic.set_size_request(72 if contain else 128, 72)
                pic.set_can_shrink(True)
                pic.set_content_fit(Gtk.ContentFit.CONTAIN if contain else Gtk.ContentFit.COVER)
                pic.set_margin_top(6)
                pic.set_margin_bottom(6)
                pic.set_valign(Gtk.Align.CENTER)
                row.add_prefix(pic)

        # "ascii_preview" (optional): a fastfetch ASCII logo file name inside
        # item["preview_dir"], drawn as a coloured text thumbnail.
        if item.get("ascii_preview"):
            apic = ascii_preview_widget(
                os.path.join(item.get("preview_dir", FASTFETCH_DIR), item["ascii_preview"]),
                item.get("ascii_colors"),
            )
            if apic is not None:
                row.add_prefix(apic)

        if item.get("disabled"):
            row.set_sensitive(False)
        else:
            check = Gtk.CheckButton()
            check.add_css_class("selection-mode")   # round, GNOME-Settings style
            check.set_valign(Gtk.Align.CENTER)
            if item["id"] == self.selected_id:
                check.set_active(True)
            check.connect("toggled", self._on_toggled, item["id"])
            # The whole row is the click target (the check is only the
            # indicator); clicking the active row never un-selects it.
            check.set_can_target(False)
            check.set_can_focus(False)
            row.add_suffix(check)
            row.set_activatable(True)
            row.connect("activated", lambda _r, c=check: c.get_active() or c.set_active(True))
            self.rows[item["id"]] = check

        self._row_widgets[item["id"]] = row
        self.group.add(row)

    def add_item(self, item: dict):
        """Append a new item row (e.g. caelestia) if not already present."""
        if item["id"] not in self._row_widgets:
            self._append_item(item)

    def remove_item(self, item_id: str):
        """Remove a row by id. If it was selected, fall back to the first row."""
        row = self._row_widgets.pop(item_id, None)
        if row is None:
            return
        self.group.remove(row)
        self.icon_widgets.pop(item_id, None)
        self.rows.pop(item_id, None)
        # If the removed item was selected, select the first available
        if self.selected_id == item_id:
            first = next(iter(self.rows), None)
            if first:
                self.rows[first].set_active(True)
                self.selected_id = first

    def sync_items(self, items: list):
        """Reconcile displayed rows with the given item list (add missing, remove extras)."""
        wanted_ids = [item["id"] for item in items]

        # Remove rows that should no longer appear
        for existing_id in list(self._row_widgets.keys()):
            if existing_id not in wanted_ids:
                self.remove_item(existing_id)

        # Add missing rows
        for item in items:
            if item["id"] not in self._row_widgets:
                self.add_item(item)

        # Safety net: if the current selection is no longer valid
        if self.selected_id not in wanted_ids and wanted_ids:
            first = wanted_ids[0]
            if first in self.rows:
                self.rows[first].set_active(True)
                self.selected_id = first

    def _on_toggled(self, check, item_id):
        if check.get_active():
            self.selected_id = item_id
            for key, other in self.rows.items():
                if key != item_id:
                    other.handler_block_by_func(self._on_toggled)
                    other.set_active(False)
                    other.handler_unblock_by_func(self._on_toggled)
            if self.on_selected is not None:
                self.on_selected(item_id)

    def update_icons(self, dark: bool):
        self._dark = dark
        theme = "dark" if dark else "light"
        for env_id, (img_widget, icon_filename) in self.icon_widgets.items():
            if getattr(img_widget, "_roudix_themed", False):
                continue   # comes from an icon theme: no dark/light variant to swap
            path = os.path.join(ICONS_DIR, theme, icon_filename)
            if os.path.exists(path):
                img_widget.set_from_file(path)
            else:
                fallback = os.path.join(ICONS_DIR, icon_filename)
                if os.path.exists(fallback):
                    img_widget.set_from_file(fallback)


class ToggleListGroup(Gtk.Box):
    """List of independent on/off switches (not mutually exclusive) — used
    for the gaming apps checklist. Unlike SelectorGroup, any number of items
    can be active at once."""

    def __init__(self, title: str, items: list, current: dict):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)

        group = Adw.PreferencesGroup()
        if title:
            group.set_title(GLib.markup_escape_text(title))
        self.append(group)
        self.group = group

        self.switches: dict[str, Gtk.Switch] = {}

        for item in items:
            row = Adw.ActionRow()
            row.set_title(item["name"])
            if item.get("subtitle"):
                row.set_subtitle(item["subtitle"])
            sw = Gtk.Switch()
            sw.set_valign(Gtk.Align.CENTER)
            sw.set_active(current.get(item["id"], True))
            row.add_suffix(sw)
            row.set_activatable_widget(sw)
            self.switches[item["id"]] = sw
            group.add(row)

    def get_states(self) -> dict:
        return {item_id: sw.get_active() for item_id, sw in self.switches.items()}

    def set_states(self, states: dict):
        """Refresh every switch from a fresh {id: bool} dict — used when the
        underlying Nix list changes source (e.g. Zen mods vs zen.sine.mods
        depending on the Sine toggle)."""
        for item_id, sw in self.switches.items():
            sw.set_active(states.get(item_id, False))


# ── Noctalia: screen of the template's widgets (roudix.noctalia.output) ──────
_NC_OUTPUT_BLOCK = r"(?m)^[ \t]*roudix\.noctalia\.output\s*=\s*\{([^}]*)\}\s*;[ \t]*\n?"
_NC_OUTPUT_LINE = r"(?m)^[ \t]*roudix\.noctalia\.output\.(name|width|height)\s*=\s*([^;\n]*);[^\n]*\n?"


def get_noctalia_output() -> str:
    """"auto", or "NAME WIDTHxHEIGHT" ("NAME" alone if no size is set)."""
    try:
        with open(HOME_CONFIG_FILE) as f:
            content = f.read()
    except OSError:
        return "auto"
    values = dict(re.findall(_NC_OUTPUT_LINE, content))
    block = re.search(_NC_OUTPUT_BLOCK, content)
    if block:
        values.update(re.findall(r"(name|width|height)\s*=\s*([^;]*);", block.group(1)))
    name = values.get("name", "null").strip().strip('"')
    if name in ("", "null"):
        return "auto"
    w, h = values.get("width", "").strip(), values.get("height", "").strip()
    return f"{name} {w}x{h}" if w.isdigit() and h.isdigit() else name


def set_noctalia_output(value: str):
    """Replace every active form of roudix.noctalia.output by the choice;
    "auto" just removes it."""
    try:
        with open(HOME_CONFIG_FILE) as f:
            content = f.read()
        content = re.sub(_NC_OUTPUT_LINE, "", re.sub(_NC_OUTPUT_BLOCK, "", content))
        if value != "auto":
            name, _, size = value.partition(" ")
            fields = f'name = "{name}";'
            if size:
                w, h = size.split("x")
                fields += f" width = {w}; height = {h};"
            content = _insert_before_closing_brace(content, f"roudix.noctalia.output = {{ {fields} }};")
        write_text_atomic(HOME_CONFIG_FILE, content)
        log.info("Configuration updated: roudix.noctalia.output set to %s.", value)
        return True
    except Exception as e:
        log.error("Failed to write configuration: %s", e)
        return str(e)


def noctalia_screen_items(current: str) -> list:
    """Automatic, then the screens plugged in right now. The compositor gives
    logical sizes (scale and rotation applied), which is what Noctalia uses."""
    items = [{"id": "auto", "name": tr("Automatic"),
              "subtitle": tr("Read from your compositor config, *-custom.nix files included")}]
    try:
        monitors = Gdk.Display.get_default().get_monitors()
        for i in range(monitors.get_n_items()):
            mon = monitors.get_item(i)
            name, geo = mon.get_connector(), mon.get_geometry()
            if name:
                items.append({"id": f"{name} {geo.width}x{geo.height}", "name": name,
                              "subtitle": f"{geo.width}×{geo.height}"})
    except Exception as e:
        log.warning("Could not list screens: %s", e)
    if current not in {i["id"] for i in items}:
        items.append({"id": current, "name": current.partition(" ")[0],
                      "subtitle": tr("Set in your config, not detected right now")})
    return items


def noctalia_template_uses_screen(template: str) -> bool:
    """True if a file of the template takes `output` (it places widgets)."""
    folder = os.path.join(NOCTALIA_USER_TEMPLATES_DIR, template)
    if not os.path.isdir(folder):
        folder = os.path.join(NOCTALIA_TEMPLATES_DIR, template)
    try:
        for n in os.listdir(folder):
            if n.endswith(".nix"):
                with open(os.path.join(folder, n)) as f:
                    if re.search(r"(?m)^\{[^}\n]*\boutput\b[^}\n]*\}\s*:", f.read()):
                        return True
    except OSError:
        pass
    return False


# roudix.noctalia.guiOwned: theme and wallpaper are always kept, these are the
# other settings.toml sections worth keeping across a template change.
NOCTALIA_GUI_OWNED_DEFAULT = ["theme", "wallpaper"]
NOCTALIA_KEEP = [
    {"id": "location", "name": tr("Location"),        "subtitle": tr("Your city, used by the weather and night light")},
    {"id": "idle",     "name": tr("Idle behaviour"),  "subtitle": tr("Lock, screen off and suspend delays")},
    {"id": "dock",     "name": tr("Dock"),            "subtitle": tr("Dock settings and pinned apps")},
]

NOCTALIA_TOGGLES = [
    {"id": "syncRadius", "name": tr("Windows follow the bar's corners"),
     "subtitle": tr("Same corner radius for windows and bar"),
     "key": "roudix.noctalia.syncWindowRadius", "default": True, "file": HOME_CONFIG_FILE},
    {"id": "branding", "name": tr("Roudix theme and wallpaper"),
     "subtitle": tr("Starting look only: what you pick in Noctalia's Settings always wins"),
     "key": "roudix.noctalia.brandingDefaults", "default": True, "file": HOME_CONFIG_FILE},
]


NOCTALIA_FEATURES = [
    ("dock",              tr("Dock")),
    ("desktopWidgets",    tr("Desktop widgets")),
    ("lockscreenWidgets", tr("Lock screen widgets")),
    ("screenCorners",     tr("Rounded screen corners")),
]
NOCTALIA_MONITORS = [
    {"id": "cpu",      "name": tr("CPU usage")},
    {"id": "cpu_temp", "name": tr("CPU temperature")},
    {"id": "ram",      "name": tr("Memory")},
    {"id": "gpu",      "name": tr("GPU usage")},
    {"id": "gpu_temp", "name": tr("GPU temperature")},
]


def _noctalia_feature_line(name: str) -> str:
    return r"(?m)^[ \t]*roudix\.noctalia\.features\." + name + r"\s*=\s*(true|false|null)\s*;[^\n]*\n?"


def get_noctalia_feature(name: str) -> str:
    """"template" (not set), "true" or "false"."""
    try:
        with open(HOME_CONFIG_FILE) as f:
            m = re.search(_noctalia_feature_line(name), f.read())
    except OSError:
        return "template"
    return m.group(1) if m and m.group(1) != "null" else "template"


def set_noctalia_feature(name: str, value: str):
    try:
        with open(HOME_CONFIG_FILE) as f:
            content = re.sub(_noctalia_feature_line(name), "", f.read())
        if value != "template":
            content = _insert_before_closing_brace(content, f"roudix.noctalia.features.{name} = {value};")
        write_text_atomic(HOME_CONFIG_FILE, content)
        log.info("Configuration updated: roudix.noctalia.features.%s set to %s.", name, value)
        return True
    except Exception as e:
        log.error("Failed to write configuration: %s", e)
        return str(e)


NOCTALIA_RADIUS_LINE = r"(?m)^[ \t]*roudix\.noctalia\.cornerRadius\s*=\s*(\d+|null)\s*;[^\n]*\n?"
NOCTALIA_RADII = ["template", "0", "4", "8", "12", "16", "20"]


def get_noctalia_radius() -> str:
    try:
        with open(HOME_CONFIG_FILE) as f:
            m = re.search(NOCTALIA_RADIUS_LINE, f.read())
    except OSError:
        return "template"
    return m.group(1) if m and m.group(1) != "null" else "template"


def set_noctalia_radius(value: str):
    try:
        with open(HOME_CONFIG_FILE) as f:
            content = re.sub(NOCTALIA_RADIUS_LINE, "", f.read())
        if value != "template":
            content = _insert_before_closing_brace(content, f"roudix.noctalia.cornerRadius = {value};")
        write_text_atomic(HOME_CONFIG_FILE, content)
        log.info("Configuration updated: roudix.noctalia.cornerRadius set to %s.", value)
        return True
    except Exception as e:
        log.error("Failed to write configuration: %s", e)
        return str(e)


class RadiusRow(Adw.ComboRow):
    def __init__(self, current: str):
        super().__init__(title=tr("Corner radius"))
        # a value written by hand stays selectable
        self.ids = NOCTALIA_RADII + ([current] if current not in NOCTALIA_RADII else [])
        names = {"template": tr("As the template"), "0": tr("Square")}
        self.set_model(Gtk.StringList.new([names.get(i, f"{i} px") for i in self.ids]))
        self.set_selected(self.ids.index(current))

    @property
    def selected_id(self) -> str:
        return self.ids[self.get_selected()]


class ChoiceRow(Adw.ComboRow):
    """Template / On / Off, with the .selected_id the apply loop expects."""
    IDS = ["template", "true", "false"]

    def __init__(self, title: str, current: str):
        super().__init__(title=title)
        self.set_model(Gtk.StringList.new([tr("As the template"), tr("On"), tr("Off")]))
        self.set_selected(self.IDS.index(current))

    @property
    def selected_id(self) -> str:
        return self.IDS[self.get_selected()]


# ── Main window ───────────────────────────────────────────────────────────────

class RoudixSwitcherWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app)
        self._rebuilding = False        # a `nh os ...` run is in progress
        self._rebuild_ok = False
        self._rebuild_mode = "boot"
        self._close_confirmed = False   # close guard already answered
        self.set_title(tr("Roudix — Customizer"))
        self.set_default_size(980, 720)
        self.set_size_request(360, 400)
        self.set_resizable(True)

        # Force an opaque background on the content area: on some
        # compositors (Hyprland/niri blur-behind, etc.), a semantic CSS
        # class like "view" isn't always enough to stop the desktop's blur
        # from showing through behind a short page (few options = a large
        # "empty" area under the content). So we force an explicit
        # background-color via a dedicated provider, using the window's
        # real background color (@window_bg_color) to stay consistent in
        # both light and dark mode.
        css_provider = Gtk.CssProvider()
        css_provider.load_from_data(
            b".roudix-content-bg { background-color: @window_bg_color; }"
            b".roudix-flash { background-color: alpha(@accent_bg_color, 0.28); }"
        )
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            css_provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

        current_de    = get_current_de()
        current_shell = get_current_shell()
        log.info("Current desktop environment: %s", current_de)
        log.info("Current shell: %s", current_shell)

        # ── Style manager ─────────────────────────────────────────────────
        self.style_manager = Adw.StyleManager.get_default()
        self.style_manager.connect("notify::dark", self.on_theme_changed)
        dark = self.style_manager.get_dark()

        # ── Main layout: navigation split view (GNOME Settings-like) ──────
        # Sidebar of categories on the left, the selected page on the right;
        # it collapses to a single column (with a back button) on narrow
        # windows.
        self.split_view = Adw.NavigationSplitView()
        self.split_view.set_min_sidebar_width(220)
        self.split_view.set_max_sidebar_width(280)
        self.split_view.set_sidebar_width_fraction(0.27)
        self.set_content(self.split_view)

        breakpoint_ = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 640sp"))
        breakpoint_.add_setter(self.split_view, "collapsed", True)
        self.add_breakpoint(breakpoint_)

        # Content side: header bar (page title + Apply) / page / status bar.
        content_toolbar = Adw.ToolbarView()
        self._content_toolbar = content_toolbar
        self._content_header = Adw.HeaderBar()
        self.content_title = Adw.WindowTitle(title="", subtitle="")
        self._content_header.set_title_widget(self.content_title)
        content_toolbar.add_top_bar(self._content_header)
        # Toasts (short, non-blocking feedback) live on top of the page.
        self.toast_overlay = Adw.ToastOverlay()
        self.toast_overlay.set_child(content_toolbar)
        self._content_page = Adw.NavigationPage.new(self.toast_overlay, "")
        self.split_view.set_content(self._content_page)

        # Intro text (shown at the top of the Desktop page).
        desc = Gtk.Label()
        desc.set_markup(
            tr("<b>Customize your Roudix</b>\n"
                "<span size='small'>Pick your desktop, shell and tweaks below.\n"
                "The system will rebuild after your selection — this may take a few minutes.</span>")
        )
        desc.set_justify(Gtk.Justification.LEFT)
        desc.set_xalign(0)
        desc.set_halign(Gtk.Align.START)
        desc.set_wrap(True)
        desc._intro = True
        self._intro_label = desc

        # ── Sidebar: categories ────────────────────────────────────────────
        sidebar_toolbar = Adw.ToolbarView()
        sidebar_header = Adw.HeaderBar()
        sidebar_header.set_title_widget(Adw.WindowTitle(title=tr("Roudix — Customizer"), subtitle=""))
        sidebar_toolbar.add_top_bar(sidebar_header)

        # Search across every option of every page (Ctrl+F).
        self._search_toggle = Gtk.ToggleButton(icon_name="system-search-symbolic")
        self._search_toggle.set_tooltip_text(tr("Search options (Ctrl+F)"))
        sidebar_header.pack_end(self._search_toggle)
        self._search_entry = Gtk.SearchEntry()
        self._search_entry.set_placeholder_text(tr("Search options…"))
        self._search_entry.set_hexpand(True)
        self._search_bar = Gtk.SearchBar()
        self._search_bar.set_child(self._search_entry)
        self._search_bar.connect_entry(self._search_entry)
        self._search_toggle.bind_property(
            "active", self._search_bar, "search-mode-enabled",
            GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE,
        )
        sidebar_toolbar.add_top_bar(self._search_bar)

        self.category_list = Gtk.ListBox()
        self.category_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.category_list.add_css_class("navigation-sidebar")

        # (id, label, [icon candidates]) — first icon the active theme has wins.
        CATEGORIES = [
            ("desktop",     tr("Desktop"),          ["video-display-symbolic", "computer-symbolic"]),
            ("noctalia",    "Noctalia",             ["preferences-desktop-theme-symbolic", "applications-system-symbolic"]),
            ("gaming",      "Gaming",               ["input-gaming-symbolic", "applications-games-symbolic"]),
            ("content_creation", tr("Content Creation"), ["camera-video-symbolic", "applications-multimedia-symbolic"]),
            ("editor",      tr("Editor"),           ["text-editor-symbolic", "accessories-text-editor-symbolic"]),
            ("terminal",    "Terminal",             ["utilities-terminal-symbolic"]),
            ("fastfetch",   "Fastfetch",            ["computer-symbolic", "image-x-generic-symbolic"]),
            ("browser",     tr("Browser"),          ["web-browser-symbolic", "network-workgroup-symbolic"]),
            ("login_shell", tr("Login Shell"),      ["system-run-symbolic", "utilities-terminal-symbolic"]),
            ("filemanager", tr("File Manager"),     ["folder-symbolic", "system-file-manager-symbolic"]),
            ("default_apps", tr("Default Apps"),    ["preferences-desktop-default-applications-symbolic", "emblem-default-symbolic", "starred-symbolic"]),
            ("chat",        tr("Chat Client"),      ["chat-bubble-text-symbolic", "mail-message-new-symbolic"]),
            ("apps",        tr("Apps"),             ["view-app-grid-symbolic", "view-grid-symbolic", "applications-system-symbolic"]),
            ("drivers",     tr("Drivers"),          ["video-card-symbolic", "drive-harddisk-symbolic"]),
            ("system",      tr("System"),           ["emblem-system-symbolic", "preferences-system-symbolic"]),
            ("integration", tr("Integration"),      ["application-x-addon-symbolic", "puzzle-piece-symbolic", "preferences-other-symbolic"]),
            ("icon_theme",  tr("Icon Theme"),       ["preferences-desktop-theme-symbolic", "image-x-generic-symbolic"]),
        ]
        _icon_theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())

        def _first_icon(cands):
            for c in cands:
                if _icon_theme.has_icon(c):
                    return c
            return "applications-system-symbolic"

        self._category_rows = {}
        for cat_id, cat_name, cat_icons in CATEGORIES:
            row = Gtk.ListBoxRow()
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            row_box.set_margin_top(6)
            row_box.set_margin_bottom(6)
            row_box.set_margin_start(4)
            row_box.set_margin_end(4)
            row_box.append(Gtk.Image.new_from_icon_name(_first_icon(cat_icons)))
            row_label = Gtk.Label(label=cat_name, halign=Gtk.Align.START)
            row_label.set_ellipsize(Pango.EllipsizeMode.END)
            row_box.append(row_label)
            row.set_child(row_box)
            row.category_id = cat_id
            row.category_name = cat_name
            self._category_rows[cat_id] = row
            self.category_list.append(row)

        sidebar_scroll = Gtk.ScrolledWindow()
        sidebar_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sidebar_scroll.set_vexpand(True)
        sidebar_scroll.set_child(self.category_list)
        self._sidebar_stack = Gtk.Stack()
        self._sidebar_stack.add_named(sidebar_scroll, "categories")
        self._build_search_results()
        sidebar_toolbar.set_content(self._sidebar_stack)

        # Only "Gaming" has a real notion of "N/M enabled" (packages that
        # get installed or not) — the other categories are exclusive
        # choices with no honest equivalent to that counter.
        self.gaming_counter_label = Gtk.Label(xalign=0)
        self.gaming_counter_label.add_css_class("dim-label")
        self.gaming_counter_label.add_css_class("caption")
        self.gaming_counter_label.set_margin_start(16)
        self.gaming_counter_label.set_margin_end(16)
        self.gaming_counter_label.set_margin_top(8)
        self.gaming_counter_label.set_margin_bottom(10)
        # (not shown: kept as an unparented label so _update_gaming_counter() stays valid)

        self.split_view.set_sidebar(Adw.NavigationPage.new(sidebar_toolbar, tr("Roudix — Customizer")))

        # ── Content pages (stack inside a clamped scroller) ─────────────────
        self.content_stack = Gtk.Stack()
        self.content_stack.set_hexpand(True)
        self.content_stack.set_valign(Gtk.Align.START)
        # vhomogeneous=False + NONE transition: each page is measured on its
        # own, so a short page never keeps the height of a longer one (the
        # large empty area bug seen with CROSSFADE on some GTK4 versions).
        self.content_stack.set_vhomogeneous(False)
        self.content_stack.set_hhomogeneous(False)
        self.content_stack.set_transition_type(Gtk.StackTransitionType.NONE)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(760)
        clamp.set_tightening_threshold(560)
        clamp.set_margin_top(24)
        clamp.set_margin_bottom(24)
        clamp.set_margin_start(12)
        clamp.set_margin_end(12)
        clamp.set_child(self.content_stack)

        content_scroll = Gtk.ScrolledWindow()
        content_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        content_scroll.set_hexpand(True)
        content_scroll.set_vexpand(True)
        # Opaque theme background, so the area under a short page doesn't
        # let the window's blurred background show through.
        content_scroll.add_css_class("roudix-content-bg")
        content_scroll.set_child(clamp)
        content_toolbar.set_content(content_scroll)
        self.content_scroll = content_scroll

        # ── "Desktop" page: DE + shell ───────────────────────────────────
        desktop_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        desktop_page.set_margin_top(4)
        desktop_page.set_margin_start(16)
        desktop_page.set_margin_end(16)
        desktop_page.set_margin_bottom(16)
        desktop_page.append(self._intro_label)

        self.de_selector = SelectorGroup(
            tr("Desktop environment"),
            offered_environments(current_de),
            current_de,
            dark,
        )
        for de_id, check in self.de_selector.rows.items():
            check.connect("toggled", self._on_de_toggled)
        desktop_page.append(self.de_selector)
        if wayland_poor_gpu_now():
            # Old GPU: only the X11 desktops run, the system enforces it anyway
            for de_id, check in self.de_selector.rows.items():
                if de_id not in ("cinnamon", "xfce"):
                    check.set_sensitive(False)
            forced_note = Gtk.Label(
                label=tr("This GPU runs Wayland compositors poorly or not at all, so only Cinnamon and Xfce (X11) work. "
                         "Set roudix.desktop.forceCinnamonOnLegacyGpu = false in local.nix to choose another desktop."),
                wrap=True, xalign=0,
            )
            forced_note.add_css_class("dim-label")
            desktop_page.append(forced_note)

        initial_shells = shells_for_de(current_de)
        if current_shell not in {s["id"] for s in initial_shells}:
            current_shell = "noctalia"

        self.shell_selector = SelectorGroup(
            tr("Graphical shell"),
            initial_shells,
            current_shell,
            dark,
        )
        self.shell_selector.set_visible(current_de in SHELL_SUPPORTED_DE)
        desktop_page.append(self.shell_selector)

        self.app_style_selector = SelectorGroup(
            tr("Roudix apps style"),
            APP_STYLES,
            get_active_string_option("roudix.desktop.appStyle", "gtk"),
            dark,
        )
        self.app_style_selector.set_visible(
            current_de in SHELL_SUPPORTED_DE and current_shell in APP_STYLE_SHELLS)
        desktop_page.append(self.app_style_selector)

        # roudix.<de>.scratchpadApps (modules/system/desktop/{mangowc,umbriel}.nix)
        # — MangoWC and Umbriel each have their own scratchpadApps option:
        # toggles chat/Spotify apps between fixed tiling (false, default)
        # and named scratchpads (true). Shown for either DE; the row reads
        # and writes whichever key matches the DE currently selected.
        initial_scratchpad_de = current_de if current_de in SCRATCHPAD_SUPPORTED_DE else "umbriel"
        self.scratchpad_row, _sp_row, self.scratchpad_switch = _switch_row(
            tr("Scratchpad apps"),
            get_bool_option(scratchpad_option_key(initial_scratchpad_de), False),
        )
        self.scratchpad_row.set_description(GLib.markup_escape_text(SCRATCHPAD_NOTE[initial_scratchpad_de]))
        self.scratchpad_row.set_visible(current_de in SCRATCHPAD_SUPPORTED_DE)
        desktop_page.append(self.scratchpad_row)
        self.scratchpad_note = _GroupNote(self.scratchpad_row)

        # Roudix palette theme, GNOME and Cinnamon only.
        self.theme_row, _th_row, self.theme_switch = _switch_row(
            tr("Roudix theme"),
            get_bool_option(ROUDIX_THEME_KEYS.get(current_de, ROUDIX_THEME_KEYS["gnome"]), True),
        )
        self.theme_row.set_description(GLib.markup_escape_text(
            tr("Roudix colours for applications. On Cinnamon, also adds the Roudix panel themes.")))
        self.theme_row.set_visible(current_de in ROUDIX_THEME_KEYS)
        desktop_page.append(self.theme_row)

        # roudix.umbriel.effects — shader/animation setup, Umbriel only.
        self.umbriel_effects_selector = SelectorGroup(
            tr("Umbriel effects"),
            UMBRIEL_EFFECTS,
            get_active_string_option("roudix.umbriel.effects", "roudix"),
            dark,
        )
        self.umbriel_effects_selector.set_visible(current_de == "umbriel")
        desktop_page.append(self.umbriel_effects_selector)

        # roudix.umbriel.disabledEffects — switch parts of the setup above off.
        disabled_now = set(get_active_list_option("roudix.umbriel.disabledEffects", []))
        self.umbriel_disabled_group = ToggleListGroup(
            tr("Umbriel — disable effects"),
            UMBRIEL_DISABLED_EFFECTS,
            {e["id"]: e["id"] in disabled_now for e in UMBRIEL_DISABLED_EFFECTS},
        )
        self.umbriel_disabled_group.set_visible(current_de == "umbriel")
        desktop_page.append(self.umbriel_disabled_group)

        self.umbriel_disabled_note = Gtk.Label(
            label=tr("Checked = switched off, on top of the effects chosen above. If a game "
                "flips between composition and direct scanout, turn off “Screen” and “Cursor”."),
        )
        self.umbriel_disabled_note.add_css_class("dim-label")
        self.umbriel_disabled_note.set_wrap(True)
        self.umbriel_disabled_note.set_halign(Gtk.Align.START)
        self.umbriel_disabled_note.set_visible(current_de == "umbriel")
        desktop_page.append(self.umbriel_disabled_note)

        # roudix.desktop.latest.<id> — nixpkgs (default) or latest (flake)
        # version of the selected compositor and of the selected shell.
        self.latest_group = Adw.PreferencesGroup()
        self.latest_group.set_title(GLib.markup_escape_text(tr("Versions")))
        self.latest_group.set_description(GLib.markup_escape_text(LATEST_NOTE))

        def _latest_row(initial_component):
            row = Adw.ActionRow(title=GLib.markup_escape_text(latest_switch_label(initial_component)))
            switch = Gtk.Switch(valign=Gtk.Align.CENTER)
            row.add_suffix(switch)
            row.set_activatable_widget(switch)
            self.latest_group.add(row)
            return row, _RowTitle(row), switch

        self.latest_de_row, self.latest_de_label, self.latest_de_switch = _latest_row("niri")
        self.latest_shell_row, self.latest_shell_label, self.latest_shell_switch = _latest_row("noctalia")

        desktop_page.append(self.latest_group)

        self.shell_selector.on_selected = lambda _id: self._on_shell_selected()
        self._update_latest_de_row()
        self._update_latest_shell_row()

        self.content_stack.add_named(desktop_page, "desktop")

        # ── "Gaming" page: master switch + apps checklist ─────────────────
        gaming_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        gaming_page.set_margin_top(4)
        gaming_page.set_margin_start(16)
        gaming_page.set_margin_end(16)
        gaming_page.set_margin_bottom(16)

        cur_gaming_master = get_bool_option("roudix.gaming.enable", False)
        self.gaming_header, _g_row, self.gaming_master_switch = _switch_row(
            "Gaming", cur_gaming_master, tr("Launchers and tools installed for gaming."))
        gaming_page.append(self.gaming_header)
        self.gaming_sep = Gtk.Box()   # placeholder: hidden together with the header by the host filter

        self.gaming_apps = host_filter_items(GAMING_APPS)
        gaming_current = {app["id"]: get_bool_option(app["key"], app["default"]) for app in self.gaming_apps}
        self.gaming_apps_group = ToggleListGroup("", self.gaming_apps, gaming_current)
        self.gaming_apps_group.set_sensitive(cur_gaming_master)
        gaming_page.append(self.gaming_apps_group)

        self.gaming_extras_label = Gtk.Box()   # placeholder (title now lives on the group)
        self.gaming_extras = host_filter_items(GAMING_EXTRAS)
        gaming_extras_current = {e["id"]: get_bool_option(e["key"], e["default"]) for e in self.gaming_extras}
        self.gaming_extras_group = ToggleListGroup("Tweaks", self.gaming_extras, gaming_extras_current)
        gaming_page.append(self.gaming_extras_group)

        # roudix.gaming.mangohud.defaultPreset — default MangoHud overlay level
        # (a rebuild; in game Shift_R+F10 cycles the levels without one).
        self.mangohud_preset_selector = SelectorGroup(
            tr("MangoHud — default overlay level"),
            MANGOHUD_PRESETS, get_active_string_option("roudix.gaming.mangohud.defaultPreset", "full"), dark,
        )
        self.mangohud_preset_selector.set_margin_top(8)
        gaming_page.append(self.mangohud_preset_selector)

        # roudix.gaming.mangohud.fpsLimits / gpuText / cpuText — FPS limits cycled
        # by Shift_L+F1 and the GPU / CPU labels of the overlay (free text, so
        # entries instead of a selector; empty label = MangoHud default).
        self.mangohud_extra_group = Adw.PreferencesGroup()
        self.mangohud_extra_group.set_title(GLib.markup_escape_text(tr("MangoHud — FPS limits and labels")))
        self.mangohud_extra_group.set_description(GLib.markup_escape_text(tr(
            "FPS limits cycle with Shift_L+F1; the first one applies at launch (0 = unlimited). "
            "Labels replace GPU / CPU in the overlay, leave them empty for the defaults.")))
        self.mangohud_extra_group.set_margin_top(8)
        self.mangohud_fps_row = Adw.EntryRow()
        self.mangohud_fps_row.set_title(tr("FPS limits (comma-separated)"))
        self.mangohud_fps_row.set_text(get_mangohud_fps_limits())
        self.mangohud_gpu_text_row = Adw.EntryRow()
        self.mangohud_gpu_text_row.set_title(tr("GPU label"))
        self.mangohud_gpu_text_row.set_text(get_active_text_option(MANGOHUD_GPU_TEXT_KEY, ""))
        self.mangohud_cpu_text_row = Adw.EntryRow()
        self.mangohud_cpu_text_row.set_title(tr("CPU label"))
        self.mangohud_cpu_text_row.set_text(get_active_text_option(MANGOHUD_CPU_TEXT_KEY, ""))
        for _row in (self.mangohud_fps_row, self.mangohud_gpu_text_row, self.mangohud_cpu_text_row):
            self.mangohud_extra_group.add(_row)
        gaming_page.append(self.mangohud_extra_group)

        self.gaming_master_switch.connect("notify::active", self._on_gaming_master_toggled)
        for sw in self.gaming_apps_group.switches.values():
            sw.connect("notify::active", lambda *_: self._update_gaming_counter())
        mh_sw = self.gaming_apps_group.switches.get("mangohud")
        if mh_sw is not None:
            mh_sw.connect("notify::active", lambda *_: self._update_mangohud_selector())
        self._update_mangohud_selector()

        self.content_stack.add_named(gaming_page, "gaming")

        # ── "Content Creation" page: OBS + plugins + video editor + extras ──
        cc_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        cc_page.set_margin_top(4)
        cc_page.set_margin_start(16)
        cc_page.set_margin_end(16)
        cc_page.set_margin_bottom(16)

        self.cc_master_row, _cc_row, self.cc_master_switch = _switch_row(
            tr("Content Creation"), get_bool_option("roudix.contentCreation.enable", False))
        cc_page.append(self.cc_master_row)

        self.cc_toggles = host_filter_items(CONTENT_CREATION_TOGGLES)
        cc_current = {t["id"]: get_bool_option(t["key"], t["default"]) for t in self.cc_toggles}
        self.cc_group = ToggleListGroup("", self.cc_toggles, cc_current)
        cc_page.append(self.cc_group)

        self.obs_plugins = host_filter_items(OBS_PLUGINS)
        current_obs_plugins = {p["id"]: get_bool_option(p["key"], p["default"]) for p in self.obs_plugins}
        self.obs_plugins_group = ToggleListGroup(tr("OBS plugins"), self.obs_plugins, current_obs_plugins)
        cc_page.append(self.obs_plugins_group)

        current_video_editor = get_string_option("roudix.contentCreation.videoEditor", "none")
        self.video_editor_selector = SelectorGroup(tr("Video editor"), VIDEO_EDITORS, current_video_editor, dark)
        cc_page.append(self.video_editor_selector)

        def _update_cc_cascade(*_):
            active = self.cc_master_switch.get_active()
            self.cc_group.set_sensitive(active)
            self.obs_plugins_group.set_sensitive(active)
            self.video_editor_selector.set_sensitive(active)

        self.cc_master_switch.connect("notify::active", _update_cc_cascade)
        _update_cc_cascade()

        self.content_stack.add_named(cc_page, "content_creation")

        # ── "Editor" page ──────────────────────────────────────────────────
        editor_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        editor_page.set_margin_top(4)
        editor_page.set_margin_start(16)
        editor_page.set_margin_end(16)
        editor_page.set_margin_bottom(16)

        current_editor = get_string_option("roudix.editor", "none")
        self.editor_selector = SelectorGroup(tr("Default editor"), EDITORS, current_editor, dark)
        editor_page.append(self.editor_selector)

        self.content_stack.add_named(editor_page, "editor")

        # ── "Terminal" page ─────────────────────────────────────────────────
        terminal_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        terminal_page.set_margin_top(4)
        terminal_page.set_margin_start(16)
        terminal_page.set_margin_end(16)
        terminal_page.set_margin_bottom(16)

        current_terminal = get_string_option("roudix.terminal", "ghostty")
        self.terminal_selector = SelectorGroup(tr("Default terminal"), TERMINALS, current_terminal, dark)
        terminal_page.append(self.terminal_selector)

        self.content_stack.add_named(terminal_page, "terminal")

        # ── "Browser" page: checklist (roudix.browsers is a list) ──────────
        browser_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        browser_page.set_margin_top(4)
        browser_page.set_margin_start(16)
        browser_page.set_margin_end(16)
        browser_page.set_margin_bottom(16)

        bsubtitle = Gtk.Label(
            label=tr("Pick any number — the first one checked below becomes the "
                "default (niri's MOD+B shortcut)."),
            halign=Gtk.Align.START,
        )
        bsubtitle.add_css_class("dim-label")
        bsubtitle.set_wrap(True)
        browser_page.append(bsubtitle)

        current_browsers = set(get_list_option("roudix.browsers", []))
        browser_current = {b["id"]: (b["id"] in current_browsers) for b in BROWSERS}
        self.browser_group = ToggleListGroup("", BROWSERS, browser_current)
        browser_page.append(self.browser_group)

        # Zen Browser lives separately on the Nix side (its own flake
        # input, not in browserDefs): an enable switch + a mod-loader
        # choice (native vs Sine, mutually exclusive on the Nix side) + a
        # mods checklist that reads/writes roudix.zen.mods or
        # roudix.zen.sine.mods depending on the Sine switch state. The
        # Sine switch only makes sense if Zen is enabled, and the mods
        # checklist only if Sine is too — so the three are chained in
        # cascade rather than always visible.
        self.zen_row, _zen_row, self.zen_switch = _switch_row(
            "Zen Browser", get_bool_option("roudix.zen.enable", False))
        browser_page.append(self.zen_row)

        current_zen_variant = get_string_option("roudix.zen.variant", "twilight")
        self.zen_variant_selector = SelectorGroup(tr("Zen channel"), ZEN_VARIANTS, current_zen_variant, dark)
        browser_page.append(self.zen_variant_selector)

        current_sine = get_bool_option("roudix.zen.sine.enable", False)
        self.sine_row, _sine_row, self.sine_switch = _switch_row(tr("Sine mod loader"), current_sine)
        browser_page.append(self.sine_row)

        self.sine_note = Gtk.Label(
            label=tr("Native Zen mods and Sine mods can't be active at the same "
                "time — the list below always targets whichever is on."),
        )
        self.sine_note.add_css_class("dim-label")
        self.sine_note.set_wrap(True)
        self.sine_note.set_halign(Gtk.Align.START)
        browser_page.append(self.sine_note)

        zen_mods_current_ids = set(
            get_list_option("roudix.zen.sine.mods" if current_sine else "roudix.zen.mods", [])
        )
        zen_mods_current = {m["id"]: (m["id"] in zen_mods_current_ids) for m in ZEN_MODS}
        self.zen_mods_group = ToggleListGroup(tr("Mods"), ZEN_MODS, zen_mods_current)
        browser_page.append(self.zen_mods_group)

        self.zen_mods_placeholder = None
        if not ZEN_MODS:
            self.zen_mods_placeholder = Gtk.Label(
                label=tr("No mods listed yet — add your mod IDs to ZEN_MODS in the script."),
            )
            self.zen_mods_placeholder.add_css_class("dim-label")
            self.zen_mods_placeholder.set_halign(Gtk.Align.START)
            browser_page.append(self.zen_mods_placeholder)

        # roudix.zen.tweaks.* — only meaningful while Zen is enabled.
        self.zen_tweaks = host_filter_items(ZEN_TWEAKS)
        zen_tweaks_current = {t["id"]: get_bool_option(t["key"], t["default"]) for t in self.zen_tweaks}
        self.zen_tweaks_group = ToggleListGroup(tr("Zen tweaks"), self.zen_tweaks, zen_tweaks_current)
        browser_page.append(self.zen_tweaks_group)

        # roudix.zen.tweaks.profile — which Zen profile receives the tweaks.
        current_zen_profile = get_active_string_option("roudix.zen.tweaks.profile", PROFILE_AUTO)
        self.zen_profile_selector = SelectorGroup(
            tr("Zen profile for the tweaks"),
            profile_selector_items(
                ZEN_PROFILE_BASES, current_zen_profile,
                tr("The profile Roudix manages"),
            ),
            current_zen_profile,
            dark,
        )
        browser_page.append(self.zen_profile_selector)

        # Firefox: tweaks + profile, only shown while Firefox is ticked above.
        self.firefox_tweaks = host_filter_items(FIREFOX_TWEAKS)
        firefox_tweaks_current = {t["id"]: get_bool_option(t["key"], t["default"]) for t in self.firefox_tweaks}
        self.firefox_tweaks_group = ToggleListGroup(tr("Firefox tweaks"), self.firefox_tweaks, firefox_tweaks_current)
        browser_page.append(self.firefox_tweaks_group)

        current_firefox_profile = get_active_string_option("roudix.firefox.tweaks.profile", PROFILE_AUTO)
        self.firefox_profile_selector = SelectorGroup(
            tr("Firefox profile for the tweaks"),
            profile_selector_items(
                FIREFOX_PROFILE_BASES, current_firefox_profile,
                tr("None: the Firefox tweaks are written nowhere"),
            ),
            current_firefox_profile,
            dark,
        )
        browser_page.append(self.firefox_profile_selector)

        def _update_zen_cascade(*_):
            zen_on = self.zen_switch.get_active()
            sine_on = self.sine_switch.get_active()
            self.zen_variant_selector.set_visible(zen_on)
            self.sine_row.set_visible(zen_on)
            self.zen_tweaks_group.set_visible(zen_on)
            self.zen_profile_selector.set_visible(zen_on)
            show_mods = zen_on and sine_on
            self.sine_note.set_visible(show_mods)
            self.zen_mods_group.set_visible(show_mods)
            if self.zen_mods_placeholder is not None:
                self.zen_mods_placeholder.set_visible(show_mods)

        def _on_sine_toggled(sw, _param):
            is_sine = sw.get_active()
            ids = set(get_list_option("roudix.zen.sine.mods" if is_sine else "roudix.zen.mods", []))
            self.zen_mods_group.set_states({m["id"]: (m["id"] in ids) for m in ZEN_MODS})
            _update_zen_cascade()

        self.zen_switch.connect("notify::active", _update_zen_cascade)
        self.sine_switch.connect("notify::active", _on_sine_toggled)
        _update_zen_cascade()

        def _update_firefox_cascade(*_):
            ff_on = self.browser_group.switches["firefox"].get_active()
            self.firefox_tweaks_group.set_visible(ff_on)
            self.firefox_profile_selector.set_visible(ff_on)

        self.browser_group.switches["firefox"].connect("notify::active", _update_firefox_cascade)
        _update_firefox_cascade()

        self.content_stack.add_named(browser_page, "browser")

        # ── "Login Shell" page ──────────────────────────────────────────────
        login_shell_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        login_shell_page.set_margin_top(4)
        login_shell_page.set_margin_start(16)
        login_shell_page.set_margin_end(16)
        login_shell_page.set_margin_bottom(16)

        current_login_shell = get_string_option("roudix.shell", "fish")
        self.login_shell_selector = SelectorGroup(tr("Login shell"), LOGIN_SHELLS, current_login_shell, dark)
        login_shell_page.append(self.login_shell_selector)

        login_shell_note = Gtk.Label(
            label=tr("This is your terminal login shell — not the graphical shell "
                "under Desktop (noctalia/dms/caelestia)."),
        )
        login_shell_note.add_css_class("dim-label")
        login_shell_note.set_wrap(True)
        login_shell_note.set_halign(Gtk.Align.START)
        login_shell_page.append(login_shell_note)

        self.content_stack.add_named(login_shell_page, "login_shell")

        # ── "File Manager" page (niri/hyprland/mangowc/umbriel only) ───────
        filemanager_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        filemanager_page.set_margin_top(4)
        filemanager_page.set_margin_start(16)
        filemanager_page.set_margin_end(16)
        filemanager_page.set_margin_bottom(16)

        current_filemanager = get_string_option("roudix.fileManager", "nautilus")
        initial_filemanagers = file_managers_for_shell(self.shell_selector.selected_id)
        if current_filemanager not in {fm["id"] for fm in initial_filemanagers}:
            # e.g. "luciole" left over from a Noctalia setup while the shell is
            # now DMS: show (and, on Apply, write) a valid choice instead.
            current_filemanager = "nautilus"
        self.filemanager_selector = SelectorGroup(tr("File manager"), initial_filemanagers, current_filemanager, dark)
        filemanager_page.append(self.filemanager_selector)

        self.content_stack.add_named(filemanager_page, "filemanager")

        # ── "Default apps" page (niri/hyprland/mangowc/umbriel only) ───────
        default_apps_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        default_apps_page.set_margin_top(4)
        default_apps_page.set_margin_start(16)
        default_apps_page.set_margin_end(16)
        default_apps_page.set_margin_bottom(16)

        self.default_apps_note = Gtk.Label(
            label=tr("Which app opens links, folders, text files, images and videos. "
                     "The file manager, video player, mail client and torrent client "
                     "follow the choice made on their own page."),
            halign=Gtk.Align.START,
        )
        self.default_apps_note.add_css_class("dim-label")
        self.default_apps_note.set_wrap(True)
        default_apps_page.append(self.default_apps_note)

        initial_default_browsers = self._default_browser_items()
        current_default_browser = get_active_string_option("roudix.defaultApps.browser", DEFAULT_APP_AUTO)
        if current_default_browser not in {b["id"] for b in initial_default_browsers}:
            current_default_browser = DEFAULT_APP_AUTO   # browser no longer installed
        self.default_browser_selector = SelectorGroup(
            tr("Browser for links"), initial_default_browsers, current_default_browser, dark)
        default_apps_page.append(self.default_browser_selector)
        # The choices follow the browsers ticked on the Browser page (and Zen).
        for _sw in self.browser_group.switches.values():
            _sw.connect("notify::active", self._sync_default_browser_items)
        self.zen_switch.connect("notify::active", self._sync_default_browser_items)

        current_default_text = get_active_string_option("roudix.defaultApps.textEditor", "text-editor")
        if current_default_text not in {e["id"] for e in DEFAULT_TEXT_EDITORS}:
            current_default_text = "text-editor"
        self.default_texteditor_selector = SelectorGroup(
            tr("Text files"), DEFAULT_TEXT_EDITORS, current_default_text, dark)
        default_apps_page.append(self.default_texteditor_selector)

        self.content_stack.add_named(default_apps_page, "default_apps")

        # ── "Chat Client" page ──────────────────────────────────────────────
        chat_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        chat_page.set_margin_top(4)
        chat_page.set_margin_start(16)
        chat_page.set_margin_end(16)
        chat_page.set_margin_bottom(16)

        current_matrix = get_string_option("roudix.matrixClient", "none")
        self.matrix_selector = SelectorGroup(tr("Matrix client"), MATRIX_CLIENTS, current_matrix, dark)
        chat_page.append(self.matrix_selector)

        current_discord = get_string_option("roudix.discord", "none")
        self.discord_selector = SelectorGroup("Discord", DISCORD_OPTIONS, current_discord, dark)
        chat_page.append(self.discord_selector)

        current_telegram = get_string_option("roudix.telegram", "none")
        self.telegram_selector = SelectorGroup("Telegram", TELEGRAM_OPTIONS, current_telegram, dark)
        chat_page.append(self.telegram_selector)

        self.content_stack.add_named(chat_page, "chat")

        # ── "Apps" page: optional apps + the player/client choices that ────
        # used to be crammed into "System" alongside unrelated system
        # toggles. These are all app-level choices (what gets installed),
        # not system-level ones (services, kernel/GPU tweaks...), so they
        # get their own page.
        apps_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        apps_page.set_margin_top(4)
        apps_page.set_margin_start(16)
        apps_page.set_margin_end(16)
        apps_page.set_margin_bottom(16)

        self.apps_toggles = host_filter_items(APPS_TOGGLES)
        apps_current = {t["id"]: get_bool_option(t["key"], t["default"]) for t in self.apps_toggles}
        self.apps_group = ToggleListGroup(tr("Optional apps"), self.apps_toggles, apps_current)
        apps_page.append(self.apps_group)

        # roudix.apps.fluxer.channel — only shown while Fluxer is switched on.
        self.fluxer_channel_selector = SelectorGroup(
            tr("Fluxer channel"),
            FLUXER_CHANNELS,
            get_active_string_option("roudix.apps.fluxer.channel", "stable"),
            dark,
        )
        apps_page.append(self.fluxer_channel_selector)
        fluxer_sw = self.apps_group.switches.get("fluxer")
        if fluxer_sw is not None:
            fluxer_sw.connect("notify::active", lambda *_: self._update_fluxer_visibility())
        self._update_fluxer_visibility()

        current_video_player = get_string_option("roudix.videoPlayer", "none")
        self.video_player_selector = SelectorGroup(tr("Video player"), VIDEO_PLAYERS, current_video_player, dark)
        apps_page.append(self.video_player_selector)

        current_torrent_client = get_string_option("roudix.torrentClient", "none")
        self.torrent_client_selector = SelectorGroup(tr("Torrent client"), TORRENT_CLIENTS, current_torrent_client, dark)
        apps_page.append(self.torrent_client_selector)

        current_music_player = get_string_option("roudix.musicPlayer", "none")
        self.music_player_selector = SelectorGroup(tr("Music player"), MUSIC_PLAYERS, current_music_player, dark)
        apps_page.append(self.music_player_selector)

        # roudix.spicetify.* — only used when the music player is Spotify.
        self.spicetify_theme_selector = SelectorGroup(
            tr("Spicetify theme"),
            SPICETIFY_THEMES,
            get_active_string_option("roudix.spicetify.theme", "colorful"),
            dark,
        )
        apps_page.append(self.spicetify_theme_selector)

        self.spicetify_toggles = host_filter_items(SPICETIFY_TOGGLES)
        spicetify_current = {t["id"]: get_bool_option(t["key"], t["default"]) for t in self.spicetify_toggles}
        self.spicetify_group = ToggleListGroup(tr("Spicetify"), self.spicetify_toggles, spicetify_current)
        apps_page.append(self.spicetify_group)

        self.music_player_selector.on_selected = lambda _id: self._update_spicetify_visibility()
        self._update_spicetify_visibility()

        current_mail_client = get_string_option("roudix.mailClient", "none")
        self.mail_client_selector = SelectorGroup(tr("Mail client"), MAIL_CLIENTS, current_mail_client, dark)
        apps_page.append(self.mail_client_selector)

        self.password_manager_selector = SelectorGroup(
            tr("Password manager"),
            PASSWORD_MANAGERS,
            get_active_string_option("roudix.passwordManager", "none"),
            dark,
        )
        apps_page.append(self.password_manager_selector)

        self.office_selector = SelectorGroup(
            tr("Office suite"),
            OFFICE_SUITES,
            get_active_string_option("roudix.office", "none"),
            dark,
        )
        apps_page.append(self.office_selector)

        office_dicts_now = set(get_active_list_option("roudix.officeDictionaries", []))
        self.office_dictionaries_group = ToggleListGroup(
            tr("Office dictionaries"),
            OFFICE_DICTIONARIES,
            {d["id"]: d["id"] in office_dicts_now for d in OFFICE_DICTIONARIES},
        )
        apps_page.append(self.office_dictionaries_group)

        self.content_stack.add_named(apps_page, "apps")

        # ── "System" page: independent toggles + RGB backend ───────────────
        system_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        system_page.set_margin_top(4)
        system_page.set_margin_start(16)
        system_page.set_margin_end(16)
        system_page.set_margin_bottom(16)

        # roudix.undervolt.only-amd.enable (undervolt.nix) sets
        # amdgpu.ppfeaturemask, irrelevant on Nvidia/Intel — no point
        # showing this switch on a machine where hardware.myGpu isn't
        # "amd"/"amd-legacy" (see hosts/roudix/local.nix).
        current_gpu = get_string_option("hardware.myGpu", "amd")
        self.system_toggles = host_filter_items([
            t for t in SYSTEM_TOGGLES
            if t["id"] != "undervoltAmd" or current_gpu in ("amd", "amd-legacy")
        ])
        system_current = {
            t["id"]: get_bool_option(t["key"], t["default"], path=t.get("file", CONFIG_FILE))
            for t in self.system_toggles
        }
        self.system_group = ToggleListGroup(tr("Toggles"), self.system_toggles, system_current)
        system_page.append(self.system_group)

        # The two mitigation sub-options only act while the master is on.
        mit_switch = self.system_group.switches.get("mitigations")
        if mit_switch is not None:
            mit_switch.connect("notify::active", lambda *_: self._update_mitigations_cascade())
        self._update_mitigations_cascade()

        # roudix.laptop.backend — TLP or tuned, only meaningful on a laptop.
        self.laptop_backend_selector = SelectorGroup(
            tr("Laptop power backend"),
            LAPTOP_BACKENDS, get_active_string_option("roudix.laptop.backend", "tlp"), dark,
        )
        system_page.append(self.laptop_backend_selector)
        laptop_switch = self.system_group.switches.get("laptop")
        if laptop_switch is not None:
            laptop_switch.connect("notify::active", lambda *_: self._update_laptop_backend_visibility())
        self._update_laptop_backend_visibility()

        current_rgb = get_string_option("roudix.rgb", "none")
        self.rgb_selector = SelectorGroup(tr("RGB backend"), RGB_BACKENDS, current_rgb, dark)
        system_page.append(self.rgb_selector)

        current_branch = current_repo_branch()
        self.branch_selector = SelectorGroup(tr("Update branch"), BRANCHES, current_branch, dark)
        system_page.append(self.branch_selector)

        self.autoupdate_interval_selector = SelectorGroup(
            tr("Update check interval"),
            AUTOUPDATE_INTERVALS,
            get_active_string_option("roudix.autoupdate.interval", "1h"),
            dark,
        )
        system_page.append(self.autoupdate_interval_selector)

        # roudix.boot.wallpaperAspect — Limine boot wallpaper format. Only with
        # Limine. The entry matching the MAIN screen (highest resolution) is
        # flagged, so after swapping screens it is a single click.
        boot_res, boot_detected = detect_main_screen()
        current_boot_aspect = get_active_string_option("roudix.boot.wallpaperAspect", "16x9")
        self.boot_aspect_selector = SelectorGroup(
            tr("Boot wallpaper format (Limine)"),
            boot_aspect_items(boot_detected, boot_res), current_boot_aspect, dark,
        )
        system_page.append(self.boot_aspect_selector)

        if boot_detected and boot_detected != current_boot_aspect:
            boot_note = tr("Your main screen ({res}) looks like {aspect}, but the boot wallpaper is "
                           "{current} — pick {aspect} if you changed screens.").format(
                res=boot_res, aspect=boot_detected.replace("x", ":"),
                current=current_boot_aspect.replace("x", ":"))
        elif boot_detected:
            boot_note = tr("Main screen detected: {res}.").format(res=boot_res)
        else:
            boot_note = tr("Could not detect your screen — pick the format closest to your "
                           "main screen (the biggest one).")
        self.boot_aspect_note = Gtk.Label(label=boot_note, halign=Gtk.Align.START)
        self.boot_aspect_note.add_css_class("dim-label")
        self.boot_aspect_note.set_wrap(True)
        self.boot_aspect_note.set_xalign(0)
        system_page.append(self.boot_aspect_note)
        if not self._boot_has_wallpaper():
            self.boot_aspect_selector.set_visible(False)
            self.boot_aspect_note.set_visible(False)

        # roudix.boot.menuResolution — Limine menu (and wallpaper) resolution. With
        # several screens of different sizes Limine can pick the smaller one:
        # forcing the MAIN screen's resolution avoids it.
        boot_count = screen_count()
        current_boot_res = get_active_string_option("roudix.boot.menuResolution", "auto")
        self.boot_resolution_selector = SelectorGroup(
            tr("Limine menu resolution"),
            boot_resolution_items(boot_res, current_boot_res), current_boot_res, dark,
        )
        system_page.append(self.boot_resolution_selector)

        if boot_count >= 2 and boot_res and current_boot_res != boot_res:
            res_note = tr("{count} screens detected: Limine can use the smaller one — pick {res} "
                          "(your main screen) to force the menu and its wallpaper to it.").format(
                count=boot_count, res=boot_res)
        else:
            res_note = tr("Only useful with several screens of different sizes. If the firmware "
                          "doesn't offer the resolution, Limine falls back to another one.")
        self.boot_resolution_note = Gtk.Label(label=res_note, halign=Gtk.Align.START)
        self.boot_resolution_note.add_css_class("dim-label")
        self.boot_resolution_note.set_wrap(True)
        self.boot_resolution_note.set_xalign(0)
        system_page.append(self.boot_resolution_note)
        if not self._boot_has_wallpaper():
            self.boot_resolution_selector.set_visible(False)
            self.boot_resolution_note.set_visible(False)

        # roudix.boot.plymouth.theme — boot splash (Plymouth), with a thumbnail per theme.
        self.plymouth_selector = SelectorGroup(
            tr("Boot splash (Plymouth)"),
            PLYMOUTH_THEMES, get_active_string_option("roudix.boot.plymouth.theme", "roudix"), dark,
        )
        system_page.append(self.plymouth_selector)

        # roudix.boot.plymouth.enable / .quiet — both on by default.
        self.plymouth_toggles = host_filter_items(PLYMOUTH_TOGGLES)
        plymouth_current = {t["id"]: get_bool_option(t["key"], t["default"]) for t in self.plymouth_toggles}
        self.plymouth_group = ToggleListGroup("", self.plymouth_toggles, plymouth_current)
        system_page.append(self.plymouth_group)
        plymouth_switch = self.plymouth_group.switches.get("enable")
        if plymouth_switch is not None:
            plymouth_switch.connect("notify::active", lambda *_: self._update_plymouth_cascade())
        self._update_plymouth_cascade()

        # roudix.boot.secureBoot / roudix.boot.eac — Secure Boot with Limine or systemd-boot, EAC Limine only, all off by default.
        self.boot_security_toggles = host_filter_items(BOOT_SECURITY_TOGGLES)
        boot_security_current = {t["id"]: get_bool_option(t["key"], t["default"]) for t in self.boot_security_toggles}
        self.boot_security_group = ToggleListGroup(tr("Secure Boot and EAC (experimental)"), self.boot_security_toggles, boot_security_current)
        system_page.append(self.boot_security_group)

        # Both vendors ship signed NVIDIA modules (openSUSE's open ones only: an older
        # GPU needs CachyOS, and the module's assertion says so).
        eac_vendors = EAC_VENDORS
        eac_vendor_current = get_active_string_option("roudix.boot.eac.vendor", "opensuse")
        if eac_vendor_current not in {v["id"] for v in EAC_VENDORS}:
            eac_vendor_current = "opensuse"  # a removed vendor (fedora, bazzite) in local.nix
        self.eac_vendor_selector = SelectorGroup(tr("EAC kernel"), eac_vendors, eac_vendor_current, dark)
        system_page.append(self.eac_vendor_selector)

        self.boot_security_note = Gtk.Label(
            label=tr("Create and enroll the sbctl keys before turning Secure Boot on in the firmware "
                     "(docs/secure-boot-eac.md). Epic has not confirmed that EAC accepts this setup yet."),
            halign=Gtk.Align.START,
        )
        self.boot_security_note.add_css_class("dim-label")
        self.boot_security_note.set_wrap(True)
        self.boot_security_note.set_xalign(0)
        system_page.append(self.boot_security_note)

        eac_switch = self.boot_security_group.switches.get("eac")
        if eac_switch is not None:
            eac_switch.connect("notify::active", lambda *_: self._update_boot_security_visibility())
        sb_switch = self.boot_security_group.switches.get("secureBoot")
        if sb_switch is not None:
            sb_switch.connect("notify::active", lambda *_: self._update_boot_security_visibility())
        self._update_boot_security_visibility()

        # roudix.pipewire.* — extras, all off by default.
        self.pipewire_toggles = host_filter_items(PIPEWIRE_TOGGLES)
        pipewire_current = {t["id"]: get_bool_option(t["key"], t["default"]) for t in self.pipewire_toggles}
        self.pipewire_group = ToggleListGroup(tr("Audio (PipeWire)"), self.pipewire_toggles, pipewire_current)
        system_page.append(self.pipewire_group)

        # roudix.tuning.* — CachyOS-style tuning, on by default: a master
        # switch, and one per block (greyed out while the master is off).
        self.tuning_master_items = host_filter_items(TUNING_MASTER)
        tuning_master_current = {t["id"]: get_bool_option(t["key"], t["default"]) for t in self.tuning_master_items}
        self.tuning_master_group = ToggleListGroup(tr("System tuning"), self.tuning_master_items, tuning_master_current)
        system_page.append(self.tuning_master_group)

        self.tuning_items = host_filter_items(TUNING_TOGGLES)
        tuning_current = {t["id"]: get_bool_option(t["key"], t["default"]) for t in self.tuning_items}
        self.tuning_group = ToggleListGroup("", self.tuning_items, tuning_current)
        system_page.append(self.tuning_group)

        tuning_master_switch = self.tuning_master_group.switches.get("enable")
        if tuning_master_switch is not None:
            tuning_master_switch.connect("notify::active", lambda *_: self._update_tuning_cascade())
        self._update_tuning_cascade()

        self.content_stack.add_named(system_page, "system")

        # ── "Drivers" page: mesa-git on/off + source, Nvidia driver source ──
        drivers_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        drivers_page.set_margin_top(4)
        drivers_page.set_margin_start(16)
        drivers_page.set_margin_end(16)
        drivers_page.set_margin_bottom(16)

        self._drivers_gpu_nvidia = current_gpu == "nvidia"

        self.mesa_toggles = host_filter_items(DRIVERS_MESA_TOGGLES)
        mesa_current = {t["id"]: get_bool_option(t["key"], t["default"]) for t in self.mesa_toggles}
        self.mesa_group = ToggleListGroup(tr("Mesa"), self.mesa_toggles, mesa_current)
        drivers_page.append(self.mesa_group)

        self.mesa_source_selector = SelectorGroup(
            tr("Mesa-git source"), MESA_GIT_SOURCES,
            get_active_string_option("roudix.mesa.gitSource", "chaotic"), dark,
        )
        drivers_page.append(self.mesa_source_selector)
        mesa_switch = self.mesa_group.switches.get("mesaGit")
        if mesa_switch is not None:
            self.mesa_source_selector.set_sensitive(mesa_switch.get_active())
            mesa_switch.connect("notify::active",
                                lambda sw, _p: self.mesa_source_selector.set_sensitive(sw.get_active()))

        self.nvidia_driver_toggles = host_filter_items(DRIVERS_NVIDIA_TOGGLES)
        nvidia_driver_current = {t["id"]: get_bool_option(t["key"], t["default"]) for t in self.nvidia_driver_toggles}
        self.nvidia_driver_group = ToggleListGroup(tr("Nvidia"), self.nvidia_driver_toggles, nvidia_driver_current)
        drivers_page.append(self.nvidia_driver_group)

        self.nvidia_source_selector = SelectorGroup(
            tr("Nvidia driver source"), NVIDIA_DRIVER_SOURCES,
            get_active_string_option("hardware.nvidiaDriverSource", "chaotic"), dark,
        )
        drivers_page.append(self.nvidia_source_selector)

        self.nvidia_branch_selector = SelectorGroup(
            tr("Nvidia legacy driver branch"), NVIDIA_LEGACY_BRANCHES,
            get_active_string_option("hardware.nvidiaLegacyBranch", "580"), dark,
        )
        drivers_page.append(self.nvidia_branch_selector)
        # Legacy and open modules exclude each other (see _sync_nvidia_exclusive)
        for _sw in (self.nvidia_driver_group.switches.get("nvidiaLegacy"),
                    self.nvidia_driver_group.switches.get("nvidiaOpen")):
            if _sw is not None:
                _sw.connect("notify::active", self._sync_nvidia_exclusive)
        self._sync_nvidia_exclusive()

        self.nvidia_driver_note = Gtk.Label(
            label=tr("The precompiled Nvidia module only exists for a Chaotic-Nyx kernel on the stable "
                     "driver. With any other kernel, the beta driver or the nixpkgs source, the module "
                     "is built locally and rebuilds take longer. The kernel itself is chosen in "
                     "Roudix Kernel Switcher."),
            halign=Gtk.Align.START,
        )
        self.nvidia_driver_note.add_css_class("dim-label")
        self.nvidia_driver_note.set_wrap(True)
        self.nvidia_driver_note.set_xalign(0)
        drivers_page.append(self.nvidia_driver_note)

        self.content_stack.add_named(drivers_page, "drivers")

        # ── "Integration" page: keyring/portal backend ─────────────────────
        integration_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        integration_page.set_margin_top(4)
        integration_page.set_margin_start(16)
        integration_page.set_margin_end(16)
        integration_page.set_margin_bottom(16)

        current_integration = get_string_option("roudix.desktopIntegration", "gnome")
        self.integration_selector = SelectorGroup(
            tr("Keyring & portal backend"),
            DESKTOP_INTEGRATIONS,
            current_integration,
            dark,
        )
        integration_page.append(self.integration_selector)

        integration_note = Gtk.Label(
            label=tr("Only applies to niri, Hyprland, MangoWC and Umbriel — "
                "GNOME and KDE always keep their own native stack. "
                "With KDE, the GNOME apps (text editor, image viewer, disk utility, "
                "default file manager) are swapped for Kate, Gwenview, "
                "Partition Manager and Dolphin; adw-gtk3 stays installed."),
        )
        integration_note.add_css_class("dim-label")
        integration_note.set_wrap(True)
        integration_note.set_halign(Gtk.Align.START)
        integration_page.append(integration_note)

        self.content_stack.add_named(integration_page, "integration")

        # ── "Icon Theme" page: Papirus vs Tela (bare compositors only) ─────
        icon_theme_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        icon_theme_page.set_margin_top(4)
        icon_theme_page.set_margin_start(16)
        icon_theme_page.set_margin_end(16)
        icon_theme_page.set_margin_bottom(16)

        # Every desktop: the curated themes to install next to the default one,
        # so the desktop's own settings app (GNOME Tweaks, System Settings...)
        # or nwg-look can offer them. The default-theme selector below is the
        # compositors' only (niri, Hyprland, MangoWC, Umbriel).
        current_icon_install = {i.lower() for i in get_list_option("roudix.iconThemeInstall", [])}
        icon_install_items = [
            dict(item, subtitle=ICON_THEME_INSTALL_SUBTITLES.get(item["id"], item["subtitle"]))
            for item in ICON_THEMES
        ]
        self.icon_theme_install_group = ToggleListGroup(
            tr("Icon themes to install"),
            icon_install_items,
            {item["id"]: item["id"] in current_icon_install for item in ICON_THEMES},
        )
        icon_theme_page.append(self.icon_theme_install_group)

        self.icon_theme_install_note = Gtk.Label(
            label=tr("Installed next to the default one so you can switch between them in "
                "your desktop's own settings (GNOME Tweaks, System Settings, nwg-look...) "
                "without a rebuild. The default theme is always installed."),
        )
        self.icon_theme_install_note.add_css_class("dim-label")
        self.icon_theme_install_note.set_wrap(True)
        self.icon_theme_install_note.set_halign(Gtk.Align.START)
        icon_theme_page.append(self.icon_theme_install_note)

        current_icon_theme = get_string_option("roudix.iconTheme", "roudix")
        # Scanned once per app launch, not on every redraw — icon themes
        # don't appear/disappear mid-session, and re-walking the icon dirs
        # on each toggle would just be wasted I/O.
        detected_icon_themes = scan_icon_themes()
        curated_icon_themes = []
        for item in ICON_THEMES:
            preview = curated_icon_theme_preview(item["id"])
            entry = dict(item)
            if preview:
                entry["icon"] = preview  # real folder glyph, not placeholder art
            curated_icon_themes.append(entry)
        self.icon_theme_selector = SelectorGroup(
            tr("Icon theme"),
            curated_icon_themes + detected_icon_themes,
            current_icon_theme,
            dark,
        )
        icon_theme_page.append(self.icon_theme_selector)

        if detected_icon_themes:
            detected_note = Gtk.Label(
                label=tr("{len} additional theme(s) detected on the system (a package you added "
                        "by hand, or dropped into ~/.icons).").format(len=len(detected_icon_themes)),
            )
            detected_note.add_css_class("dim-label")
            detected_note.set_wrap(True)
            detected_note.set_halign(Gtk.Align.START)
            icon_theme_page.append(detected_note)

        icon_theme_note = Gtk.Label(
            label=tr("Only applies to niri, Hyprland, MangoWC and Umbriel — "
                "GNOME and KDE keep their own native icon picker. With Tela, "
                "the first recolor happens on the next Noctalia theme/accent "
                "change."),
        )
        icon_theme_note.add_css_class("dim-label")
        icon_theme_note.set_wrap(True)
        icon_theme_note.set_halign(Gtk.Align.START)
        icon_theme_page.append(icon_theme_note)

        # Widgets only the compositors get (default theme switch).
        self.icon_theme_wm_widgets = [self.icon_theme_selector, icon_theme_note]
        if detected_icon_themes:
            self.icon_theme_wm_widgets.append(detected_note)

        self.content_stack.add_named(icon_theme_page, "icon_theme")

        # ── "Fastfetch" page: roudix.fastfetch.* (Home Manager options) ─────
        fastfetch_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        fastfetch_page.set_margin_top(4)
        fastfetch_page.set_margin_start(16)
        fastfetch_page.set_margin_end(16)
        fastfetch_page.set_margin_bottom(16)

        self.fastfetch_main_toggles = host_filter_items(FASTFETCH_MAIN_TOGGLES)
        self.fastfetch_main_group = ToggleListGroup(
            tr("Fastfetch"), self.fastfetch_main_toggles,
            {t["id"]: get_bool_option(t["key"], t["default"], path=t["file"])
             for t in self.fastfetch_main_toggles},
        )
        fastfetch_page.append(self.fastfetch_main_group)

        self.fastfetch_note = Gtk.Label(
            label=tr("Turn it off to keep your own ~/.config/fastfetch/config.jsonc: "
                     "Roudix then only installs fastfetch."),
        )
        self.fastfetch_note.add_css_class("dim-label")
        self.fastfetch_note.set_wrap(True)
        self.fastfetch_note.set_halign(Gtk.Align.START)
        fastfetch_page.append(self.fastfetch_note)

        def _ff_selector(title, items, key, default):
            return SelectorGroup(
                title, items, get_active_string_option(key, default, path=HOME_CONFIG_FILE), dark,
            )

        self.fastfetch_preset_selector = _ff_selector(
            tr("Layout preset"), FASTFETCH_PRESETS, "roudix.fastfetch.preset", "roudix")
        fastfetch_page.append(self.fastfetch_preset_selector)

        self.fastfetch_tracker_selector = _ff_selector(
            tr("Install age"), FASTFETCH_TRACKERS, "roudix.fastfetch.tracker", "challenge")
        fastfetch_page.append(self.fastfetch_tracker_selector)

        self.fastfetch_footer_toggles = host_filter_items(FASTFETCH_FOOTER_TOGGLES)
        self.fastfetch_footer_group = ToggleListGroup(
            tr("Footer"), self.fastfetch_footer_toggles,
            {t["id"]: get_bool_option(t["key"], t["default"], path=t["file"])
             for t in self.fastfetch_footer_toggles},
        )
        fastfetch_page.append(self.fastfetch_footer_group)

        # Custom footer text (roudix.fastfetch.footer.text): free text, so it
        # has its own group + entry instead of a selector.
        self.fastfetch_footer_text_group = Adw.PreferencesGroup()
        self.fastfetch_footer_text_group.set_title(GLib.markup_escape_text(tr("Footer text")))
        self.fastfetch_footer_text_group.set_description(GLib.markup_escape_text(
            tr("Your own text on the last line of fastfetch. Leave it empty for a blank line.")))
        self.fastfetch_footer_text_row = Adw.EntryRow()
        self.fastfetch_footer_text_row.set_title(tr("Text"))
        self.fastfetch_footer_text_row.set_text(
            get_active_text_option(FASTFETCH_FOOTER_TEXT_KEY, FASTFETCH_FOOTER_TEXT_DEFAULT, path=HOME_CONFIG_FILE))
        _ff_text_reset = Gtk.Button.new_from_icon_name("edit-undo-symbolic")
        _ff_text_reset.add_css_class("flat")
        _ff_text_reset.set_valign(Gtk.Align.CENTER)
        _ff_text_reset.set_tooltip_text(tr("Reset to default text"))
        _ff_text_reset.connect(
            "clicked", lambda _b: self.fastfetch_footer_text_row.set_text(FASTFETCH_FOOTER_TEXT_DEFAULT))
        self.fastfetch_footer_text_row.add_suffix(_ff_text_reset)
        self.fastfetch_footer_text_group.add(self.fastfetch_footer_text_row)
        fastfetch_page.append(self.fastfetch_footer_text_group)

        self.fastfetch_logo_type_selector = _ff_selector(
            tr("Logo type"), FASTFETCH_LOGO_TYPES, "roudix.fastfetch.logo.type", "ascii")
        fastfetch_page.append(self.fastfetch_logo_type_selector)

        self.fastfetch_random_toggles = host_filter_items(FASTFETCH_RANDOM_TOGGLES)
        self.fastfetch_random_group = ToggleListGroup(
            tr("Logo effects"), self.fastfetch_random_toggles,
            {t["id"]: get_bool_option(t["key"], t["default"], path=t["file"])
             for t in self.fastfetch_random_toggles},
        )
        fastfetch_page.append(self.fastfetch_random_group)

        self.fastfetch_ascii_selector = _ff_selector(
            tr("ASCII logo"), FASTFETCH_ASCII_LOGOS, "roudix.fastfetch.logo.ascii", "roudix")
        fastfetch_page.append(self.fastfetch_ascii_selector)

        self.fastfetch_png_selector = _ff_selector(
            tr("PNG logo"), FASTFETCH_PNG_LOGOS, "roudix.fastfetch.logo.png", "roudix")
        fastfetch_page.append(self.fastfetch_png_selector)

        self.fastfetch_protocol_selector = _ff_selector(
            tr("Image protocol"), FASTFETCH_IMAGE_PROTOCOLS, "roudix.fastfetch.logo.imageProtocol", "kitty-direct")
        fastfetch_page.append(self.fastfetch_protocol_selector)

        # The options below only mean something while the Roudix config is on,
        # and the ASCII / PNG choices only for their own logo type.
        ff_switch = self.fastfetch_main_group.switches.get("fastfetchNix")
        if ff_switch is not None:
            ff_switch.connect("notify::active", lambda *_: self._update_fastfetch_visibility())
        ff_footer_switch = self.fastfetch_footer_group.switches.get("footer")
        if ff_footer_switch is not None:
            ff_footer_switch.connect("notify::active", lambda *_: self._update_fastfetch_visibility())
        ff_random_switch = self.fastfetch_random_group.switches.get("fastfetchRandom")
        if ff_random_switch is not None:
            ff_random_switch.connect("notify::active", lambda *_: self._update_fastfetch_visibility())
        self.fastfetch_logo_type_selector.on_selected = lambda _id: self._update_fastfetch_visibility()
        self._update_fastfetch_visibility()

        self.content_stack.add_named(fastfetch_page, "fastfetch")

        # ── "Noctalia" page: roudix.noctalia.* (Home Manager options) ────────
        noctalia_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        noctalia_page.set_margin_top(4)
        noctalia_page.set_margin_start(16)
        noctalia_page.set_margin_end(16)
        noctalia_page.set_margin_bottom(16)

        def _nc_selector(title, items, key, default):
            return SelectorGroup(
                title, items, get_active_string_option(key, default, path=HOME_CONFIG_FILE), dark,
            )

        self.noctalia_template_selector = _nc_selector(
            tr("Settings template"), noctalia_template_items(), "roudix.noctalia.template", "roudix")
        noctalia_page.append(self.noctalia_template_selector)

        self.noctalia_mode_selector = _nc_selector(
            tr("Who manages the config"), NOCTALIA_MODES, "roudix.noctalia.mode", "home-manager")
        noctalia_page.append(self.noctalia_mode_selector)

        current_screen = get_noctalia_output()
        self.noctalia_screen_selector = SelectorGroup(
            tr("Screen for the widgets"), noctalia_screen_items(current_screen), current_screen, dark)
        noctalia_page.append(self.noctalia_screen_selector)

        self.noctalia_toggles = host_filter_items(NOCTALIA_TOGGLES)
        self.noctalia_toggle_group = ToggleListGroup(
            tr("Appearance"), self.noctalia_toggles,
            {t["id"]: get_bool_option(t["key"], t["default"], path=t["file"])
             for t in self.noctalia_toggles},
        )
        noctalia_page.append(self.noctalia_toggle_group)

        self.noctalia_feature_group = Adw.PreferencesGroup()
        self.noctalia_feature_group.set_title(GLib.markup_escape_text(tr("Features")))
        self.noctalia_feature_rows = {}
        for feature, title in NOCTALIA_FEATURES:
            choice = ChoiceRow(title, get_noctalia_feature(feature))
            self.noctalia_feature_rows[feature] = choice
            self.noctalia_feature_group.add(choice)
        noctalia_page.append(self.noctalia_feature_group)

        self.noctalia_radius_row = RadiusRow(get_noctalia_radius())
        self.noctalia_feature_group.add(self.noctalia_radius_row)

        monitors = get_active_list_option("roudix.noctalia.systemMonitor", [], path=HOME_CONFIG_FILE)
        self.noctalia_monitor_group = ToggleListGroup(
            tr("System monitor in the bar"), NOCTALIA_MONITORS,
            {i["id"]: i["id"] in monitors for i in NOCTALIA_MONITORS},
        )
        noctalia_page.append(self.noctalia_monitor_group)

        self.noctalia_save_group = Adw.PreferencesGroup()
        self.noctalia_save_group.set_title(GLib.markup_escape_text(tr("Your own template")))
        self.noctalia_save_group.set_description(GLib.markup_escape_text(
            tr("Saves the current Noctalia setup (without theme and wallpaper) to a folder git ignores.")))
        self.noctalia_save_row = Adw.EntryRow()
        self.noctalia_save_row.set_title(tr("Name"))
        save_button = Gtk.Button(label=tr("Save"), valign=Gtk.Align.CENTER)
        save_button.connect("clicked", lambda _b: self._save_noctalia_template())
        self.noctalia_save_row.add_suffix(save_button)
        self.noctalia_save_group.add(self.noctalia_save_row)
        copy_row = Adw.ActionRow(title=tr("Copy the selected template instead"),
                                 subtitle=tr("To edit its files, under the name above"))
        copy_button = Gtk.Button(label=tr("Copy"), valign=Gtk.Align.CENTER)
        copy_button.connect("clicked", lambda _b: self._save_noctalia_template(
            self.noctalia_template_selector.selected_id))
        copy_row.add_suffix(copy_button)
        self.noctalia_save_group.add(copy_row)
        noctalia_page.append(self.noctalia_save_group)

        self.noctalia_manage_group = Adw.PreferencesGroup()
        self.noctalia_manage_group.set_title(GLib.markup_escape_text(tr("Manage your templates")))
        self.noctalia_manage_rows = []
        noctalia_page.append(self.noctalia_manage_group)
        self._refresh_noctalia_manage()

        kept = get_active_list_option(
            "roudix.noctalia.guiOwned", NOCTALIA_GUI_OWNED_DEFAULT, path=HOME_CONFIG_FILE)
        self.noctalia_keep_group = ToggleListGroup(
            tr("Keep when the template changes"), NOCTALIA_KEEP,
            {i["id"]: i["id"] in kept for i in NOCTALIA_KEEP},
        )
        noctalia_page.append(self.noctalia_keep_group)

        self.noctalia_template_selector.on_selected = lambda _id: self._update_noctalia_options()
        self.noctalia_mode_selector.on_selected = lambda _id: self._update_noctalia_options()
        self._update_noctalia_options()

        self.noctalia_note = Gtk.Label(
            label=tr("Theme and wallpapers are not part of the template: change them live in Noctalia's "
                     "Settings, no rebuild needed, and a rebuild never overwrites them."),
        )
        self.noctalia_note.add_css_class("dim-label")
        self.noctalia_note.set_wrap(True)
        self.noctalia_note.set_halign(Gtk.Align.START)
        noctalia_page.append(self.noctalia_note)

        self.content_stack.add_named(noctalia_page, "noctalia")

        # Uniform GNOME-style rhythm: groups 24px apart, notes hugging the
        # group they follow. (The pages above were written with their own
        # ad-hoc margins/spacing.)
        _page = self.content_stack.get_first_child()
        while _page is not None:
            for _m in ("top", "bottom", "start", "end"):
                getattr(_page, f"set_margin_{_m}")(0)
            _page.set_spacing(6)
            _first = True
            _child = _page.get_first_child()
            while _child is not None:
                if getattr(_child, "_intro", False):
                    _child.set_margin_bottom(6)
                elif isinstance(_child, Gtk.Label):
                    _child.set_margin_top(0)
                    _child.set_margin_start(12)
                    _child.set_margin_end(12)
                    _child.set_xalign(0)
                    _child.add_css_class("caption")
                    _child.add_css_class("dim-label")
                else:
                    _child.set_margin_top(0 if _first else 18)
                _first = False
                _child = _child.get_next_sibling()
            _page = _page.get_next_sibling()

        self.content_stack.set_visible_child_name("desktop")
        self.category_list.select_row(self._category_rows["desktop"])
        self.category_list.connect("row-selected", self._on_category_selected)
        self.category_list.connect("row-activated", lambda _lb, _row: self.split_view.set_show_content(True))
        self._set_page_title(self._category_rows["desktop"])

        self._update_gaming_counter()
        self._update_integration_visibility(current_de)
        self._update_filemanager_visibility(current_de)
        self._update_default_apps_visibility(current_de)
        self._update_icon_theme_visibility(current_de)
        self._update_noctalia_visibility()

        # Options added after the original pages, handled by generic loops in
        # on_apply()/on_confirm_response() instead of one hand-written block
        # each. `relevant(de)` = only compared/written when it means something
        # for what is being applied (Umbriel effects mean nothing on GNOME,
        # Spicetify nothing without Spotify, a hidden Zen profile nothing
        # without Zen...). "null_value": the selector id written as `null`.
        self.extra_selectors = [
            {"widget": self.app_style_selector,           "key": "roudix.desktop.appStyle",    "default": "gtk",
             "label": tr("Roudix apps style"),            "relevant": lambda de: self._app_style_relevant(de)},
            {"widget": self.umbriel_effects_selector,     "key": "roudix.umbriel.effects",     "default": "roudix",
             "label": tr("Umbriel effects"),              "relevant": lambda de: de == "umbriel"},
            {"widget": self.default_browser_selector,     "key": "roudix.defaultApps.browser", "default": DEFAULT_APP_AUTO,
             "label": tr("Default browser"),              "relevant": lambda de: de in DEFAULT_APPS_SUPPORTED_DE,
             "null_value": DEFAULT_APP_AUTO},
            {"widget": self.default_texteditor_selector,  "key": "roudix.defaultApps.textEditor", "default": "text-editor",
             "label": tr("Default app for text files"),   "relevant": lambda de: de in DEFAULT_APPS_SUPPORTED_DE},
            {"widget": self.password_manager_selector,    "key": "roudix.passwordManager",     "default": "none",
             "label": tr("Password manager"),             "relevant": lambda de: True},
            {"widget": self.office_selector,              "key": "roudix.office",              "default": "none",
             "label": tr("Office suite"),                 "relevant": lambda de: True},
            {"widget": self.autoupdate_interval_selector, "key": "roudix.autoupdate.interval", "default": "1h",
             "label": tr("Update interval"),              "relevant": lambda de: True},
            {"widget": self.boot_aspect_selector,         "key": "roudix.boot.wallpaperAspect", "default": "16x9",
             "label": tr("Boot wallpaper format"),        "relevant": lambda de: self._boot_has_wallpaper()},
            {"widget": self.boot_resolution_selector,     "key": "roudix.boot.menuResolution", "default": "auto",
             "label": tr("Limine menu resolution"),       "relevant": lambda de: self._boot_has_wallpaper()},
            {"widget": self.plymouth_selector,            "key": "roudix.boot.plymouth.theme", "default": "roudix",
             "label": tr("Boot splash"),                  "relevant": lambda de: True},
            {"widget": self.laptop_backend_selector,      "key": "roudix.laptop.backend",     "default": "tlp",
             "label": tr("Laptop power backend"),         "relevant": lambda de: self._laptop_enabled()},
            {"widget": self.eac_vendor_selector,          "key": "roudix.boot.eac.vendor",    "default": "opensuse",
             "label": tr("EAC kernel"),                   "relevant": lambda de: self._boot_is_limine() and not self._boot_is_bios() and self._eac_enabled()},
            {"widget": self.mesa_source_selector,         "key": "roudix.mesa.gitSource",        "default": "chaotic",
             "label": tr("Mesa-git source"),              "relevant": lambda de: self._mesa_git_on()},
            {"widget": self.nvidia_source_selector,       "key": "hardware.nvidiaDriverSource",   "default": "chaotic",
             "label": tr("Nvidia driver source"),         "relevant": lambda de: self._drivers_gpu_nvidia},
            {"widget": self.nvidia_branch_selector,       "key": "hardware.nvidiaLegacyBranch",   "default": "580",
             "label": tr("Nvidia legacy driver branch"),  "relevant": lambda de: self._drivers_gpu_nvidia and self._nvidia_legacy_on()},
            {"widget": self.mangohud_preset_selector,     "key": "roudix.gaming.mangohud.defaultPreset", "default": "full",
             "label": tr("MangoHud overlay level"),       "relevant": lambda de: self._mangohud_enabled()},
            {"widget": self.fluxer_channel_selector,      "key": "roudix.apps.fluxer.channel", "default": "stable",
             "label": tr("Fluxer channel"),               "relevant": lambda de: self._fluxer_enabled()},
            {"widget": self.spicetify_theme_selector,     "key": "roudix.spicetify.theme",     "default": "colorful",
             "label": tr("Spicetify theme"),              "relevant": lambda de: self.music_player_selector.selected_id == "spotify"},
            {"widget": self.zen_profile_selector,         "key": "roudix.zen.tweaks.profile",  "default": PROFILE_AUTO,
             "label": tr("Zen profile (tweaks)"),         "relevant": lambda de: self.zen_switch.get_active(),
             "null_value": PROFILE_AUTO},
            {"widget": self.firefox_profile_selector,     "key": "roudix.firefox.tweaks.profile", "default": PROFILE_AUTO,
             "label": tr("Firefox profile (tweaks)"),     "relevant": lambda de: self.browser_group.switches["firefox"].get_active(),
             "null_value": PROFILE_AUTO},
            # Noctalia templates (Home Manager options, hence "file"): only while
            # the graphical shell is Noctalia on a compositor that supports it.
            {"widget": self.noctalia_template_selector,   "key": "roudix.noctalia.template",  "default": "roudix",
             "label": tr("Noctalia settings template"),   "relevant": lambda de: self._noctalia_relevant(de),
             "file": HOME_CONFIG_FILE},
            {"widget": self.noctalia_mode_selector,       "key": "roudix.noctalia.mode",      "default": "home-manager",
             "label": tr("Noctalia config management"),   "relevant": lambda de: self._noctalia_relevant(de),
             "file": HOME_CONFIG_FILE},
            {"widget": self.noctalia_screen_selector,     "key": "roudix.noctalia.output",    "default": "auto",
             "label": tr("Noctalia widgets screen"),
             "relevant": lambda de: self._noctalia_relevant(de) and self._noctalia_uses_screen(),
             "read": get_noctalia_output, "write": set_noctalia_output},
            {"widget": self.noctalia_radius_row, "key": "roudix.noctalia.cornerRadius",
             "default": "template", "label": tr("Noctalia corner radius"),
             "relevant": lambda de: self._noctalia_relevant(de) and self._noctalia_managed(),
             "read": get_noctalia_radius, "write": set_noctalia_radius},
            *[{"widget": self.noctalia_feature_rows[f], "key": f"roudix.noctalia.features.{f}",
               "default": "template", "label": f"Noctalia — {title}",
               "relevant": lambda de: self._noctalia_relevant(de) and self._noctalia_managed(),
               "read": lambda f=f: get_noctalia_feature(f),
               "write": lambda v, f=f: set_noctalia_feature(f, v)}
              for f, title in NOCTALIA_FEATURES],
            # Fastfetch (Home Manager options, hence "file"): only compared
            # while the Roudix config is on; the logo choices follow the type.
            {"widget": self.fastfetch_preset_selector,    "key": "roudix.fastfetch.preset",   "default": "roudix",
             "label": tr("Fastfetch layout preset"),      "relevant": lambda de: self._fastfetch_nix_on(),
             "file": HOME_CONFIG_FILE},
            {"widget": self.fastfetch_tracker_selector,   "key": "roudix.fastfetch.tracker",  "default": "challenge",
             "label": tr("Fastfetch install age"),        "relevant": lambda de: self._fastfetch_nix_on(),
             "file": HOME_CONFIG_FILE},
            {"widget": self.fastfetch_logo_type_selector, "key": "roudix.fastfetch.logo.type", "default": "ascii",
             "label": tr("Fastfetch logo type"),          "relevant": lambda de: self._fastfetch_nix_on(),
             "file": HOME_CONFIG_FILE},
            {"widget": self.fastfetch_ascii_selector,     "key": "roudix.fastfetch.logo.ascii", "default": "roudix",
             "label": tr("Fastfetch ASCII logo"),
             "relevant": lambda de: self._fastfetch_nix_on() and self.fastfetch_logo_type_selector.selected_id == "ascii",
             "file": HOME_CONFIG_FILE},
            {"widget": self.fastfetch_png_selector,       "key": "roudix.fastfetch.logo.png", "default": "roudix",
             "label": tr("Fastfetch PNG logo"),
             "relevant": lambda de: self._fastfetch_nix_on() and self.fastfetch_logo_type_selector.selected_id == "png",
             "file": HOME_CONFIG_FILE},
            {"widget": self.fastfetch_protocol_selector,  "key": "roudix.fastfetch.logo.imageProtocol", "default": "kitty-direct",
             "label": tr("Fastfetch image protocol"),
             "relevant": lambda de: self._fastfetch_nix_on() and self.fastfetch_logo_type_selector.selected_id == "png",
             "file": HOME_CONFIG_FILE},
        ]

        # Free-text entries (fastfetch footer text): compared and written like
        # the selectors, but through the Nix-escaping text helpers.
        self.extra_text_entries = [
            {"widget": self.fastfetch_footer_text_row, "key": FASTFETCH_FOOTER_TEXT_KEY,
             "default": FASTFETCH_FOOTER_TEXT_DEFAULT, "label": tr("Fastfetch footer text"),
             "relevant": lambda de: self._fastfetch_nix_on() and self._fastfetch_footer_on(),
             "file": HOME_CONFIG_FILE},
            # MangoHud FPS limits (a list of ints, hence custom read / write / normalize)
            # and the GPU / CPU overlay labels ("" = MangoHud default).
            {"widget": self.mangohud_fps_row, "key": MANGOHUD_FPS_LIMITS_KEY,
             "default": MANGOHUD_FPS_LIMITS_DEFAULT, "label": tr("MangoHud FPS limits"),
             "relevant": lambda de: self._mangohud_enabled(),
             "read": get_mangohud_fps_limits, "write": set_mangohud_fps_limits,
             "normalize": normalize_fps_limits},
            {"widget": self.mangohud_gpu_text_row, "key": MANGOHUD_GPU_TEXT_KEY,
             "default": "", "label": tr("MangoHud GPU label"),
             "relevant": lambda de: self._mangohud_enabled()},
            {"widget": self.mangohud_cpu_text_row, "key": MANGOHUD_CPU_TEXT_KEY,
             "default": "", "label": tr("MangoHud CPU label"),
             "relevant": lambda de: self._mangohud_enabled()},
        ]

        # (tag, items, group, relevant) — independent booleans. The tag keeps
        # ids unique when the groups are merged into one dict.
        self.extra_bool_groups = [
            ("zen",   self.zen_tweaks,          self.zen_tweaks_group,      lambda de: self.zen_switch.get_active()),
            ("ff",    self.firefox_tweaks,      self.firefox_tweaks_group,  lambda de: self.browser_group.switches["firefox"].get_active()),
            ("boot",  self.boot_security_toggles, self.boot_security_group, lambda de: not self._boot_is_bios()),
            ("mesa",  self.mesa_toggles,        self.mesa_group,            lambda de: True),
            ("nvdrv", self.nvidia_driver_toggles, self.nvidia_driver_group, lambda de: self._drivers_gpu_nvidia),
            ("plym",  self.plymouth_toggles,    self.plymouth_group,        lambda de: True),
            ("pw",    self.pipewire_toggles,    self.pipewire_group,        lambda de: True),
            ("tune0", self.tuning_master_items, self.tuning_master_group,   lambda de: True),
            ("tune",  self.tuning_items,        self.tuning_group,          lambda de: self._tuning_master_on()),
            ("spice", self.spicetify_toggles,   self.spicetify_group,       lambda de: self.music_player_selector.selected_id == "spotify"),
            ("ffmain", self.fastfetch_main_toggles,   self.fastfetch_main_group,   lambda de: True),
            ("ffrand", self.fastfetch_random_toggles, self.fastfetch_random_group, lambda de: self._fastfetch_nix_on()),
            ("fffoot", self.fastfetch_footer_toggles, self.fastfetch_footer_group, lambda de: self._fastfetch_nix_on()),
            ("noct",  self.noctalia_toggles,    self.noctalia_toggle_group, lambda de: self._noctalia_relevant(de)),
        ]

        # List options shown as one checkbox per allowed value.
        self.extra_list_groups = [
            {"items": UMBRIEL_DISABLED_EFFECTS, "group": self.umbriel_disabled_group,
             "key": "roudix.umbriel.disabledEffects", "label": tr("Umbriel — disabled effects"),
             "relevant": lambda de: de == "umbriel"},
            {"items": OFFICE_DICTIONARIES, "group": self.office_dictionaries_group,
             "key": "roudix.officeDictionaries", "label": tr("Office dictionaries"),
             "relevant": lambda de: True},
            # "keep_others": entries without a checkbox (theme, wallpaper, your
            # own additions) stay in the list.
            {"items": NOCTALIA_KEEP, "group": self.noctalia_keep_group,
             "key": "roudix.noctalia.guiOwned", "label": tr("Noctalia settings kept"),
             "default": NOCTALIA_GUI_OWNED_DEFAULT, "keep_others": True, "file": HOME_CONFIG_FILE,
             "relevant": lambda de: self._noctalia_relevant(de) and self._noctalia_managed()},
            {"items": NOCTALIA_MONITORS, "group": self.noctalia_monitor_group,
             "key": "roudix.noctalia.systemMonitor", "label": tr("Noctalia system monitor"),
             "file": HOME_CONFIG_FILE,
             "relevant": lambda de: self._noctalia_relevant(de) and self._noctalia_managed()},
        ]

        self._apply_host_filter()

        # ── Integrated terminal ───────────────────────────────────────────
        # Hidden by default: while no rebuild is running, this frame is
        # useless and just reserves space unnecessarily below the options
        # (the empty block you'd otherwise see). It's only revealed once a
        # rebuild actually starts (see on_apply).
        self.term_frame = Gtk.Frame()
        self.term_frame.add_css_class("card")
        self.term_frame.set_visible(False)
        term_frame = self.term_frame

        term_scroll = Gtk.ScrolledWindow()
        term_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
        term_scroll.set_size_request(-1, 180)
        term_scroll.set_vexpand(False)

        self.term_view = Gtk.TextView()
        self.term_view.set_editable(False)
        self.term_view.set_cursor_visible(False)
        self.term_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        self.term_view.set_monospace(True)
        self.term_view.set_left_margin(10)
        self.term_view.set_right_margin(10)
        self.term_view.set_top_margin(8)
        self.term_view.set_bottom_margin(8)

        # Dark terminal background via CSS
        # No custom CSS — inherit theme colors (follows dynamic accent/wallpaper)
        self.term_view.add_css_class("card")

        self.term_buf = self.term_view.get_buffer()

        # Text tags for coloured output
        # Colours are set by _apply_term_colors() (they depend on light/dark).
        self.tag_section  = self.term_buf.create_tag("section",  weight=Pango.Weight.BOLD)
        self.tag_info     = self.term_buf.create_tag("info")
        self.tag_ok       = self.term_buf.create_tag("ok")
        self.tag_error    = self.term_buf.create_tag("error")
        self.tag_warn     = self.term_buf.create_tag("warn")
        self.tag_dim      = self.term_buf.create_tag("dim")
        self._apply_term_colors(self.style_manager.get_dark())

        # Progress bar (thin, below the terminal)
        self.progress_bar = Gtk.ProgressBar()
        self.progress_bar.set_pulse_step(0.07)
        self.progress_bar.set_visible(False)

        # Status label (success / error summary)
        self.status = Gtk.Label(label="")
        self.status.set_justify(Gtk.Justification.CENTER)
        self.status.set_wrap(True)
        self.status.set_lines(2)
        self.status.set_ellipsize(Pango.EllipsizeMode.END)
        self.status.set_valign(Gtk.Align.CENTER)

        # Kept for API compatibility — no longer shown, output goes to terminal
        self.log_label = Gtk.Label(label="")
        self.log_label.set_visible(False)

        term_scroll.set_child(self.term_view)
        # Small "copy" button floating over the log (handy for bug reports).
        term_overlay = Gtk.Overlay()
        term_overlay.set_child(term_scroll)
        copy_btn = Gtk.Button(icon_name="edit-copy-symbolic")
        copy_btn.set_tooltip_text(tr("Copy log"))
        copy_btn.add_css_class("flat")
        copy_btn.add_css_class("circular")
        copy_btn.set_halign(Gtk.Align.END)
        copy_btn.set_valign(Gtk.Align.START)
        copy_btn.set_margin_top(6)
        copy_btn.set_margin_end(18)
        copy_btn.connect("clicked", self._on_copy_log)
        term_overlay.add_overlay(copy_btn)
        term_frame.set_child(term_overlay)

        # Status bar under the page: only takes room while there is something
        # to show (terminal output, progress, result message).
        status_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        status_box.set_margin_top(12)
        status_box.set_margin_bottom(12)
        status_box.set_margin_start(16)
        status_box.set_margin_end(16)
        status_box.append(term_frame)
        status_box.append(self.progress_bar)
        status_box.append(self.status)
        self._status_box = status_box
        self._content_toolbar.add_bottom_bar(status_box)

        def _refresh_status_box(*_):
            status_box.set_visible(
                self.term_frame.get_visible()
                or self.progress_bar.get_visible()
                or bool(self.status.get_label())
            )

        self.term_frame.connect("notify::visible", _refresh_status_box)
        self.progress_bar.connect("notify::visible", _refresh_status_box)
        self.status.connect("notify::label", _refresh_status_box)
        _refresh_status_box()

        self._pulse_source = None

        # ── Buttons ───────────────────────────────────────────────────────
        # Apply lives in the header bar (primary action, GNOME style). The
        # window's own close button replaces "Exit"; the button object is
        # kept (hidden) because the rebuild code toggles its sensitivity.
        self.apply_btn = Gtk.Button(label=tr("Apply & Rebuild"))
        self.apply_btn.add_css_class("suggested-action")
        self.apply_btn.connect("clicked", self.on_apply)
        self._content_header.pack_end(self.apply_btn)

        self.exit_btn = Gtk.Button(label=tr("Exit"))
        self.exit_btn.connect("clicked", lambda _: self.close())
        self.exit_btn.set_visible(False)

        self.apply_btn.set_tooltip_text(tr("Apply & Rebuild (Ctrl+Enter)"))
        self._install_shortcuts()
        self.connect("close-request", self._on_close_request)

    # ── Helpers ───────────────────────────────────────────────────────────

    # ── UX: toasts, terminal colours, shortcuts, search, close guard ──────

    def _toast(self, text: str, timeout: int = 3):
        toast = Adw.Toast.new(text)
        toast.set_timeout(timeout)
        self.toast_overlay.add_toast(toast)

    def _apply_term_colors(self, dark: bool):
        palette = TERM_COLORS["dark" if dark else "light"]
        table = self.term_buf.get_tag_table()
        for name, color in palette.items():
            tag = table.lookup(name)
            if tag is not None:
                tag.set_property("foreground", color)

    def _on_copy_log(self, _btn):
        buf = self.term_buf
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        self.get_clipboard().set(text)
        self._toast(tr("Log copied to clipboard"))

    def _install_shortcuts(self):
        controller = Gtk.ShortcutController()
        controller.set_scope(Gtk.ShortcutScope.GLOBAL)

        def add(accel, callback):
            controller.add_shortcut(Gtk.Shortcut.new(
                Gtk.ShortcutTrigger.parse_string(accel),
                Gtk.CallbackAction.new(lambda _w, _a, cb=callback: cb()),
            ))

        add("<Control>f", self._focus_search)
        add("<Control>Return|<Control>KP_Enter", self._apply_shortcut)
        add("<Control>q", lambda: (self.close(), True)[1])
        self.add_controller(controller)

    def _apply_shortcut(self):
        if self.apply_btn.get_sensitive():
            self.on_apply(self.apply_btn)
        return True

    # ── search across all options ─────────────────────────────────────────

    def _build_search_results(self):
        self._results_list = Gtk.ListBox()
        self._results_list.set_selection_mode(Gtk.SelectionMode.NONE)
        self._results_list.add_css_class("navigation-sidebar")
        self._results_list.connect("row-activated", self._on_result_activated)

        self._results_empty = Adw.StatusPage()
        self._results_empty.set_icon_name("system-search-symbolic")
        self._results_empty.set_title(tr("No results"))
        self._results_empty.set_description(tr("Try a different word."))
        self._results_empty.add_css_class("compact")
        self._results_empty.set_visible(False)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.append(self._results_list)
        box.append(self._results_empty)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        scroll.set_child(box)
        self._sidebar_stack.add_named(scroll, "results")

        self._search_entry.connect("search-changed", self._on_search_changed)
        self._search_entry.connect("activate", self._on_search_activate)
        self._search_bar.connect("notify::search-mode-enabled", self._on_search_mode)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_search_key)
        self._search_entry.add_controller(keys)

    def _focus_search(self):
        if self.split_view.get_collapsed():
            self.split_view.set_show_content(False)
        self._search_bar.set_search_mode(True)
        self._search_entry.grab_focus()
        return True

    def _on_search_mode(self, bar, _param):
        if not bar.get_search_mode():
            self._search_entry.set_text("")
            self._sidebar_stack.set_visible_child_name("categories")

    def _on_search_key(self, _ctrl, keyval, _keycode, _state):
        if keyval == Gdk.KEY_Down:
            row = self._results_list.get_row_at_index(0)
            if row is not None:
                row.grab_focus()
                return True
        return False

    def _on_search_activate(self, _entry):
        row = self._results_list.get_row_at_index(0)
        if row is not None:
            self._on_result_activated(self._results_list, row)

    def _collect_search_index(self) -> list:
        """(category id, category name, title, subtitle, row widget) for every
        option currently visible on every page. Rebuilt per query so that rows
        shown/hidden by other switches (and the per-host filter) are honoured."""
        entries = []
        for cat_id, cat_row in self._category_rows.items():
            if not cat_row.get_visible():
                continue
            page = self.content_stack.get_child_by_name(cat_id)
            if page is None:
                continue
            for w in _iter_descendants(page):
                if not isinstance(w, Adw.PreferencesRow):
                    continue
                title = _plain(w.get_title())
                if not title:
                    continue
                p, shown = w, True
                while p is not None and p is not page:
                    if not p.get_visible():
                        shown = False
                        break
                    p = p.get_parent()
                if not shown:
                    continue
                get_sub = getattr(w, "get_subtitle", None)
                subtitle = _plain(get_sub()) if get_sub else ""
                entries.append((cat_id, cat_row.category_name, title, subtitle, w))
        return entries

    def _on_search_changed(self, entry):
        query = _fold(entry.get_text().strip())
        if not query:
            self._sidebar_stack.set_visible_child_name("categories")
            return
        tokens = query.split()
        scored = []
        for order, (cat_id, cat_name, title, subtitle, widget) in enumerate(self._collect_search_index()):
            in_title = _fold(title)
            haystack = in_title + " " + _fold(subtitle) + " " + _fold(cat_name)
            if all(t in haystack for t in tokens):
                # title match > title+page match > subtitle-only match
                with_page = in_title + " " + _fold(cat_name)
                rank = (0 if all(t in in_title for t in tokens)
                        else 1 if all(t in with_page for t in tokens) else 2)
                scored.append((rank, order, cat_id, cat_name, title, widget))
        scored.sort(key=lambda s: (s[0], s[1]))

        child = self._results_list.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self._results_list.remove(child)
            child = nxt
        for _score, _order, cat_id, cat_name, title, widget in scored[:SEARCH_MAX_RESULTS]:
            row = Gtk.ListBoxRow()
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            box.set_margin_top(6)
            box.set_margin_bottom(6)
            box.set_margin_start(6)
            box.set_margin_end(6)
            name = Gtk.Label(label=title, xalign=0)
            name.set_ellipsize(Pango.EllipsizeMode.END)
            where = Gtk.Label(label=cat_name, xalign=0)
            where.add_css_class("dim-label")
            where.add_css_class("caption")
            where.set_ellipsize(Pango.EllipsizeMode.END)
            box.append(name)
            box.append(where)
            row.set_child(box)
            row._target = (cat_id, widget)
            self._results_list.append(row)
        self._results_empty.set_visible(not scored)
        self._sidebar_stack.set_visible_child_name("results")

    def _on_result_activated(self, _listbox, row):
        target = getattr(row, "_target", None)
        if target is None:
            return
        cat_id, widget = target
        self.category_list.select_row(self._category_rows[cat_id])
        self.split_view.set_show_content(True)
        # An option inside a collapsed expander must be revealed first.
        p = widget.get_parent()
        while p is not None:
            if isinstance(p, Adw.ExpanderRow):
                p.set_expanded(True)
            p = p.get_parent()

        def _reveal():
            # Scroll first by hand: rows inside a disabled group can't take
            # focus, so relying on focus-follows-scroll isn't enough.
            pt = widget.translate_coordinates(self.content_scroll, 0, 0)
            if pt is not None:
                view_h = self.content_scroll.get_height()
                if pt[1] < 0 or pt[1] + widget.get_height() > view_h:
                    adj = self.content_scroll.get_vadjustment()
                    adj.set_value(adj.get_value() + pt[1] - (view_h - widget.get_height()) / 2)
            widget.grab_focus()
            widget.add_css_class("roudix-flash")
            GLib.timeout_add(1600, lambda: (widget.remove_css_class("roudix-flash"), False)[1])
            return False
        GLib.timeout_add(120, _reveal)

    # ── close guard ───────────────────────────────────────────────────────

    def _on_close_request(self, _win):
        if self._close_confirmed:
            return False

        if self._rebuilding:
            dialog = Adw.AlertDialog()
            dialog.set_heading(tr("Rebuild in progress"))
            dialog.set_body(tr("Closing this window now may interrupt the rebuild. "
                               "It's safer to wait until it finishes."))
            dialog.add_response("stay", tr("Keep Open"))
            dialog.add_response("close", tr("Close Anyway"))
            dialog.set_response_appearance("close", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.set_default_response("stay")
            dialog.set_close_response("stay")
            dialog.connect("response", self._on_close_response)
            dialog.present(self)
            return True

        try:
            dirty = bool(self.on_apply(None, dry_run=True))
        except Exception:
            log.exception("Could not check for unapplied changes.")
            dirty = False
        if not dirty:
            return False

        dialog = Adw.AlertDialog()
        dialog.set_heading(tr("Discard unapplied changes?"))
        dialog.set_body(tr("You changed some options but haven't applied them yet."))
        dialog.add_response("stay", tr("Keep Editing"))
        dialog.add_response("discard", tr("Discard"))
        dialog.add_response("apply", tr("Apply…"))
        dialog.set_response_appearance("discard", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_response_appearance("apply", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("apply")
        dialog.set_close_response("stay")
        dialog.connect("response", self._on_close_response)
        dialog.present(self)
        return True

    def _on_close_response(self, _dialog, response):
        if response in ("close", "discard"):
            self._close_confirmed = True
            self.close()
        elif response == "apply":
            self.on_apply(self.apply_btn)

    # ── rebuild bookkeeping ───────────────────────────────────────────────

    def _rebuild_finished(self):
        """Runs on the main thread once the rebuild thread is done."""
        self._rebuilding = False
        # A rebuild takes minutes: if the user went elsewhere, tell them.
        if not self.is_active():
            if self._rebuild_ok:
                note = Gio.Notification.new(tr("Rebuild finished"))
                note.set_body(tr("Restart to apply your changes.")
                              if self._rebuild_mode == "boot"
                              else tr("Your changes are applied."))
            else:
                note = Gio.Notification.new(tr("Rebuild failed"))
                note.set_body(tr("Open the app to see the log."))
            note.set_default_action("app.present")
            app = self.get_application()
            if app is not None:
                app.send_notification("rebuild-done", note)
        return False

    def _term_append(self, text: str, tag_name: str = "info"):
        """Append a line to the integrated terminal (must be called from the main thread)."""
        buf = self.term_buf
        end_iter = buf.get_end_iter()
        tag = buf.get_tag_table().lookup(tag_name)
        if tag:
            buf.insert_with_tags(end_iter, text + "\n", tag)
        else:
            buf.insert(end_iter, text + "\n")
        # Auto-scroll to bottom
        adj = self.term_view.get_parent().get_vadjustment()
        adj.set_value(adj.get_upper() - adj.get_page_size())

    def _term_clear(self):
        self.term_buf.set_text("")

    def _pick_tag(self, line: str) -> str:
        lo = line.lower()
        if line.startswith("="):
            return "section"
        if any(w in lo for w in ("error", "failed", "✗", "fail")):
            return "error"
        if any(w in lo for w in ("warning", "warn")):
            return "warn"
        if any(w in lo for w in ("done", "success", "✓", "completed", "ok")):
            return "ok"
        if line.startswith("Running") or line.startswith("Checking"):
            return "dim"
        return "info"

    def _start_progress(self):
        self.progress_bar.set_visible(True)
        self.status.set_label("")
        if self._pulse_source is None:
            self._pulse_source = GLib.timeout_add(80, self._do_pulse)

    def _do_pulse(self):
        self.progress_bar.pulse()
        return True

    def _stop_progress(self):
        if self._pulse_source is not None:
            GLib.source_remove(self._pulse_source)
            self._pulse_source = None
        self.progress_bar.set_visible(False)

    # ── per-host option filter (see host_listed_options) ─────────────────
    @staticmethod
    def _make_hideable(widget):
        """Several _update_* callbacks keep calling widget.set_visible(...)
        depending on other answers; wrap it so a widget hidden because the
        host doesn't list its option stays hidden whatever they ask for."""
        if getattr(widget, "_host_hideable", False):
            return
        original = widget.set_visible
        widget._host_hidden = False
        widget._host_original_set_visible = original
        widget._host_hideable = True
        widget.set_visible = lambda visible, _w=widget, _o=original: _o(False if _w._host_hidden else visible)

    def _host_hide(self, widget, hidden: bool):
        if widget is None:
            return
        self._make_hideable(widget)
        widget._host_hidden = hidden
        if hidden:
            widget._host_original_set_visible(False)

    def _apply_host_filter(self):
        """Hide the widgets/pages whose option isn't listed in
        hosts/<host>/local.nix.example (only for hosts carrying the
        `only-listed` marker). Hidden widgets keep the value read from
        local.nix, so on_apply() sees no change for them and never writes
        anything for them."""
        if HOST_LISTED is None:
            return
        scratchpad_keys = [scratchpad_option_key(d) for d in SCRATCHPAD_SUPPORTED_DE]
        latest_keys = [latest_option_key(c) for c in sorted(LATEST_DE_IDS | LATEST_SHELL_IDS)]
        zen_mod_keys = ["roudix.zen.mods", "roudix.zen.sine.mods"]
        # category -> [(widget, shown)]
        pages = {
            "desktop": [
                # switcherChoices: the host offers a desktop choice even though
                # its local.nix.example keeps the line "fixed" for the installer.
                (self.de_selector,     host_lists("roudix.desktop.type") or bool(switcher_desktops())),
                (self.shell_selector,  host_lists("roudix.desktop.shell")),
                (self.app_style_selector, host_lists("roudix.desktop.appStyle")),
                (self.scratchpad_row,  host_lists(*scratchpad_keys)),
                (self.scratchpad_note, host_lists(*scratchpad_keys)),
                (self.theme_row,       host_lists(*ROUDIX_THEME_KEYS.values())),
                (self.latest_group,    host_lists(*latest_keys)),
                (self.umbriel_effects_selector, host_lists("roudix.umbriel.effects")),
                (self.umbriel_disabled_group,   host_lists("roudix.umbriel.disabledEffects")),
                (self.umbriel_disabled_note,    host_lists("roudix.umbriel.disabledEffects")),
            ],
            "gaming": [
                (self.gaming_header,       host_lists("roudix.gaming.enable")),
                (self.gaming_sep,          host_lists("roudix.gaming.enable")),
                (self.gaming_apps_group,   bool(self.gaming_apps)),
                (self.gaming_extras_label, bool(self.gaming_extras)),
                (self.gaming_extras_group, bool(self.gaming_extras)),
                (self.mangohud_preset_selector, host_lists("roudix.gaming.mangohud.defaultPreset")),
                (self.mangohud_extra_group, host_lists(MANGOHUD_FPS_LIMITS_KEY, MANGOHUD_GPU_TEXT_KEY,
                                                       MANGOHUD_CPU_TEXT_KEY)),
            ],
            "content_creation": [
                (self.cc_master_row,           host_lists("roudix.contentCreation.enable")),
                (self.cc_group,                bool(self.cc_toggles)),
                (self.obs_plugins_group,       bool(self.obs_plugins)),
                (self.video_editor_selector,   host_lists("roudix.contentCreation.videoEditor")),
            ],
            "editor":      [(self.editor_selector,      host_lists("roudix.editor"))],
            "terminal":    [(self.terminal_selector,    host_lists("roudix.terminal"))],
            "browser": [
                (self.browser_group,         host_lists("roudix.browsers")),
                (self.zen_row,               host_lists("roudix.zen.enable")),
                (self.zen_variant_selector,  host_lists("roudix.zen.variant")),
                (self.sine_row,              host_lists("roudix.zen.sine.enable")),
                (self.sine_note,             host_lists(*zen_mod_keys)),
                (self.zen_mods_group,        host_lists(*zen_mod_keys)),
                (self.zen_mods_placeholder,  host_lists(*zen_mod_keys)),
                (self.zen_tweaks_group,      bool(self.zen_tweaks)),
                (self.zen_profile_selector,  host_lists("roudix.zen.tweaks.profile")),
                (self.firefox_tweaks_group,  bool(self.firefox_tweaks)),
                (self.firefox_profile_selector, host_lists("roudix.firefox.tweaks.profile")),
            ],
            "login_shell": [(self.login_shell_selector, host_lists("roudix.shell"))],
            "filemanager": [(self.filemanager_selector, host_lists("roudix.fileManager"))],
            "default_apps": [
                (self.default_apps_note,           host_lists("roudix.defaultApps.browser", "roudix.defaultApps.textEditor")),
                (self.default_browser_selector,    host_lists("roudix.defaultApps.browser")),
                (self.default_texteditor_selector, host_lists("roudix.defaultApps.textEditor")),
            ],
            "chat": [
                (self.matrix_selector,   host_lists("roudix.matrixClient")),
                (self.discord_selector,  host_lists("roudix.discord")),
                (self.telegram_selector, host_lists("roudix.telegram")),
            ],
            "apps": [
                (self.apps_group,             bool(self.apps_toggles)),
                (self.fluxer_channel_selector, host_lists("roudix.apps.fluxer.channel")),
                (self.video_player_selector,  host_lists("roudix.videoPlayer")),
                (self.torrent_client_selector, host_lists("roudix.torrentClient")),
                (self.music_player_selector,  host_lists("roudix.musicPlayer")),
                (self.mail_client_selector,   host_lists("roudix.mailClient")),
                (self.password_manager_selector, host_lists("roudix.passwordManager")),
                (self.office_selector,           host_lists("roudix.office")),
                (self.office_dictionaries_group, host_lists("roudix.officeDictionaries")),
                (self.spicetify_theme_selector,  host_lists("roudix.spicetify.theme")),
                (self.spicetify_group,           bool(self.spicetify_toggles)),
            ],
            "drivers": [
                (self.mesa_group,              bool(self.mesa_toggles)),
                (self.mesa_source_selector,    host_lists("roudix.mesa.gitSource", "roudix.mesa.useGit")),
                (self.nvidia_driver_group,     bool(self.nvidia_driver_toggles) and self._drivers_gpu_nvidia),
                (self.nvidia_source_selector,  host_lists("hardware.nvidiaDriverSource", "hardware.myGpu") and self._drivers_gpu_nvidia),
                (self.nvidia_branch_selector,  host_lists("hardware.nvidiaLegacyBranch", "hardware.nvidiaLegacy") and self._drivers_gpu_nvidia),
                (self.nvidia_driver_note,      self._drivers_gpu_nvidia),
            ],
            "system": [
                (self.system_group,     bool(self.system_toggles)),
                (self.rgb_selector,     host_lists("roudix.rgb")),
                (self.branch_selector,  host_lists("roudix.autoupdate.branch")),
                (self.autoupdate_interval_selector, host_lists("roudix.autoupdate.interval")),
                (self.boot_aspect_selector, host_lists("roudix.boot.wallpaperAspect")),
                (self.boot_aspect_note,     host_lists("roudix.boot.wallpaperAspect")),
                (self.boot_resolution_selector, host_lists("roudix.boot.menuResolution")),
                (self.boot_resolution_note,     host_lists("roudix.boot.menuResolution")),
                (self.plymouth_selector,        host_lists("roudix.boot.plymouth.theme")),
                (self.plymouth_group,           bool(self.plymouth_toggles)),
                (self.laptop_backend_selector,  host_lists("roudix.laptop.backend")),
                (self.boot_security_group,      bool(self.boot_security_toggles)),
                (self.eac_vendor_selector,      host_lists("roudix.boot.eac.vendor")),
                (self.boot_security_note,       bool(self.boot_security_toggles)),
                (self.pipewire_group,      bool(self.pipewire_toggles)),
                (self.tuning_master_group, bool(self.tuning_master_items)),
                (self.tuning_group,        bool(self.tuning_items)),
            ],
            "noctalia": [
                (self.noctalia_template_selector, host_lists("roudix.noctalia.template")),
                (self.noctalia_mode_selector,     host_lists("roudix.noctalia.mode")),
                (self.noctalia_screen_selector,   host_lists("roudix.noctalia.output")),
                (self.noctalia_toggle_group,      bool(self.noctalia_toggles) and host_lists("roudix.noctalia.brandingDefaults")),
                (self.noctalia_keep_group,        host_lists("roudix.noctalia.guiOwned")),
                (self.noctalia_feature_group,     host_lists(*[f"roudix.noctalia.features.{f}" for f, _t in NOCTALIA_FEATURES])),
                (self.noctalia_monitor_group,     host_lists("roudix.noctalia.systemMonitor")),
                (self.noctalia_save_group,        host_lists("roudix.noctalia.template")),
                (self.noctalia_manage_group,      bool(self.noctalia_manage_rows) and host_lists("roudix.noctalia.template")),
                (self.noctalia_note,              host_lists("roudix.noctalia.template", "roudix.noctalia.mode")),
            ],
            "integration": [(self.integration_selector, host_lists("roudix.desktopIntegration"))],
            "icon_theme":  [(self.icon_theme_selector,      host_lists("roudix.iconTheme")),
                            (self.icon_theme_install_group, host_lists("roudix.iconThemeInstall")),
                            (self.icon_theme_install_note,  host_lists("roudix.iconThemeInstall"))],
        }
        for cat_id, widgets in pages.items():
            for widget, shown in widgets:
                self._host_hide(widget, not shown)
            row = self._category_rows[cat_id]
            page_hidden = not any(shown for _w, shown in widgets)
            self._host_hide(row, page_hidden)
            if cat_id == "gaming":
                self._host_hide(self.gaming_counter_label, page_hidden)

        # Land on the first page that is still there.
        selected = self.category_list.get_selected_row()
        if selected is None or getattr(selected, "_host_hidden", False):
            for cat_id in pages:
                row = self._category_rows[cat_id]
                if row.get_visible() and not getattr(row, "_host_hidden", False):
                    self.category_list.select_row(row)
                    break

    def _set_page_title(self, row):
        self.content_title.set_title(row.category_name)
        self._content_page.set_title(row.category_name)

    def _on_category_selected(self, listbox, row):
        if row is None:
            return
        self.content_stack.set_visible_child_name(row.category_id)
        self._set_page_title(row)
        self.split_view.set_show_content(True)
        # Safety net: forces the ScrolledWindow to re-measure against the
        # newly shown page rather than keeping the (potentially larger)
        # previous page's allocation.
        self.content_scroll.queue_resize()

    def _on_gaming_master_toggled(self, sw, _param):
        active = sw.get_active()
        self.gaming_apps_group.set_sensitive(active)
        self._update_gaming_counter()
        self._update_mangohud_selector()

    def _mangohud_enabled(self) -> bool:
        """The MangoHud level only means something with Gaming on and MangoHud ticked."""
        sw = self.gaming_apps_group.switches.get("mangohud")
        return self.gaming_master_switch.get_active() and (sw is None or sw.get_active())

    def _update_mangohud_selector(self):
        self.mangohud_preset_selector.set_sensitive(self._mangohud_enabled())
        self.mangohud_extra_group.set_sensitive(self._mangohud_enabled())

    def _update_gaming_counter(self):
        if not self.gaming_master_switch.get_active():
            self.gaming_counter_label.set_label(tr("Gaming disabled"))
            return
        states = self.gaming_apps_group.get_states()
        enabled = sum(1 for v in states.values() if v)
        self.gaming_counter_label.set_label(
            tr("{enabled}/{len} gaming apps enabled").format(enabled=enabled, len=len(states))
        )

    def _noctalia_relevant(self, de_id: str) -> bool:
        """The Noctalia page only means something with Noctalia as graphical
        shell on a compositor that supports it."""
        return de_id in NOCTALIA_SUPPORTED_DE and self.shell_selector.selected_id == "noctalia"

    def _noctalia_uses_screen(self) -> bool:
        return noctalia_template_uses_screen(self.noctalia_template_selector.selected_id)

    def _update_noctalia_options(self):
        """Screen choice only for templates placing widgets; the keep list only
        where something gets reset (Home Manager mode)."""
        self.noctalia_screen_selector.set_visible(self._noctalia_uses_screen())
        managed = self._noctalia_managed()
        self.noctalia_keep_group.set_visible(managed)
        # copied once in the traditional mode: toggles would do nothing there
        if hasattr(self, "noctalia_feature_group"):
            self.noctalia_feature_group.set_visible(managed)
            self.noctalia_monitor_group.set_visible(managed)

    def _noctalia_managed(self) -> bool:
        return self.noctalia_mode_selector.selected_id == "home-manager"

    def _save_noctalia_template(self, source: str = None):
        name = self.noctalia_save_row.get_text().strip()
        try:
            command = ["roudix-noctalia-save", name] + (["--from", source] if source else [])
            r = subprocess.run(command, capture_output=True, text=True, timeout=30)
            ok, message = r.returncode == 0, (r.stdout if r.returncode == 0 else r.stderr).strip()
        except (OSError, subprocess.SubprocessError) as e:
            ok, message = False, str(e)
        if ok:
            for item in noctalia_template_items():
                self.noctalia_template_selector.add_item(item)
            self.noctalia_save_row.set_text("")
            self._refresh_noctalia_manage()
        self.noctalia_save_group.set_description(GLib.markup_escape_text(message))

    def _refresh_noctalia_manage(self):
        """One row per template of yours; the group is hidden without any."""
        for row in self.noctalia_manage_rows:
            self.noctalia_manage_group.remove(row)
        self.noctalia_manage_rows = []
        try:
            names = sorted(n for n in os.listdir(NOCTALIA_USER_TEMPLATES_DIR)
                           if os.path.isdir(os.path.join(NOCTALIA_USER_TEMPLATES_DIR, n)))
        except OSError:
            names = []
        for name in names:
            row = Adw.ActionRow(title=GLib.markup_escape_text(name))
            for icon, tooltip, action in (
                    ("document-edit-symbolic", tr("Rename"), self._ask_rename_noctalia),
                    ("user-trash-symbolic", tr("Remove"), self._ask_remove_noctalia)):
                button = Gtk.Button(icon_name=icon, tooltip_text=tooltip, valign=Gtk.Align.CENTER)
                button.add_css_class("flat")
                button.connect("clicked", lambda _b, a=action, n=name: a(n))
                row.add_suffix(button)
            self.noctalia_manage_group.add(row)
            self.noctalia_manage_rows.append(row)
        self.noctalia_manage_group.set_visible(bool(names))

    def _noctalia_dialog(self, heading: str, body: str, label: str, appearance, on_confirm, entry=None):
        dialog = Adw.AlertDialog(heading=heading, body=body)
        if entry:
            dialog.set_extra_child(entry)
        dialog.add_response("cancel", tr("Cancel"))
        dialog.add_response("ok", label)
        dialog.set_response_appearance("ok", appearance)
        dialog.set_close_response("cancel")
        dialog.connect("response", lambda _d, r: r == "ok" and on_confirm())
        dialog.present(self)

    def _ask_rename_noctalia(self, name: str):
        entry = Gtk.Entry(text=name)
        self._noctalia_dialog(
            tr("Rename template"), name, tr("Rename"), Adw.ResponseAppearance.SUGGESTED,
            lambda: self._manage_noctalia_template(name, entry.get_text().strip()), entry)

    def _ask_remove_noctalia(self, name: str):
        self._noctalia_dialog(
            tr("Remove template?"), name, tr("Remove"), Adw.ResponseAppearance.DESTRUCTIVE,
            lambda: self._manage_noctalia_template(name))

    def _manage_noctalia_template(self, name: str, new: str = None):
        """new=None removes the template, else renames it."""
        if new == name:
            return
        try:
            command = ["roudix-noctalia-save", name] + (["--remove"] if new is None else [f"--rename={new}"])
            r = subprocess.run(command, capture_output=True, text=True, timeout=30)
            ok, message = r.returncode == 0, (r.stdout if r.returncode == 0 else r.stderr).strip()
        except (OSError, subprocess.SubprocessError) as e:
            ok, message = False, str(e)
        if ok:
            selector = self.noctalia_template_selector
            selected = selector.selected_id
            if selected == name:
                selected = new or "roudix"
            # rebuild the rows: a removed override gives Roudix's entry back
            selector.sync_items([i for i in noctalia_template_items() if i["id"] != name])
            for item in noctalia_template_items():
                selector.add_item(item)
            if selected in selector.rows:
                selector.rows[selected].set_active(True)
            self._refresh_noctalia_manage()
            self._update_noctalia_options()
        self.noctalia_save_group.set_description(GLib.markup_escape_text(message))

    def _update_noctalia_visibility(self):
        """Hide the Noctalia page unless Noctalia is the selected shell (on a
        supported compositor) and fall back to Desktop if it was selected."""
        supported = self._noctalia_relevant(self.de_selector.selected_id)
        row = self._category_rows["noctalia"]
        row.set_visible(supported)
        if not supported and self.category_list.get_selected_row() is row:
            self.category_list.select_row(self._category_rows["desktop"])

    def _update_integration_visibility(self, de_id: str):
        """Cache la page Integration pour gnome/kde (sans effet dessus) et
        retombe sur Desktop si elle était sélectionnée."""
        supported = de_id in DESKTOP_INTEGRATION_SUPPORTED_DE
        row = self._category_rows["integration"]
        row.set_visible(supported)
        if not supported and self.category_list.get_selected_row() is row:
            self.category_list.select_row(self._category_rows["desktop"])

    def _default_browser_items(self) -> list:
        """Choices for the default browser: "automatic" plus the browsers
        currently ticked on the Browser page (and Zen when it is on)."""
        items = [{"id": DEFAULT_APP_AUTO, "name": tr("Automatic"),
                  "subtitle": tr("The first browser ticked on the Browser page (or Zen if it is the only one)")}]
        states = self.browser_group.get_states()
        items += [{"id": b["id"], "name": b["name"], "subtitle": ""}
                  for b in BROWSERS if states.get(b["id"])]
        if self.zen_switch.get_active():
            items.append({"id": "zen", "name": "Zen Browser", "subtitle": ""})
        return items

    def _sync_default_browser_items(self, *_args):
        """A browser was ticked/unticked (or Zen toggled): reconcile the list.
        A browser that disappears while selected falls back to "automatic"."""
        self.default_browser_selector.sync_items(self._default_browser_items())

    def _update_default_apps_visibility(self, de_id: str):
        """Cache la page Default Apps pour gnome/kde/cinnamon/cosmic (leur
        panneau natif s'en charge) et retombe sur Desktop si elle était
        sélectionnée."""
        supported = de_id in DEFAULT_APPS_SUPPORTED_DE
        row = self._category_rows["default_apps"]
        row.set_visible(supported)
        if not supported and self.category_list.get_selected_row() is row:
            self.category_list.select_row(self._category_rows["desktop"])

    def _update_filemanager_visibility(self, de_id: str):
        """Cache la page File Manager pour gnome/kde (sans effet dessus) et
        retombe sur Desktop si elle était sélectionnée."""
        supported = de_id in FILE_MANAGER_SUPPORTED_DE
        row = self._category_rows["filemanager"]
        row.set_visible(supported)
        if not supported and self.category_list.get_selected_row() is row:
            self.category_list.select_row(self._category_rows["desktop"])

    def _update_icon_theme_visibility(self, de_id: str):
        """The Icon Theme page is there on every desktop: the list of themes to
        install (roudix.iconThemeInstall) is for everyone, while the default
        theme switch (roudix.iconTheme) only means something on niri /
        Hyprland / MangoWC / Umbriel. The other desktops keep their own
        native icon picker for the theme in use."""
        wm = de_id in DESKTOP_INTEGRATION_SUPPORTED_DE
        for w in self.icon_theme_wm_widgets:
            w.set_visible(wm)

    def _fluxer_enabled(self) -> bool:
        sw = self.apps_group.switches.get("fluxer")
        return False if sw is None else sw.get_active()

    def _update_fluxer_visibility(self):
        """The Fluxer channel only means something while Fluxer is enabled."""
        self.fluxer_channel_selector.set_visible(self._fluxer_enabled())

    def _update_spicetify_visibility(self):
        """Spicetify settings only mean something with Spotify as music player."""
        show = self.music_player_selector.selected_id == "spotify"
        self.spicetify_theme_selector.set_visible(show)
        self.spicetify_group.set_visible(show)

    @staticmethod
    def _boot_is_bios() -> bool:
        """Legacy BIOS machine (booted without /sys/firmware/efi, or installed with
        roudix.boot.biosDevice): Secure Boot and the EAC entry are UEFI-only."""
        return (not os.path.exists("/sys/firmware/efi")
                or get_active_string_option("roudix.boot.biosDevice", "") != "")

    @staticmethod
    def _boot_is_limine() -> bool:
        """Only Limine shows a wallpaper (default bootloader of Roudix)."""
        return get_active_string_option("roudix.boot.bootloader", "limine") == "limine"

    @staticmethod
    def _boot_has_wallpaper() -> bool:
        """Only Limine draws the boot wallpaper (systemd-boot has none)."""
        return get_active_string_option("roudix.boot.bootloader", "limine") == "limine"

    def _mesa_git_on(self) -> bool:
        sw = self.mesa_group.switches.get("mesaGit")
        return sw is not None and sw.get_active()

    def _nvidia_legacy_on(self) -> bool:
        sw = self.nvidia_driver_group.switches.get("nvidiaLegacy")
        return sw is not None and sw.get_active()

    def _sync_nvidia_exclusive(self, *_args):
        """The legacy drivers (580 / 470 / 390) are closed-source and always built locally, so the
        open modules (Turing and newer) and the beta driver do not apply to them, and the open
        modules cannot drive a legacy card. Legacy on greys out open + beta and enables the branch
        choice; open modules on greys out the legacy switch. Nothing is switched here, only greyed:
        the legacy switch stays usable while it is on, so the two can never block each other."""
        sw = self.nvidia_driver_group.switches
        legacy, opn, beta = sw.get("nvidiaLegacy"), sw.get("nvidiaOpen"), sw.get("nvidiaBeta")
        legacy_on = legacy is not None and legacy.get_active()
        for other in (opn, beta):
            if other is not None:
                other.set_sensitive(not legacy_on)
        if legacy is not None:
            legacy.set_sensitive(legacy_on or not (opn is not None and opn.get_active()))
        self.nvidia_branch_selector.set_sensitive(legacy_on)
        # A legacy driver is always built locally from nixpkgs: the driver source has no say
        self.nvidia_source_selector.set_sensitive(not legacy_on)

    def _eac_enabled(self) -> bool:
        sw = self.boot_security_group.switches.get("eac")
        return False if sw is None else sw.get_active()

    @staticmethod
    def _set_toggle_row_sensitive(group, item_id: str, sensitive: bool):
        """Grey out (not hide) one row of a ToggleListGroup."""
        sw = group.switches.get(item_id)
        if sw is None:
            return
        row = sw.get_ancestor(Adw.ActionRow)
        (row or sw).set_sensitive(sensitive)

    def _update_mitigations_cascade(self):
        """The Copy Fail / Dirty Frag blacklists only act while the CVE
        mitigations master switch is on."""
        sw = self.system_group.switches.get("mitigations")
        on = True if sw is None else sw.get_active()
        for item_id in ("blacklistCopyFail", "blacklistDirtyFrag"):
            self._set_toggle_row_sensitive(self.system_group, item_id, on)

    def _laptop_enabled(self) -> bool:
        sw = self.system_group.switches.get("laptop")
        return False if sw is None else sw.get_active()

    def _update_laptop_backend_visibility(self):
        """TLP vs tuned only means something on a laptop."""
        self.laptop_backend_selector.set_visible(self._laptop_enabled())

    def _fastfetch_nix_on(self) -> bool:
        sw = self.fastfetch_main_group.switches.get("fastfetchNix")
        return True if sw is None else sw.get_active()

    def _fastfetch_footer_on(self) -> bool:
        sw = self.fastfetch_footer_group.switches.get("footer")
        return True if sw is None else sw.get_active()

    def _update_fastfetch_visibility(self):
        """With the Roudix config off, fastfetch keeps the user's own file and
        none of the options apply; the ASCII / PNG choices follow the logo type."""
        on = self._fastfetch_nix_on()
        png = self.fastfetch_logo_type_selector.selected_id == "png"
        self.fastfetch_preset_selector.set_visible(on)
        self.fastfetch_tracker_selector.set_visible(on)
        self.fastfetch_footer_group.set_visible(on)
        self.fastfetch_footer_text_group.set_visible(on and self._fastfetch_footer_on())
        self.fastfetch_logo_type_selector.set_visible(on)
        random_sw = self.fastfetch_random_group.switches.get("fastfetchRandom")
        random = random_sw is not None and random_sw.get_active()
        self.fastfetch_random_group.set_visible(on)
        self.fastfetch_ascii_selector.set_visible(on and not png and not random)
        self.fastfetch_png_selector.set_visible(on and png and not random)
        self.fastfetch_protocol_selector.set_visible(on and png)

    def _update_plymouth_cascade(self):
        """The theme and the quiet switch only act while the splash is on."""
        sw = self.plymouth_group.switches.get("enable")
        on = True if sw is None else sw.get_active()
        self.plymouth_selector.set_sensitive(on)
        self._set_toggle_row_sensitive(self.plymouth_group, "quiet", on)

    def _update_boot_security_visibility(self):
        """Secure Boot signing works with Limine and systemd-boot; the EAC entry
        is Limine-only, and its kernel choice only matters while it is on."""
        limine = self._boot_is_limine()
        if self._boot_is_bios():
            # Legacy BIOS: no Secure Boot, so none of these options exist.
            self.boot_security_group.set_visible(False)
            self.boot_security_note.set_visible(False)
            self.eac_vendor_selector.set_visible(False)
            return
        eac_sw = self.boot_security_group.switches.get("eac")
        if eac_sw is not None:
            eac_row = eac_sw.get_ancestor(Adw.ActionRow)
            if eac_row is not None:
                eac_row.set_visible(limine)
            if not limine:
                eac_sw.set_active(False)
        # Dependants: greyed out while their parent switch is off; the
        # boot-order entry belongs to the (Limine-only) EAC entry.
        sb_sw = self.boot_security_group.switches.get("secureBoot")
        self._set_toggle_row_sensitive(
            self.boot_security_group, "autoKeys", True if sb_sw is None else sb_sw.get_active())
        order_sw = self.boot_security_group.switches.get("eacBootOrder")
        if order_sw is not None:
            order_row = order_sw.get_ancestor(Adw.ActionRow)
            if order_row is not None:
                order_row.set_visible(limine)
            if not limine:
                order_sw.set_active(False)
        self._set_toggle_row_sensitive(
            self.boot_security_group, "eacBootOrder", self._eac_enabled())
        self.boot_security_group.set_visible(bool(self.boot_security_toggles))
        self.boot_security_note.set_visible(bool(self.boot_security_toggles))
        self.eac_vendor_selector.set_visible(limine and self._eac_enabled())

    def _tuning_master_on(self) -> bool:
        sw = self.tuning_master_group.switches.get("enable")
        return True if sw is None else sw.get_active()

    def _update_tuning_cascade(self):
        """The per-block tuning switches only act while the master is on."""
        self.tuning_group.set_sensitive(self._tuning_master_on())

    def _update_latest_group_visibility(self):
        self.latest_group.set_visible(
            self.latest_de_row.get_visible() or self.latest_shell_row.get_visible()
        )

    def _update_latest_de_row(self):
        """Compositor switch: shown only for a compositor that has a flake
        version (niri, mangowc, umbriel). Reloads that compositor's value."""
        de = self.de_selector.selected_id
        visible = de in LATEST_DE_IDS
        self.latest_de_row.set_visible(visible)
        if visible:
            self.latest_de_label.set_label(latest_switch_label(de))
            self.latest_de_switch.set_active(get_bool_option(latest_option_key(de), False))
        self._update_latest_group_visibility()

    def _app_style_relevant(self, de):
        return de in SHELL_SUPPORTED_DE and self.shell_selector.selected_id in APP_STYLE_SHELLS

    def _update_app_style_visibility(self):
        self.app_style_selector.set_visible(
            self._app_style_relevant(self.de_selector.selected_id)
            and (HOST_LISTED is None or host_lists("roudix.desktop.appStyle")))

    def _update_latest_shell_row(self):
        """Shell switch: shown only while the selected compositor supports a
        shell and the selected shell has a flake version."""
        de = self.de_selector.selected_id
        shell = self.shell_selector.selected_id
        visible = de in SHELL_SUPPORTED_DE and shell in LATEST_SHELL_IDS
        self.latest_shell_row.set_visible(visible)
        if visible:
            self.latest_shell_label.set_label(latest_switch_label(shell))
            self.latest_shell_switch.set_active(get_bool_option(latest_option_key(shell), False))
        self._update_latest_group_visibility()

    def _on_shell_selected(self):
        """Shell changed: refresh the flake-version switch and the file
        managers that depend on the shell (Luciole needs Noctalia, Dux Files DMS)."""
        self._update_latest_shell_row()
        self._update_app_style_visibility()
        self._sync_filemanager_items()
        self._update_noctalia_visibility()

    def _sync_filemanager_items(self):
        """Reconcile the file manager list with the selected shell. If Luciole
        was selected and the shell stops being Noctalia, the selection falls
        back to the first remaining entry (Nautilus)."""
        self.filemanager_selector.sync_items(
            file_managers_for_shell(self.shell_selector.selected_id)
        )

    def _on_de_toggled(self, check, *_):
        """Affiche/cache le shell selector et met à jour la liste selon le DE choisi."""
        new_de  = self.de_selector.selected_id
        visible = new_de in SHELL_SUPPORTED_DE
        self.shell_selector.set_visible(visible)
        self._update_integration_visibility(new_de)
        self._update_filemanager_visibility(new_de)
        self._update_default_apps_visibility(new_de)
        self._update_icon_theme_visibility(new_de)

        scratchpad_visible = new_de in SCRATCHPAD_SUPPORTED_DE
        self.scratchpad_row.set_visible(scratchpad_visible)
        self.scratchpad_note.set_visible(scratchpad_visible)
        if scratchpad_visible:
            # Reload this DE's own persisted value rather than carrying
            # over whatever the switch showed for the previous DE —
            # mangowc and umbriel each have their own independent option.
            self.scratchpad_note.set_label(SCRATCHPAD_NOTE[new_de])
            self.scratchpad_switch.set_active(get_bool_option(scratchpad_option_key(new_de), False))

        self.theme_row.set_visible(new_de in ROUDIX_THEME_KEYS
                                   and host_lists(*ROUDIX_THEME_KEYS.values()))
        if new_de in ROUDIX_THEME_KEYS:
            self.theme_switch.set_active(get_bool_option(ROUDIX_THEME_KEYS[new_de], True))

        umbriel_on = new_de == "umbriel"
        self.umbriel_effects_selector.set_visible(umbriel_on)
        self.umbriel_disabled_group.set_visible(umbriel_on)
        self.umbriel_disabled_note.set_visible(umbriel_on)

        self._update_latest_de_row()

        if not visible:
            self._update_app_style_visibility()
            self._update_latest_shell_row()
            self._update_noctalia_visibility()
            return

        # Reconciles the displayed shell list with the ones expected for
        # this DE (e.g.: Hyprland → Noctalia/DMS + Caelestia, any other
        # compositor → Noctalia/DMS)
        self.shell_selector.sync_items(shells_for_de(new_de))
        self._update_app_style_visibility()
        self._update_latest_shell_row()
        self._sync_filemanager_items()
        self._update_noctalia_visibility()

        log.debug(
            "DE changed to '%s' — shell selector updated (shells: %s)",
            new_de,
            [item["id"] for item in shells_for_de(new_de)],
        )

    def on_theme_changed(self, style_manager, _param):
        dark = style_manager.get_dark()
        log.debug("Theme changed — dark: %s", dark)
        self._apply_term_colors(dark)
        self.de_selector.update_icons(dark)
        self.shell_selector.update_icons(dark)
        self.integration_selector.update_icons(dark)
        self.editor_selector.update_icons(dark)
        self.terminal_selector.update_icons(dark)
        self.login_shell_selector.update_icons(dark)
        self.filemanager_selector.update_icons(dark)
        self.matrix_selector.update_icons(dark)
        self.discord_selector.update_icons(dark)
        self.telegram_selector.update_icons(dark)
        self.rgb_selector.update_icons(dark)
        self.branch_selector.update_icons(dark)
        self.video_player_selector.update_icons(dark)
        self.torrent_client_selector.update_icons(dark)
        self.music_player_selector.update_icons(dark)
        self.mail_client_selector.update_icons(dark)
        self.umbriel_effects_selector.update_icons(dark)
        self.password_manager_selector.update_icons(dark)
        self.office_selector.update_icons(dark)
        self.autoupdate_interval_selector.update_icons(dark)
        self.laptop_backend_selector.update_icons(dark)
        self.spicetify_theme_selector.update_icons(dark)
        self.fluxer_channel_selector.update_icons(dark)

    # ── Apply logic ───────────────────────────────────────────────────────

    def on_apply(self, btn, dry_run=False):
        new_de    = self.de_selector.selected_id
        cur_de    = get_current_de()
        cur_shell = get_current_shell()

        de_changed = new_de != cur_de

        # The shell only matters for niri/hyprland/mangowc/umbriel
        shell_relevant = new_de in SHELL_SUPPORTED_DE
        new_shell      = self.shell_selector.selected_id if shell_relevant else cur_shell
        shell_changed  = shell_relevant and (new_shell != cur_shell)

        # Keyring/portal — only relevant for bare compositors
        integration_relevant = new_de in DESKTOP_INTEGRATION_SUPPORTED_DE
        cur_integration = get_string_option("roudix.desktopIntegration", "gnome")
        new_integration = self.integration_selector.selected_id if integration_relevant else cur_integration
        integration_changed = integration_relevant and (new_integration != cur_integration)

        # Default editor
        cur_editor = get_string_option("roudix.editor", "none")
        new_editor = self.editor_selector.selected_id
        editor_changed = new_editor != cur_editor

        # Default terminal
        cur_terminal = get_string_option("roudix.terminal", "ghostty")
        new_terminal = self.terminal_selector.selected_id
        terminal_changed = new_terminal != cur_terminal

        # Browsers (list) + Zen (separate switch)
        cur_browsers = get_list_option("roudix.browsers", [])
        new_browsers = [b["id"] for b in BROWSERS if self.browser_group.get_states()[b["id"]]]
        browsers_changed = new_browsers != cur_browsers

        cur_zen = get_bool_option("roudix.zen.enable", False)
        new_zen = self.zen_switch.get_active()
        zen_changed = new_zen != cur_zen

        cur_zen_variant = get_string_option("roudix.zen.variant", "twilight")
        new_zen_variant = self.zen_variant_selector.selected_id
        zen_variant_changed = new_zen_variant != cur_zen_variant

        # roudix.<de>.scratchpadApps — only makes sense under MangoWC/Umbriel.
        # The key depends on new_de (the DE being applied to), since that's
        # the option namespace the toggle is meant for going forward.
        scratchpad_relevant = new_de in SCRATCHPAD_SUPPORTED_DE
        scratchpad_key = scratchpad_option_key(new_de) if scratchpad_relevant else None
        cur_scratchpad = get_bool_option(scratchpad_key, False) if scratchpad_relevant else False
        new_scratchpad = self.scratchpad_switch.get_active() if scratchpad_relevant else cur_scratchpad
        scratchpad_changed = scratchpad_relevant and (new_scratchpad != cur_scratchpad)

        theme_key = ROUDIX_THEME_KEYS.get(new_de)
        cur_theme = get_bool_option(theme_key, True) if theme_key else True
        new_theme = self.theme_switch.get_active() if theme_key else cur_theme
        theme_changed = new_theme != cur_theme

        # roudix.desktop.latest.<id> — nixpkgs (false) or latest/flake (true)
        # for the compositor and for the shell being applied. The key follows
        # the DE/shell being applied to, like scratchpadApps above.
        latest_de_relevant = new_de in LATEST_DE_IDS
        latest_de_key = latest_option_key(new_de) if latest_de_relevant else None
        cur_latest_de = get_bool_option(latest_de_key, False) if latest_de_relevant else False
        new_latest_de = self.latest_de_switch.get_active() if latest_de_relevant else cur_latest_de
        latest_de_changed = latest_de_relevant and (new_latest_de != cur_latest_de)

        latest_shell_relevant = shell_relevant and new_shell in LATEST_SHELL_IDS
        latest_shell_key = latest_option_key(new_shell) if latest_shell_relevant else None
        cur_latest_shell = get_bool_option(latest_shell_key, False) if latest_shell_relevant else False
        new_latest_shell = self.latest_shell_switch.get_active() if latest_shell_relevant else cur_latest_shell
        latest_shell_changed = latest_shell_relevant and (new_latest_shell != cur_latest_shell)

        cur_sine = get_bool_option("roudix.zen.sine.enable", False)
        new_sine = self.sine_switch.get_active()
        sine_changed = new_sine != cur_sine

        # The mods list targets roudix.zen.mods or roudix.zen.sine.mods
        # based on the chosen Sine state (not the previous one) — that's
        # the one that will be active once the rebuild is done.
        zen_mods_key = "roudix.zen.sine.mods" if new_sine else "roudix.zen.mods"
        cur_zen_mods = get_list_option(zen_mods_key, [])
        new_zen_mods = [m["id"] for m in ZEN_MODS if self.zen_mods_group.get_states()[m["id"]]]
        zen_mods_changed = new_zen_mods != cur_zen_mods

        # Gaming apps: independent booleans, only touch the ones that changed
        gaming_changes = _diff_bool_items(self.gaming_apps, self.gaming_apps_group.get_states())

        # Extra gaming tweaks (ananicy, GTA fix)
        gaming_extras_changes = _diff_bool_items(self.gaming_extras, self.gaming_extras_group.get_states())

        # Master switch for the gaming group
        cur_gaming_master = get_bool_option("roudix.gaming.enable", False)
        new_gaming_master = self.gaming_master_switch.get_active()
        gaming_master_changed = new_gaming_master != cur_gaming_master

        # Content creation: master switch + independent toggles + OBS
        # plugins (list) + video editor (enum)
        cur_cc_master = get_bool_option("roudix.contentCreation.enable", False)
        new_cc_master = self.cc_master_switch.get_active()
        cc_master_changed = new_cc_master != cur_cc_master

        cc_changes = _diff_bool_items(self.cc_toggles, self.cc_group.get_states())

        obs_plugins_changes = _diff_bool_items(self.obs_plugins, self.obs_plugins_group.get_states())

        cur_video_editor = get_string_option("roudix.contentCreation.videoEditor", "none")
        new_video_editor = self.video_editor_selector.selected_id
        video_editor_changed = new_video_editor != cur_video_editor

        # Login shell (fish/bash)
        cur_login_shell = get_string_option("roudix.shell", "fish")
        new_login_shell = self.login_shell_selector.selected_id
        login_shell_changed = new_login_shell != cur_login_shell

        # File manager — only relevant on bare compositors
        filemanager_relevant = new_de in FILE_MANAGER_SUPPORTED_DE
        cur_filemanager = get_string_option("roudix.fileManager", "nautilus")
        new_filemanager = self.filemanager_selector.selected_id if filemanager_relevant else cur_filemanager
        filemanager_changed = filemanager_relevant and (new_filemanager != cur_filemanager)

        # Matrix client
        cur_matrix = get_string_option("roudix.matrixClient", "none")
        new_matrix = self.matrix_selector.selected_id
        matrix_changed = new_matrix != cur_matrix

        # Discord
        cur_discord = get_string_option("roudix.discord", "none")
        new_discord = self.discord_selector.selected_id
        discord_changed = new_discord != cur_discord

        # Telegram
        cur_telegram = get_string_option("roudix.telegram", "none")
        new_telegram = self.telegram_selector.selected_id
        telegram_changed = new_telegram != cur_telegram

        # Optional apps (GIMP, Inkscape, SongRec, EasyEffects...)
        apps_changes = _diff_bool_items(self.apps_toggles, self.apps_group.get_states())

        # Independent system toggles
        system_changes = _diff_bool_items(self.system_toggles, self.system_group.get_states())

        # RGB backend
        cur_rgb = get_string_option("roudix.rgb", "none")
        new_rgb = self.rgb_selector.selected_id
        rgb_changed = new_rgb != cur_rgb

        # Video player
        cur_video_player = get_string_option("roudix.videoPlayer", "none")
        new_video_player = self.video_player_selector.selected_id
        video_player_changed = new_video_player != cur_video_player

        # Torrent client
        cur_torrent_client = get_string_option("roudix.torrentClient", "none")
        new_torrent_client = self.torrent_client_selector.selected_id
        torrent_client_changed = new_torrent_client != cur_torrent_client

        # Update branch
        cur_branch = current_repo_branch()
        new_branch = self.branch_selector.selected_id
        branch_changed = new_branch != cur_branch

        # Music player
        cur_music_player = get_string_option("roudix.musicPlayer", "none")
        new_music_player = self.music_player_selector.selected_id
        music_player_changed = new_music_player != cur_music_player

        # Mail client
        cur_mail_client = get_string_option("roudix.mailClient", "none")
        new_mail_client = self.mail_client_selector.selected_id
        mail_client_changed = new_mail_client != cur_mail_client

        # Icon theme
        cur_icon_theme = get_string_option("roudix.iconTheme", "roudix")
        new_icon_theme = self.icon_theme_selector.selected_id
        icon_theme_changed = new_icon_theme != cur_icon_theme

        # Themes to install (every desktop). Ids we don't offer (typed by hand in local.nix) are kept as they are.
        cur_icon_install = get_list_option("roudix.iconThemeInstall", [])
        _icon_states = self.icon_theme_install_group.get_states()
        _icon_curated = {i["id"] for i in ICON_THEMES}
        new_icon_install = (
            [i["id"] for i in ICON_THEMES if _icon_states[i["id"]]]
            + [c for c in cur_icon_install if c.lower() not in _icon_curated]
        )
        icon_install_changed = (
            {c.lower() for c in new_icon_install} != {c.lower() for c in cur_icon_install}
        )

        # Independent booleans of the extra groups (Zen/Firefox tweaks,
        # PipeWire, tuning, Spicetify). Only the groups that mean something
        # for what is being applied are compared.
        extra_bool_changes = {}
        for tag, items, group, relevant in self.extra_bool_groups:
            if not relevant(new_de):
                continue
            for item_id, change in _diff_bool_items(items, group.get_states()).items():
                extra_bool_changes[f"{tag}:{item_id}"] = change

        # String-valued extras (Umbriel effects, password manager, interval,
        # bootloader, Spicetify theme, browser profiles)
        extra_sel_changes = {}
        for ex in self.extra_selectors:
            if not ex["relevant"](new_de):
                continue
            cur_val = (ex["read"]() if "read" in ex else
                       get_active_string_option(ex["key"], ex["default"], path=ex.get("file")))
            new_val = ex["widget"].selected_id
            if new_val != cur_val:
                extra_sel_changes[ex["key"]] = (new_val, ex["label"], cur_val, ex.get("null_value"), ex.get("file"))

        # List-valued extras (Umbriel disabled effects)
        extra_list_changes = {}
        for ex in self.extra_list_groups:
            if not ex["relevant"](new_de):
                continue
            cur_list = get_active_list_option(ex["key"], ex.get("default", []), path=ex.get("file"))
            states = ex["group"].get_states()
            new_list = [i["id"] for i in ex["items"] if states[i["id"]]]
            if ex.get("keep_others"):
                offered = {i["id"] for i in ex["items"]}
                new_list = [v for v in cur_list if v not in offered] + new_list
            if set(new_list) != set(cur_list):
                extra_list_changes[ex["key"]] = (new_list, ex["label"], ex.get("file"))

        # Free-text extras (fastfetch footer text)
        extra_text_changes = {}
        for ex in self.extra_text_entries:
            if not ex["relevant"](new_de):
                continue
            cur_val = (ex["read"]() if "read" in ex else
                       get_active_text_option(ex["key"], ex["default"], path=ex.get("file")))
            new_val = ex["widget"].get_text().strip()
            if "normalize" in ex:
                new_val = ex["normalize"](new_val)
            if new_val != cur_val:
                extra_text_changes[ex["key"]] = (new_val, ex["label"], cur_val, ex.get("file"))

        if not any([de_changed, shell_changed, integration_changed, editor_changed,
                    terminal_changed, browsers_changed, zen_changed, zen_variant_changed, sine_changed,
                    zen_mods_changed, scratchpad_changed, theme_changed,
                    latest_de_changed, latest_shell_changed,
                    login_shell_changed, filemanager_changed, matrix_changed,
                    discord_changed, telegram_changed,
                    apps_changes,
                    system_changes, rgb_changed, video_player_changed, torrent_client_changed,
                    music_player_changed, branch_changed,
                    mail_client_changed,
                    icon_theme_changed, icon_install_changed,
                    gaming_changes, gaming_extras_changes, gaming_master_changed,
                    cc_master_changed, cc_changes, obs_plugins_changes, video_editor_changed,
                    extra_bool_changes, extra_sel_changes, extra_list_changes,
                    extra_text_changes]):
            if dry_run:
                return False
            log.info("No changes detected — nothing to do.")
            self.status.set_markup("")
            self._toast(tr("No changes to apply"))
            return

        if dry_run:
            return True   # only asked whether something is pending

        # Build a human-readable summary of what will change
        _en = tr("enabled")
        _dis = tr("disabled")
        _none = tr("none")
        changes = []
        if de_changed:
            changes.append(f"{tr('Desktop')}: <b>{cur_de}</b> → <b>{new_de}</b>")
        if shell_changed:
            changes.append(f"{tr('Shell')}: <b>{cur_shell}</b> → <b>{new_shell}</b>")
        if integration_changed:
            changes.append(f"{tr('Keyring/portal')}: <b>{cur_integration}</b> → <b>{new_integration}</b>")
        if editor_changed:
            changes.append(f"{tr('Editor')}: <b>{cur_editor}</b> → <b>{new_editor}</b>")
        if terminal_changed:
            changes.append(f"{tr('Terminal')}: <b>{cur_terminal}</b> → <b>{new_terminal}</b>")
        if browsers_changed:
            changes.append(f"{tr('Browsers')}: <b>{', '.join(new_browsers) or _none}</b>")
        if zen_changed:
            changes.append(f"Zen Browser: <b>{_en if new_zen else _dis}</b>")
        if zen_variant_changed:
            changes.append(f"{tr('Zen channel')}: <b>{cur_zen_variant}</b> → <b>{new_zen_variant}</b>")
        if sine_changed:
            changes.append(f"{tr('Sine mod loader')}: <b>{_en if new_sine else _dis}</b>")
        if zen_mods_changed:
            changes.append(f"{tr('Zen mods')}: <b>{', '.join(new_zen_mods) or _none}</b>")
        if scratchpad_changed:
            changes.append(f"{tr('Scratchpad apps')} ({SCRATCHPAD_DE_LABEL[new_de]}): <b>{_en if new_scratchpad else _dis}</b>")
        if theme_changed:
            changes.append(f"{tr('Roudix theme')}: <b>{_en if new_theme else _dis}</b>")
        _latest_txt = tr("latest version (flake)")
        _nixpkgs_txt = tr("nixpkgs version")
        if latest_de_changed:
            changes.append(f"{LATEST_LABEL[new_de]}: <b>{_latest_txt if new_latest_de else _nixpkgs_txt}</b>")
        if latest_shell_changed:
            changes.append(f"{LATEST_LABEL[new_shell]}: <b>{_latest_txt if new_latest_shell else _nixpkgs_txt}</b>")
        if login_shell_changed:
            changes.append(f"{tr('Login shell')}: <b>{cur_login_shell}</b> → <b>{new_login_shell}</b>")
        if filemanager_changed:
            changes.append(f"{tr('File manager')}: <b>{cur_filemanager}</b> → <b>{new_filemanager}</b>")
        if matrix_changed:
            changes.append(f"{tr('Matrix client')}: <b>{cur_matrix}</b> → <b>{new_matrix}</b>")
        if discord_changed:
            changes.append(f"Discord: <b>{cur_discord}</b> → <b>{new_discord}</b>")
        if telegram_changed:
            changes.append(f"Telegram: <b>{cur_telegram}</b> → <b>{new_telegram}</b>")
        if rgb_changed:
            changes.append(f"{tr('RGB backend')}: <b>{cur_rgb}</b> → <b>{new_rgb}</b>")
        if video_player_changed:
            changes.append(f"{tr('Video player')}: <b>{cur_video_player}</b> → <b>{new_video_player}</b>")
        if torrent_client_changed:
            changes.append(f"{tr('Torrent client')}: <b>{cur_torrent_client}</b> → <b>{new_torrent_client}</b>")
        if branch_changed:
            changes.append(f"{tr('Update branch')}: <b>{cur_branch}</b> → <b>{new_branch}</b>")
        if music_player_changed:
            changes.append(f"{tr('Music player')}: <b>{cur_music_player}</b> → <b>{new_music_player}</b>")
        if mail_client_changed:
            changes.append(f"{tr('Mail client')}: <b>{cur_mail_client}</b> → <b>{new_mail_client}</b>")
        if icon_theme_changed:
            changes.append(f"{tr('Icon theme')}: <b>{cur_icon_theme}</b> → <b>{new_icon_theme}</b>")
        if icon_install_changed:
            changes.append(f"{tr('Icon themes to install')}: <b>{', '.join(new_icon_install) or '—'}</b>")
        if gaming_master_changed:
            changes.append(f"Gaming: <b>{_en if new_gaming_master else _dis}</b>")
        for _key, new_val, name, _file in gaming_changes.values():
            changes.append(f"{name}: <b>{_en if new_val else _dis}</b>")
        for _key, new_val, name, _file in gaming_extras_changes.values():
            changes.append(f"{name}: <b>{_en if new_val else _dis}</b>")
        if cc_master_changed:
            changes.append(f"{tr('Content Creation')}: <b>{_en if new_cc_master else _dis}</b>")
        for _key, new_val, name, _file in cc_changes.values():
            changes.append(f"{name}: <b>{_en if new_val else _dis}</b>")
        for _key, new_val, name, _file in obs_plugins_changes.values():
            changes.append(f"{name}: <b>{_en if new_val else _dis}</b>")
        if video_editor_changed:
            changes.append(f"{tr('Video editor')}: <b>{cur_video_editor}</b> → <b>{new_video_editor}</b>")
        for _key, new_val, name, _file in apps_changes.values():
            changes.append(f"{name}: <b>{_en if new_val else _dis}</b>")
        for _key, new_val, name, _file in system_changes.values():
            changes.append(f"{name}: <b>{_en if new_val else _dis}</b>")
        for _key, new_val, name, _file in extra_bool_changes.values():
            changes.append(f"{name}: <b>{_en if new_val else _dis}</b>")
        for _new, _label, _cur, _null, _file in extra_sel_changes.values():
            changes.append(
                f"{_label}: <b>{GLib.markup_escape_text(_cur)}</b> → <b>{GLib.markup_escape_text(_new)}</b>"
            )
        for _new_list, _label, _file in extra_list_changes.values():
            changes.append(f"{_label}: <b>{', '.join(_new_list) or _none}</b>")
        for _new, _label, _cur, _file in extra_text_changes.values():
            changes.append(
                f"{_label}: <b>{GLib.markup_escape_text(_cur) or _none}</b> → "
                f"<b>{GLib.markup_escape_text(_new) or _none}</b>"
            )
        body_changes = "\n".join(changes)

        pending = {
            "de_changed": de_changed, "new_de": new_de,
            "shell_changed": shell_changed, "new_shell": new_shell,
            "integration_changed": integration_changed, "new_integration": new_integration,
            "editor_changed": editor_changed, "new_editor": new_editor,
            "terminal_changed": terminal_changed, "new_terminal": new_terminal,
            "browsers_changed": browsers_changed, "new_browsers": new_browsers,
            "zen_changed": zen_changed, "new_zen": new_zen,
            "zen_variant_changed": zen_variant_changed, "new_zen_variant": new_zen_variant,
            "sine_changed": sine_changed, "new_sine": new_sine,
            "zen_mods_changed": zen_mods_changed, "new_zen_mods": new_zen_mods, "zen_mods_key": zen_mods_key,
            "scratchpad_changed": scratchpad_changed, "new_scratchpad": new_scratchpad, "scratchpad_key": scratchpad_key,
            "theme_changed": theme_changed, "new_theme": new_theme, "theme_key": theme_key,
            "latest_de_changed": latest_de_changed, "new_latest_de": new_latest_de, "latest_de_key": latest_de_key,
            "latest_shell_changed": latest_shell_changed, "new_latest_shell": new_latest_shell, "latest_shell_key": latest_shell_key,
            "login_shell_changed": login_shell_changed, "new_login_shell": new_login_shell,
            "filemanager_changed": filemanager_changed, "new_filemanager": new_filemanager,
            "matrix_changed": matrix_changed, "new_matrix": new_matrix,
            "discord_changed": discord_changed, "new_discord": new_discord,
            "telegram_changed": telegram_changed, "new_telegram": new_telegram,
            "rgb_changed": rgb_changed, "new_rgb": new_rgb,
            "video_player_changed": video_player_changed, "new_video_player": new_video_player,
            "torrent_client_changed": torrent_client_changed, "new_torrent_client": new_torrent_client,
            "music_player_changed": music_player_changed, "new_music_player": new_music_player,
            "branch_changed": branch_changed, "cur_branch": cur_branch, "new_branch": new_branch,
            "mail_client_changed": mail_client_changed, "new_mail_client": new_mail_client,
            "icon_theme_changed": icon_theme_changed, "new_icon_theme": new_icon_theme,
            "icon_install_changed": icon_install_changed, "new_icon_install": new_icon_install,
            "gaming_master_changed": gaming_master_changed, "new_gaming_master": new_gaming_master,
            "gaming_changes": gaming_changes,
            "gaming_extras_changes": gaming_extras_changes,
            "apps_changes": apps_changes,
            "system_changes": system_changes,
            "cc_master_changed": cc_master_changed, "new_cc_master": new_cc_master,
            "cc_changes": cc_changes,
            "obs_plugins_changes": obs_plugins_changes,
            "video_editor_changed": video_editor_changed, "new_video_editor": new_video_editor,
            "extra_bool_changes": extra_bool_changes,
            "extra_sel_changes": extra_sel_changes,
            "extra_list_changes": extra_list_changes,
            "extra_text_changes": extra_text_changes,
        }

        dialog = Adw.AlertDialog()
        dialog.set_heading(tr("Apply changes?"))
        if de_changed:
            # Changing the desktop environment is never applied live: swapping
            # the display manager / compositor under a running session is what
            # breaks it. Force `nh os boot`; everything else stays `nh os switch`.
            dialog.set_body(
                f"{body_changes}\n\n"
                + tr("Changing the desktop is applied at the next boot only: the new "
                    "generation is prepared now, nothing changes until you restart.")
            )
        else:
            dialog.set_body(
                f"{body_changes}\n\n"
                + tr("Apply now switches your running session immediately (a few things, "
                    "like the desktop/shell, only fully take effect after you log out). "
                    "Apply at next boot just prepares the new generation — nothing "
                    "changes until you restart.")
            )
        # body_changes contains Pango markup (<b>...</b>) to highlight the
        # values that change — without this, AlertDialog would display the
        # tags literally instead of interpreting them.
        dialog.set_body_use_markup(True)
        dialog.add_response("cancel", tr("Cancel"))
        dialog.add_response("boot", tr("Apply at Next Boot"))
        if de_changed:
            # Desktop change: "Apply Now" is not offered, boot is the only way.
            dialog.set_response_appearance("boot", Adw.ResponseAppearance.SUGGESTED)
            dialog.set_default_response("boot")
        else:
            dialog.add_response("switch", tr("Apply Now"))
            dialog.set_response_appearance("switch", Adw.ResponseAppearance.SUGGESTED)
            dialog.set_default_response("switch")
        dialog.set_close_response("cancel")
        dialog.connect("response", self.on_confirm_response, pending)
        dialog.present(self)

    def on_confirm_response(self, dialog, response, pending):
        if response not in ("boot", "switch"):
            log.info("User cancelled the rebuild dialog.")
            return
        mode = response  # "boot" (next reboot) or "switch" (right now)
        if pending["de_changed"]:
            mode = "boot"  # desktop change: always `nh os boot`, never a live switch

        if pending["de_changed"]:
            result = set_de(pending["new_de"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing DE config: {markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["shell_changed"]:
            result = set_shell(pending["new_shell"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing shell config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["integration_changed"]:
            result = set_string_option("roudix.desktopIntegration", pending["new_integration"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing keyring/portal config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["editor_changed"]:
            result = set_string_option("roudix.editor", pending["new_editor"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing editor config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["terminal_changed"]:
            result = set_string_option("roudix.terminal", pending["new_terminal"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing terminal config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["browsers_changed"]:
            result = set_list_option("roudix.browsers", pending["new_browsers"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing browsers config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["zen_changed"]:
            result = set_bool_option("roudix.zen.enable", pending["new_zen"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing Zen Browser config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["zen_variant_changed"]:
            result = set_string_option("roudix.zen.variant", pending["new_zen_variant"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing Zen channel config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["sine_changed"]:
            result = set_bool_option("roudix.zen.sine.enable", pending["new_sine"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing Sine config: {markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["zen_mods_changed"]:
            result = set_list_option(pending["zen_mods_key"], pending["new_zen_mods"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing Zen mods config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["scratchpad_changed"]:
            result = set_bool_option(pending["scratchpad_key"], pending["new_scratchpad"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing scratchpad config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["theme_changed"]:
            result = set_bool_option(pending["theme_key"], pending["new_theme"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing theme config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        for _flag, _key, _val in (
            ("latest_de_changed", "latest_de_key", "new_latest_de"),
            ("latest_shell_changed", "latest_shell_key", "new_latest_shell"),
        ):
            if pending[_flag]:
                result = set_bool_option(pending[_key], pending[_val])
                if result is not True:
                    self.status.set_markup(
                        tr("<span color='red'>Error writing nixpkgs/flake version config: "
                                "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                    )
                    return

        if pending["login_shell_changed"]:
            result = set_string_option("roudix.shell", pending["new_login_shell"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing login shell config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["filemanager_changed"]:
            result = set_string_option("roudix.fileManager", pending["new_filemanager"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing file manager config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["matrix_changed"]:
            result = set_string_option("roudix.matrixClient", pending["new_matrix"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing Matrix client config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["discord_changed"]:
            result = set_string_option("roudix.discord", pending["new_discord"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing Discord config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["telegram_changed"]:
            result = set_string_option("roudix.telegram", pending["new_telegram"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing Telegram config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["rgb_changed"]:
            result = set_string_option("roudix.rgb", pending["new_rgb"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing RGB backend config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["video_player_changed"]:
            result = set_string_option("roudix.videoPlayer", pending["new_video_player"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing video player config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["torrent_client_changed"]:
            result = set_string_option("roudix.torrentClient", pending["new_torrent_client"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing torrent client config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["music_player_changed"]:
            result = set_string_option("roudix.musicPlayer", pending["new_music_player"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing music player config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["mail_client_changed"]:
            result = set_string_option("roudix.mailClient", pending["new_mail_client"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing mail client config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["icon_theme_changed"]:
            result = set_string_option("roudix.iconTheme", pending["new_icon_theme"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing icon theme config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["icon_install_changed"]:
            result = set_list_option("roudix.iconThemeInstall", pending["new_icon_install"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing icon theme config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["gaming_master_changed"]:
            result = set_bool_option("roudix.gaming.enable", pending["new_gaming_master"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing gaming config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        for key, new_val, name, file in pending["gaming_changes"].values():
            result = set_bool_option(key, new_val, path=file)
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing {name} config: "
                            "{markup_escape_text}</span>").format(name=name, markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        for key, new_val, name, file in pending["gaming_extras_changes"].values():
            result = set_bool_option(key, new_val, path=file)
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing {name} config: "
                            "{markup_escape_text}</span>").format(name=name, markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["cc_master_changed"]:
            result = set_bool_option("roudix.contentCreation.enable", pending["new_cc_master"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing Content Creation config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        for key, new_val, name, file in pending["cc_changes"].values():
            result = set_bool_option(key, new_val, path=file)
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing {name} config: "
                            "{markup_escape_text}</span>").format(name=name, markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        for key, new_val, name, file in pending["obs_plugins_changes"].values():
            result = set_bool_option(key, new_val, path=file)
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing {name} config: "
                            "{markup_escape_text}</span>").format(name=name, markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        if pending["video_editor_changed"]:
            result = set_string_option("roudix.contentCreation.videoEditor", pending["new_video_editor"])
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing video editor config: "
                            "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        for key, new_val, name, file in pending["apps_changes"].values():
            result = set_bool_option(key, new_val, path=file)
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing {name} config: "
                            "{markup_escape_text}</span>").format(name=name, markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        for key, new_val, name, file in pending["system_changes"].values():
            result = set_bool_option(key, new_val, path=file)
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing {name} config: "
                            "{markup_escape_text}</span>").format(name=name, markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        for key, new_val, name, file in pending["extra_bool_changes"].values():
            result = set_bool_option(key, new_val, path=file)
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing {name} config: "
                            "{markup_escape_text}</span>").format(name=name, markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        for key, (new_val, label, _cur, null_value, file) in pending["extra_sel_changes"].items():
            custom = next((e["write"] for e in self.extra_selectors if e["key"] == key and "write" in e), None)
            result = (custom(new_val) if custom else
                      set_active_string_option(key, None if new_val == null_value else new_val, path=file))
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing {name} config: "
                            "{markup_escape_text}</span>").format(name=label, markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        for key, (new_val, label, _cur, file) in pending["extra_text_changes"].items():
            custom = next((e["write"] for e in self.extra_text_entries if e["key"] == key and "write" in e), None)
            result = custom(new_val) if custom else set_active_text_option(key, new_val, path=file)
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing {name} config: "
                            "{markup_escape_text}</span>").format(name=label, markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        for key, (new_list, label, file) in pending["extra_list_changes"].items():
            result = set_active_list_option(key, new_list, path=file)
            if result is not True:
                self.status.set_markup(
                    tr("<span color='red'>Error writing {name} config: "
                            "{markup_escape_text}</span>").format(name=label, markup_escape_text=GLib.markup_escape_text(result))
                )
                return

        # Git checkout + option write both happen in run_rebuild (network, off
        # the UI thread): local.nix is only touched once the switch succeeded.
        self._branch_switch = (pending["cur_branch"], pending["new_branch"]) if pending["branch_changed"] else None

        self.status.set_markup("")
        GLib.idle_add(self.term_frame.set_visible, True)
        GLib.idle_add(self._term_clear)
        GLib.idle_add(self._term_append, "=" * 50, "section")
        GLib.idle_add(self._term_append, tr("Important Notices:"), "section")
        GLib.idle_add(self._term_append, "=" * 50, "section")
        GLib.idle_add(self._term_append, tr("No issues currently reported."), "info")
        GLib.idle_add(self._term_append, "", "dim")
        GLib.idle_add(self._term_append, "=" * 50, "section")
        GLib.idle_add(self._start_progress)
        self.apply_btn.set_sensitive(False)
        self.exit_btn.set_sensitive(False)
        self._rebuilding = True
        self._rebuild_ok = False
        self._rebuild_mode = mode

        reset_log()
        log.info(
            "Starting NixOS rebuild (nh os %s) — DE: %s, shell: %s",
            mode,
            pending["new_de"] if pending["de_changed"] else "(unchanged)",
            pending["new_shell"] if pending["shell_changed"] else "(unchanged)",
        )

        import threading
        threading.Thread(target=self.run_rebuild, args=(mode,), daemon=True).start()

    def _offer_reboot(self):
        """After a successful `nh os boot`: offer to restart right away."""
        dialog = Adw.AlertDialog()
        dialog.set_heading(tr("Restart now?"))
        dialog.set_body(tr("The new generation is ready. Restart now to apply your changes, "
                           "or later — nothing changes until you restart."))
        dialog.add_response("later", tr("Later"))
        dialog.add_response("reboot", tr("Restart Now"))
        dialog.set_response_appearance("reboot", Adw.ResponseAppearance.SUGGESTED)
        dialog.set_default_response("reboot")
        dialog.set_close_response("later")
        dialog.connect("response", self._on_reboot_response)
        dialog.present(self)
        return False  # one-shot for GLib.idle_add

    def _on_reboot_response(self, dialog, response):
        if response != "reboot":
            log.info("User postponed the reboot.")
            return
        log.info("User asked to restart now.")
        try:
            subprocess.Popen(["systemctl", "reboot"])
        except Exception as e:
            log.exception("Could not start the reboot.")
            self.status.set_markup(
                tr("<span color='red'>✗ Unexpected error: {markup_escape_text}</span>")
                .format(markup_escape_text=GLib.markup_escape_text(str(e)))
            )

    def run_rebuild(self, mode: str = "boot"):
        try:
            cmd_str = (
                f"{tr('Running')}: nh os {mode} --elevation-strategy pkexec "
                f"--accept-flake-config {NH_FLAKE}"
            )
            log.info(cmd_str)
            GLib.idle_add(self._term_append, cmd_str, "dim")
            GLib.idle_add(self._term_append, tr("Checking repositories..."), "dim")

            branch_switch = getattr(self, "_branch_switch", None)
            if branch_switch:
                old_branch, new_branch = branch_switch
                GLib.idle_add(self._term_append, tr("Switching to branch {new_branch}…").format(new_branch=new_branch), "dim")
                ok, msg = switch_repo_branch(new_branch)
                if not ok:
                    log.error("Branch switch to %s failed: %s", new_branch, msg)
                    GLib.idle_add(self._term_append, tr("✗ Could not switch to {new_branch}: {msg}").format(new_branch=new_branch, msg=msg), "error")
                    GLib.idle_add(self._stop_progress)
                    GLib.idle_add(
                        self.status.set_markup,
                        tr("<span color='red'>✗ Branch switch failed — nothing was changed. "
                                "{markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(msg)),
                    )
                    return
                GLib.idle_add(self._term_append, tr("✓ Repository on branch {new_branch}.").format(new_branch=new_branch), "info")
                if msg:
                    GLib.idle_add(self._term_append, f"⚠ {msg}", "error")
                res = write_branch_option(new_branch)
                if res is not True:
                    log.error("Could not write roudix.autoupdate.branch: %s", res)
                    GLib.idle_add(self._term_append, tr("⚠ Branch not written to local.nix: {res}").format(res=res), "error")

            proc = subprocess.Popen(
                [
                    "nh", "os", mode,
                    "--elevation-strategy", "pkexec",
                    "--accept-flake-config", f"path:{NH_FLAKE}",
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )

            # Read char-by-char to handle \r (in-place timer updates from nh).
            # \r resets the current line buffer; \n commits it to the terminal.
            _buf = ""
            for ch in iter(lambda: proc.stdout.read(1), ""):
                if ch == "\r":
                    _buf = ""  # discard in-place overwrite
                elif ch == "\n":
                    line = strip_ansi(_buf).strip()
                    _buf = ""
                    if line:
                        log.info(line)
                        GLib.idle_add(self._term_append, line, self._pick_tag(line))
                else:
                    _buf += ch
            if _buf.strip():
                line = strip_ansi(_buf).strip()
                if line:
                    log.info(line)
                    GLib.idle_add(self._term_append, line, self._pick_tag(line))

            proc.wait()

            if proc.returncode != 0:
                raise subprocess.CalledProcessError(proc.returncode, "nh")

            log.info("Rebuild completed successfully.")
            self._rebuild_ok = True
            GLib.idle_add(self._term_append, "", "dim")
            if mode == "switch":
                GLib.idle_add(self._term_append, tr("✓ Rebuild completed and applied to your running session."), "ok")
                GLib.idle_add(
                    self.status.set_markup,
                    tr("<span color='green'>✓ Done! Applied now — some things (desktop/shell) "
                        "may still need a logout to fully take effect.</span>"),
                )
            else:
                GLib.idle_add(self._term_append, tr("✓ Rebuild completed successfully. Reboot to apply changes."), "ok")
                GLib.idle_add(
                    self.status.set_markup,
                    tr("<span color='green'>✓ Done! Reboot to apply changes.</span>"),
                )
                GLib.idle_add(self._offer_reboot)
            GLib.idle_add(self._stop_progress)

        except subprocess.CalledProcessError as e:
            log.error("Rebuild failed (exit code %d).", e.returncode)
            GLib.idle_add(self._term_append, "", "dim")
            GLib.idle_add(self._term_append, tr("✗ Rebuild failed (exit code {returncode}).").format(returncode=e.returncode), "error")
            GLib.idle_add(self._stop_progress)
            GLib.idle_add(
                self.status.set_markup,
                tr("<span color='red'>✗ Rebuild failed. Check <tt>~/.local/share/roudix-switcher/switcher.log</tt> for details.</span>"),
            )
        except Exception as e:
            log.exception("Unexpected error during rebuild.")
            GLib.idle_add(self._term_append, "", "dim")
            GLib.idle_add(self._term_append, tr("✗ Unexpected error: {e}").format(e=e), "error")
            GLib.idle_add(self._stop_progress)
            GLib.idle_add(
                self.status.set_markup,
                tr("<span color='red'>✗ Unexpected error: {markup_escape_text}</span>").format(markup_escape_text=GLib.markup_escape_text(str(e))),
            )
        finally:
            GLib.idle_add(self.apply_btn.set_sensitive, True)
            GLib.idle_add(self.exit_btn.set_sensitive, True)
            GLib.idle_add(self._rebuild_finished)


# ── Application ───────────────────────────────────────────────────────────────

class RoudixSwitcherApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id="io.roudix.switcher")
        self.connect("activate", self.on_activate)
        present = Gio.SimpleAction.new("present", None)
        present.connect("activate", lambda *_: self.on_activate(self))
        self.add_action(present)

    def on_activate(self, app):
        # Launching the app again (or clicking its notification) brings the
        # existing window forward instead of opening a second editor on the
        # same local.nix.
        win = self.props.active_window or RoudixSwitcherWindow(app)
        win.present()


def main():
    setup_logging()
    log.info("=== Roudix Switcher started ===")
    app = RoudixSwitcherApp()
    sys.exit(app.run(sys.argv))


if __name__ == "__main__":
    main()
