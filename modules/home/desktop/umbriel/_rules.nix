## _rules.nix — Umbriel: [[window_rule]] and [[layer_rule]].
##
## Every matching rule contributes its settings; on a conflict over the
## same key, the LOWEST rule in the list wins.
##
## `default_floating_size_px` sets a pixel-perfect floating size (used
## below); `default_floating_size` sets it as a fraction of the usable
## area instead (better if you change resolution often). It expects a
## TABLE — `{ width = <int>; height = <int>; }` — not an array.
##
## `match.app_id` / `match.title` accept an ARRAY of patterns (any one
## matching is enough, umbriel #353): rules with identical settings are merged
## below instead of being repeated.
##
## Docs: https://docs.noctalia.dev/umbriel/window-rules/
{ lib, osConfig, ... }:
let
  # roudix.umbriel.scratchpadApps (declared in
  # modules/system/desktop/umbriel.nix): toggles Discord/Telegram/Spotify
  # between fixed tiling (false, default) and named scratchpads (true).
  # See _binds.nix for the keybind side, and _animation.nix for the
  # scratchpad shader (applies in both cases; it's a no-op when no
  # scratchpad is shown).
  scratchpadApps = osConfig.roudix.umbriel.scratchpadApps or false;

  # spawn_when_empty (umbriel PR #255): toggling an EMPTY scratchpad runs this
  # command and the first window it opens joins the scratchpad and is shown.
  # One bind then launches AND shows the app (instead of one bind to spawn and
  # another to toggle). Command for "music" follows roudix.musicPlayer.
  # ⚠ "sonora" binary name not verified against the sonora package.
  musicPlayerCmd = {
    spotify    = "spotify";
    ytmdesktop = "ytmdesktop";
    sonora     = "sonora";
  }.${osConfig.roudix.musicPlayer or "spotify"} or null;
