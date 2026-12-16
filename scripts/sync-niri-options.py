#!/usr/bin/env python3
"""Maintainer tool: lists the settings the pinned niri-flake accepts -> pkgs/roudix-config/niri-options.json

roudix-config shows them under "All options" for Niri, with their type and default. The list
comes from niri-flake's own option documentation (docs.md) at the revision flake.lock pins, so
it is exactly what `nh os switch` will accept: a path that is not in it can't break the build.
Only names, types and defaults are kept (no prose). Re-run after `nix flake update`.

  python3 scripts/sync-niri-options.py
  python3 scripts/sync-niri-options.py --docs-file docs.md --rev <sha>   # offline
"""
import argparse
import datetime
import json
import re
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _flake_pins import PKG, pin  # noqa: E402

URL = "https://raw.githubusercontent.com/{}/{}/{}/docs.md"
# Not plain settings (lists, per-name tables, rules) or handled by dedicated pages.
SKIP_TOP = {"binds", "window-rules", "layer-rules", "outputs", "workspaces", "spawn-at-startup",
            "environment", "switch-events", "includes", "debug", "xwayland-satellite"}
CHOICE = re.compile(r'^one of ((?:"[^"]*"(?:, )?)+)$')


def parse(text: str) -> dict:
    out = {}
    for m in re.finditer(r"^## `programs\.niri\.settings\.([^`]+)`\n((?:- .*\n)+)", text, re.M):
        path, body = m.group(1), m.group(2)
        ty = re.search(r"- type: (.*)", body)
        df = re.search(r"- default: (.*)", body)
        if (not ty or path.split(".")[0] in SKIP_TOP or path.rsplit(".", 1)[-1] == "enable"
                or "custom-shader" in path):            # GLSL source, not a setting
            continue
        t = ty.group(1).strip().strip("`")
        nullable = t.startswith("null or ")
        t = t[8:] if nullable else t
        o: dict = {"nullable": nullable}
        if t == "boolean":
            o["kind"] = "bool"
        elif t == "signed integer":
            o["kind"] = "int"
        elif t in ("floating point number or signed integer", "floating point number"):
            o["kind"] = "float"
        elif t in ("string", "non-empty string"):
            o["kind"] = "text"
        elif CHOICE.match(t):
            o["kind"] = "choice"
            o["choices"] = re.findall(r'"([^"]*)"', t)
        else:
            continue
        if df:
            try:
                d = json.loads(df.group(1).strip().strip("`"))
                if d is not None and not isinstance(d, (dict, list)):
                    o["default"] = d
            except ValueError:
                pass
        out[path] = o
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--docs-file")
    ap.add_argument("--rev")
    ap.add_argument("--out", default=str(PKG / "niri-options.json"))
    a = ap.parse_args()
    owner, repo, rev = pin("niri-flake")
    rev = a.rev or rev
    if a.docs_file:
        text = Path(a.docs_file).read_text(encoding="utf-8")
    else:
        with urllib.request.urlopen(URL.format(owner, repo, rev), timeout=30) as r:
            text = r.read().decode("utf-8")
    opts = parse(text)
    Path(a.out).write_text(json.dumps({"source": f"{owner}/{repo}", "rev": rev,
                                       "generated": datetime.date.today().isoformat(),
                                       "options": dict(sorted(opts.items()))}, indent=1) + "\n",
                           encoding="utf-8")
    print(f"{len(opts)} options from {owner}/{repo}@{rev[:10]} -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
