# Ly-sec's Noctalia config, adapted for Roudix (credits: see THIRD_PARTY.md).
# Bars. The active one is "nde"; the others are kept but disabled.
# "minimal" is meant for the main screen, "minimal-DP2" for the other ones.
{ output, ... }:
let
  disabledOn = names: builtins.listToAttrs
    (map (name: { inherit name; value.enabled = false; }) names);
in
{
  bar = {
    order = [ "minimal" "minimal-DP2" "fancy" "nde" ];
    # Noctalia also knows an implicit "default" bar. It is switched off here so
    # that only "nde" shows: a bar.default left over in your GUI settings
    # (e.g. from the Roudix template) no longer adds a second bar on top.
    default.enabled = false;
    fancy = {
      center = [ "notifications" "clock" "media" "bar" ];
      end = [ "tray" "volume" "input_volume" "recorder_3" "session" ];
      font_family = "Noto Sans";
      hover_highlight = false;
      margin_ends = 0;
      radius_top_left = 0;
      radius_top_right = 0;
      start = [ "workspaces" ];
      widget_spacing = 8;
      border = "hover";
      enabled = false;
      radius = 10;
    };
    minimal = {
      capsule_radius = 0;
      center = [ "workspace_minimal" ];
      color = "on_surface_variant";
      enabled = false;
      end = [
        "left_bracket"
        "tray_minimal"
        "separator"
        "nix_monitor_2"
        "separator"
        "recorder_2"
        "separator"
        "volume_minimal"
        "separator"
        "volume_input_minimal"
        "separator"
        "brightness_minimal"
        "separator"
        "weather"
        "separator"
        "clock_minimal"
        "separator"
        "right_bracket"
        "session"
      ];
      font_family = "JetBrains Mono";
      hover_highlight = false;
      margin_ends = 0;
      padding = 5;
      radius = 0;
      shadow = false;
      show_on_workspace_switch = false;
      start = [
        "left_bracket"
        "cpu_usage_minimal"
        "separator"
        "cpu_temp_minimal"
        "separator"
        "ram_usage_minimal"
        "right_bracket"
      ];
      thickness = 27;
      monitor = disabledOn output.others;
    };
    minimal-DP2 = {
      center = [
        "cpu_usage_minimal"
        "separator"
        "cpu_temp_minimal"
        "separator"
        "ram_usage_minimal"
      ];
      color = "on_surface_variant";
      enabled = false;
      end = [ ];
      font_family = "JetBrains Mono";
      font_scale = 0.8499999884516001;
      hover_highlight = false;
      margin_ends = 0;
      padding = 5;
      radius = 0;
      start = [ "clock_minimal" ];
      thickness = 21;
      monitor = disabledOn [ output.name ];
    };
    nde = {
      border_width = 2.0;
      capsule = true;
      capsule_border = "outline_variant";
      capsule_radius = 8;
      capsule_thickness = 0.5999999903142452;
      concave_edge_corners = false;
      enabled = true;
      end = [ "tray" "group:g4" "group:g3" "group:g2" "group:g1" ];
      hover_highlight = false;
      margin_edge = 5;
      margin_ends = 5;
      padding = 9;
      start = [ "workspaces" "group:g5" ];
      thickness = 39;
      radius = 12;
      capsule_group = [
        {
          accordion = false;
          accordion_direction = "end";
          border = "outline_variant";
          border_width = 1.0;
          enabled = true;
          fill = "surface_container";
          id = "g1";
          members = [ "session" ];
          opacity = 1.0;
          padding = 6.0;
        }
        {
          accordion = false;
          accordion_direction = "end";
          border = "outline_variant";
          border_width = 1.0;
          enabled = true;
          fill = "surface_container";
          id = "g2";
          members = [ "volume" "input_volume" "brightness" "battery" ];
          opacity = 1.0;
          padding = 6.0;
        }
        {
          accordion = false;
          accordion_direction = "end";
          border = "outline_variant";
          border_width = 1.0;
          enabled = true;
          fill = "surface_container";
          id = "g3";
          members = [ "network" "bluetooth" ];
          opacity = 1.0;
          padding = 6.0;
        }
        {
          accordion = false;
          accordion_direction = "end";
          border = "outline_variant";
          border_width = 1.0;
          enabled = true;
          fill = "surface_container";
          id = "g5";
          members = [ "media" "bar_2" ];
          opacity = 1.0;
          padding = 6.0;
          radius = 8.0;
        }
        {
          accordion = false;
          accordion_direction = "end";
          border = "outline_variant";
          border_width = 1.0;
          enabled = true;
          fill = "surface_container";
          id = "g4";
          members = [ "recorder_4" "notifications" ];
          opacity = 1.0;
          padding = 6.0;
          radius = 8.0;
        }
      ];
    };
  };
}
