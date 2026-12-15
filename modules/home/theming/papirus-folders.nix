{ pkgs, lib, osConfig, ... }: {
  # Static copy of Papirus, only for GNOME / KDE. The other desktops get their
  # icons elsewhere (papirus-icon.nix on the compositors, icon-theme.nix on
  # Cinnamon / Xfce / COSMIC). The file is imported by several desktops, so the
  # guard lives here.
  config = lib.mkIf (builtins.elem osConfig.roudix.desktop.type [ "gnome" "kde" ]) {
    home.activation.copyPapirus = lib.hm.dag.entryAfter ["writeBoundary"] ''
      if [ ! -d "$HOME/.local/share/icons/Papirus-Dark" ]; then
        mkdir -p $HOME/.local/share/icons/
        cp -r ${pkgs.papirus-icon-theme}/share/icons/Papirus* $HOME/.local/share/icons/
        chmod -R u+w $HOME/.local/share/icons/Papirus*
      fi
    '';
  };
}
