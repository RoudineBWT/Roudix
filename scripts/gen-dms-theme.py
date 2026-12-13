#!/usr/bin/env python3
"""Generate assets/dms/roudix-theme.json (Dux Shell / DMS custom theme)
from assets/palette/Roudix.json, the single source of truth for the palette.

DMS needs ~20 Material roles per mode (primaryContainer, surfaceContainer*,
background, ...); Roudix.json only has the Noctalia subset, so the missing
roles are derived by mixing existing colours. Re-run after editing Roudix.json:

    python3 scripts/gen-dms-theme.py          # rewrite the JSON
    python3 scripts/gen-dms-theme.py --check  # exit 1 if it is out of date

Format: https://duxlabs.dev/docs/dms/custom-themes (dark/light blocks).
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "assets/palette/Roudix.json"
OUT = ROOT / "assets/dms/roudix-theme.json"


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hexc(c):
    return "#" + "".join(f"{max(0, min(255, round(v))):02X}" for v in c)


def mix(a, b, t):
    """t=0 -> a, t=1 -> b."""
    ca, cb = rgb(a), rgb(b)
    return hexc(tuple(x + (y - x) * t for x, y in zip(ca, cb)))


def build(p, mode):
    dark = mode == "dark"
    bg, var, fg = p["mSurface"], p["mSurfaceVariant"], p["mOnSurface"]
    # Elevation ramp: dark mode goes lighter with elevation, light mode darker.
    toward = fg
    ramp = {
        "surfaceContainerLowest": mix(bg, "#000000" if dark else "#FFFFFF", 0.35),
        "surfaceContainerLow": mix(bg, var, 0.5),
        "surfaceContainer": var,
        "surfaceContainerHigh": mix(var, toward, 0.07),
        "surfaceContainerHighest": mix(var, toward, 0.13),
    }
    return {
        "name": f"Roudix {'Dark' if dark else 'Light'}",
        "primary": p["mPrimary"],
        "primaryText": p["mOnPrimary"],
        # tone-30-ish container: primary pulled toward the background
        "primaryContainer": mix(p["mPrimary"], bg, 0.62 if dark else 0.72),
        "secondary": p["mSecondary"],
        "surface": mix(bg, var, 0.5),
        "surfaceText": fg,
        "surfaceVariant": var,
        "surfaceVariantText": p["mOnSurfaceVariant"],
        "surfaceTint": p["mPrimary"],
        "background": bg,
        "backgroundText": fg,
        # DMS also uses outline for muted icons / subtle text: keep it readable
        "outline": mix(p["mOutline"], p["mOnSurfaceVariant"], 0.45),
        **ramp,
        "error": p["mError"],
        "warning": p["terminal"]["normal"]["yellow"],
        "info": p["terminal"]["normal"]["blue"],
        "matugen_type": "scheme-fidelity",
    }


def main():
    raw = json.loads(SRC.read_text())
    out = {m: build(raw[m], m) for m in ("dark", "light")}
    text = json.dumps(out, indent=2) + "\n"
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            print(f"{OUT.relative_to(ROOT)} is out of date: run scripts/gen-dms-theme.py")
            sys.exit(1)
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
