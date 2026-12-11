# Ly-sec's Noctalia config, adapted for Roudix (credits: see THIRD_PARTY.md).
# Shell: launcher, panels, session menu.
# Left out on purpose: theme, wallpapers, location, avatar and personal paths.
# The desktop / lockscreen widget layouts are in 40- and 42-, computed from
# roudix.noctalia.output.
{
  config_version = 20;
  shell = {
    app_icon_color = "on_surface";
    button_borders = true;
    card_borders = true;
    circular_avatar = false;
    font_family = "Inter";
    input_borders = true;
    launch_apps_as_systemd_services = true;
    polkit_agent = true;
    popup_borders = true;
    screen_time_enabled = true;
    settings_show_advanced = true;
    show_location = false;
    telemetry_enabled = false;
    umbriel_overview_type_to_launch_enabled = true;
    clipboard_enabled = true;
    polkit_colorize_icons = true;
    screen_time_colorize_icons = true;
    greeter_sync.auto_sync = true;
    launcher = {
      compact = true;
      pinned = [ ];
      show_app_actions = true;
      width = 670;
      app_grid = true;
      colorize_icons = true;
    };
    panel = {
      borders = true;
      clipboard_placement = "floating";
      launcher_placement = "floating";
      list_item_background = true;
      open_near_click_session = true;
      session_placement = "floating";
      shadow = false;
      clipboard_position = "auto";
      control_center_placement = "floating";
      launcher_position = "auto";
      polkit_position = "auto";
      wallpaper_placement = "floating";
    };
    screen_corners = {
      enabled = true;
      size = 30;
    };
    session = {
      grid = true;
      grid_columns = 1;
      actions = [
        {
          action = "lock";
          countdown_seconds = 0.0;
          enabled = true;
          shortcut = "1";
          variant = "default";
        }
        {
          action = "logout";
          countdown_seconds = 0.0;
          enabled = true;
          shortcut = "2";
          variant = "default";
        }
        {
          action = "suspend";
          countdown_seconds = 0.0;
          enabled = true;
          variant = "default";
        }
        {
          action = "lock_and_suspend";
          countdown_seconds = 0.0;
          enabled = true;
          shortcut = "3";
          variant = "default";
        }
        {
          action = "reboot";
          countdown_seconds = 0.0;
          enabled = true;
          shortcut = "4";
          variant = "default";
        }
        {
          action = "shutdown";
          countdown_seconds = 10.0;
          enabled = true;
          shortcut = "5";
          variant = "destructive";
        }
      ];
    };
    shadow.alpha = 0.0;
    window_switcher = {
      colorize_icons = true;
      mru = true;
      show_count = false;
    };
  };
}
