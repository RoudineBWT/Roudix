## _input.nix — niri: [input] (identical between noctalia and dms).
{ osConfig, ... }:
{
  programs.niri.settings.input = {
    keyboard = {
      xkb = {
        layout = osConfig.roudix.keyboardLayout;
        variant = osConfig.roudix.keyboardVariant;
      };
      numlock = true;
    };

    touchpad = {
      tap = true;
      natural-scroll = true;
    };

    mouse.accel-profile = "flat";

    # max-scroll-amount = 0%: hovering a window at the screen edge focuses it
    # without scrolling the view (no surprise jumps).
    focus-follows-mouse = {
      enable = true;
      max-scroll-amount = "0%";
    };
    workspace-auto-back-and-forth = true;
  };
}
