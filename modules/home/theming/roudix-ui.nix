# Palette for the Roudix apps drawn with the Noctalia team's toolkit
# (pkgs/roudix-ui). Noctalia or Pollen, whichever is the shell, renders the same
# template to the same file on every theme change; open windows pick it up.
{ lib, osConfig, ... }:
let
  compositor = builtins.elem osConfig.roudix.desktop.type [ "niri" "hyprland" "mangowc" "umbriel" ];
  shell = osConfig.roudix.desktop.shell or "noctalia";
  template = ../../../pkgs/roudix-ui/roudix-ui.toml;
  output = "~/.config/roudix-ui/colors.toml";
  enabled = (osConfig.roudix.desktop.appStyle or "gtk") == "noctalia";
in
{
  config = lib.mkIf (enabled && compositor && (shell == "noctalia" || shell == "pollen")) (lib.mkMerge [
    # So that the output directory exists before the first render.
    { xdg.configFile."roudix-ui/.keep".text = ""; }

    (lib.mkIf (shell == "noctalia") {
      xdg.configFile."noctalia/templates/roudix-ui.toml.tmpl".source = template;
      xdg.configFile."noctalia/52-roudix-ui.toml".text = ''
        [theme.templates.user.roudix_ui]
        input_path  = "~/.config/noctalia/templates/roudix-ui.toml.tmpl"
        output_path = "${output}"
      '';
    })

    # Pollen reads every ~/.config/pollen/*.toml: the template must not end in .toml.
    (lib.mkIf (shell == "pollen") {
      xdg.configFile."pollen/roudix-ui.toml.tmpl".source = template;
      xdg.configFile."pollen/52-roudix-ui.toml".text = ''
        [theme.templates.user.roudix_ui]
        input_path  = "roudix-ui.toml.tmpl"
        output_path = "${output}"
      '';
    })
  ]);
}
