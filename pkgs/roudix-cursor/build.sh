#!/usr/bin/env bash
# roudix-cursor-build ACCENT OUTLINE DEST [NAME]
#
# Builds the Roudix cursor theme into DEST (DEST/cursors + DEST/index.theme).
#
#   ACCENT   RRGGBB  main cursor fill         (Roudix: mPrimary)
#   OUTLINE  RRGGBB  cursor outline / pads    (Roudix: terminal background)
#
# Recipe: take the SVG sources of varlesh/material-cursors, swap their
# colours for the Roudix palette (hands included), render every SVG with
# rsvg-convert and pack the PNGs with xcursorgen.
#
# Used both by pkgs/roudix-cursor (static theme) and by
# modules/home/theming/cursor.nix (live recolour from the Noctalia palette).
set -euo pipefail

src='@materialSrc@'

accent="${1:-}"
outline="${2:-}"
dest="${3:-}"
name="${4:-@themeName@}"

hex='^[0-9A-Fa-f]{6}$'
if [[ ! "$accent" =~ $hex || ! "$outline" =~ $hex || -z "$dest" ]]; then
  echo "usage: roudix-cursor-build RRGGBB RRGGBB DEST [NAME]" >&2
  exit 2
fi

work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
svg="$work/svg"
png="$work/png"
cfg="$work/config"
mkdir -p "$svg" "$png" "$cfg"

cp -r "$src"/src/material_cursors/*.svg "$svg"/
cp "$src"/src/config/*.cursor "$cfg"/
chmod -R u+w "$work"

# --- 1. Palette ---------------------------------------------------------
# Material's blue-grey fill -> accent, black outline -> outline colour; the
# coloured badges/spinners (amber, orange, red, purple, blues, teal) are
# mapped to the fixed Roudix palette; the hands' skin tones become accent /
# hover / light-amber. Shadows (#000000) are left alone.
sed -i \
  -e "s/#526d78/#$accent/Ig" \
  -e "s/#010101/#$outline/Ig" \
  -e 's/#ffc107/@amber@/Ig' \
  -e 's/#fb8300/@orange@/Ig' \
  -e 's/#fa3e30/@red@/Ig' \
  -e 's/#f44336/@red@/Ig' \
  -e 's/#a544c9/@purple@/Ig' \
  -e 's/#03a9f4/@blue@/Ig' \
  -e 's/#278df2/@blue@/Ig' \
  -e 's/#2196f3/@blue@/Ig' \
  -e 's/#009688/@teal@/Ig' \
  -e 's/#eba384/#'"$accent"'/Ig' \
  -e 's/#f4bb8e/@hover@/Ig' \
  -e 's/#f6cba8/@sun@/Ig' \
  "$svg"/*.svg

# --- 2. Render -----------------------------------------------------------
# Same file names as upstream's build.sh: <svg>_<size>.png; the *_24.svg set
# feeds the 24/48 px sizes, the 32-px set feeds 32/64.
render() {
  local f="$1" base sizes s
  base="$(basename "$f" .svg)"
  if [[ "$base" == *_24 ]]; then sizes="24 48"; else sizes="32 64"; fi
  for s in $sizes; do
    rsvg-convert -w "$s" -h "$s" -o "$png/${base}_${s}.png" "$f"
  done
}
export -f render
export png
find "$svg" -name '*.svg' -print0 | xargs -0 -n 1 -P "$(nproc)" bash -c 'render "$0"'

# --- 3. Pack XCursor files ----------------------------------------------
install -dm0755 "$dest/cursors"
for c in "$cfg"/*.cursor; do
  xcursorgen -p "$png" "$c" "$dest/cursors/$(basename "$c" .cursor)"
done

# --- 4. Aliases -----------------------------------------------------------
# cursorList is "<alias> <target>".
while read -r link target; do
  [[ -n "$link" ]] || continue
  [[ -e "$dest/cursors/$link" || -L "$dest/cursors/$link" ]] && continue
  ln -s "$target" "$dest/cursors/$link"
done < "$src/src/cursorList"

cat > "$dest/index.theme" <<THEME
[Icon Theme]
Name=$name
Comment=Material Cursors in the Roudix palette
THEME
