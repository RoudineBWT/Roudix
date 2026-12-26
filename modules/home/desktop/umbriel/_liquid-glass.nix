## _liquid-glass.nix — opt-in "liquid glass" backdrop behind Noctalia's bar and
## panels (roudix.umbriel.liquidGlass). Preset shipped by Umbriel, adapted from
## trivisa-itihasa/umbriel-glass. Only visible through translucent surfaces.
##
## Docs: https://docs.noctalia.dev/umbriel/effects/#liquid-glass
{ lib, osConfig, ... }:
{
  config = lib.mkIf (osConfig.roudix.umbriel.liquidGlass or false) {
    programs.umbriel.settings = {
      include.files = [
        "${osConfig.programs.umbriel.package}/share/umbriel/effects/backdrop/liquid-glass/effect.toml"
      ];
      # After _rules.nix: the last matching rule wins.
      layer_rule = lib.mkAfter [
        {
          match.namespace = "^noctalia-(bar-.*|notification|dock|panel|attached-panel|osd)$";
          backdrop_effect = "liquid-glass";
          blur_ignore_alpha = 0.0;
          corner_radius = 12;
        }
      ];
    };
  };
}
