# roudix-switcher drawn with the Noctalia team's toolkit. Wayland only:
# modules/home/common.nix keeps the GTK package (default.nix) as fallback.
{ lib, stdenv, python3, gettext, gtk4, pango, gsettings-desktop-schemas, gobject-introspection, wrapGAppsNoGuiHook
, libnotify, wl-clipboard, papirus-icon-theme, tela-icon-theme, qogir-icon-theme
, whitesur-icon-theme, colloid-icon-theme, roudix-icon-theme, roudix-ui-host }:

let
  # PyGObject: screens (Gdk), icon theme of the session (Gtk), ASCII logo
  # thumbnails (PangoCairo).
  pythonEnv = python3.withPackages (ps: [ ps.pygobject3 ps.pycairo ]);
  # Folder previews of the "Icon Theme" page (see default.nix).
  iconThemesForPreview = [
    papirus-icon-theme tela-icon-theme qogir-icon-theme
    whitesur-icon-theme colloid-icon-theme roudix-icon-theme
  ];
in

stdenv.mkDerivation {
  pname = "roudix-switcher-noctalia";
  version = "1.0.0";
  src = ./.;

  nativeBuildInputs = [ gettext gobject-introspection wrapGAppsNoGuiHook python3 ];
  # The schemas: without them GTK does not know the icon theme of the session.
  buildInputs = [ gtk4 pango gsettings-desktop-schemas ];
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    # The core looks for ../share next to itself: it goes in $out/lib.
    mkdir -p $out/lib $out/bin $out/share/roudix-switcher $out/share/icons/hicolor/scalable/apps
    python3 extract_core.py roudix-switcher.py $out/lib/roudix_switcher_core.py
    install -Dm644 ${../roudix-common/roudix_common.py} $out/lib/roudix-switcher/roudix_common.py
    install -Dm644 ${../roudix-ui/roudix_ui.py} $out/lib/roudix-switcher/roudix_ui.py
    cp -r icons plymouth-previews mangohud-previews $out/share/roudix-switcher/
    cp roudix-switcher.svg $out/share/icons/hicolor/scalable/apps/io.roudix.switcher.svg
    cp roudix-switcher-light.svg $out/share/icons/hicolor/scalable/apps/io.roudix.switcher-light.svg
    { echo '#!${pythonEnv}/bin/python3'; tail -n +2 roudix-switcher-noctalia.py; } > $out/bin/roudix-switcher-noctalia
    chmod +x $out/bin/roudix-switcher-noctalia

    for po in po/*.po; do
      lang=$(basename "$po" .po)
      mkdir -p "$out/share/locale/$lang/LC_MESSAGES"
      msgfmt --check -o "$out/share/locale/$lang/LC_MESSAGES/roudix-switcher.mo" "$po"
    done
    runHook postInstall
  '';

  preFixup = ''
    gappsWrapperArgs+=(
      --set ROUDIX_UI_HOST ${lib.getExe roudix-ui-host}
      --set ROUDIX_ICON_THEME_PREVIEW_PATH "${lib.concatMapStringsSep ":" (p: "${p}/share/icons") iconThemesForPreview}"
      --suffix XDG_DATA_DIRS : $out/share
      --suffix PATH : ${lib.makeBinPath [ libnotify wl-clipboard ]}
    )
  '';

  meta = {
    description = "Roudix Customizer with the Noctalia toolkit";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
    mainProgram = "roudix-switcher-noctalia";
  };
}
