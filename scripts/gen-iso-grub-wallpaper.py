#!/usr/bin/env python3
"""Wallpaper of the ISO's GRUB menu (iso/roudix-grub-wallpaper.png), 1920x1080.

Separate from the Limine wallpapers of the installed system: replace the PNG with any
picture you like (16:9, 1920x1080 is ideal — GRUB stretches it to the screen). This
script only makes the default one: dark ink, a warm glow behind the logo, and a dark
lower half where the boot menu is drawn so the entries stay readable.

  nix shell nixpkgs#python3Packages.pillow nixpkgs#python3Packages.numpy -c scripts/gen-iso-grub-wallpaper.py

GRUB's PNG loader wants 8-bit RGB(A), not interlaced: that is what this writes.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

W, H = 1920, 1080
INK = np.array((0x15, 0x0B, 0x05), float)
UMBER = np.array((0x5C, 0x2A, 0x12), float)
ORANGE = np.array((0xFF, 0x8C, 0x42), float)


def main(out: Path):
    y, x = np.mgrid[0:H, 0:W].astype(float)
    img = np.tile(INK, (H, W, 1))

    # warm glow centred behind the logo (top centre of the theme, ~16% down)
    d = np.hypot((x - W / 2) / (W * 0.45), (y - H * 0.17) / (H * 0.42))
    glow = np.clip(1 - d, 0, 1) ** 2
    img += glow[..., None] * (UMBER - INK) * 1.15

    # faint orange horizon low on the screen
    horizon = np.exp(-(((y - H * 0.94) / (H * 0.035)) ** 2))
    img += horizon[..., None] * (ORANGE - INK) * 0.22

    # vignette
    v = np.hypot((x - W / 2) / (W / 2), (y - H / 2) / (H / 2))
    img *= (1 - 0.35 * np.clip(v - 0.6, 0, 1))[..., None]

    # a little noise against banding on 8-bit gradients
    img += np.random.default_rng(7).normal(0, 0.8, img.shape)
    Image.fromarray(np.clip(img, 0, 255).astype("uint8"), "RGB").save(out, optimize=True)
    print(f"wrote {out}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "iso/roudix-grub-wallpaper.png")
