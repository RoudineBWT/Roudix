## _rules-common.nix — niri: [[window-rule]] shared between noctalia and
## dms. Shell-specific rules live in _rules-noctalia.nix / _rules-dms.nix
## — imported alongside this file in default.nix, they CONCATENATE
## automatically (lists merge by concatenation in the Home Manager module
## system, no manual merge needed).
{ config, ... }:
let
  ws = import ./_ws.nix { };
  # 0 unless it follows Noctalia's bar (roudix.noctalia.syncWindowRadius)
  radius = config.roudix.noctalia.windowRadius * 1.0;
in
{
  programs.niri.settings.window-rules = [
    {
      matches = [ { at-startup = true; app-id = "^(discord|vesktop)$"; } ];
      open-on-workspace = ws.chat;
      default-column-width.proportion = 0.5;
      default-window-height.proportion = 0.7;
      default-floating-position = { x = 0; y = 0; relative-to = "top-left"; };
    }
    {
      matches = [ { at-startup = true; app-id = "^Element$"; } ];
      open-on-workspace = ws.chat;
      default-column-width.proportion = 0.5;
      default-window-height.proportion = 0.7;
      default-floating-position = { x = 0; y = 0; relative-to = "top-left"; };
    }
    {
      matches = [ { at-startup = true; app-id = "org.telegram.desktop"; } ];
      open-on-workspace = ws.chat;
      default-column-width.proportion = 0.25;
      default-window-height.proportion = 0.7;
      default-floating-position = { x = 0; y = 0; relative-to = "top-right"; };
    }
    {
      matches = [ { app-id = "^firefox$"; } ];
      open-on-workspace = ws.web;
      open-maximized = true;
    }
    {
      matches = [ { title = "About Mozilla Firefox"; } ];
      open-on-workspace = ws.web;
      open-floating = true;
    }
    {
      matches = [ { app-id = "dev.zed.Zed"; } ];
      open-on-workspace = ws.code;
      open-maximized = true;
    }
    {
      matches = [ { app-id = "^(org.gnome.Nautilus|nemo)$"; title = "^Save As$"; } ];
      open-focused = true;
    }
    {
      matches = [ { app-id = "^com\\.mitchellh\\.ghostty$"; } ];
      default-column-width.proportion = 0.6;
      default-window-height.proportion = 0.5;
      open-floating = true;
    }
    {
      matches = [ { app-id = "^steam$"; } ];
      open-on-workspace = ws.games;
      open-maximized = true;
    }
    {
      matches = [ { app-id = "^openrgb$"; } ];
      open-on-workspace = ws.games;
    }
    {
      matches = [ { app-id = "^kitty$"; } ];
      open-on-workspace = ws.term;
      open-floating = true;
    }
    {
      matches = [ { app-id = "^org\\.gnome\\.Ptyxis$"; } ];
      open-on-workspace = ws.term;
    }
    {
      matches = [ { app-id = "^(steam_app_.*)$"; } ];
      open-on-workspace = ws.games;
      # On-demand VRR (DP-1, see _output.nix) only turns on when a window asks for it.
      variable-refresh-rate = true;
      open-fullscreen = true;
    }
    {
      matches = [ { app-id = "^heroic$"; } ];
      open-on-workspace = ws.games;
      # On-demand VRR (DP-1, see _output.nix) only turns on when a window asks for it.
      variable-refresh-rate = true;
      open-fullscreen = true;
    }
    {
      matches = [ { app-id = "org.prismlauncher.PrismLauncher"; } ];
      open-on-workspace = ws.games;
      # On-demand VRR (DP-1, see _output.nix) only turns on when a window asks for it.
      variable-refresh-rate = true;
      open-maximized = true;
    }
    {
      matches = [ { app-id = "^Minecraft"; } ];
      open-on-workspace = ws.games;
      # On-demand VRR (DP-1, see _output.nix) only turns on when a window asks for it.
      variable-refresh-rate = true;
      open-fullscreen = true;
    }
    {
      matches = [ { app-id = "^firefox$"; title = "^Picture-in-Picture$"; } ];
      open-floating = true;
    }
    {
      matches = [ { app-id = "^zen$"; title = "^Picture-in-Picture$"; } ];
      open-floating = true;
    }
    {
      matches = [ { app-id = "^brave$"; title = "^Picture-in-Picture$"; } ];
      open-floating = true;
    }
    {
      matches = [ { app-id = "^steam$"; title = "^notificationtoasts_\\d+_desktop$"; } ];
      default-floating-position = { x = 10; y = 10; relative-to = "bottom-right"; };
    }
    {
      matches = [ { title = "Friends List"; } ];
      open-on-workspace = ws.games;
      open-floating = true;
    }
    {
      matches = [ { app-id = "^(org\\.(gnome\\.Nautilus|kde\\.dolphin)|nemo|dev\\.noctalia\\.luciole|dev\\.duxlabs\\.files)$"; } ];
      excludes = [
        { app-id = "^xdg-desktop-portal(-gtk)?$"; }
        { title = "(?i)^(Open|Open File|Save As|Save File|Enregistrer|Enregistrer Sous|Ouvrir|Choisir un Fichier)$"; }
      ];
      open-on-workspace = ws.files;
      open-maximized = true;
    }
    {
      matches = [ { app-id = "^org\\.(gnome\\.TextEditor|kde\\.kate)$"; } ];
      open-on-workspace = ws.files;
    }
    {
      matches = [ { app-id = "^com\\.github\\.wwmm\\.easyeffects$"; } ];
      open-on-workspace = ws.music;
    }
    # ── Browsers / music (shell-agnostic placement; blur & opacity stay in
    #    _rules-noctalia.nix) ──
    {
      matches = [ { app-id = "^zen-twilight$"; } ];
      open-on-workspace = ws.web;
      open-maximized = true;
    }
    {
      matches = [ { title = "About Zen Twilight"; } ];
      open-on-workspace = ws.web;
      open-floating = true;
    }
    {
      matches = [ { app-id = "^brave-origin-beta$"; } ];
      open-on-workspace = ws.web;
      open-maximized = true;
    }
    {
      matches = [ { app-id = "^brave-browser$"; } ];
      open-on-workspace = ws.browser2;
      open-maximized = true;
    }
    {
      # Spotify reports "Spotify" or "spotify" depending on the toolkit / XWayland.
      matches = [ { app-id = "(?i)^spotify$"; } ];
      open-on-workspace = ws.music;
      open-maximized = true;
    }

    # ── Small utility windows: floating ──
    {
      matches = [
        { app-id = "^com\\.saivert\\.pwvucontrol$"; }
        { app-id = "^org\\.pulseaudio\\.pavucontrol$"; }
        { app-id = "^nm-connection-editor$"; }
        { app-id = "^org\\.gnome\\.Calculator$"; }
        { app-id = "^io\\.missioncenter\\.MissionCenter$"; }
      ];
      open-floating = true;
    }

    # ── Password managers: never visible in screen casts / recordings ──
    {
      matches = [
        { app-id = "^org\\.keepassxc\\.KeePassXC$"; }
        { app-id = "^(Bitwarden|bitwarden)$"; }
      ];
      block-out-from = "screencast";
    }

    {
      # Corner radius + clip applied to all windows (matches = [{}] — one
      # empty criteria group — applies to everything; matches = [] — an
      # empty list — matches NOTHING, counter-intuitively).
      matches = [ { } ];
      geometry-corner-radius = { top-left = radius; top-right = radius; bottom-left = radius; bottom-right = radius; };
      clip-to-geometry = true;
    }
  ];
}
