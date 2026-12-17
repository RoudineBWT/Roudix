#!/usr/bin/env python3
"""Maintainer tool: lists the settings of the pinned MangoWC -> pkgs/roudix-config/mango-options.json

roudix-config shows them under "All options" for MangoWC. Source: assets/config.conf of the
mango revision flake.lock pins (key names and default values only, no prose). Re-run after
`nix flake update`.

  python3 scripts/sync-mango-options.py
  python3 scripts/sync-mango-options.py --conf-file config.conf --rev <sha>   # offline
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

URL = "https://raw.githubusercontent.com/{}/{}/{}/assets/config.conf"
# Lines that repeat or hold lists: handled by the Shortcuts / Rules / Screens pages.
LISTS = {"bind", "mousebind", "axisbind", "gesturebind", "switchbind", "windowrule", "monitorrule",
         "tag_rule", "layer_rule", "env", "exec", "exec-once", "keymode"}
# 0 / 1 values that are numbers, not on/off switches.
NUMERIC = re.compile(r"(duration|size|px|num|count|ratio|threshold|speed|timeout|gap|interval|distance|"
                     r"delay|rate|width|height|radius|position|opacity|decel|gain|tab_mode|direction|"
                     r"proportion|structs|margin)")
CHOICES = {"animation_type_open": ["slide", "zoom"], "animation_type_close": ["slide", "zoom"],
           "workspace_overview_scroll_direction": ["vertical", "horizontal"]}


def parse(text: str) -> dict:
    seen: dict[str, list[str]] = {}
    for line in text.splitlines():
        m = re.match(r"^\s*([a-z][a-z_0-9\-]*)\s*=\s*(.*?)\s*(#.*)?$", line)
        if m and m.group(1) not in LISTS:
            seen.setdefault(m.group(1), []).append(m.group(2))
    out = {}
    for key, vals in seen.items():
        if len(vals) != 1:
            continue
        v = vals[0]
        o: dict
        if key in CHOICES:
            o = {"kind": "choice", "choices": CHOICES[key], "default": v}
        elif re.fullmatch(r"-?\d+", v):
            n = int(v)
            if n in (0, 1) and not NUMERIC.search(key):
                o = {"kind": "bool", "default": bool(n)}
            else:
                o = {"kind": "int", "default": n}
        elif re.fullmatch(r"-?\d*\.\d+", v):
            o = {"kind": "float", "default": float(v)}
        else:
            o = {"kind": "text", "default": v}
        out[key] = o
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--conf-file")
    ap.add_argument("--rev")
    ap.add_argument("--out", default=str(PKG / "mango-options.json"))
    a = ap.parse_args()
    owner, repo, rev = pin("mango")
    rev = a.rev or rev
    if a.conf_file:
        text = Path(a.conf_file).read_text(encoding="utf-8")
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
