"""Shared helper for the sync-/check- scripts: which upstream revisions flake.lock pins."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "pkgs" / "roudix-config"


def pin(repo: str) -> tuple[str, str, str]:
    """(owner, repo, rev) of the first flake.lock input whose repo name is `repo`."""
    lock = json.loads((ROOT / "flake.lock").read_text(encoding="utf-8"))
    for node in lock["nodes"].values():
        loc = node.get("locked") or {}
        if loc.get("repo") == repo and loc.get("rev"):
            return loc["owner"], loc["repo"], loc["rev"]
    raise SystemExit(f"{repo} is not pinned in flake.lock")
