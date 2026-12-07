"""Managed block in Roudix's local.nix files (the only thing roudix-store writes).

Scopes and where they live (hosts/*/local.nix and modules/home/local.nix are
already gitignored, so nothing here ever gets committed or pulled over):
  home    -> ~/.config/roudix/modules/home/local.nix  roudix.store.packages
  system  -> ~/.config/roudix/hosts/<host>/local.nix  roudix.store.systemPackages
  flatpak           -> ~/.config/roudix/hosts/<host>/local.nix  roudix.store.flatpaks          (system, flathub)
  flatpak-beta      -> ~/.config/roudix/hosts/<host>/local.nix  roudix.store.flatpaksBeta      (system, flathub-beta)
  flatpak-user      -> ~/.config/roudix/modules/home/local.nix  roudix.store.flatpaksUser      (user,   flathub)
  flatpak-user-beta -> ~/.config/roudix/modules/home/local.nix  roudix.store.flatpaksUserBeta  (user,   flathub-beta)
  home-flake        -> ~/.config/roudix/modules/home/local.nix  roudix.store.flakePackages        "<flake>#<attr>" for the user
  system-flake      -> ~/.config/roudix/hosts/<host>/local.nix  roudix.store.systemFlakePackages  "<flake>#<attr>" system-wide
"""
from __future__ import annotations

import os
import re
import shutil
import socket
import tempfile

NH_FLAKE = os.path.expanduser("~/.config/roudix")
HOST = os.environ.get("ROUDIX_HOST") or socket.gethostname()
HOME_FILE = os.path.join(NH_FLAKE, "modules/home/local.nix")
HOST_FILE = os.path.join(NH_FLAKE, "hosts", HOST, "local.nix")
SCOPES = {
    "home": (HOME_FILE, "roudix.store.packages"),
    "system": (HOST_FILE, "roudix.store.systemPackages"),
    "flatpak": (HOST_FILE, "roudix.store.flatpaks"),
    "flatpak-beta": (HOST_FILE, "roudix.store.flatpaksBeta"),
    "flatpak-user": (HOME_FILE, "roudix.store.flatpaksUser"),
    "flatpak-user-beta": (HOME_FILE, "roudix.store.flatpaksUserBeta"),
    "home-flake": (HOME_FILE, "roudix.store.flakePackages"),
    "system-flake": (HOST_FILE, "roudix.store.systemFlakePackages"),
}
FLAKE_SCOPES = ("home-flake", "system-flake")
NIX_SCOPES = ("home", "system") + FLAKE_SCOPES  # the ones that need a rebuild
# Quick installs: `nix profile add/remove`, no rebuild and nothing written to local.nix.
#   profile        -> "nixpkgs#<attr>" in the user's nix profile
#   profile-flake  -> "<flake>#<attr>" in the user's nix profile
PROFILE_SCOPES = ("profile", "profile-flake")
# Flatpak scope key by (remote, system?) and back
FLATPAK_SCOPES = {
    ("flathub", True): "flatpak",
    ("flathub-beta", True): "flatpak-beta",
    ("flathub", False): "flatpak-user",
    ("flathub-beta", False): "flatpak-user-beta",
}
FLATPAK_REMOTE_LABELS = {"flathub": "Flathub", "flathub-beta": "Flathub Beta"}
# same remotes as modules/system/packaging/flatpak.nix; added on demand to a user installation
FLATPAK_REMOTE_URLS = {
    "flathub": "https://dl.flathub.org/repo/flathub.flatpakrepo",
    "flathub-beta": "https://flathub.org/beta-repo/flathub-beta.flatpakrepo",
}
FLATPAK_SCOPE_INFO = {key: (remote, "system" if system else "user") for (remote, system), key in FLATPAK_SCOPES.items()}


def register_remote(name: str, url: str = "", label: str = "") -> None:
    """Teach the store an extra Flatpak remote (declared in the NixOS config or added by the user).

    Its scope keys ("flatpak-x:<remote>" system, "flatpak-x-user:<remote>" user) are not in `SCOPES`:
    nothing is written to local.nix for them, they are installed with `flatpak` directly and read
    back from what is really installed."""
    if not NAME_RE.match(name):
        return
    for system in (True, False):
        key = f"flatpak-x:{name}" if system else f"flatpak-x-user:{name}"
        FLATPAK_SCOPES[(name, system)] = key
        FLATPAK_SCOPE_INFO[key] = (name, "system" if system else "user")
    FLATPAK_REMOTE_LABELS.setdefault(name, label or name)
    if label:
        FLATPAK_REMOTE_LABELS[name] = label
    if url:
        FLATPAK_REMOTE_URLS.setdefault(name, url)
BACKUP_DIR = os.path.expanduser("~/.cache/roudix-store")
NAME_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.+-]*$")
FLAKE_REF_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_.+-]*#[A-Za-z0-9_][A-Za-z0-9_.+-]*$")


def valid_name(name: str) -> bool:
    """A nixpkgs attribute / Flatpak id, or a "<flake>#<attr>" reference."""
    return bool(NAME_RE.match(name) or FLAKE_REF_RE.match(name))
