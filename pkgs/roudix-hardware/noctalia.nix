# roudix-hardware drawn with the Noctalia team's toolkit. Wayland only:
# modules/home/common.nix keeps the GTK package (default.nix) as fallback.
{ lib, stdenv, python3, gettext, makeWrapper, scxctl, systemd, libnotify, roudix-ui-host }:

stdenv.mkDerivation {
  pname = "roudix-hardware-noctalia";
  version = "1.0.0";
  src = ./.;

  nativeBuildInputs = [ gettext makeWrapper python3 ];
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    lib=$out/lib/roudix-hardware
    install -Dm644 icons/roudix-hardware.svg $out/share/icons/hicolor/scalable/apps/io.roudix.hardware.svg

    # Same logic as the GTK app: the part of each page above its widgets.
    python3 extract_core.py pages $lib
    install -Dm644 ${../roudix-common/roudix_common.py} $lib/roudix_common.py
    install -Dm644 ${../roudix-ui/roudix_ui.py} $lib/roudix_ui.py
    # next to hw_hwsync_core.py, where it looks for the CLI first
    install -m755 roudix-hw-sync $lib/roudix-hw-sync
    substituteInPlace $lib/roudix-hw-sync \
      --replace-fail '@localedir@' "$out/share/locale" \
      --replace-fail '@gettext@' "${gettext}/bin/gettext"

    mkdir -p $out/bin
    { echo '#!${python3}/bin/python3'; tail -n +2 roudix-hardware-noctalia.py; } > $out/bin/roudix-hardware-noctalia
    chmod +x $out/bin/roudix-hardware-noctalia

    for app in kernel:roudix-kernel-switcher scheduler:roudix-scheduler hw-sync:roudix-hw-sync sidebar:roudix-hardware; do
      for po in po/''${app%:*}/*.po; do
        lang=$(basename "$po" .po)
        mkdir -p $out/share/locale/$lang/LC_MESSAGES
        msgfmt --check -o $out/share/locale/$lang/LC_MESSAGES/''${app#*:}.mo "$po"
      done
    done

    wrapProgram $out/bin/roudix-hardware-noctalia \
      --set ROUDIX_UI_HOST ${lib.getExe roudix-ui-host} \
      --suffix XDG_DATA_DIRS : $out/share \
      --prefix PATH : ${lib.makeBinPath [ scxctl systemd libnotify ]}
    runHook postInstall
  '';

  meta = {
    description = "Roudix Hardware with the Noctalia toolkit";
    platforms = lib.platforms.linux;
    mainProgram = "roudix-hardware-noctalia";
  };
}
