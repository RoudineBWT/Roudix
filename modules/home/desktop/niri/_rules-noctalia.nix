## _rules-noctalia.nix — niri: extra rules specific to Noctalia
## (blur/xray, Zen opacity, KDE easyeffects, noctalia-*
## layers). Concatenated automatically with _rules-common.nix by the
## module system (see default.nix).
{ ... }:
let
  ws = import ./_ws.nix { };
in
{
  programs.niri.settings = {
  window-rules = [
    {
      matches = [ { app-id = "^zen-twilight$"; } ];
      draw-border-with-background = false;
      opacity = 0.95;
      background-effect = { blur = true; xray = false; };
    }
    {
      matches = [ { title = "About Zen Twilight"; } ];
      draw-border-with-background = false;
      opacity = 0.95;
      background-effect = { blur = true; xray = false; };
    }
    {
      matches = [ { app-id = "^com\\.kde\\.easyeffects$"; } ];
      open-on-workspace = ws.music;
    }
    # Floating Noctalia settings window (same rule as the Umbriel side).
    {
      matches = [ { app-id = "^dev\\.noctalia\\.Noctalia$"; } ];
      open-floating = true;
      default-column-width.fixed = 1080;
      default-window-height.fixed = 920;
    }
    # Global blur (all windows) without xray, for a realistic look.
    {
      matches = [ { } ];
      background-effect = { blur = true; xray = false; };
    }
  ];

  layer-rules = [
    {
      matches = [ { namespace = "^noctalia-wallpaper"; } ];
      place-within-backdrop = true;
    }
    {
      matches = [ { namespace = "^noctalia-(bar-[^\"]+|notification|dock|panel|attached-panel|osd)$"; } ];
      background-effect.xray = false;
      # Extends the background effect to popups spawned by these
      # surfaces (e.g. quick-settings dropdown menus) — otherwise only
      # the bar itself gets blurred, not its popups.
      popups.background-effect.xray = false;
    }
    {
      matches = [ { namespace = "noctalia-window-switcher"; } ];
      background-effect = { blur = true; xray = false; };
    }
    # Hides only notification TOASTS from screen capture/streaming (OBS,
    # Discord Go Live...) — the bar and dock stay visible. Prevents a
    # private DM from flashing on stream without hiding notifications
    # app-by-app. To also block a specific app (e.g. a password manager),
    # add a window-rule with `block-out-from = "screencast";` in
    # niri-custom.nix.
    {
      matches = [ { namespace = "^noctalia-notification$"; } ];
      block-out-from = "screencast";
    }
  ];

  blur = { passes = 2; offset = 3.0; noise = 0.03; saturation = 1.0; };
  };
}
