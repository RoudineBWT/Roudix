# roudix-transfer drawn with the Noctalia team's toolkit. Wayland only:
# modules/home/common.nix keeps the GTK package (default.nix) as fallback.
{ lib, stdenv, python3, git, gettext, makeWrapper, roudix-ui-host }:

stdenv.mkDerivation {
  pname = "roudix-transfer-noctalia";
  version = "1.0.0";
  src = ./.;

  nativeBuildInputs = [ gettext makeWrapper ];
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    install -Dm644 roudix-transfer.py $out/lib/roudix-transfer/roudix_transfer.py
    install -Dm644 ${../../iso/roudix-installer/src/roudix_installer/import_local.py} \
      $out/lib/roudix-transfer/import_local.py
    install -Dm644 ${../roudix-ui/roudix_ui.py} $out/lib/roudix-transfer/roudix_ui.py
    mkdir -p $out/bin
    { echo '#!${python3}/bin/python3'; tail -n +2 roudix-transfer-noctalia.py; } > $out/bin/roudix-transfer-noctalia
    chmod +x $out/bin/roudix-transfer-noctalia

    for po in po/*.po; do
      lang=$(basename "$po" .po)
      mkdir -p "$out/share/locale/$lang/LC_MESSAGES"
      msgfmt --check -o "$out/share/locale/$lang/LC_MESSAGES/roudix-transfer.mo" "$po"
    done

    wrapProgram $out/bin/roudix-transfer-noctalia \
      --set ROUDIX_UI_HOST ${lib.getExe roudix-ui-host} \
      --prefix PATH : ${lib.makeBinPath [ git ]}
    runHook postInstall
  '';

  meta = {
    description = "Roudix Transfer with the Noctalia toolkit";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
    mainProgram = "roudix-transfer-noctalia";
  };
}
