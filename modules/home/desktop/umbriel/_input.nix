## _input.nix — Umbriel: [input], [input.keyboard], [input.touchpad],
## [input.mouse], [input.cursor], [input.focus].
##
## Docs: https://docs.noctalia.dev/umbriel/input/
{ osConfig, roudix-cursor, ... }:
{
  programs.umbriel.settings = {
  input = {
    # middle_click_paste left at its default (true).

    keyboard = {
      layout = osConfig.roudix.keyboardLayout;
      variant = osConfig.roudix.keyboardVariant;
      numlock_toggle = true; # niri: keyboard { numlock } on startup
    };

    touchpad = {
      tap = true;
      natural_scroll = true;
      # Buttons for 1/2/3-finger taps (umbriel #301): "left_right_middle"
      # (libinput default) or "left_middle_right". Set explicitly so the
      # behavior doesn't change if the compositor default ever does.
      tap_button_map = "left_right_middle";
    };

    mouse.accel_profile = "flat";

    focus = {
      # Now a string, not a bool: "off" | "sloppy" | "always". "sloppy" is the
      # equivalent of niri's focus-follows-mouse (pointer motion onto a window
      # focuses it; a still pointer never steals focus). "always" would also
      # refocus under a still pointer after layout changes.
      follows_mouse = "sloppy"; # niri: focus-follows-mouse
      # niri: max-scroll-amount "0%": hovering a window that is only partly visible
      # does not scroll the strip to reveal it (only fully visible windows take focus).
      follows_mouse_max_scroll = 0.0;
      # hover_raises (umbriel e57420b): by default hovering a window with
      # follows_mouse also RAISES it, so sweeping the pointer over a larger
      # window underneath buries the one above (the floating ghostty / chat
      # windows over a tiled browser). false = hover only focuses; clicks,
      # keybinds and activation still raise.
      hover_raises = false;
    };

    # `input.window_snapping` is gone (umbriel b95c1ae): edge/corner drop zones
    # are now `layout.stacking.drop_zones`, pinned to false in _layout.nix.

    # Edge scroll while dragging (umbriel #401): holding a window (Mod+drag
    # or tab bar) or a drag-and-drop near either end of a scrolling workspace
    # scrolls the strip so off-screen columns can be reached. Web / games /
    # DP-3 web workspaces are scrolling. Values below are the documented ones.
    drag_edge_scroll = {
      enabled = true;
      trigger_zone = 30;  # px at each end of the layout
      delay_ms = 100;     # time in the zone before scrolling starts
      max_speed = 1500.0; # px/s at the outer edge
    };

    # ── Opt-in (off by default in Umbriel, uncomment to try) ─────────────────
    # tiled_edge_resize = true;        # drag a tiled window's border/gap to resize it, no modifier
    # mod_right_double_click = "maximize"; # 2nd Mod+right-click toggles maximize
    # window_drag_toggle = "floating"; # other mouse button during a drag: tile <-> float
    # keyboard.options = "caps:escape"; # XKB options (see `xkbcli list`)
    # keyboard.track_layout = "window"; # remember the layout per window
    cursor = {
      theme = roudix-cursor.themeName; # misc.kdl: cursor { xcursor-theme ... }
      size = 24;
      hide_when_typing = true;
      hide_timeout_ms = 1000; # niri: hide-after-inactive-ms 1000
      # Hardware cursor plane (Umbriel default). If the cursor freezes at its
      # last position in-game or flickers/disappears (hardware cursor plane
      # desync with fullscreen direct scanout — DP-1 has tearing=true +
      # direct_scanout, see _output.nix), set this to false: the cursor is then
      # composited into the render (slight extra GPU cost, no stuck cursor).
      hardware_cursor = true;
      # follows_focus = true;  # the pointer jumps to the window focused from the keyboard
      # warp_on_open = true;   # ... and to a new window that takes focus as it opens
    };
  };
  };
}
