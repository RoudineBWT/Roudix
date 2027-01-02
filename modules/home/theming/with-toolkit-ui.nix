# Noctalia / Pollen shell with roudix.desktop.appStyle = "noctalia": the same
# command and .desktop entry open the version drawn with their toolkit.
# Everywhere else: GTK.
{ pkgs, lib, osConfig }:
let
  toolkitUi = builtins.elem osConfig.roudix.desktop.type [ "niri" "hyprland" "mangowc" "umbriel" ]
    && builtins.elem (osConfig.roudix.desktop.shell or "noctalia") [ "noctalia" "pollen" ]
    && (osConfig.roudix.desktop.appStyle or "gtk") == "noctalia";
in
name: gtkApp: toolkitApp:
  if !toolkitUi then gtkApp else pkgs.symlinkJoin {
    name = "${name}-auto";
    paths = [ gtkApp ]; # keeps the .desktop file, icons and translations
    postBuild = ''
      rm $out/bin/${name}
      cat > $out/bin/${name} <<'EOF'
      #!${pkgs.runtimeShell}
      # An X11 session has no Wayland socket: fall back to GTK.
      if [ -n "$WAYLAND_DISPLAY" ]; then
        exec ${lib.getExe toolkitApp} "$@"
      fi
      exec ${gtkApp}/bin/${name} "$@"
      EOF
      chmod +x $out/bin/${name}
    '' + lib.concatStrings (lib.mapAttrsToList (alias: page: ''
      # Old command names must open the same version as ${name}.
      rm $out/bin/${alias}
      printf '#!${pkgs.runtimeShell}\nexec %s/bin/${name} --page ${page}\n' "$out" > $out/bin/${alias}
      chmod +x $out/bin/${alias}
    '') (gtkApp.pageAliases or {}));
  }
