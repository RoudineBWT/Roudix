# Roudix template — Top bar and its capsule groups.
# No [theme] / [wallpaper] here on purpose: see docs/noctalia.md.
{
  bar.default = {
    background_opacity = 0.5;
    border = "secondary";
    border_width = 0.5;
    capsule_border = "primary";
    capsule_radius = 0;
    color = "primary";
    concave_edge_corners = false;
    font_family = "RoudixSans Nerd Font Propo";
    font_weight = 700;
    margin_edge = 4;
    margin_opposite_edge = 4;
    radius = 5;
    shadow = false;
    widget_spacing = 5;
    start = [ "launcher" "group:g2" "group:g1" ];
    center = [ "corner_open" "workspaces" "corner_close" ];
    end = [
      "corner_open"
      "tray"
      "slash"
      "notifications"
      "slash"
      "clipboard"
      "slash"
      "network"
      "slash"
      "bluetooth"
      "slash"
      "volume"
      "slash"
      "date"
      "slash"
      "clock"
      "slash"
      "control-center"
      "corner_close"
    ];
    capsule_group = [
      {
        id = "g1";
        enabled = true;
        accordion = false;
        accordion_direction = "end";
        border = "";
        border_width = 1.0;
        fill = "surface_container";
        members = [ "corner_open" "media" "corner_close" ];
        opacity = 0.0;
        padding = 0.0;
      }
      {
        id = "g2";
        enabled = true;
        accordion = false;
        accordion_direction = "end";
        border = "";
        border_width = 1.0;
        fill = "surface_container";
        members = [
          "corner_open"
          "cpu"
          "slash"
          "temp"
          "slash"
          "ram"
          "slash"
          "sysmon"
          "corner_close"
        ];
        opacity = 0.0;
        padding = 6.0;
        radius = 0.0;
      }
    ];
  };
}
