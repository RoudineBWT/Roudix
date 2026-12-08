{ config, lib, ... }:
let
  cfg = config.roudix.defaultApps;
  wms = [ "niri" "hyprland" "mangowc" "umbriel" ];
  browserChoices = config.roudix.browsers ++ lib.optional config.roudix.zen.enable "zen";
in
{
  # Default applications (xdg mime associations) for the bare compositors.
  # GNOME / KDE / Cinnamon / COSMIC have their own "Default applications"
  # panel, so nothing is written there. On niri / hyprland / mangowc / umbriel
  # nothing plays that role: links, folders, videos... were opened by whatever
  # the system happened to pick.
  #
  # Implemented on the home-manager side (modules/home/apps/default-apps.nix,
  # xdg.mimeApps). Only the choices that are NOT already implied by another
  # option live here: the file manager, video player, mail client, torrent
  # client and image viewer simply follow roudix.fileManager /
  # roudix.videoPlayer / roudix.mailClient / roudix.torrentClient /
  # roudix.desktopIntegration.
  options.roudix.defaultApps = {
    enable = lib.mkOption {
      type = lib.types.bool;
      default = builtins.elem config.roudix.desktop.type wms;
      description = ''
        Write ~/.config/mimeapps.list from the apps selected in roudix.*.
        On by default on niri / hyprland / mangowc / umbriel, off elsewhere
        (the desktop environment manages it). Set to false to keep full
        control of mimeapps.list yourself.
      '';
    };

    browser = lib.mkOption {
      type = lib.types.nullOr lib.types.str;
      default = null;
      example = "firefox";
      description = ''
        Browser that opens links (http/https/html/pdf). Must be one of
        `roudix.browsers`, or "zen" when `roudix.zen.enable = true`.
        `null` = automatic: `roudix.browser.default` (the first of
        `roudix.browsers`, also the niri MOD+B bind), or Zen when it is the
        only browser.
      '';
    };

    textEditor = lib.mkOption {
      type = lib.types.enum [ "text-editor" "code-editor" ];
      default = "text-editor";
      description = ''
        What opens plain-text and Markdown files:
          "text-editor" : the small editor of the desktop integration
                          (GNOME Text Editor, or Kate with the KDE integration).
          "code-editor" : the editor chosen in `roudix.editor` (VS Code, Zed,
                          Neovim). Falls back to "text-editor" when
                          `roudix.editor = "none"`.
      '';
    };
  };

  config.assertions = lib.optional (cfg.enable && cfg.browser != null) {
    assertion = builtins.elem cfg.browser browserChoices;
    message = "roudix: roudix.defaultApps.browser = \"${cfg.browser}\" is not installed. Pick one of roudix.browsers (${lib.concatStringsSep ", " config.roudix.browsers})${lib.optionalString config.roudix.zen.enable " or \"zen\""}, or set it to null.";
  };
}
