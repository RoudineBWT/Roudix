{ lib
, stdenv
, python3
, git
, gtk4
, libadwaita
, adwaita-icon-theme
, gobject-introspection
, wrapGAppsHook4
, gettext
}:

let
  pythonEnv = python3.withPackages (ps: [ ps.pygobject3 ]);
in
stdenv.mkDerivation {
  pname = "roudix-transfer";
  version = "1.0.0";

  # The app and po/ (compiled to .mo below).
  src = ./.;

  nativeBuildInputs = [ wrapGAppsHook4 gobject-introspection gettext ];
  buildInputs = [ gtk4 libadwaita adwaita-icon-theme ];

  dontBuild = true;

  # git for `push` / restoring from a repository, found even from a minimal PATH.
  preFixup = ''
    gappsWrapperArgs+=(--prefix PATH : ${lib.makeBinPath [ git ]})
  '';

  installPhase = ''
    runHook preInstall

    mkdir -p $out/bin $out/lib/roudix-transfer $out/share/applications \
             $out/share/icons/hicolor/scalable/apps

    # Own icon, same convention as the other Roudix apps: dark badge + a -light variant.
    cp io.roudix.transfer.svg io.roudix.transfer-light.svg $out/share/icons/hicolor/scalable/apps/

    # Which files make up "the personal files of a Roudix" is decided by the installer's own
    # import_local.py (GTK-free): the very same file is shipped here, so the installer and this
    # tool can never disagree about what a backup holds or what an import reads.
    install -Dm644 ${../../iso/roudix-installer/src/roudix_installer/import_local.py} \
      $out/lib/roudix-transfer/import_local.py

    { echo '#!${pythonEnv}/bin/python3'; tail -n +2 roudix-transfer.py; } > $out/bin/roudix-transfer
    chmod +x $out/bin/roudix-transfer

    cat > $out/share/applications/io.roudix.transfer.desktop <<EOT
    [Desktop Entry]
    Type=Application
    Name=Roudix Transfer
    Name[fr]=Transfert Roudix
    Name[es]=Copia de seguridad de Roudix
    Name[pt_BR]=Backup do Roudix
    Name[ru]=Резервные копии Roudix
    Name[zh_CN]=Roudix 备份
    Name[hi]=Roudix बैकअप
    Name[ar]=نسخ Roudix الاحتياطي
    Comment=Carry your local.nix and *-custom.nix files
    Comment[fr]=Emportez vos fichiers local.nix et *-custom.nix sur un autre PC
    Exec=$out/bin/roudix-transfer
    Icon=io.roudix.transfer
    Terminal=false
    StartupNotify=true
    StartupWMClass=io.roudix.Transfer
    Categories=System;Settings;X-Roudix;
    Keywords=transfer;backup;sauvegarde;local.nix;custom;git;usb;nixos;
    EOT

    # Translations: po/<lang>.po → share/locale/<lang>/LC_MESSAGES/roudix-transfer.mo
    for po in po/*.po; do
      [ -e "$po" ] || continue
      lang=$(basename "$po" .po)
      mkdir -p $out/share/locale/$lang/LC_MESSAGES
      msgfmt --check -o $out/share/locale/$lang/LC_MESSAGES/roudix-transfer.mo "$po"
    done

    runHook postInstall
  '';

  meta = {
    description = "Save and restore the personal files of a Roudix (local.nix, *-custom.nix)";
    mainProgram = "roudix-transfer";
    platforms = lib.platforms.linux;
  };
}
