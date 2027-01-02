# roudix-samba drawn with the Noctalia team's toolkit. Wayland only:
# modules/home/common.nix keeps the GTK package (default.nix) as fallback.
{ lib, stdenv, python3, gettext, glib, gobject-introspection, wrapGAppsNoGuiHook
, samba, avahi, libnotify, roudix-ui-host }:

let
  # PyGObject: to ask the XDG portal for the desktop's folder chooser.
  pythonEnv = python3.withPackages (ps: [ ps.pygobject3 ]);
in

stdenv.mkDerivation {
  pname = "roudix-samba-noctalia";
  version = "1.1.0";
  src = ./.;

  nativeBuildInputs = [ gettext gobject-introspection wrapGAppsNoGuiHook ];
  buildInputs = [ glib ];
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    # Own icons, so the header also has one with `nix run`.
    for icon in io.roudix.samba.svg io.roudix.samba-light.svg; do
      install -Dm644 $icon $out/share/icons/hicolor/scalable/apps/$icon
    done
    install -Dm644 roudix_samba_core.py $out/lib/roudix-samba/roudix_samba_core.py
    install -Dm644 ${../roudix-ui/roudix_ui.py} $out/lib/roudix-samba/roudix_ui.py
    mkdir -p $out/bin
    { echo '#!${pythonEnv}/bin/python3'; tail -n +2 roudix-samba-noctalia.py; } > $out/bin/roudix-samba-noctalia
    chmod +x $out/bin/roudix-samba-noctalia
    # pkexec runs this path for the credentials helper
    substituteInPlace $out/bin/roudix-samba-noctalia --replace-fail 'SELF = "@self@"' "SELF = \"$out/bin/.roudix-samba-noctalia-wrapped\""

    for po in po/*.po; do
      lang=$(basename "$po" .po)
      mkdir -p "$out/share/locale/$lang/LC_MESSAGES"
      msgfmt --check -o "$out/share/locale/$lang/LC_MESSAGES/roudix-samba.mo" "$po"
    done
    runHook postInstall
  '';

  preFixup = ''
    gappsWrapperArgs+=(
      --set ROUDIX_UI_HOST ${lib.getExe roudix-ui-host}
      --suffix XDG_DATA_DIRS : $out/share
      --prefix PATH : ${lib.makeBinPath [ samba avahi libnotify ]}
    )
  '';

  meta = {
    description = "Roudix Samba with the Noctalia toolkit";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
    mainProgram = "roudix-samba-noctalia";
  };
}
