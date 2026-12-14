#!/usr/bin/env python3
"""Agrandit le glyphe `roudix-logo` (U+E100) dans les polices Roudix.

Usage :
    python3 scale_logo.py <dossier_fonts> <dossier_sortie> [facteur]

  <dossier_fonts>  = pkgs/roudix-mono-font/fonts
  <dossier_sortie> = dossier où écrire les polices modifiées
  facteur          = agrandissement (défaut 1.30)

Règles par variante :
  - nerd-font-mono, base (RoudixMono*) : cellule monospace stricte de 600 unités,
    le logo la remplit déjà (596 de large) -> NON modifié.
  - nerd-font (non-Mono)               : logo agrandi, centré verticalement,
    collé à gauche et qui déborde à droite (convention Nerd Fonts), avance = 600.
  - sans-base / sans-nerd-font-propo   : logo agrandi et centré, l'avance
    (largeur du glyphe) est recalculée car la police est proportionnelle.
"""
import sys
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.boundsPen import BoundsPen

GLYPH = "roudix-logo"
CODEPOINT = 0xE100

# dossier -> "overflow" (monospace qui déborde à droite) | "proportional" | None (inchangé)
VARIANTS = {
    "base": None,
    "nerd-font-mono": None,
    "nerd-font": "overflow",
    "sans-base": "proportional",
    "sans-nerd-font-propo": "proportional",
}
SIDE_BEARING = 50  # marge gauche/droite (unités) pour les polices proportionnelles


def patch(src: Path, dst: Path, mode: str, scale: float) -> None:
    # recalcBBoxes=False : on ne touche à AUCUN autre glyphe (certains glyphes Nerd Font
    # ont une bbox légèrement décalée de leur marge gauche ; la recalculer les déplacerait)
    font = TTFont(src, recalcBBoxes=False)
    assert font.getBestCmap().get(CODEPOINT) == GLYPH, f"U+E100 != {GLYPH} dans {src.name}"
    gs = font.getGlyphSet()

    bp = BoundsPen(gs)
    gs[GLYPH].draw(bp)
    xmin, ymin, xmax, ymax = bp.bounds
    cy = (ymin + ymax) / 2  # on garde le même centre vertical
    w, h = (xmax - xmin) * scale, (ymax - ymin) * scale

    if mode == "overflow":
        new_xmin = 0
        advance = font["hmtx"][GLYPH][0]  # inchangée (cellule monospace)
    else:  # proportional
        new_xmin = SIDE_BEARING
        advance = round(w + 2 * SIDE_BEARING)

    dx = new_xmin - xmin * scale
    dy = cy - cy * scale  # = recentrage vertical autour de cy

    pen = TTGlyphPen(gs)
    gs[GLYPH].draw(TransformPen(pen, (scale, 0, 0, scale, dx, dy)))
    glyf = font["glyf"]
    newglyph = pen.glyph()
    newglyph.recalcBounds(glyf)
    glyf[GLYPH] = newglyph
    lsb = newglyph.xMin
    font["hmtx"][GLYPH] = (advance, lsb)

    # tables dérivées, mises à jour à la main car recalcBBoxes=False
    head, hhea = font["head"], font["hhea"]
    head.xMin, head.yMin = min(head.xMin, newglyph.xMin), min(head.yMin, newglyph.yMin)
    head.xMax, head.yMax = max(head.xMax, newglyph.xMax), max(head.yMax, newglyph.yMax)
    hhea.advanceWidthMax = max(hhea.advanceWidthMax, advance)
    hhea.minLeftSideBearing = min(hhea.minLeftSideBearing, lsb)
    hhea.minRightSideBearing = min(hhea.minRightSideBearing, advance - newglyph.xMax)
    hhea.xMaxExtent = max(hhea.xMaxExtent, newglyph.xMax)
    coords, ends, _ = newglyph.getCoordinates(glyf)
    maxp = font["maxp"]
    assert len(coords) <= maxp.maxPoints and len(ends) <= maxp.maxContours

    dst.parent.mkdir(parents=True, exist_ok=True)
    font.save(dst)
    print(f"{src.parent.name}/{src.name}: {w:.0f}x{h:.0f}, "
          f"y {cy - h / 2:.0f}..{cy + h / 2:.0f}, avance {advance}")


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    fonts, out = Path(sys.argv[1]), Path(sys.argv[2])
    scale = float(sys.argv[3]) if len(sys.argv) > 3 else 1.30
    for folder, mode in VARIANTS.items():
        for ttf in sorted((fonts / folder).glob("*.ttf")):
            if mode is None:
                print(f"{folder}/{ttf.name}: inchangé (cellule mono déjà remplie)")
                continue
            patch(ttf, out / folder / ttf.name, mode, scale)


if __name__ == "__main__":
    main()
