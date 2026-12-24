{ lib, config, osConfig, ... }:
{
  imports = [
    ../../theming/mangohud.nix
    ../../theming/papirus-folders.nix
    ./_extensions.nix
  ];

  # libadwaita apps: Roudix colours through the user's gtk.css, only with
  # roudix.gnome.roudixTheme (removed by Home Manager when turned off).
  xdg.configFile."gtk-4.0/gtk.css" = lib.mkIf
    (osConfig.roudix.desktop.type == "gnome" && osConfig.roudix.gnome.roudixTheme) {
      text = import ../../theming/_gtk-named-colors.nix {
        inherit lib;
        p = config.roudix.palette.dark;
      };
    };

  # Nothing else here on purpose. GNOME's look & feel (wallpaper, theme,
  # icons, cursor, extension settings) is shipped as dconf *defaults* by
  # modules/system/desktop/gnome.nix. Setting it here through home-manager
  # (dconf.settings / home.pointerCursor) would re-apply it on every rebuild
  # and overwrite whatever the user chose in the meantime.
}
