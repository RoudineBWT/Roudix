{
  lib,
  stdenvNoCC,
  coreutils,
  bash,
  imagemagick,
  wallpapers
}:

stdenvNoCC.mkDerivation {
  pname = "roudix-branding";
  version = "1.0.0";

  src = ../../assets;

  buildInputs = [ bash coreutils imagemagick ];

  installPhase = ''
    # ── PNG icons (all sizes) ───────────────────────────────────────────────
    for SIZE in 16 32 48 64 128 256; do
      mkdir -p $out/share/icons/hicolor/''${SIZE}x''${SIZE}/apps

      convert $src/logo/roudix-logo.png \
        -resize ''${SIZE}x''${SIZE} \
        $out/share/icons/hicolor/''${SIZE}x''${SIZE}/apps/roudix-logo.png

      convert $src/logo/roudix-logo.png \
        -resize ''${SIZE}x''${SIZE} \
        $out/share/icons/hicolor/''${SIZE}x''${SIZE}/apps/start-here-kde.png

      convert $src/logo/roudix-logo.png \
        -resize ''${SIZE}x''${SIZE} \
        $out/share/icons/hicolor/''${SIZE}x''${SIZE}/apps/start-here.png
    done

    # ── Scalable SVG icons ───────────────────────────────────────────────────
    mkdir -p $out/share/icons/hicolor/scalable/apps

    cp $src/logo/roudix-logo.svg \
      $out/share/icons/hicolor/scalable/apps/roudix-logo.svg

    cp $src/logo/roudix-logo.svg \
      $out/share/icons/hicolor/scalable/apps/start-here-kde.svg

    cp $src/logo/roudix-logo.svg \
      $out/share/icons/hicolor/scalable/apps/start-here.svg

    cp $src/logo/roudix-logo.svg \
      $out/share/icons/hicolor/scalable/apps/start-here-kde-symbolic.svg

    # ── Kickoff symbolic icon (highest priority) ──────────────────────────────
    mkdir -p $out/share/icons/hicolor/symbolic/apps

    cp $src/logo/roudix-logo.svg \
      $out/share/icons/hicolor/symbolic/apps/start-here-kde-symbolic.svg

    # ── KDE colour schemes (Roudix Dark / Light) ──────────────────────────────
    # Generated from assets/palette/Roudix.json by
    # scripts/gen-kde-colorscheme.py — re-run it after touching the palette.
    mkdir -p $out/share/color-schemes
    cp $src/kde/color-schemes/RoudixDark.colors  $out/share/color-schemes/RoudixDark.colors
    cp $src/kde/color-schemes/RoudixLight.colors $out/share/color-schemes/RoudixLight.colors

    # ── GNOME Shell themes (Roudix Dark / Light) ──────────────────────────────
    # Generated from assets/palette/Roudix.json by
    # scripts/gen-gnome-shell-theme.py — re-run it after touching the palette.
    # Picked up by the User Themes extension (gnome.nix sets Roudix-Dark).
    for THEME in Roudix-Dark Roudix-Light; do
      mkdir -p $out/share/themes/$THEME/gnome-shell
      cp $src/gnome-shell/$THEME/gnome-shell/gnome-shell.css \
        $out/share/themes/$THEME/gnome-shell/gnome-shell.css
    done

    # ── Terminal colour schemes (palette-generated, see gen-kde-colorscheme.py) ─
    # Konsole: colour schemes + default "Roudix" profile.
    mkdir -p $out/share/konsole
    cp $src/konsole/RoudixDark.colorscheme  $out/share/konsole/RoudixDark.colorscheme
    cp $src/konsole/RoudixLight.colorscheme $out/share/konsole/RoudixLight.colorscheme
    cp $src/konsole/Roudix.profile          $out/share/konsole/Roudix.profile
    # Ptyxis: one palette file with light + dark variants.
    mkdir -p $out/share/org.gnome.Ptyxis/palettes
    cp $src/ptyxis/Roudix.palette $out/share/org.gnome.Ptyxis/palettes/Roudix.palette

    # ── Wallpapers SVG (fallback) ─────────────────────────────────────────────
    mkdir -p $out/share/backgrounds/roudix
    cp ${wallpapers}/roudix-dark.svg $out/share/backgrounds/roudix/roudix-dark.svg
    cp ${wallpapers}/roudix-light.svg $out/share/backgrounds/roudix/roudix-light.svg
    cp ${wallpapers}/roudix_wallpaper_cosmos.svg $out/share/backgrounds/roudix/roudix_wallpaper_cosmos.svg
    cp ${wallpapers}/roudix_wallpaper_dark_logo.svg $out/share/backgrounds/roudix/roudix_wallpaper_dark_logo.svg
    cp ${wallpapers}/roudix_wallpaper_light_logo.svg $out/share/backgrounds/roudix/roudix_wallpaper_light_logo.svg
    cp ${wallpapers}/roudix_wallpaper_orbit.svg $out/share/backgrounds/roudix/roudix_wallpaper_orbit.svg
    cp ${wallpapers}/roudix_wallpaper_drift.svg $out/share/backgrounds/roudix/roudix_wallpaper_drift.svg
    cp ${wallpapers}/Roudix_Moonrise.jpg $out/share/backgrounds/roudix/Roudix_Moonrise.jpg

    # ── Wallpapers PNG GNOME (libpng/librsvg crash workaround) ────────────────
    # -strip                   : strips metadata and ICC profiles
    # -define png:color-type=2 : forces RGB with no alpha channel
    # -depth 8                 : forces 8 bits per channel
    convert ${wallpapers}/roudix-dark.svg \
      -resize 3840x2160 \
      -strip \
      -define png:color-type=2 \
      -depth 8 \
      $out/share/backgrounds/roudix/roudix-dark.png

    convert ${wallpapers}/roudix-light.svg \
      -resize 3840x2160 \
      -strip \
      -define png:color-type=2 \
      -depth 8 \
      $out/share/backgrounds/roudix/roudix-light.png

      convert ${wallpapers}/roudix_wallpaper_cosmos.svg \
        -resize 3840x2160 \
        -strip \
        -define png:color-type=2 \
        -depth 8 \
        $out/share/backgrounds/roudix/roudix_wallpaper_cosmos.png

        convert ${wallpapers}/roudix_wallpaper_dark_logo.svg \
          -resize 3840x2160 \
          -strip \
          -define png:color-type=2 \
          -depth 8 \
          $out/share/backgrounds/roudix/roudix_wallpaper_dark_logo.png

          convert ${wallpapers}/roudix_wallpaper_light_logo.svg \
            -resize 3840x2160 \
            -strip \
            -define png:color-type=2 \
            -depth 8 \
            $out/share/backgrounds/roudix/roudix_wallpaper_light_logo.png

    convert ${wallpapers}/roudix_wallpaper_orbit.svg \
      -resize 3840x2160 \
      -strip \
      -define png:color-type=2 \
      -depth 8 \
      $out/share/backgrounds/roudix/roudix_wallpaper_orbit.png

    convert ${wallpapers}/roudix_wallpaper_drift.svg \
      -resize 3840x2160 \
      -strip \
      -define png:color-type=2 \
      -depth 8 \
      $out/share/backgrounds/roudix/roudix_wallpaper_drift.png

    # ── Amber Repose (previous default, still shipped as a regular wallpaper; Vitrail, the default, comes from the loop below) ─
    convert ${wallpapers}/roudix-amber-repose.png \
      -strip \
      -define png:color-type=2 \
      -depth 8 \
      $out/share/backgrounds/roudix/roudix-amber-repose.png

    # ── Extra wallpapers PNG (GNOME) ──────────────────────────────────────────
    for WP in roudix-ember-cove roudix-bamboo-dusk roudix-emberlit-valley roudix-emblem roudix-solstice roudix-ember-halo roudix-kaede-shrine roudix-forge roudix-kirigami roudix-amber roudix-relic roudix-basalt roudix-vortex roudix-honey roudix-filament roudix-dawn roudix-skyward roudix-firefly roudix-papercraft roudix-sumi roudix-hologram roudix-origami roudix-graffiti roudix-vitrail roudix-breeze roudix-wisp roudix-grove roudix-clockwork roudix-sanctuary roudix-rooftop roudix-charge roudix-hero roudix-ready roudix-harvest roudix-canopy roudix-millstream roudix-furrow roudix-mesa roudix-hamlet roudix-beacon roudix-nocturne roudix-leap roudix-jubilee roudix-supernova roudix-spacewalk roudix-confluence roudix-corona roudix-flare; do
      convert ${wallpapers}/$WP.png \
        -strip \
        -define png:color-type=2 \
        -depth 8 \
        $out/share/backgrounds/roudix/$WP.png
    done

    # ── Wallpaper KDE Ember Cove ──────────────────────────────────────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixEmberCove/contents/images

    cp ${wallpapers}/roudix-ember-cove.png \
      $out/share/wallpapers/RoudixEmberCove/contents/images/2560x1440.png

    convert ${wallpapers}/roudix-ember-cove.png \
      -resize 400x225 \
      $out/share/wallpapers/RoudixEmberCove/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixEmberCove/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixEmberCove",
    "License": "AGPL-3.0+",
    "Name": "Roudix Ember Cove",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixEmberCove"
}
JSONEOF

    # ── Wallpaper KDE Bamboo Dusk ───────────────────────────────────────────────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixBambooDusk/contents/images

    cp ${wallpapers}/roudix-bamboo-dusk.png \
      $out/share/wallpapers/RoudixBambooDusk/contents/images/2560x1440.png

    convert ${wallpapers}/roudix-bamboo-dusk.png \
      -resize 400x225 \
      $out/share/wallpapers/RoudixBambooDusk/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixBambooDusk/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixBambooDusk",
    "License": "AGPL-3.0+",
    "Name": "Roudix Bamboo Dusk",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixBambooDusk"
}
JSONEOF

    # ── Wallpaper KDE Roudix Emberlit Valley ───────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixEmberlitValley/contents/images

    cp ${wallpapers}/roudix-emberlit-valley.png \
      $out/share/wallpapers/RoudixEmberlitValley/contents/images/2560x1440.png

    convert ${wallpapers}/roudix-emberlit-valley.png \
      -resize 400x225 \
      $out/share/wallpapers/RoudixEmberlitValley/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixEmberlitValley/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixEmberlitValley",
    "License": "AGPL-3.0+",
    "Name": "Roudix Emberlit Valley",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixEmberlitValley"
}
JSONEOF

    # ── Wallpaper KDE Roudix Emblem ───────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixEmblem/contents/images

    cp ${wallpapers}/roudix-emblem.png \
      $out/share/wallpapers/RoudixEmblem/contents/images/2560x1440.png

    convert ${wallpapers}/roudix-emblem.png \
      -resize 400x225 \
      $out/share/wallpapers/RoudixEmblem/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixEmblem/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixEmblem",
    "License": "AGPL-3.0+",
    "Name": "Roudix Emblem",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixEmblem"
}
JSONEOF

    # ── Wallpaper KDE Kaede Shrine ─────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixKaedeShrine/contents/images

    cp ${wallpapers}/roudix-kaede-shrine.png \
      $out/share/wallpapers/RoudixKaedeShrine/contents/images/2560x1440.png

    convert ${wallpapers}/roudix-kaede-shrine.png \
      -resize 400x225 \
      $out/share/wallpapers/RoudixKaedeShrine/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixKaedeShrine/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixKaedeShrine",
    "License": "AGPL-3.0+",
    "Name": "Roudix Kaede Shrine",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixKaedeShrine"
}
JSONEOF

    # ── Wallpaper KDE Roudix Solstice ───────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixSolstice/contents/images

    cp ${wallpapers}/roudix-solstice.png \
      $out/share/wallpapers/RoudixSolstice/contents/images/2560x1440.png

    convert ${wallpapers}/roudix-solstice.png \
      -resize 400x225 \
      $out/share/wallpapers/RoudixSolstice/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixSolstice/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixSolstice",
    "License": "AGPL-3.0+",
    "Name": "Roudix Solstice",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixSolstice"
}
JSONEOF

    # ── Wallpaper KDE Roudix Ember Halo ───────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixEmberHalo/contents/images

    cp ${wallpapers}/roudix-ember-halo.png \
      $out/share/wallpapers/RoudixEmberHalo/contents/images/2560x1440.png

    convert ${wallpapers}/roudix-ember-halo.png \
      -resize 400x225 \
      $out/share/wallpapers/RoudixEmberHalo/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixEmberHalo/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixEmberHalo",
    "License": "AGPL-3.0+",
    "Name": "Roudix Ember Halo",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixEmberHalo"
}
JSONEOF

    # ── Wallpaper KDE Roudix Amber Repose (former default) ───────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixAmberRepose/contents/images

    cp ${wallpapers}/roudix-amber-repose.png \
      $out/share/wallpapers/RoudixAmberRepose/contents/images/2560x1440.png

    convert ${wallpapers}/roudix-amber-repose.png \
      -resize 400x225 \
      $out/share/wallpapers/RoudixAmberRepose/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixAmberRepose/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixAmberRepose",
    "License": "AGPL-3.0+",
    "Name": "Roudix Amber Repose",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixAmberRepose"
}
JSONEOF

    # ── Wallpaper KDE Dark ────────────────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixDark/contents/images

    convert ${wallpapers}/roudix-dark.svg \
      -resize 3840x2160 \
      $out/share/wallpapers/RoudixDark/contents/images/3840x2160.png

    convert ${wallpapers}/roudix-dark.svg \
      -resize 400x250 \
      $out/share/wallpapers/RoudixDark/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixDark/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixDark",
    "License": "AGPL-3.0+",
    "Name": "Roudix Dark",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixDark"
}
JSONEOF

    # ── Wallpaper KDE Light ───────────────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixLight/contents/images

    convert ${wallpapers}/roudix-light.svg \
      -resize 3840x2160 \
      $out/share/wallpapers/RoudixLight/contents/images/3840x2160.png

    convert ${wallpapers}/roudix-light.svg \
      -resize 400x250 \
      $out/share/wallpapers/RoudixLight/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixLight/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixLight",
    "License": "AGPL-3.0+",
    "Name": "Roudix Light",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixLight"
}
JSONEOF

    # ── Wallpaper KDE Cosmos ──────────────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixCosmos/contents/images

    convert ${wallpapers}/roudix_wallpaper_cosmos.svg \
      -resize 3840x2160 \
      $out/share/wallpapers/RoudixCosmos/contents/images/3840x2160.png

    convert ${wallpapers}/roudix_wallpaper_cosmos.svg \
      -resize 400x250 \
      $out/share/wallpapers/RoudixCosmos/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixCosmos/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixCosmos",
    "License": "AGPL-3.0+",
    "Name": "Roudix Cosmos",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixCosmos"
}
JSONEOF

    # ── Wallpaper KDE Dark Logo ───────────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixDarkLogo/contents/images

    convert ${wallpapers}/roudix_wallpaper_dark_logo.svg \
      -resize 3840x2160 \
      $out/share/wallpapers/RoudixDarkLogo/contents/images/3840x2160.png

    convert ${wallpapers}/roudix_wallpaper_dark_logo.svg \
      -resize 400x250 \
      $out/share/wallpapers/RoudixDarkLogo/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixDarkLogo/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixDarkLogo",
    "License": "AGPL-3.0+",
    "Name": "Roudix Dark Logo",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixDarkLogo"
}
JSONEOF

    # ── Wallpaper KDE Light Logo ──────────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixLightLogo/contents/images

    convert ${wallpapers}/roudix_wallpaper_light_logo.svg \
      -resize 3840x2160 \
      $out/share/wallpapers/RoudixLightLogo/contents/images/3840x2160.png

    convert ${wallpapers}/roudix_wallpaper_light_logo.svg \
      -resize 400x250 \
      $out/share/wallpapers/RoudixLightLogo/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixLightLogo/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixLightLogo",
    "License": "AGPL-3.0+",
    "Name": "Roudix Light Logo",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixLightLogo"
}
JSONEOF

    # ── Wallpaper KDE Orbit ───────────────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixOrbit/contents/images

    convert ${wallpapers}/roudix_wallpaper_orbit.svg \
      -resize 3840x2160 \
      $out/share/wallpapers/RoudixOrbit/contents/images/3840x2160.png

    convert ${wallpapers}/roudix_wallpaper_orbit.svg \
      -resize 400x250 \
      $out/share/wallpapers/RoudixOrbit/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixOrbit/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixOrbit",
    "License": "AGPL-3.0+",
    "Name": "Roudix Orbit",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixOrbit"
}
JSONEOF

    # ── Wallpaper KDE Drift ───────────────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixDrift/contents/images

    convert ${wallpapers}/roudix_wallpaper_drift.svg \
      -resize 3840x2160 \
      $out/share/wallpapers/RoudixDrift/contents/images/3840x2160.png

    convert ${wallpapers}/roudix_wallpaper_drift.svg \
      -resize 400x250 \
      $out/share/wallpapers/RoudixDrift/contents/screenshot.png

    cat <<JSONEOF > $out/share/wallpapers/RoudixDrift/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixDrift",
    "License": "AGPL-3.0+",
    "Name": "Roudix Drift",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixDrift"
}
JSONEOF

    # ── Wallpaper KDE Moonrise ────────────────────────────────────────────────
    mkdir -p $out/share/wallpapers/RoudixMoonrise/contents/images

    cp ${wallpapers}/Roudix_Moonrise.jpg \
      $out/share/wallpapers/RoudixMoonrise/contents/images/2560x1440.jpg

    convert ${wallpapers}/Roudix_Moonrise.jpg \
      -resize 400x250 \
      $out/share/wallpapers/RoudixMoonrise/contents/screenshot.jpg

    cat <<JSONEOF > $out/share/wallpapers/RoudixMoonrise/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "RoudixMoonrise",
    "License": "AGPL-3.0+",
    "Name": "Roudix Moonrise",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "RoudixMoonrise"
}
JSONEOF

    # ── Wallpapers KDE: Forge, Kirigami, Amber, Relic, Basalt, Vortex, Honey, Filament, Dawn, Skyward, Firefly, Papercraft, Sumi, Hologram, Origami, Graffiti, Vitrail, Breeze, Wisp, Grove, Clockwork, Sanctuary, Rooftop, Charge, Hero, Ready, Harvest, Canopy, Millstream, Furrow, Mesa, Hamlet, Beacon, Nocturne, Leap, Jubilee, Supernova, Spacewalk, Confluence, Corona, Flare ──
    for WP in forge kirigami amber relic basalt vortex honey filament dawn skyward firefly papercraft sumi hologram origami graffiti vitrail breeze wisp grove clockwork sanctuary rooftop charge hero ready harvest canopy millstream furrow mesa hamlet beacon nocturne leap jubilee supernova spacewalk confluence corona flare; do
      NAME="$(echo "$WP" | sed 's/^./\U&/')"
      mkdir -p $out/share/wallpapers/Roudix$NAME/contents/images

      cp ${wallpapers}/roudix-$WP.png \
        $out/share/wallpapers/Roudix$NAME/contents/images/2560x1440.png

      convert ${wallpapers}/roudix-$WP.png \
        -resize 400x225 \
        $out/share/wallpapers/Roudix$NAME/contents/screenshot.png

      cat <<JSONEOF > $out/share/wallpapers/Roudix$NAME/metadata.json
{
  "KPlugin": {
    "Authors": [ { "Name": "Roudix" } ],
    "Id": "Roudix$NAME",
    "License": "AGPL-3.0+",
    "Name": "Roudix $NAME",
    "Version": "1.0"
  },
  "KPackageStructure": "Wallpaper/Images",
  "X-KDE-PluginInfo-Name": "Roudix$NAME"
}
JSONEOF
    done

    # ── GNOME background properties entries ───────────────────────────────────
    mkdir -p $out/share/gnome-background-properties
    cat <<XMLEOF > $out/share/gnome-background-properties/roudix.xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE wallpapers SYSTEM "gnome-wp-list.dtd">
