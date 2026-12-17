# roudix-cursor — Material Cursors recoloured with the Roudix palette.
#
# Base: varlesh/material-cursors (GPL-3.0). Its SVG sources are re-coloured
# (blue-grey fill -> Roudix accent, black outline -> Roudix outline, badges and
# hands' skin tones -> Roudix palette), then everything is rendered with
# rsvg-convert and packed with xcursorgen. The recipe lives in ./build.sh.
#
# This is the *static* theme (system closure: greeter, GNOME, KDE, Cinnamon, and
# the fallback everywhere else). Colours come from assets/palette/Roudix.json.
# On Noctalia sessions modules/home/theming/cursor.nix runs the very same
# builder (`passthru.builder`) at runtime with the live Noctalia palette and
# shadows this theme in ~/.local/share/icons.
#
#   nix build .#roudix-cursor        # -> result/share/icons/Material-Roudix
#
# Approach borrowed from Ly-sec's cursor module.
{
  lib,
  stdenvNoCC,
  fetchFromGitHub,
  makeWrapper,
  librsvg,
  xcursorgen,
  findutils,
  gawk,
  gnused,
  coreutils,
  # Override to build another colourway, e.g.
  #   callPackage ./. { accentColor = "#E0661A"; outlineColor = "#14100D"; }
  # NOT named `accent` / `outline`: callPackage fills any argument that exists
  # in pkgs even when it has a default, and pkgs.outline is the (unfree) wiki.
  accentColor ? null,
  outlineColor ? null
}:

let
  palette = (builtins.fromJSON (builtins.readFile ../../assets/palette/Roudix.json)).dark;
  term = palette.terminal.normal;

  strip = lib.removePrefix "#";
  accent' = strip (if accentColor != null then accentColor else palette.mPrimary);
  outline' = strip (if outlineColor != null then outlineColor else palette.terminal.background);

  themeName = "Material-Roudix";

  materialSrc = fetchFromGitHub {
    owner = "varlesh";
    repo = "material-cursors";
    rev = "2a5f302fefe04678c421473bed636b4d87774b4a";
    # If this ever mismatches, Nix prints the right one: paste it here.
    hash = "sha256-uC2qx3jF4d2tGLPnXEpogm0vyC053MvDVVdVXX8AZ60=";
  };

  # roudix-cursor-build ACCENT OUTLINE DEST [NAME]
  # Shared by the static theme below and by the live Noctalia sync.
  builder = stdenvNoCC.mkDerivation {
    pname = "roudix-cursor-build";
    version = "1";

    dontUnpack = true;
    dontConfigure = true;
    dontBuild = true;

    nativeBuildInputs = [ makeWrapper ];

    installPhase = ''
      runHook preInstall

      install -Dm755 ${./build.sh} $out/bin/roudix-cursor-build
      substituteInPlace $out/bin/roudix-cursor-build \
        --subst-var-by materialSrc ${materialSrc} \
        --subst-var-by themeName ${themeName} \
        --subst-var-by amber '${palette.mSecondary}' \
        --subst-var-by orange '${palette.mPrimary}' \
        --subst-var-by red '${palette.mError}' \
        --subst-var-by purple '${term.magenta}' \
        --subst-var-by blue '${term.blue}' \
        --subst-var-by teal '${term.cyan}' \
        --subst-var-by hover '${palette.mHover}' \
        --subst-var-by sun '${palette.terminal.bright.yellow}'

      wrapProgram $out/bin/roudix-cursor-build \
        --prefix PATH : ${lib.makeBinPath [
          coreutils
          findutils
          gawk
          gnused
          librsvg
          xcursorgen
        ]}

      runHook postInstall
    '';

    meta = {
      description = "Builds the Roudix cursor theme (Material Cursors, Roudix colours) for a given accent/outline colour";
      mainProgram = "roudix-cursor-build";
      platforms = lib.platforms.linux;
    };
  };
in
stdenvNoCC.mkDerivation {
  pname = "roudix-cursor";
  version = "0-unstable-2022-08-17";

  dontUnpack = true;
  dontConfigure = true;

  buildPhase = ''
    runHook preBuild

    ${lib.getExe builder} '${accent'}' '${outline'}' "$PWD/${themeName}" '${themeName}'

    runHook postBuild
  '';

  installPhase = ''
    runHook preInstall

    install -dm0755 "$out/share/icons"
    cp -r "${themeName}" "$out/share/icons/"

    runHook postInstall
  '';

  passthru = { inherit themeName builder; };

  meta = {
    description = "Material Cursors recoloured with the Roudix palette";
    homepage = "https://github.com/varlesh/material-cursors";
    license = lib.licenses.gpl3Only;
    platforms = lib.platforms.linux;
  };
}
