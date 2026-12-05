{ lib, pkgs, osConfig, ... }:
let
  terminalType = osConfig.roudix.terminal or "ghostty";

  terminalPackage = {
    ghostty   = pkgs.ghostty;
    kitty     = pkgs.kitty;
    alacritty = pkgs.alacritty;
    foot      = pkgs.foot;
    wezterm   = pkgs.wezterm;
    ptyxis    = pkgs.ptyxis;
    konsole   = pkgs.kdePackages.konsole;
    velocitty = pkgs.velocitty;
  }.${terminalType};
in
{
  # Terminal choisi par l'utilisateur (roudix.terminal) — pas de choix
  # "none", il y en a toujours un. Option déclarée dans
  # modules/system/apps/utilities/terminal.nix
  home.packages = [ terminalPackage ];

  # Velocitty only looks for palettes in ~/.local/share/velocitty/palettes and
  # in its own package, not in the system profile.
  xdg.dataFile = lib.mkIf (terminalType == "velocitty") {
    "velocitty/palettes/Roudix.palette".source = ../../../../assets/velocitty/Roudix.palette;
  };
}
