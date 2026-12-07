"""Flatpak remotes the store knows about: Flathub, Flathub Beta, the ones the NixOS config declares
(`roudix.store.flatpakRemotes`, or a flake's `roudixStore.flatpakRemotes`) and any remote a user added
with `flatpak remote-add`. Discovery only looks at files (no subprocess), so it is cheap enough to run
at every start; `register()` then teaches `localnix` the scope keys of the extra remotes."""
from __future__ import annotations

import json
import os
import platform
from pathlib import Path

from . import localnix

DECLARED_FILE = "/etc/roudix-store/flatpak-remotes.json"
BUILTIN = ("flathub", "flathub-beta")  # always first, in this order
FLATPAK_APPSTREAM = "/var/lib/flatpak/appstream"


def appstream_roots() -> list[Path]:
    """appstream dirs of the system installation, then of the user installation."""
    data_home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return [Path(FLATPAK_APPSTREAM), Path(data_home) / "flatpak" / "appstream"]


def declared() -> dict[str, dict[str, str]]:
    """{name: {"url": ..., "label": ...}} from the NixOS-generated file (insertion order kept)."""
    path = os.environ.get("ROUDIX_STORE_FLATPAK_REMOTES") or DECLARED_FILE
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    rows = data.get("remotes") if isinstance(data, dict) else None
    out: dict[str, dict[str, str]] = {}
    if isinstance(rows, dict):
        for name, spec in rows.items():
            if isinstance(name, str) and localnix.NAME_RE.match(name) and isinstance(spec, dict):
                out[name] = {"url": str(spec.get("url") or ""), "label": str(spec.get("label") or "")}
    return out


def _with_appstream() -> list[str]:
    """Remotes that have a synced appstream catalog, in either installation."""
    arch = platform.machine()
    found: list[str] = []
    for root in appstream_roots():
        try:
            names = sorted(p.name for p in root.iterdir() if p.is_dir())
        except OSError:
            continue
        for name in names:
            if name not in found and localnix.NAME_RE.match(name) and (root / name / arch / "active").exists():
                found.append(name)
    return found


def names() -> list[str]:
    """Every remote to show, Flathub first, then the declared ones, then the user's own."""
    decl = declared()
    rest = [n for n in decl if n not in BUILTIN] + [n for n in _with_appstream() if n not in BUILTIN and n not in decl]
    return list(BUILTIN) + rest


def rank(name: str) -> int:
    ordered = names()
    return ordered.index(name) if name in ordered else len(ordered)


def label_for(name: str) -> str:
    return localnix.FLATPAK_REMOTE_LABELS.get(name) or name


def register() -> list[str]:
    """Make every known remote usable as a source (idempotent); returns the names."""
    decl = declared()
    found = names()
    for name in found:
        if name in BUILTIN:
            continue
        spec = decl.get(name, {})
        localnix.register_remote(name, spec.get("url", ""), spec.get("label", ""))
    return found


def scopes_for(name: str) -> list[str]:
    """Installations ("system", "user") whose appstream holds `name`, system first."""
    arch = platform.machine()
    return [scope for scope, root in zip(("system", "user"), appstream_roots())
            if (root / name / arch / "active").exists()]
