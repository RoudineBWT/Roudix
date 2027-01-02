# Pollen Desktop: Roudix bar + palette (port of the Noctalia "nde" bar).
#
# Pollen reads every ~/.config/pollen/*.toml in alphabetical order, then
# ~/.local/state/pollen/pollen.toml (written by Settings), which always wins.
{ config, lib, pkgs, osConfig, ... }:

let
  active = osConfig.roudix.desktop.type == "umbriel"
    && (osConfig.roudix.desktop.shell or "noctalia") == "pollen";

  raw = builtins.fromJSON (builtins.readFile ../../../../assets/palette/Roudix.json);

  # Roudix.json (Noctalia names) -> Pollen palette, format 3
  mode = p: {
    primary = p.mPrimary;
    on_primary = p.mOnPrimary;
    secondary = p.mSecondary;
    on_secondary = p.mOnSecondary;
    tertiary = p.mTertiary;
    on_tertiary = p.mOnTertiary;
    error = p.mError;
    on_error = p.mOnError;
    surface = p.mSurface;
    on_surface = p.mOnSurface;
    surface_container = p.mSurfaceVariant;
    on_surface_variant = p.mOnSurfaceVariant;
    outline_variant = p.mOutline;
    shadow = p.mShadow;
    terminal = {
      inherit (p.terminal) normal bright foreground background cursor;
      cursor_text = p.terminal.cursorText;
      selection_fg = p.terminal.selectionFg;
      selection_bg = p.terminal.selectionBg;
    };
  };

  peek = { glyph_position = "after"; peek = true; peek_delay_ms = 350; };
  sysmon = stat: { type = "sysmon"; inherit stat; };

  # Same capsule style for every group
  group = id: members: {
    inherit id members;
    background = {
      color = "surface_container";
      foreground = "primary";
      border_color = "outline_variant";
      border_width = 1.0;
      padding = 6.0;
      radius = 8.0;
    };
  };

  settings = {
    theme = {
      mode = "dark";
      source = "custom";
      custom_palette = "Roudix";
    };

    shell = {
      app_icon_color = "primary";
      material = { outline = "secondary"; outline_width = 1.0; };
    };

    bar.order = [ "main" ];
    bar.main = {
      position = "top";
      thickness = 39;
      margin_edge = 5;
      margin_ends = 5;
      padding = 9;
      radius = 12;
      concave_edge_corners = false;
      hover_highlight = false;
      font.family = "Inter";

      start = [ "roudix-logo" "group:stats" "group:media" ];
      center = [ "workspaces" ];
      end = [ "tray" "group:tools" "group:net" "group:audio" "date" "clock" "group:session" ];

      widget_background = {
        enabled = true;
        color = "surface_container";
        border_color = "outline_variant";
        border_width = 1.0;
        radius = 8.0;
        thickness = 0.6;
      };

      group = [
        (group "stats" [ "roudix_cpu" "roudix_cpu_temp" "roudix_ram" "roudix_gpu" "roudix_gpu_temp" ])
        (group "media" [ "media" ])
        (group "tools" [ "clipboard" "screen_recorder" "notifications" ])
        (group "net" [ "network" "bluetooth" ])
        (group "audio" [ "volume" "input_volume" "brightness" "battery" ])
        (group "session" [ "session" ])
      ];
    };

    widget = {
      roudix-logo = {
        type = "custom_button";
        glyph = "";
        custom_image = "${../../../../assets/logo/roudix-logo.svg}";
      };

      roudix_cpu = sysmon "cpu_usage";
      roudix_cpu_temp = sysmon "cpu_temp";
      roudix_ram = sysmon "ram_used";
      roudix_gpu = sysmon "gpu_usage";
      roudix_gpu_temp = sysmon "gpu_temp";

      workspaces = {
        style = "minimal";
        show_icons = false;
        colorize_icons = true;
        hide_when_empty = true;
        max_label_chars = 2;
        focused_color = "on_primary";
        occupied_color = "tertiary";
        empty_color = raw.dark.mHover;
      };

      tray = peek // {
        colorize_icons = true;
        icon_color = "primary";
        icon_type = "symbolic";
      };

      media = { peek = true; peek_delay_ms = 350; show_glyph = false; };
      volume = peek;
      input_volume = peek // { type = "volume"; device = "input"; };
      brightness = peek;
      network = peek;

      date = { type = "clock"; format = "%a %d %b"; color = "primary"; };
      clock = {
        anchor = true;
        color = "primary";
        format = "%-I:%M:%S %p";
        tooltip_format = "%m/%d/%Y";
        timezone = osConfig.time.timeZone or "";
      };
    };
  };
in
{
  config = lib.mkIf active {
    xdg.configFile."pollen/50-roudix.toml".source =
      (pkgs.formats.toml { }).generate "50-roudix.toml" settings;

    xdg.configFile."pollen/palettes/Roudix.json".text = builtins.toJSON {
      version = 3;
      dark = mode raw.dark;
      light = mode raw.light;
    };
  };
}