<wallpapers>
  <wallpaper deleted="false">
    <name>Roudix Kaede Shrine</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-kaede-shrine.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Ember Cove</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-ember-cove.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Bamboo Dusk</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-bamboo-dusk.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Emberlit Valley</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-emberlit-valley.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Emblem</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-emblem.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Solstice</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-solstice.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Ember Halo</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-ember-halo.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Amber Repose</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-amber-repose.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Forge</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-forge.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Kirigami</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-kirigami.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Amber</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-amber.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Relic</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-relic.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Basalt</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-basalt.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Vortex</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-vortex.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Honey</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-honey.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Filament</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-filament.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Dawn</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-dawn.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Skyward</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-skyward.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Firefly</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-firefly.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Papercraft</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-papercraft.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Sumi</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-sumi.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#F5EBDC</pcolor>
    <scolor>#F5EBDC</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Hologram</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-hologram.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Origami</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-origami.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Graffiti</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-graffiti.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Vitrail</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-vitrail.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Breeze</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-breeze.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Wisp</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-wisp.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Grove</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-grove.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Clockwork</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-clockwork.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Sanctuary</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-sanctuary.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Rooftop</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-rooftop.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Charge</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-charge.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Hero</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-hero.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Ready</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-ready.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Harvest</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-harvest.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Canopy</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-canopy.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Millstream</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-millstream.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Furrow</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-furrow.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Mesa</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-mesa.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Hamlet</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-hamlet.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Beacon</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-beacon.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#F5EBDC</pcolor>
    <scolor>#F5EBDC</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Nocturne</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-nocturne.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Leap</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-leap.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Jubilee</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-jubilee.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Supernova</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-supernova.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Spacewalk</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-spacewalk.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Confluence</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-confluence.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Corona</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-corona.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Flare</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-flare.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix-light.png</filename>
    <filename-dark>/run/current-system/sw/share/backgrounds/roudix/roudix-dark.png</filename-dark>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#FBF5EE</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Cosmos</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix_wallpaper_cosmos.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Moonrise</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/Roudix_Moonrise.jpg</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Logo</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix_wallpaper_light_logo.png</filename>
    <filename-dark>/run/current-system/sw/share/backgrounds/roudix/roudix_wallpaper_dark_logo.png</filename-dark>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#FBF5EE</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Orbit</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix_wallpaper_orbit.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
  <wallpaper deleted="false">
    <name>Roudix Drift</name>
    <filename>/run/current-system/sw/share/backgrounds/roudix/roudix_wallpaper_drift.png</filename>
    <options>zoom</options>
    <shade_type>solid</shade_type>
    <pcolor>#14100D</pcolor>
    <scolor>#14100D</scolor>
  </wallpaper>
</wallpapers>
XMLEOF
  '';

  meta = {
    description = "Roudix branding";
    license = lib.licenses.agpl3Plus;
  };
}
