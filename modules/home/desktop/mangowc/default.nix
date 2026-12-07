{ pkgs, inputs, config, lib, osConfig, ... }:
let
  isMango = osConfig.roudix.desktop.type == "mangowc";
  shellType = osConfig.roudix.desktop.shell or "noctalia";
  isNoctalia = shellType == "noctalia";
  isDms = shellType == "dms";
  dp = import ../../../desktop-pkgs.nix {
    inherit pkgs inputs;
    latest = osConfig.roudix.desktop.latest;
  };
  integrationApps = import ../_integration-apps.nix { inherit pkgs osConfig; };
in
{
  imports = [
    inputs.mango.hmModules.mango
    ../../theming/mangohud.nix
    ../../theming/papirus-icon.nix
    ../../theming/tela-icon.nix
  ]
  ++ lib.optionals isMango [
    ./_general.nix
    ./_appearance.nix
    ./_animation.nix
    ./_layout.nix
    ./_output.nix
    ./_env.nix
    ./_binds-common.nix
    ./_binds-scratchpad.nix
    ./_rules-common.nix
    ./_rules-apps.nix
    ./_rules-gaming.nix
  ]
  ++ lib.optionals (isMango && isNoctalia) [ ./_binds-noctalia.nix ./_include-noctalia.nix ]
  ++ lib.optionals (isMango && isDms) [ ./_binds-dms.nix ];

  config = lib.mkIf isMango {
    programs.noctalia = lib.mkIf isNoctalia {
      enable = true;
      package = dp.noctalia;
      systemd.enable = false;
    };

    programs.dank-material-shell = lib.mkIf isDms {
      enable = true;
      systemd.enable = false;
    };

    wayland.windowManager.mango = {
      enable = true;
      package = dp.mango;

      systemd = {
        enable = true;
        variables = [
          "DISPLAY"
          "WAYLAND_DISPLAY"
          "XDG_CURRENT_DESKTOP"
          "XDG_SESSION_TYPE"
          "NIXOS_OZONE_WL"
          "XCURSOR_THEME"
          "XCURSOR_SIZE"
        ];
      };

      # DMS writes these files dynamically. Keep them real, writable files
      # while the rest of Mango remains declarative in Nix.
      extraConfig = lib.optionalString isDms ''
        source=~/.config/mango/dms/colors.conf
        source=~/.config/mango/dms/layout.conf
        source=~/.config/mango/dms/outputs.conf
      '';

      autostart_sh = lib.concatStringsSep "\n" (
        lib.optional isNoctalia "noctalia"
        ++ lib.optional (osConfig.roudix.discord != "none") "discord"
        ++ lib.optional (osConfig.roudix.rgb == "openrgb") "openrgb"
      );
    };

    home.activation.mangoDmsFiles = lib.mkIf isDms (lib.hm.dag.entryAfter [ "writeBoundary" ] ''
      mkdir -p "$HOME/.config/mango/dms"
      touch "$HOME/.config/mango/dms/colors.conf"
      touch "$HOME/.config/mango/dms/layout.conf"
      touch "$HOME/.config/mango/dms/outputs.conf"
    '');

    home.packages = integrationApps.desktopApps ++ (with pkgs; [
      awww
      # No xwayland-satellite: mango runs its own native Xwayland and never
      # spawns the satellite (unlike niri), so it was dead weight here.
      playerctl
      wl-clipboard
      pwvucontrol
      kdePackages.qtmultimedia
      mpvpaper
      mission-center
      gpu-screen-recorder
      nwg-look
      adw-gtk3
      papirus-icon-theme
      papirus-folders
      qt6Packages.qt6ct
      libsForQt5.qt5ct
      gvfs
      cava
    ]);
  };
}
