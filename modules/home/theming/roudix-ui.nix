# Palette for the Roudix apps drawn with the Noctalia toolkit (pkgs/roudix-ui):
# Noctalia renders it again on every theme change, open windows pick it up.
{ lib, osConfig, ... }:
{
  config = lib.mkIf (builtins.elem osConfig.roudix.desktop.type [ "niri" "hyprland" "mangowc" "umbriel" ]) {
    xdg.configFile."noctalia/templates/roudix-ui.toml.tmpl".source = ../../../pkgs/roudix-ui/roudix-ui.toml;
    xdg.configFile."noctalia/52-roudix-ui.toml".text = ''
      [theme.templates.user.roudix_ui]
      input_path  = "~/.config/noctalia/templates/roudix-ui.toml.tmpl"
      output_path = "~/.config/noctalia/generated/roudix-ui.toml"
    '';
  };
}
