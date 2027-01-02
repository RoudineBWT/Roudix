# roudix-config drawn with the Noctalia team's toolkit. Wayland only:
# modules/home/roudix-config.nix keeps the GTK package (default.nix) as fallback.
{ lib, stdenv, python3, gettext, makeWrapper, roudixConfig, roudix-ui-host }:

stdenv.mkDerivation {
  pname = "roudix-config-noctalia";
  version = "0.2.0";
  src = ./.;
  nativeBuildInputs = [ gettext makeWrapper ];
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    for icon in io.roudix.config.svg io.roudix.config-light.svg; do
      install -Dm644 $icon $out/share/icons/hicolor/scalable/apps/$icon
    done
    mkdir -p $out/bin $out/lib/roudix-config
    cp roudix_config_core.py roudix_config_backends.py *.json $out/lib/roudix-config/
    cp ${../roudix-ui/roudix_ui.py} $out/lib/roudix-config/roudix_ui.py
    { echo '#!${python3}/bin/python3'; tail -n +2 roudix-config-noctalia.py; } > $out/bin/roudix-config-noctalia
    chmod +x $out/bin/roudix-config-noctalia
    for po in po/*.po; do
      lang=$(basename "$po" .po)
      mkdir -p "$out/share/locale/$lang/LC_MESSAGES"
      msgfmt --check -o "$out/share/locale/$lang/LC_MESSAGES/roudix-config.mo" "$po"
    done
    wrapProgram $out/bin/roudix-config-noctalia \
      --set ROUDIX_UI_HOST ${lib.getExe roudix-ui-host} \
      --set ROUDIX_CONFIG_GTK ${lib.getExe roudixConfig} \
      --suffix XDG_DATA_DIRS : $out/share
    runHook postInstall
  '';

  meta = {
    description = "Roudix Config with the Noctalia toolkit";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
    mainProgram = "roudix-config-noctalia";
  };
}
