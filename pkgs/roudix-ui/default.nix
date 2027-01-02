# roudix-ui-host, built against pollen-toolkit (the Noctalia team's UI toolkit).
# The toolkit's headers are private: build inside pollen's own source tree, at
# the same revision as the library.
{ lib, stdenv, tomlplusplus, pollen-toolkit, pollenSrc }:

stdenv.mkDerivation {
  pname = "roudix-ui-host";
  inherit (pollen-toolkit) version nativeBuildInputs;
  src = pollenSrc;

  buildInputs = [ pollen-toolkit tomlplusplus ] ++ pollen-toolkit.uiDependencies;

  postPatch = ''
    cp -r ${./host} roudix-ui-host
    echo "subdir('roudix-ui-host')" >> meson.build
  '';

  mesonFlags = [
    "-Dauto_features=disabled"
    "-Dtoolkit=true"
    "-Dtoolkit_libdir=${pollen-toolkit}/lib/pollen"
    "-Dtests=disabled"
  ];
  mesonInstallTags = [ "roudix-ui" ];

  meta = {
    description = "Window host for Roudix apps using pollen-toolkit";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
    mainProgram = "roudix-ui-host";
  };
}
