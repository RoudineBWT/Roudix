{ lib, stdenv, python3, gtk4, libadwaita, gobject-introspection, wrapGAppsHook4, gettext, scxctl, systemd }:

stdenv.mkDerivation {
  pname = "roudix-hardware";
  version = "1.0.0";
  src = ./.;

  nativeBuildInputs = [ wrapGAppsHook4 gobject-introspection gettext ];
  buildInputs = [ gtk4 libadwaita (python3.withPackages (ps: [ ps.pygobject3 ])) ];

  installPhase = ''
    runHook preInstall
    mkdir -p $out/bin $out/share/applications $out/share/icons/hicolor/scalable/apps

    install -m755 roudix-hardware.py $out/bin/roudix-hardware
    install -m644 pages/kernel.py $out/bin/_kernel.py
    install -m644 pages/scheduler.py $out/bin/_scheduler.py
    install -m644 pages/hwsync.py $out/bin/_hwsync.py
    install -m755 roudix-hw-sync $out/bin/roudix-hw-sync
    substituteInPlace $out/bin/roudix-hw-sync \
      --replace-fail '@localedir@' "$out/share/locale" \
      --replace-fail '@gettext@' "${gettext}/bin/gettext"

    install -Dm644 ${../roudix-common/roudix_common.py} $out/lib/roudix-hardware/roudix_common.py

    # Old command names open the matching page
    for pair in kernel-switcher:kernel scheduler:scheduler hw-sync-gui:hardware; do
      printf '#!${stdenv.shell}\nexec %s/bin/roudix-hardware --page %s\n' "$out" "''${pair#*:}" \
        > $out/bin/roudix-''${pair%:*}
      chmod +x $out/bin/roudix-''${pair%:*}
    done

    cp icons/roudix-hardware.svg $out/share/icons/hicolor/scalable/apps/io.roudix.hardware.svg
    cat > $out/share/applications/io.roudix.hardware.desktop << EOF
    [Desktop Entry]
    Type=Application
    Name=Roudix Hardware
    Comment=Kernel, SCX scheduler and hardware sync
    Comment[fr]=Noyau, ordonnanceur SCX et détection du matériel
    Exec=roudix-hardware
    Icon=io.roudix.hardware
    Categories=System;Settings;X-Roudix;
    EOF

    for app in kernel:roudix-kernel-switcher scheduler:roudix-scheduler hw-sync:roudix-hw-sync; do
      for po in po/''${app%:*}/*.po; do
        lang=$(basename "$po" .po)
        mkdir -p $out/share/locale/$lang/LC_MESSAGES
        msgfmt --check -o $out/share/locale/$lang/LC_MESSAGES/''${app#*:}.mo "$po"
      done
    done
    for po in po/sidebar/*.po; do
      lang=$(basename "$po" .po)
      mkdir -p $out/share/locale/$lang/LC_MESSAGES
      msgfmt --check -o $out/share/locale/$lang/LC_MESSAGES/roudix-hardware.mo "$po"
    done
    runHook postInstall
  '';

  preFixup = ''
    gappsWrapperArgs+=(--prefix PATH : ${lib.makeBinPath [ scxctl systemd ]})
  '';

  # Old command names and their page (used by modules/home/theming/with-toolkit-ui.nix).
  passthru.pageAliases = {
    roudix-kernel-switcher = "kernel";
    roudix-scheduler = "scheduler";
    roudix-hw-sync-gui = "hardware";
  };

  meta.platforms = lib.platforms.linux;
}
