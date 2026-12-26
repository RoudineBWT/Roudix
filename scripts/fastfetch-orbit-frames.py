#!/usr/bin/env python3
"""Regenerate the roudix-orbit ASCII logo and its animation frames (needs Pillow).

Writes, in dotfiles/fastfetch/:
  roudix-orbit-ascii.txt   the still logo (first frame)
  roudix-orbit-frames.txt  all frames, separated by a line "@@"
  roudix-orbit-animated.gif  the same animation as a GIF, played by the terminal itself
The two planets go round with a comet tail, bigger in front of the emblem and smaller
behind it; the emblem and the orbits stay still.
"""
import math
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw

DIR = Path(__file__).resolve().parent.parent / "dotfiles" / "fastfetch"
N, WIDTH, FRAMES = 680, 40, 36
PAL = {"1": (255, 140, 66), "2": (255, 200, 120), "3": (242, 176, 94),
       "4": (245, 235, 221), "5": (92, 42, 18)}
ORBITS = ((28, "3", 20), (-28, "2", 200))  # tilt, ring colour, planet start angle

# Planet radius (grows in front, shrinks behind) and comet tail.
PLANET, DEPTH = 32, 11
TAIL, TAIL_GAP = 9, 6  # number of puffs, degrees between two of them


def layer():
    return Image.new("RGBA", (N, N))


def emblem():
    src = Image.open(DIR / "roudix-logo.png").convert("RGBA")
    src = src.crop(src.getbbox())
    side = max(src.size)
    square = Image.new("RGBA", (side, side))
    square.paste(src, ((side - src.width) // 2, (side - src.height) // 2))
    size = int(N * 0.64)
    out = layer()
    out.alpha_composite(square.resize((size, size), Image.LANCZOS), ((N - size) // 2,) * 2)
    return out


def rings():
    out = layer()
    for tilt, colour, _ in ORBITS:
        one = layer()
        ImageDraw.Draw(one).ellipse([12, N / 2 - 120, N - 12, N / 2 + 120],
                                    outline=PAL[colour] + (255,), width=14)
        out.alpha_composite(one.rotate(tilt, resample=Image.BICUBIC))
    return out


def frame(step, logo, ring):
    back, front = layer(), layer()
    for tilt, _, start in ORBITS:
        parts = {False: layer(), True: layer()}  # keyed by "in front of the emblem"
        # tail first (farthest puff first), then the planet on top of it
        for puff in range(TAIL, -1, -1):
            angle = math.radians(start + 360 * step / FRAMES - puff * TAIL_GAP)
            x = N / 2 + (N / 2 - 19) * math.cos(angle)
            y = N / 2 + 113 * math.sin(angle)
            radius = PLANET + DEPTH * math.sin(angle)
            if puff:
                radius *= 0.65 * (1 - puff / (TAIL + 1)) + 0.15
            colour = PAL["4" if puff < 3 else "2"]
            ImageDraw.Draw(parts[math.sin(angle) >= 0]).ellipse(
                [x - radius, y - radius, x + radius, y + radius], fill=colour + (255,))
        for in_front, target in ((False, back), (True, front)):
            target.alpha_composite(parts[in_front].rotate(tilt, resample=Image.BICUBIC))
    image = ring.copy()
    for part in (back, logo, front):
        image.alpha_composite(part)
    return image


def quantise(image, w, h):
    data = image.resize((w, h), Image.BOX).load()

    def nearest(px):
        if px[3] < 128:
            return None
        return min(PAL, key=lambda k: sum((a - b) ** 2 for a, b in zip(PAL[k], px)))

    return [[nearest(data[x, y]) for x in range(w)] for y in range(h)]


def braille(image):
    height = WIDTH // 2
    grid = quantise(image, WIDTH * 2, height * 4)
    bits = ((1, 8), (2, 16), (4, 32), (64, 128))
    rows = []
    for cy in range(height):
        row = []
        for cx in range(WIDTH):
            value, colours = 0, []
            for dy in range(4):
                for dx in range(2):
                    key = grid[cy * 4 + dy][cx * 2 + dx]
                    if key:
                        value |= bits[dy][dx]
                        colours.append(key)
            colour = Counter(colours).most_common(1)[0][0] if colours else None
            row.append((chr(0x2800 + value) if value else " ", colour))
        rows.append(row)
    return rows


def text(rows):
    lines = []
    for row in rows:
        current, line = None, ""
        for char, colour in row:
            if colour and colour != current:
                line, current = line + "$" + colour, colour
            line += char
        lines.append(line)  # every line keeps WIDTH columns, so a frame erases the previous one
    return lines


def main():
    logo, ring = emblem(), rings()
    images = [frame(step, logo, ring) for step in range(FRAMES)]
    small = [image.resize((360, 360), Image.LANCZOS) for image in images]
    # GIF, not APNG: ImageMagick (used by fastfetch) only reads all GIF frames here.
    small[0].save(DIR / "roudix-orbit-animated.gif", save_all=True,
                  append_images=small[1:], duration=80, loop=0, disposal=2)
    grids = [braille(image) for image in images]
    # drop the rows that stay empty in every frame
    blank = [all(cell[0] == " " for g in grids for cell in g[y]) for y in range(len(grids[0]))]
    top = blank.index(False)
    bottom = len(blank) - blank[::-1].index(False)
    grids = [g[top:bottom] for g in grids]
    frames = ["\n".join(text(g)) for g in grids]
    (DIR / "roudix-orbit-ascii.txt").write_text(frames[0] + "\n")
    (DIR / "roudix-orbit-frames.txt").write_text("\n@@\n".join(frames) + "\n")


if __name__ == "__main__":
    main()
