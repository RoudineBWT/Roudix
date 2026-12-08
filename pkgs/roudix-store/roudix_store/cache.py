"""On-disk caches of Roudix Store: paths, atomic writes, and "did this file really change?".

Everything lives under ~/.cache/roudix-store (same folder as the nixpkgs index):

    catalog/manifest.json        which shards make the catalog, and what each was built from
    catalog/<shard>.json         the parsed apps of one source (nixpkgs, or one Flatpak remote)
    state.json                   last known "what is installed" (shown instantly, re-checked in background)
    index.json / index.meta.json nixpkgs index (see nix_backend.py)

A cache is never trusted blindly nor thrown away eagerly: the store always *shows* what is on disk
first, then checks in the background whether it is still right.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

from .localnix import BACKUP_DIR

CACHE_ROOT = Path(BACKUP_DIR)
CATALOG_DIR = CACHE_ROOT / "catalog"
STATE_FILE = CACHE_ROOT / "state.json"


def read_json(path: str | os.PathLike) -> Any | None:
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def write_json_atomic(path: str | os.PathLike, data: Any) -> bool:
    """tmp file + rename: an interrupted write never leaves a truncated cache. False if not writable."""
    path = Path(path)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh, separators=(",", ":"), ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except (OSError, TypeError, ValueError):
        try:
            tmp.unlink()
        except OSError:
            pass
        return False


def locale_tag() -> str:
    """The language the catalog text is built in, normalised (``fr_BE.UTF-8`` -> ``fr_BE``).

    Only LC_ALL > LC_MESSAGES > LANG count, like setlocale: the raw variables differ between a
    terminal and a desktop launcher (LANGUAGE unset or not…) and must not invalidate the cache."""
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = os.environ.get(var, "").split(".")[0].split("@")[0]
        if value:
            return "C" if value in ("C", "POSIX") else value
    return "C"


def _digest(path: str) -> str:
    h = hashlib.blake2b(digest_size=16)
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def file_stamp(path: str | os.PathLike, previous: dict | None = None) -> dict | None:
    """{real, size, mtime_ns, digest} of a file, or None when it is missing.

    The (cheap) stat decides whether the content is hashed again: with the same size and mtime as
    ``previous`` the old digest is reused, so a normal start never reads the file."""
    path = str(path)
    try:
        st = os.stat(path)
        real = os.path.realpath(path)
    except OSError:
        return None
    if (previous and previous.get("real") == real and previous.get("size") == st.st_size
            and previous.get("mtime_ns") == st.st_mtime_ns and previous.get("digest")):
        return previous
    try:
        digest = _digest(path)
    except OSError:
        return None
    return {"real": real, "size": st.st_size, "mtime_ns": st.st_mtime_ns, "digest": digest}


def same_content(a: dict | None, b: dict | None) -> bool:
    """Two stamps describe the same bytes (a touched or re-linked file is still the same file)."""
    return bool(a and b and a.get("size") == b.get("size") and a.get("digest") == b.get("digest"))


def fingerprints_match(recorded: dict | None, current: dict) -> bool:
    """``{"meta": {...}, "files": {name: stamp}}``: meta compared as is, files by content."""
    if not isinstance(recorded, dict):
        return False
    if recorded.get("meta") != current.get("meta"):
        return False
    old, new = recorded.get("files") or {}, current.get("files") or {}
    if set(old) != set(new):
        return False
    return all(same_content(old[name], new[name]) for name in new)


def shard_file(key: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in key)
    return CATALOG_DIR / f"{safe}.json"
