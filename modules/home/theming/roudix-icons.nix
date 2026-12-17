# Home-Manager side of the Roudix icon theme (github:RoudineBWT/roudix-icon-theme).
{ lib, osConfig, inputs, roudix-icon-theme, ... }:
let
  iconChoice  = lib.toLower (osConfig.roudix.iconTheme or "papirus");
  desktopType = osConfig.roudix.desktop.type;
  shellType   = osConfig.roudix.desktop.shell or "noctalia";

  # The Roudix theme can also be installed through roudix.iconThemeInstall
  # (and picked in the desktop's settings / nwg-look): it needs the app icons
  # drawn just like when it is the default.
  installed = map lib.toLower (osConfig.roudix.iconThemeInstall or [ ]);
  usesRoudixIcons =
    lib.hasPrefix "roudix" iconChoice
    || builtins.any (lib.hasPrefix "roudix") installed;

  # Only on the bare compositors with Noctalia: elsewhere nothing renders the
  # palette template, and gtk-theme.nix does not apply the theme.
  followsNoctalia =
    iconChoice == "roudix-noctalia"
    && shellType == "noctalia"
    && builtins.elem desktopType [ "niri" "hyprland" "mangowc" "umbriel" ];
in
{
  imports = [ inputs.roudix-icon-theme.homeManagerModules.noctalia ];

  # roudix.iconTheme = "Roudix-Noctalia": the theme follows the live palette.
  programs.roudix-icons.noctalia = {
    enable  = followsNoctalia;
    package = roudix-icon-theme;
  };

  # Draws the installed apps the static theme does not have, and the
  # Roudix-Tinted / -Themed / -Color variants. Triggered at login and when apps
  # are installed or removed; the script itself does nothing unless the theme or
  # the app list changed (`roudix-icons-regen --force` redraws anyway).
  home.packages = lib.mkIf usesRoudixIcons [ roudix-icon-theme ];

  systemd.user.services.roudix-icons-regen = lib.mkIf usesRoudixIcons {
    Unit = {
      Description = "Generate the Roudix icons of the installed apps";
      # a rebuild or a Flatpak install fires the path unit several times in a row
      StartLimitIntervalSec = 0;
    };
    Service = {
      Type = "oneshot";
      ExecStart = "${roudix-icon-theme}/bin/roudix-icons-regen";
    };
    Install.WantedBy = [ "default.target" ];
  };

  systemd.user.paths.roudix-icons-regen = lib.mkIf usesRoudixIcons {
    Unit.Description = "Redraw the Roudix icons when apps are installed or removed";
    Path.PathChanged = [
      "/run/current-system"                                 # nixos-rebuild switch
      "/var/lib/flatpak/exports/share/applications"         # system Flatpaks
      "%h/.local/share/flatpak/exports/share/applications"  # user Flatpaks
      "%h/.local/share/applications"                        # AppImages, web apps, Steam shortcuts
    ];
    Install.WantedBy = [ "paths.target" ];
  };
}