BEGIN = "# >>> roudix-store (managed by Roudix Store, edit with care) >>>"
END = "# <<< roudix-store <<<"
BLOCK_RE = re.compile(r"\n?[ \t]*" + re.escape(BEGIN) + r".*?" + re.escape(END) + r"[ \t]*\n?", re.S)
LIST_RE = re.compile(r"([A-Za-z0-9_.]+)\s*=\s*\[(.*?)\]\s*;", re.S)


def _files() -> list[str]:
    seen: list[str] = []
    for path, _key in SCOPES.values():
        if path not in seen:
            seen.append(path)
    return seen


def read_file(path: str) -> dict[str, list[str]]:
    """{nix option: [names]} found in the managed block of one file."""
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return {}
    m = BLOCK_RE.search(text)
    if not m:
        return {}
    return {key: [n for n in re.findall(r'"([^"\n]+)"', body) if valid_name(n)]
            for key, body in LIST_RE.findall(m.group(0))}


def read_all() -> dict[str, set[str]]:
    cache: dict[str, dict[str, list[str]]] = {}
    out: dict[str, set[str]] = {}
    for scope, (path, key) in SCOPES.items():
        out[scope] = set(cache.setdefault(path, read_file(path)).get(key, []))
    return out


def _render(lists: dict[str, list[str]]) -> str:
    body = ""
    for key, names in lists.items():
        if names:
            items = "".join(f'    "{n}"\n' for n in sorted(set(names)))
            body += f"  {key} = [\n{items}  ];\n"
    return f"  {BEGIN}\n{body}  {END}\n" if body else ""


def write_file(path: str, lists: dict[str, list[str]]) -> bool | str:
    """Replace/insert/remove the managed block of one file. True, or an error string."""
    for names in lists.values():
        bad = [n for n in names if not valid_name(n)]
        if bad:
            return f"invalid package name: {bad[0]!r}"
    try:
        text = open(path, encoding="utf-8").read()
    except FileNotFoundError:
        text = "{ ... }:\n{\n}\n"
    except OSError as exc:
        return str(exc)
    body = _render(lists)
    if BLOCK_RE.search(text):
        new = BLOCK_RE.sub(lambda _m: ("\n" + body) if body else "", text, count=1)
    elif not body:
        return True
    else:
        i = text.rstrip().rfind("}")
        if i < 0:
            return "no closing '}' found in " + path
        new = text[:i].rstrip("\n") + "\n\n" + body + text[i:]
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".store-")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(new)
        os.replace(tmp, path)
    except OSError as exc:
        return str(exc)
    return True


def write_all(state: dict[str, set[str]]) -> bool | str:
    """Write every scope; each file is rewritten once with all its lists."""
    for path in _files():
        lists = {key: sorted(state.get(scope, ())) for scope, (p, key) in SCOPES.items() if p == path}
        res = write_file(path, lists)
        if res is not True:
            return res
    return True


def backup_files() -> dict[str, str | None]:
    """Copy the local.nix files outside the repo (gitwatch must not see them)."""
    os.makedirs(BACKUP_DIR, exist_ok=True)
    saved: dict[str, str | None] = {}
    for i, path in enumerate(_files()):
        dst = os.path.join(BACKUP_DIR, f"{i}.local.nix.bak")
        if os.path.exists(path):
            shutil.copy2(path, dst)
            saved[path] = dst
        else:
            saved[path] = None
    return saved


def restore_files(saved: dict[str, str | None]) -> None:
    for path, bak in saved.items():
        if bak:
            shutil.copy2(bak, path)
        elif os.path.exists(path):
            os.remove(path)


# ── Flatpak support switch (roudix.flatpak.enable) ───────────────────────────
FP_BEGIN = "# >>> roudix-store flatpak (managed by Roudix Store) >>>"
FP_END = "# <<< roudix-store flatpak <<<"
FP_BLOCK_RE = re.compile(r"\n?[ \t]*" + re.escape(FP_BEGIN) + r".*?" + re.escape(FP_END) + r"[ \t]*\n?", re.S)
# an uncommented `roudix.flatpak.enable = <bool>;` written by hand
FP_LINE_RE = re.compile(r"^([ \t]*roudix\.flatpak\.enable[ \t]*=[ \t]*)(true|false)([ \t]*;)", re.M)


def set_flatpak_enabled(enabled: bool = True) -> bool | str:
    """Make hosts/<host>/local.nix say `roudix.flatpak.enable = <enabled>;` exactly once.

    A hand-written (uncommented) line is edited in place — a second definition with another value
    would make the rebuild fail. Otherwise a small managed block is added."""
    path = HOST_FILE
    value = "true" if enabled else "false"
    try:
        text = open(path, encoding="utf-8").read()
    except FileNotFoundError:
        text = "{ ... }:\n{\n}\n"
    except OSError as exc:
        return str(exc)
    text = FP_BLOCK_RE.sub("\n", text)  # drop our own previous block
    if FP_LINE_RE.search(text):
        new = FP_LINE_RE.sub(lambda m: m.group(1) + value + m.group(3), text)
    else:
        i = text.rstrip().rfind("}")
        if i < 0:
            return "no closing '}' found in " + path
        block = f"  {FP_BEGIN}\n  roudix.flatpak.enable = {value};\n  {FP_END}\n"
        new = text[:i].rstrip("\n") + "\n\n" + block + text[i:]
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".store-")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(new)
        os.replace(tmp, path)
    except OSError as exc:
        return str(exc)
    return True
