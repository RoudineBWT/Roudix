#!/usr/bin/env python3
"""CI / maintainer check: the Niri and MangoWC settings catalogs against the pinned upstreams.

  python3 scripts/check-docs-drift.py

Errors (exit 1): a setting roudix-config writes that the pinned version doesn't know
  - Niri : every option path must exist in the niri-flake docs at the revision flake.lock pins
           (an unknown option would make `nh os switch` fail);
  - Mango: every config key must exist in assets/config.conf at the pinned revision.
Warnings: niri-options.json / mango-options.json were generated from another revision than the
  one now pinned (run scripts/sync-niri-options.py / sync-mango-options.py).
Umbriel needs no check: its catalog follows `umbriel config schema --json` at runtime.
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _flake_pins import PKG, pin  # noqa: E402

sys.path.insert(0, str(PKG))
import roudix_config_backends as B  # noqa: E402

# Not in the reference config.conf and not confirmed elsewhere: check before relying on it.
UNVERIFIED_MANGO = {"cursor_theme"}


def fetch(url: str) -> str:
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read().decode("utf-8")


def stale(fname: str, repo: str) -> None:
    try:
        have = json.loads((PKG / fname).read_text(encoding="utf-8")).get("rev", "")
    except (OSError, ValueError):
        print(f"warn  {fname} is missing: run its sync script")
        return
    want = pin(repo)[2]
    if have != want:
        print(f"warn  {fname} was generated from {have[:8]}, flake.lock pins {want[:8]}")


def main() -> int:
    bad = 0
    o, r, rev = pin("niri-flake")
    docs = fetch(f"https://raw.githubusercontent.com/{o}/{r}/{rev}/docs.md")
    known = set(re.findall(r"^## `programs\.niri\.settings\.([^`]+)`", docs, re.M))
    for s in B.Niri().settings_catalog():
        if s.path not in known:
            print(f"ERROR niri   {s.id}: programs.niri.settings.{s.path} does not exist in {o}/{r}@{rev[:8]}")
            bad += 1
    o, r, rev = pin("mango")
    conf = fetch(f"https://raw.githubusercontent.com/{o}/{r}/{rev}/assets/config.conf")
    keys = set(re.findall(r"^\s*#?\s*([a-z_0-9]+)\s*=", conf, re.M))
    for s in B.Mango().settings_catalog():
        for k in s.keys:
            if k not in keys:
                if k in UNVERIFIED_MANGO:
                    print(f"warn  mango  {s.id}: '{k}' is not in the reference config.conf (unverified)")
                else:
                    print(f"ERROR mango  {s.id}: key '{k}' does not exist in {o}/{r}@{rev[:8]}")
                    bad += 1
    stale("niri-options.json", "niri-flake")
    stale("mango-options.json", "mango")
    print("drift found" if bad else "catalogs match the pinned versions")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
