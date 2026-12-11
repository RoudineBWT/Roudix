# Roudix template — Shell: launcher, panels, session menu, screenshots.
# No [theme] / [wallpaper] here on purpose: see docs/noctalia.md.
{
  config_version = 20;
  shell = {
    app_icon_color = "primary";
    corner_radius_scale = 0.0;
    font_family = "RoudixSans Nerd Font Propo";
    polkit_agent = true;
    polkit_colorize_icons = true;
    screen_time_colorize_icons = true;
    settings_show_advanced = true;
    settings_window_translucent = true;
    telemetry_enabled = false;
    animation.enabled = false;
    greeter_sync.auto_sync = true;
    launcher = {
      app_grid = true;
      category_icons_only = true;
      default_view = "all";
      search_position = "top";
      providers.calculator.prefix = "";
    };
    panel = {
      control_center_placement = "floating";
      open_near_click_control_center = true;
      session_placement = "centered";
      wallpaper_placement = "centered";
    };
    screenshot = {
      annotate = true;
      confirm_region = true;
    };
    session.actions = [
      {
        action = "lock";
        enabled = true;
        shortcut = "1";
        variant = "default";
      }
      {
        action = "logout";
        enabled = true;
        shortcut = "2";
        variant = "default";
      }
      {
        action = "suspend";
        enabled = true;
        shortcut = "3";
        variant = "default";
      }
      {
        action = "reboot";
        enabled = true;
        shortcut = "4";
        variant = "default";
      }
      {
        action = "shutdown";
        enabled = true;
        shortcut = "5";
        variant = "destructive";
      }
      {
        action = "command";
        command = "systemctl reboot --firmware-setup";
        enabled = true;
        label = "Reboot to UEFI";
        variant = "default";
      }
    ];
    window_switcher = {
      colorize_icons = true;
      style = "compact";
    };
  };
}
