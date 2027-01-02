# roudix-welcome drawn with the Noctalia team's toolkit. Wayland only:
# modules/home/roudix-welcome.nix keeps the GTK package (default.nix) as fallback.
{ lib, stdenv, python3, gettext, makeWrapper, xdg-utils, roudix-ui-host }:

stdenv.mkDerivation {
  pname = "roudix-welcome-noctalia";
  version = "1.3.0";
  src = ./.;

  nativeBuildInputs = [ gettext makeWrapper ];
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    install -Dm644 roudix_welcome_core.py $out/lib/roudix-welcome/roudix_welcome_core.py
    install -Dm644 ${../roudix-common/roudix_common.py} $out/lib/roudix-welcome/roudix_common.py
    install -Dm644 ${../roudix-ui/roudix_ui.py} $out/lib/roudix-welcome/roudix_ui.py
    mkdir -p $out/bin
    { echo '#!${python3}/bin/python3'; tail -n +2 roudix-welcome-noctalia.py; } > $out/bin/roudix-welcome-noctalia
    chmod +x $out/bin/roudix-welcome-noctalia

    for po in po/*.po; do
      lang=$(basename "$po" .po)
      mkdir -p "$out/share/locale/$lang/LC_MESSAGES"
      msgfmt --check -o "$out/share/locale/$lang/LC_MESSAGES/roudix-welcome.mo" "$po"
    done

    # xdg-utils as a fallback only: the user's own xdg-open comes first.
    wrapProgram $out/bin/roudix-welcome-noctalia \
      --set ROUDIX_UI_HOST ${lib.getExe roudix-ui-host} \
      --suffix PATH : ${lib.makeBinPath [ xdg-utils ]}
    runHook postInstall
  '';

  meta = {
    description = "Roudix Welcome with the Noctalia toolkit";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
    mainProgram = "roudix-welcome-noctalia";
  };
}