in
{
  programs.umbriel.settings = {
  # "communication" only relaunches Discord when the scratchpad holds no window
  # at all (Telegram open = not empty, so no spawn); "misc" has no command.
  scratchpad = [
    # Always declared: defining ANY named scratchpad removes Umbriel's implicit
    # "default", so the generic binds (_binds.nix) target "misc" and keep
    # working when more pads are added (roudix-config → Special workspaces).
    { name = "misc"; }
  ] ++ lib.optionals scratchpadApps [
    { name = "communication"; spawn_when_empty = "discord"; }
    ({ name = "music"; }
      // lib.optionalAttrs (musicPlayerCmd != null) { spawn_when_empty = musicPlayerCmd; })
  ];

  # Per-workspace rules: `match.workspace` takes an exact workspace name
  # (string) or a one-based position on its output (integer); combine it with
  # `match.output` to limit a position to one monitor. It is for live
  # settings (opacity, block_capture...) rather than initial placement, and
  # scratchpads never match it (use `match.is_scratchpad`). Example:
  #   { match.app_id = "^org.signal.Signal$"; match.workspace = "work"; block_capture = true; }
  window_rule = [
    # Title bars are opt-in (roudix-config → Title bar): dialogs only get "close".
    {
      match.is_dialog = true;
      title_bar_buttons = [ "close" ];
    }
    # Keep compositor shortcuts (Mod+...) working inside VM / remote-desktop
    # windows that would otherwise grab the keyboard (umbriel 155665c).
    # Mod+Ctrl+Shift+Escape still toggles passthrough by hand.
    {
      match.app_id = "^(virt-manager|virt-viewer|remote-viewer)$";
      allow_shortcuts_inhibit = false;
    }
    # Discord / Element: Umbriel has no "fixed-width tiled" equivalent
    # (default_width only accepts a fraction), so these are floating to
    # match the original niri size/position exactly.
    (
    {
      # A scratchpad floats by default (stacking layout; tiling is opt-in via
      # layout.mode on a [[scratchpad]], unused here): default_floating=false
      # only makes sense in tiled mode, default_scratchpad only in scratchpad mode —
      # hence the conditional // instead of hardcoding both keys. Size and
      # position stay the same in both cases so Discord+Telegram sit
      # side by side (top_left/top_right).
      match.app_id = "^(discord|vesktop|Element)$";
      default_output = "DP-3";
      default_workspace = 1;
      default_floating_size_px = { width = 1316; height = 1011; };
      default_position = { x = 0; y = 0; anchor = "top_left"; };
    } // (if scratchpadApps
          then { default_scratchpad = "communication"; default_pinned = true; }
          else { default_floating = false; })
    )
    (
    {
      # Under Xwayland (native Wayland session capture is broken on this
      # machine), Telegram Desktop exposes the legacy X11 class
      # "TelegramDesktop" rather than the native Wayland app_id
      # "org.telegram.desktop". Both forms are kept in case Telegram
      # later runs natively under Wayland here.
      match.app_id = "^(org\\.telegram\\.desktop|TelegramDesktop)$";
      default_output = "DP-3";
      default_workspace = 1;
      default_floating_size_px = { width = 555; height = 1011; };
      default_position = { x = 0; y = 0; anchor = "top_right"; };
    } // (if scratchpadApps
          then { default_scratchpad = "communication"; default_pinned = true; }
          else { default_floating = false; })
    )
    (
    {
      # Same placement as Spotify/Sonora below. In scratchpad mode it now
      # joins the "music" scratchpad like them (roudix.musicPlayer =
      # "ytmdesktop" is spawned by that scratchpad's spawn_when_empty);
      # tiled mode keeps its previous behavior (no forced maximize).
      match.app_id = "^youtube-music-desktop-app";
      default_output = "DP-3";
      default_workspace = 2;
    } // lib.optionalAttrs scratchpadApps {
      default_scratchpad = "music";
      default_floating_size = { width = 0.8; height = 0.85; };
      default_pinned = true;
    }
    )
    {
      match.app_id = "^com\\.mitchellh\\.ghostty$";
      default_floating = true;
      default_floating_size_px = { width = 1505; height = 755; };
    }
    # Main browsers (Firefox / Zen / Brave Origin Beta): web workspace, maximized.
    {
      match.app_id = [ "^firefox$" "^zen-twilight$" "^brave-origin-beta$" ];
      default_output = "DP-1";
      default_workspace = 1;
      default_maximize = true;
    }
    {
      match.title = [ "^About Mozilla Firefox$" "^About Zen Twilight$" ];
      default_output = "DP-1";
      default_workspace = 1;
      default_floating = true;
    }
    {
      match.app_id = "^dev\\.zed\\.Zed$";
      default_output = "DP-1";
      default_workspace = 2;
      default_maximize = true;
    }
    {
      match.app_id = "^steam$";
      default_output = "DP-1";
      default_workspace = 4;
      default_maximize = true;
    }
    {
      match.app_id = "^openrgb$";
      default_output = "DP-1";
      default_workspace = 4;
    }
    {
      match.app_id = "^kitty$";
      default_output = "DP-1";
      default_workspace = 3;
      default_floating = true;
    }
    {
      match.app_id = "^org\\.gnome\\.Ptyxis$";
      default_output = "DP-1";
      default_workspace = 3;
    }
    {
      match.app_id = "^brave-browser$";
      default_output = "DP-3";
      default_workspace = 3;
      default_maximize = true;
    }
    # Games (Steam/Proton, Heroic, Minecraft): games workspace, fullscreen.
    {
      match.app_id = [ "^steam_app_.*$" "^com.heroicgameslauncher.hgl$" "^com.mojang.minecraft$" "^EpicGamesLauncher$" ];
      default_output = "DP-1";
      default_workspace = 4;
      default_fullscreen = true;
    }
    {
      match.app_id = "^org\\.prismlauncher\\.PrismLauncher$";
      default_output = "DP-1";
      default_workspace = 4;
      default_maximize = true;
    }
    # Pointer confinement for Steam/Proton games (umbriel docs "Pointer
    # confinement"): keeps the pointer inside the focused game window and
    # re-grabs it when the game releases its lock. Test for the "mouse dead
    # until Esc" problem. Escape hatch: any focus/workspace keybind.
    # Client-requested pointer locks still work.
    {
      match.app_id = "^steam_app_.*$";
      confine_pointer = true;
    }
    # match.content_type = "game" (new selector, docs.noctalia.dev/umbriel/
    # window-rules/): catches any window Umbriel/the content-type protocol
    # identifies as a game, so tearing/VRR no longer need to be repeated
    # per app_id above (steam_app_*, Minecraft previously each set
    # `tearing = true` by hand). Output DP-1 still needs tearing=true set
    # globally in _output.nix for async presentation to be allowed at all;
    # this just requests it whenever content_type says "game".
    # ⚠ `vrr = "always"` removed while debugging frame-pacing hitches that
    # only happen on Umbriel, not mangowc. mangowc keeps VRR off except for
    # fullscreen games (vrr_only_fullscreen:1); the output-level
    # `vrr = "fullscreen"` in _output.nix does the same here. Untested guess:
    # `vrr = "always"` may flip the output's VRR policy when a window's
    # content type changes.
    {
      match.content_type = "game";
      tearing = true;
    }
    # Title-only on purpose: the real app_ids are zen-twilight /
    # brave-origin-beta (not zen / brave), and Chromium titles its PiP window
    # "Picture in picture" (no hyphens).
    {
      match.title = "^(Picture-in-Picture|Picture in picture)$";
      default_floating = true;
    }
    # Steam notification toasts: default_focused=false + default_pinned=true
    # keeps the toast visible even over a fullscreen game.
    {
      match.title = "^notificationtoasts_\\d+_desktop$";
      default_floating = true;
      default_position = { x = 10; y = 10; anchor = "bottom_right"; };
      default_focused = false;
      default_pinned = true;
    }
    {
      match.title = "^Friends List$";
      default_output = "DP-1";
      default_workspace = 4;
      default_floating = true;
    }
    # Generic dialogs/utilities, matching ANY parent app (not just
    # Nautilus): file pickers via xdg-desktop-portal, zenity,
    # pavucontrol, calculator, etc.
    {
      match.app_id = "^(Emulator|zenity|xdg-desktop-portal|qalculate-gtk|org\\.pulseaudio\\.pavucontrol)$";
      default_floating = true;
    }
    {
      match.title = "^(Open File|Select|Choose a wallpaper|Open Folder|Save As|Library|Choose Where to Download|File Operation Progress|Rename|Copy Files|Move Files|Search Files)";
      default_floating = true;
    }
    {
      # ⚠ niri's case-insensitive (?i) prefix isn't confirmed supported by
      # Umbriel (ECMAScript regex, no flags mentioned in the doc) — verify
      # that mixed-case dialog titles are still excluded correctly.
      match.app_id = "^(org\\.(gnome\\.Nautilus|kde\\.dolphin)|nemo|dev\\.noctalia\\.luciole|dev\\.duxlabs\\.files)$";
      match.title = "^(?!(Open|Open File|Save As|Save File|Enregistrer|Enregistrer Sous|Ouvrir|Choisir un Fichier)$).*$";
      default_output = "DP-1";
      default_workspace = 5;
      default_maximize = true;
    }
    {
      match.app_id = "^org\\.(gnome\\.TextEditor|kde\\.kate)$";
      default_output = "DP-1";
      default_workspace = 5;
    }
    (
    {
      # Spotify + Sonora (roudix.musicPlayer = "sonora"): same placement.
      # default_maximize (tiled) and default_scratchpad+default_floating_size
      # (scratchpad, sized as a fraction to stay correct across resolution
      # changes) are mutually exclusive, hence the conditional //.
      # Sonora's app_id is not verified against a running Sonora yet —
      # unanchored [Ss]onora on purpose so "sonora" / "Sonora" /
      # "org.*.Sonora" all match; tighten it once the real app_id is known.
      match.app_id = [ "^Spotify$" "[Ss]onora" ];
      default_output = "DP-3";
      default_workspace = 2;
    } // (if scratchpadApps
          then { default_scratchpad = "music"; default_floating_size = { width = 0.8; height = 0.85; }; default_pinned = true; }
          else { default_maximize = true; })
    )
    {
      # "easyeffects" = the class it exposes under Xwayland (seen in `umbriel windows`).
      match.app_id = "^com\\.github\\.wwmm\\.easyeffects$";
      default_output = "DP-3";
      default_workspace = 2;
    }
    {
      match.app_id = "^dev\\.noctalia\\.Noctalia$";
      default_floating = true;
      default_floating_size_px = { width = 1020; height = 900; };
      blur_popups = false;
    }
    {
      match.app_id = "^dev\\.noctalia\\.UmbrielSharePicker$";
      default_floating = true;
      default_floating_size_px = { width = 800; height = 600; };
      default_position = { x = 32; y = 32; anchor = "bottom_right"; };
    }
    # background_render (umbriel a08a0011): a window on another workspace / in
    # a hidden tab or scratchpad is normally told it is suspended and gets no
    # frame callbacks. OBS ties capture/encoding to its drawing loop, so it
    # would stall while you play on another workspace. This keeps it running
    # as if shown (Umbriel still doesn't draw it). Costs CPU/GPU while hidden.
    {
      match.app_id = "^(obs|com\\.obsproject\\.Studio)$";
      background_render = true;
    }
    # ── New per-window decoration / border-color overrides (umbriel #266,
    # #268, outer_border_width) ───────────────────────────────────────────
    # Refreshed live while the window is open. Layout spacing keeps using the
    # GLOBAL border widths, so a rule never moves other windows. Uncomment to
    # use. Keys: border_color_focused / _unfocused / _outer, border_width,
    # outer_border_width, corner_radius (0..100), shadow.
    # Also per window: opacity, hdr, vrr, window_effect / border_effect
    # (GLSL effects), focus_on_activate, blur_optimized.
    #
    # No border at all on a lone window (floats included), niri-style:
    # {
    #   match.is_only_window = true;
    #   border_width = 0;
    #   outer_border_width = 0;
    # }
    #
    # Tell scratchpad windows apart with a golden border:
    # {
    #   match.is_scratchpad = true;
    #   border_color_focused = "#E5C07BFF";
    #   border_color_unfocused = "#5C4A2AFF";
    # }
    #
    # Apps drawing their own rounded corners + shadow look best without ours:
    # {
    #   match.app_id = "^org\\.gnome\\.TextEditor$";
    #   border_width = 0;
    #   corner_radius = 0;
    #   shadow = false;
    # }
    # Global blur (niri equivalent: window-rule global { background-effect
    # { blur true; xray false } }) — blur_ignore_alpha=0.0 approximates
    # "xray false" (no unblurred transparent area); verify visually.
    {
      blur = true;
      blur_ignore_alpha = 0.0;
    }
  ];

  layer_rule = [
    # From the official Umbriel/Noctalia example:
    # https://docs.noctalia.dev/umbriel/layer-rules/
    {
      match.namespace = "^noctalia-(bar-[^\"]+|notification|dock|panel|attached-panel|osd|desktop-widget-[^\"]*)$";
      blur = true;
      blur_ignore_alpha = 0.5;
      blur_popups = true;
    }
    # Panels/docks/notifications open over windows: blur the live content
    # behind them instead of the cached wallpaper blur (docs: layer-rules).
    # The bar only covers the wallpaper, so it keeps the cheaper optimized blur.
    {
      match.namespace = "^noctalia-(notification|dock|panel|attached-panel|osd)$";
      blur_optimized = false;
    }
    {
      match.namespace = "^noctalia-window-switcher$";
      blur = true;
      blur_ignore_alpha = 0.0;
      blur_optimized = false;
    }
  ];
  };
}
