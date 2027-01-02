# Prototype of roudix-store with the Noctalia toolkit. Not installed by default.
{ lib, stdenv, python3, wrapGAppsNoGuiHook, gobject-introspection, glib, appstream
, roudix-ui-host, nixos-appstream-data }:

let
  py = python3.withPackages (ps: [ ps.pygobject3 ps.brotli ]);
in
stdenv.mkDerivation {
  pname = "roudix-store-noctalia";
  version = "0.1.0";
  src = ./.;
  nativeBuildInputs = [ wrapGAppsNoGuiHook gobject-introspection ];
  buildInputs = [ glib appstream ];
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    mkdir -p $out/bin $out/share/roudix-store $out/share/icons/hicolor/scalable/apps
    cp -r roudix_store $out/share/roudix-store/
    cp ${../roudix-ui/roudix_ui.py} $out/share/roudix-store/roudix_ui.py
    cp io.roudix.store.svg io.roudix.store-light.svg $out/share/icons/hicolor/scalable/apps/
    { echo '#!${py}/bin/python3'; tail -n +2 roudix-store-noctalia.py; } > $out/bin/roudix-store-noctalia
    chmod +x $out/bin/roudix-store-noctalia
    runHook postInstall
  '';

  preFixup = ''
    gappsWrapperArgs+=(--set ROUDIX_UI_HOST ${lib.getExe roudix-ui-host}
      --set ROUDIX_STORE_CATALOG ${nixos-appstream-data}/share/swcatalog
      --suffix XDG_DATA_DIRS : $out/share)
  '';

  meta.mainProgram = "roudix-store-noctalia";
}
