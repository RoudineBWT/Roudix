#!/usr/bin/env python3
"""Recolore une copie de Mint-Y-Dark-Aqua avec la palette Roudix.

Usage : recolor.py <dossier-du-theme> <Roudix.json>

- bleu/aqua (accent Mint)  -> mPrimary (les nuances claires/foncées sont gardées)
- gris                     -> rampe Roudix, selon la luminosité
- rouge, vert, orange      -> inchangés (erreur, succès, avertissement)
"""
import colorsys
import json
import re
import sys
from pathlib import Path

from PIL import Image

root = Path(sys.argv[1])
p = json.loads(Path(sys.argv[2]).read_text())["dark"]


def rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hls(c):
    return colorsys.rgb_to_hls(*(v / 255 for v in c))


ACCENT = hls(rgb("#1f9ede"))
PRIMARY = hls(rgb(p["mPrimary"]))

# (gris Mint d'origine -> couleur Roudix), interpolé entre les points
RAMP = [(hls(rgb(a))[1], rgb(b)) for a, b in [
    ("#000000", "#000000"),
    ("#18181b", "#0f0c0a"),
    ("#202023", p["mSurface"]),
    ("#222226", p["terminal"]["background"]),
    ("#2e2e33", p["mSurfaceVariant"]),
    ("#38383e", p["terminal"]["normal"]["black"]),
    ("#44444c", p["mOutline"]),
    ("#676767", p["terminal"]["bright"]["black"]),
    ("#949498", p["mOnSurfaceVariant"]),
    ("#dadada", p["mOnSurface"]),
    ("#ffffff", p["terminal"]["bright"]["white"]),
]]


def convert(c):
    if c == rgb("#3584e4"):  # accent of the stock "Cinnamon" theme
        return rgb(p["mPrimary"])
    h, l, s = hls(c)
    chroma = (max(c) - min(c)) / 255
    if 185 <= h * 360 <= 225 and s > 0.35 and chroma > 0.08:
        dl = l - ACCENT[1]
        span = (1 - PRIMARY[1]) / (1 - ACCENT[1]) if dl > 0 else PRIMARY[1] / ACCENT[1]
        out = colorsys.hls_to_rgb(PRIMARY[0], PRIMARY[1] + dl * span, PRIMARY[2])
        return tuple(round(v * 255) for v in out)
    if chroma < 0.09:
        for (l0, c0), (l1, c1) in zip(RAMP, RAMP[1:]):
            if l <= l1:
                t = 0 if l1 == l0 else max(0, (l - l0) / (l1 - l0))
                return tuple(round(a + (b - a) * t) for a, b in zip(c0, c1))
        return RAMP[-1][1]
    return c


HEX = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-zA-Z_-])")
RGB = re.compile(r"(rgba?\(\s*)(\d+)\s*,\s*(\d+)\s*,\s*(\d+)")


def recolor_text(text):
    text = HEX.sub(lambda m: "#%02x%02x%02x" % convert(rgb(m[0])), text)
    return RGB.sub(
        lambda m: m[1] + ", ".join(map(str, convert((int(m[2]), int(m[3]), int(m[4]))))),
        text,
    )


def fix_contrast(css):
    """Texte clair sur fond orange -> mOnPrimary."""
    primary = p["mPrimary"].lower()
    light = {"#%02x%02x%02x" % convert(rgb(c)) for c in ("#ffffff", "#fefefe")}

    def block(m):
        body = m[0]
        if not re.search(r"background(-color)?\s*:\s*%s\b" % primary, body):
            return body
        return re.sub(
            r"(?<![\w-])color(\s*:\s*)(#[0-9a-f]{6}|white)",
            lambda c: "color" + c[1] + (p["mOnPrimary"] if c[2] in light | {"white"} else c[2]),
            body,
        )

    css = re.sub(r"\{[^{}]*\}", block, css)
    return re.sub(
        r"(@define-color\s+(?:theme_selected_fg_color|accent_fg_color|selected_fg_color)\s+)[^;]+;",
        lambda m: m[1] + p["mOnPrimary"] + ";",
        css,
    )


changed = 0
for f in root.rglob("*"):
    if not f.is_file() or f.is_symlink():
        continue
    if f.suffix in {".css", ".svg", ".rc", ".xml"} or f.name in {"gtkrc", "themerc"}:
        old = f.read_text(encoding="utf-8", errors="surrogateescape")
        new = recolor_text(old)
        if f.suffix == ".css":
            new = fix_contrast(new)
        f.write_text(new, encoding="utf-8", errors="surrogateescape")
        changed += new != old
    elif f.suffix == ".png" and f.name != "thumbnail.png":
        im = Image.open(f).convert("RGBA")
        cache = {}
        px = im.load()
        for y in range(im.height):
            for x in range(im.width):
                r, g, b, a = px[x, y]
                if (r, g, b) not in cache:
                    cache[r, g, b] = convert((r, g, b))
                px[x, y] = (*cache[r, g, b], a)
        im.save(f)
        changed += 1

# Ce que le remplacement de couleurs ne couvre pas : le bouton "suggéré" (vert
# chez Mint) et le texte clair hérité sur les lignes sélectionnées.
OVERRIDES = """
/* Roudix */
button.suggested-action {{ background-image: none; background-color: {mPrimary};
  border-color: {mPrimary}; color: {mOnPrimary}; }}
button.suggested-action:hover {{ background-color: {mHover}; }}
button.suggested-action:disabled {{ opacity: 0.5; }}
button.suggested-action label {{ color: {mOnPrimary}; }}
row:selected, row:selected label, row:selected image,
list row:selected, list row:selected label, list row:selected:hover label {{ color: {mOnPrimary}; }}
"""
for f in root.glob("gtk-[34].0/gtk*.css"):
    with f.open("a") as out:
        out.write(OVERRIDES.format(**p))

if not changed:
    sys.exit("roudix: aucune couleur modifiée, le thème de base a changé ?")
print(f"roudix: {changed} fichiers recolorés")
