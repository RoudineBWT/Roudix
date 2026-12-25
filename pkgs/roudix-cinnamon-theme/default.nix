# Deux thèmes Cinnamon aux couleurs de assets/palette/Roudix.json.
# Dans Paramètres → Thèmes, "Applications" et "Bureau" se choisissent à part,
# donc les deux se mélangent librement.
#   Roudix       apps : adw-gtk3-dark    bureau : thème "Cinnamon" d'origine
#   Roudix-Mint  apps et bureau : Mint-Y-Dark-Aqua
{ lib, runCommand, writeText, adw-gtk3, cinnamon, mint-themes, python3 }:

let
  palette = ../../assets/palette/Roudix.json;
  c = (builtins.fromJSON (builtins.readFile palette)).dark;
  adwColors = writeText "roudix-colors.css" (import ../../modules/home/theming/_gtk-named-colors.nix {
    inherit lib;
    p = {
      primary = c.mPrimary;
      onPrimary = c.mOnPrimary;
      error = c.mError;
      onError = c.mOnError;
      surface = c.mSurface;
      onSurface = c.mOnSurface;
      surfaceVariant = c.mSurfaceVariant;
      outline = c.mOutline;
    };
  });
in
runCommand "roudix-cinnamon-themes"
  { nativeBuildInputs = [ (python3.withPackages (ps: [ ps.pillow ])) ]; }
  ''
    themes=$out/share/themes

    # ── Roudix ──────────────────────────────────────────────────────────
    mkdir -p $themes/Roudix/cinnamon
    cp -rL ${adw-gtk3}/share/themes/adw-gtk3-dark/. $themes/Roudix/
    cp -rL ${cinnamon}/share/cinnamon/theme/. $themes/Roudix/cinnamon/
    chmod -R u+w $themes/Roudix
    test -f $themes/Roudix/cinnamon/cinnamon.css
    python3 ${./recolor.py} $themes/Roudix/cinnamon ${palette}
    for css in $themes/Roudix/gtk-3.0/gtk.css $themes/Roudix/gtk-3.0/gtk-dark.css; do
      if [ -f "$css" ]; then cat ${adwColors} >> "$css"; fi
    done
    sed -i -e 's/^Name=.*/Name=Roudix/' \
           -e 's/^GtkTheme=.*/GtkTheme=Roudix/' $themes/Roudix/index.theme

    # ── Roudix-Mint ─────────────────────────────────────────────────────
    theme=$themes/Roudix-Mint
    mkdir -p $theme
    src=${mint-themes}/share/themes/Mint-Y-Dark-Aqua
    for part in cinnamon gtk-2.0 gtk-3.0 gtk-4.0 index.theme; do
      cp -rL $src/$part $theme/
    done
    chmod -R u+w $theme
    sed -i -e 's/^Name=.*/Name=Roudix-Mint/' \
           -e 's/^GtkTheme=.*/GtkTheme=Roudix-Mint/' $theme/index.theme
    python3 ${./recolor.py} $theme ${palette}
  ''
