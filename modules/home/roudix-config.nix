{ config, lib, osConfig, pkgs, roudixConfig, roudix-config-noctalia, ... }:

with lib;

let
  cfg = config.roudix.configApp;
  withToolkitUi = import ./theming/with-toolkit-ui.nix { inherit pkgs lib osConfig; };
in
{
  options.roudix.configApp.enable = mkOption {
    type = types.bool;
    # Installed on every desktop: from GNOME, KDE… the app can set up Umbriel,
    # Niri or MangoWC before switching. Not on X11-only machines (old GPU),
    # where those compositors aren't available.
    default = !osConfig.roudix.desktop.x11Only;
    description = ''
      Installe Roudix Config (GUI `roudix-config`, version terminal
      `roudix-config-tui`) : une interface pour ajouter des règles de fenêtres,
      régler les écrans et les raccourcis de Umbriel, Niri ou MangoWC sans écrire
      de Nix. Elle écrit dans un bloc balisé de modules/home/<compositeur>-custom.nix,
      dans le dépôt (par défaut ~/.config/roudix, ou ROUDIX_DIR).
    '';
  };

  config = mkIf cfg.enable {
    home.packages = [ (withToolkitUi "roudix-config" roudixConfig roudix-config-noctalia) ];
  };
}
