{ pkgs, lib, osConfig, ... }:
let
  # Only needed when a Papirus-based theme is in use (Papirus itself, or the
  # Roudix themes which inherit from it), as default or listed in
  # roudix.iconThemeInstall.
  iconChoice  = lib.toLower (osConfig.roudix.iconTheme or "papirus");
  installed   = map lib.toLower (osConfig.roudix.iconThemeInstall or [ ]);
  usesPapirus = id: id == "papirus" || lib.hasPrefix "roudix" id;
  wanted = usesPapirus iconChoice || builtins.any usesPapirus installed;
in
{
  # Static copy of Papirus, only for GNOME / KDE. The other desktops get their
  # icons elsewhere (papirus-icon.nix on the compositors, icon-theme.nix on
  # Cinnamon / Xfce / COSMIC). The file is imported by several desktops, so the
  # guard lives here.
  config = lib.mkIf (wanted && builtins.elem osConfig.roudix.desktop.type [ "gnome" "kde" ]) {
    home.activation.copyPapirus = lib.hm.dag.entryAfter ["writeBoundary"] ''
      if [ ! -d "$HOME/.local/share/icons/Papirus-Dark" ]; then
        mkdir -p $HOME/.local/share/icons/
        cp -r ${pkgs.papirus-icon-theme}/share/icons/Papirus* $HOME/.local/share/icons/
        chmod -R u+w $HOME/.local/share/icons/Papirus*
      fi
    '';
  };
}
