{ lib, stdenv, python3, gtk4, libadwaita, adwaita-icon-theme, gobject-introspection
, wrapGAppsHook4, gettext, samba, avahi }:

let
  pythonEnv = python3.withPackages (ps: [ ps.pygobject3 ]);
in
stdenv.mkDerivation {
  pname = "roudix-samba";
  version = "1.1.0";
  src = ./.;

  nativeBuildInputs = [ wrapGAppsHook4 gobject-introspection gettext ];
  buildInputs = [ gtk4 libadwaita adwaita-icon-theme ];
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    install -Dm644 roudix_samba_core.py $out/lib/roudix-samba/roudix_samba_core.py
    mkdir -p $out/bin $out/share/applications
    { echo '#!${pythonEnv}/bin/python3'; tail -n +2 roudix-samba.py; } > $out/bin/roudix-samba
    chmod +x $out/bin/roudix-samba
    # pkexec runs this path for the credentials helper
    substituteInPlace $out/bin/roudix-samba --replace-fail 'SELF = "@self@"' "SELF = \"$out/bin/roudix-samba\""

    for icon in io.roudix.samba.svg io.roudix.samba-light.svg; do
      install -Dm644 $icon $out/share/icons/hicolor/scalable/apps/$icon
    done

    cat > $out/share/applications/io.roudix.samba.desktop <<EOF
    [Desktop Entry]
    Type=Application
    Name=Roudix Samba
    Comment=Mount Samba network shares
    Comment[fr]=Monte des partages réseau Samba
    Exec=roudix-samba
    Icon=io.roudix.samba
    Terminal=false
    Categories=System;Settings;X-Roudix;
    Keywords=samba;smb;cifs;nas;share;partage;network;réseau;
    EOF

    for po in po/*.po; do
      lang=$(basename "$po" .po)
      mkdir -p "$out/share/locale/$lang/LC_MESSAGES"
      msgfmt --check -o "$out/share/locale/$lang/LC_MESSAGES/roudix-samba.mo" "$po"
    done
    runHook postInstall
  '';

  # smbclient lists a server's shares, avahi-browse finds the servers
  preFixup = ''
    gappsWrapperArgs+=(--prefix PATH : ${lib.makeBinPath [ samba avahi ]})
  '';

  meta = {
    description = "GTK4/Adwaita Samba share mounter for Roudix";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
    mainProgram = "roudix-samba";
  };
}
