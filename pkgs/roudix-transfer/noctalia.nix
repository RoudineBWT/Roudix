# roudix-transfer drawn with the Noctalia team's toolkit. Wayland only:
# modules/home/common.nix keeps the GTK package (default.nix) as fallback.
{ lib, stdenv, python3, git, gettext, glib, gobject-introspection, wrapGAppsNoGuiHook, roudix-ui-host }:

let
  # PyGObject: to ask the XDG portal for the desktop's file chooser.
  pythonEnv = python3.withPackages (ps: [ ps.pygobject3 ]);
in

stdenv.mkDerivation {
  pname = "roudix-transfer-noctalia";
  version = "1.0.0";
  src = ./.;

  nativeBuildInputs = [ gettext gobject-introspection wrapGAppsNoGuiHook ];
  buildInputs = [ glib ];
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    # Own icons, so the header also has one with `nix run`.
    for icon in io.roudix.transfer.svg io.roudix.transfer-light.svg; do
      install -Dm644 $icon $out/share/icons/hicolor/scalable/apps/$icon
    done
    install -Dm644 roudix-transfer.py $out/lib/roudix-transfer/roudix_transfer.py
    install -Dm644 ${../../iso/roudix-installer/src/roudix_installer/import_local.py} \
      $out/lib/roudix-transfer/import_local.py
    install -Dm644 ${../roudix-ui/roudix_ui.py} $out/lib/roudix-transfer/roudix_ui.py
    mkdir -p $out/bin
    { echo '#!${pythonEnv}/bin/python3'; tail -n +2 roudix-transfer-noctalia.py; } > $out/bin/roudix-transfer-noctalia
    chmod +x $out/bin/roudix-transfer-noctalia

    for po in po/*.po; do
      lang=$(basename "$po" .po)
      mkdir -p "$out/share/locale/$lang/LC_MESSAGES"
      msgfmt --check -o "$out/share/locale/$lang/LC_MESSAGES/roudix-transfer.mo" "$po"
    done
    runHook postInstall
  '';

  preFixup = ''
    gappsWrapperArgs+=(
      --set ROUDIX_UI_HOST ${lib.getExe roudix-ui-host}
      --suffix XDG_DATA_DIRS : $out/share
      --prefix PATH : ${lib.makeBinPath [ git ]}
    )
  '';

  meta = {
    description = "Roudix Transfer with the Noctalia toolkit";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
    mainProgram = "roudix-transfer-noctalia";
  };
}
