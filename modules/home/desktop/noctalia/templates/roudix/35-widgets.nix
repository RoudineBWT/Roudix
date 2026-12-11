# Roudix template — Widget definitions used by the bar.
# No [theme] / [wallpaper] here on purpose: see docs/noctalia.md.
{
  widget = {
    active_window.colorize_icons = true;
    audio_visualizer.centered = false;
    clock.format = "{:%-I:%M:%S %p}";
    control-center = {
      custom_image_colorize = true;
      glyph = "settings";
    };
    corner_close = {
      font_weight = 700;
      interactive = false;
      text = "」";
      type = "text";
    };
    corner_open = {
      font_weight = 700;
      interactive = false;
      text = "「";
      type = "text";
    };
    launcher = {
      custom_image_colorize = true;
      glyph = "brand-snowflake";
    };
    media = {
      color = "primary";
      icon_color = "primary";
    };
    network.show_label = false;
    slash = {
      interactive = false;
      text = "/";
      type = "text";
    };
    sysmon.stat = "gpu_temp";
    taskbar.colorize_icons = true;
    tray = {
      color = "primary";
      colorize_icons = true;
      drawer = true;
    };
    workspaces = {
      colorize_icons = true;
      empty_color = "tertiary";
      hide_when_empty = true;
      label_source = "name";
      max_label_chars = 20;
      minimal = true;
      occupied_color = "tertiary";
      style = "minimal";
    };
  };
}
