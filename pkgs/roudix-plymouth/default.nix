{
  stdenvNoCC,
  imagemagick,
}:

# Plymouth boot splashes for Roudix. One package, ten themes (pick one with
# roudix.boot.plymouth.theme, modules/system/boot/plymouth.nix):
#
#   roudix           logo, gentle pulse, thin progress bar        (default)
#   roudix-spin      logo turning slowly
#   roudix-gradient  warm gradient background + pulsing glow behind the logo
#   roudix-ember     embers rising, a 72-tick progress ring, logo in a growing glow
#   roudix-panda     Pandoudix, the mascot (waves; sleeps on shutdown; teary on messages)
#   roudix-dots      logo + five bouncing dots, no bar
#   roudix-orbit     logo inside a ring of dots, a comet runs around it
#   roudix-sonar     the logo sends out sonar pings (flash + rings) + thin bar
#   roudix-supernova a star ignites into the logo, shock wave + sparks, thin bar
#   roudix-light     cream background, progress line along the bottom of the screen
#
# All of them share the Limine menu colours and a LUKS password prompt. Every
# image is generated here from the logo / mascot (no binary copies to maintain).
stdenvNoCC.mkDerivation {
  pname = "roudix-plymouth";
  version = "1.5.1";

  src = ../../assets;

  nativeBuildInputs = [ imagemagick ];

  dontUnpack = true;
  dontConfigure = true;
  dontBuild = true;

  installPhase = ''
    mascot=${../../assets/mascot}
    logo=$src/logo/roudix-logo.png

    # Every image is generated at about twice its 1080p size: the scripts scale
    # them to the real screen (px() in common.script), so they stay sharp on
    # 4K and are shrunk, not stretched, on full HD.

    # common <theme> <description>: bar, password box, descriptor, script
    common() {
      theme=$out/share/plymouth/themes/$1
      mkdir -p "$theme"

      # Progress bar: track + fill (same size, the fill is scaled in the script)
      magick -size 640x8 xc:none -fill '#3a2010' \
        -draw 'roundrectangle 0,0 639,7 4,4' "$theme/track.png"
      magick -size 640x8 xc:none -fill '#ff8c42' \
        -draw 'roundrectangle 0,0 639,7 4,4' "$theme/fill.png"

      # Password prompt: entry box + bullet
      magick -size 640x80 xc:none -fill '#2a160b' -stroke '#5c2a12' -strokewidth 2 \
        -draw 'roundrectangle 2,2 637,77 16,16' "$theme/box.png"
      magick -size 24x24 xc:none -fill '#f6e2c4' \
        -draw 'circle 12,12 12,0.5' "$theme/bullet.png"

      cat > "$theme/$1.plymouth" <<DESC
    [Plymouth Theme]
    Name=$1
    Description=$2
    ModuleName=script

    [script]
    ImageDir=$theme
    ScriptFile=$theme/$1.script
    DESC

      # One script per theme: shared header + the theme + shared password prompt,
      # messages and main loop (a plain "cat >" because store files are read-only).
      cat ${./.}/common.script ${./.}/$1.script ${./.}/prompt.script > "$theme/$1.script"
    }

    # mkspin <theme> <size>: 48 anti-aliased frames of the logo turning through
    # 60 degrees. The logo has 6-fold symmetry, so frame 47 -> 0 loops with no seam.
    mkspin() {
      for i in $(seq 0 47); do
        ang=$(printf '%d.%02d' $((i * 125 / 100)) $((i * 125 % 100)))
        magick $logo -resize 640x640 -background none -rotate "$ang" +repage \
          -gravity center -extent 640x640 -resize $2x$2 "$theme/spin-$i.png"
      done
    }

    # mkglow <file>: soft orange radial glow
    mkglow() {
      magick -size 720x720 xc:'#ff8c42' \
        \( -size 720x720 radial-gradient:'gray30-black' \) \
        -alpha off -compose copy_opacity -composite "$1"
    }

    # ── roudix: pulsing logo ────────────────────────────────────────────────
    common roudix "Roudix boot splash"
    magick $logo -resize 512x512 "$theme/logo.png"

    # ── roudix-spin: rotating logo ──────────────────────────────────────────
    common roudix-spin "Roudix boot splash, rotating logo"
    mkspin roudix-spin 320

    # ── roudix-gradient: logo + radial glow ─────────────────────────────────
    common roudix-gradient "Roudix boot splash, gradient and glow"
    magick $logo -resize 512x512 "$theme/logo.png"
    mkglow "$theme/glow.png"

    # ── roudix-ember: embers + progress ring + glow + vignette ──────────────
    common roudix-ember "Roudix boot splash, embers and progress ring"
    mkspin roudix-ember 288
    mkglow "$theme/glow.png"
    magick -size 960x540 xc:black \
      \( -size 960x540 radial-gradient:'gray10-gray85' \) \
      -alpha off -compose copy_opacity -composite "$theme/vignette.png"
    # Ember sprites (3 sizes): warm dot, opaque centre fading to transparent
    mkember() {
      magick -size $1x$1 xc:'#ffb35c' \
        \( -size $1x$1 radial-gradient:'white-black' \) \
        -alpha off -compose copy_opacity -composite "$theme/ember-$2.png"
    }
    mkember 18 s
    mkember 30 m
    mkember 48 l
    # Progress ring: 72 ticks, each pre-rotated (5 degree steps) in a 56x56
    # square canvas: dim (under) and lit (on top, faded in by the script)
    for i in $(seq 0 71); do
      for v in "dim #3a2010" "lit #ff8c42"; do
        set -- $v
        magick -size 56x56 xc:none -fill "$2" -draw 'roundrectangle 24,10 31,44 2,2' \
          -background none -rotate $((i * 5)) +repage -gravity center -extent 56x56 \
          "$theme/tick-$1-$i.png"
      done
    done

    # ── roudix-panda: Pandoudix, 3 poses (cut-outs in assets/mascot) ────────
    common roudix-panda "Roudix boot splash, Pandoudix"
    magick $mascot/pandoudix-wave.png  -resize 640x640 "$theme/panda-wave.png"
    magick $mascot/pandoudix-sleep.png -resize 640x640 "$theme/panda-sleep.png"
    magick $mascot/pandoudix-tear.png  -resize 640x640 "$theme/panda-tear.png"

    # ── roudix-dots: logo + five bouncing dots ──────────────────────────────
    common roudix-dots "Roudix boot splash, bouncing dots"
    magick $logo -resize 512x512 "$theme/logo.png"
    magick -size 28x28 xc:none -fill '#ff8c42' \
      -draw 'circle 14,14 14,1' "$theme/dot.png"

    # ── roudix-orbit: ring of dots with a comet running around it ───────────
    common roudix-orbit "Roudix boot splash, orbiting comet"
    magick $logo -resize 512x512 "$theme/logo.png"
    magick -size 20x20 xc:none -fill '#ff8c42' \
      -draw 'circle 10,10 10,1' "$theme/dot-dim.png"
    magick -size 20x20 xc:none -fill '#ffb35c' \
      -draw 'circle 10,10 10,1' "$theme/dot-lit.png"

    # ── roudix-sonar: the logo sends rings (24 pre-drawn sizes) ─────────────
    common roudix-sonar "Roudix boot splash, sonar pings"
    magick $logo -resize 512x512 "$theme/logo.png"
    mkglow "$theme/glow.png"
    # Rings start at the logo's outline (radius 180 on this 2x canvas) and grow
    # to 480; the stroke thins from 10 to 4 px as they spread.
    for i in $(seq 0 23); do
      r=$((180 + i * 300 / 23))
      w100=$((1000 - i * 600 / 23))
      magick -size 1000x1000 xc:none -fill none -stroke '#ff8c42' \
        -strokewidth "$((w100 / 100)).$(printf '%02d' $((w100 % 100)))" \
        -draw "circle 500,500 500,$((500 - r))" "$theme/ring-$i.png"
    done

    # ── roudix-supernova: ignition, six-arc shock wave, sparks ──────────────
    common roudix-supernova "Roudix boot splash, supernova"
    magick $logo -resize 512x512 "$theme/logo.png"
    mkglow "$theme/glow.png"
    # White-hot flash, also used (small) as the charging star
    magick -size 720x720 xc:'#ffe6c2' \
      \( -size 720x720 radial-gradient:'white-black' -level 0%,85% -gamma 0.6 \) \
      -alpha off -compose copy_opacity -composite "$theme/flash.png"
    # Night-blue background: cooler box and track than the brown themes
    magick -size 640x8 xc:none -fill '#2a2436' \
      -draw 'roundrectangle 0,0 639,7 4,4' "$theme/track.png"
    magick -size 640x80 xc:none -fill '#17131f' -stroke '#5c2a12' -strokewidth 2 \
      -draw 'roundrectangle 2,2 637,77 16,16' "$theme/box.png"
    mkember 18 s
    mkember 30 m
    # The wave: two wavy rings cut into six arcs, gaps facing the logo's arms
    # (same shape as the fastfetch logo), then shrunk into 24 sizes.
    arcs() {
      for k in 0 1 2 3 4 5; do
        awk -v k=$k -v R=$1 'BEGIN {
          pi = atan2(0, -1); printf "polyline";
          for (j = 0; j <= 40; j++) {
            a = k * pi / 3 + 0.17 + j / 40 * (pi / 3 - 0.34);
            r = R + 7 * sin(a * 18) + 4 * sin(a * 42);
            printf " %.1f,%.1f", 900 + r * sin(a), 900 - r * cos(a);
          }
        }'
        echo
      done
    }
    magick -size 1800x1800 xc:none -fill none \
      -stroke '#ff8c42' -strokewidth 22 -draw "$(arcs 790)" \
      -stroke '#ffc878' -strokewidth 8 -draw "$(arcs 862)" "$TMPDIR/wave.png"
    for i in $(seq 0 23); do
      s=$((420 + i * 1380 / 23))
      magick "$TMPDIR/wave.png" -resize ''${s}x$s "$theme/ring-$i.png"
    done

    # ── roudix-light: cream background, progress line along the bottom ──────
    common roudix-light "Roudix boot splash, light"
    # The logo was drawn for dark backgrounds (its cream centre vanishes on
    # cream), so it gets a soft brown shadow; the box and bullets are light too.
    magick -size 640x640 xc:none \
      \( $logo -resize 512x512 -background '#5a2a10' -shadow 50x14+0+0 +repage \) \
        -gravity center -geometry +0+10 -composite \
      \( $logo -resize 512x512 \) -gravity center -geometry +0+0 -composite \
      "$theme/logo.png"
    magick -size 640x80 xc:none -fill '#fff6e6' -stroke '#c98a50' -strokewidth 2 \
      -draw 'roundrectangle 2,2 637,77 16,16' "$theme/box.png"
    magick -size 24x24 xc:none -fill '#3a2010' \
      -draw 'circle 12,12 12,0.5' "$theme/bullet.png"
    magick -size 8x4 xc:'#ff8c42' "$theme/line.png"
  '';

  meta = {
    description = "Roudix Plymouth boot splashes";
    platforms = [ "x86_64-linux" "aarch64-linux" ];
  };
}
