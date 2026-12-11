# Ly-sec's Noctalia config, adapted for Roudix (credits: see THIRD_PARTY.md).
# Desktop widgets: a card at the bottom of the desktop with clock, weather,
# media player, audio visualizer and lyrics.
#
# The layout is computed from the screen size, so it follows
# roudix.noctalia.output (name / width / height) instead of being tied to one
# monitor. Needs the noctalia/lyrics plugin (enabled by 50-plugins).
{ output, ... }:
let
  # Match the desktop's 5px spacing unit, with two units between cards.
  spacing = 5.0;
  gutter = 2 * spacing;

  rect = x: y: width: height: { inherit x y width height; };
  inset = amount: area:
    rect (area.x + amount) (area.y + amount)
      (area.width - 2 * amount) (area.height - 2 * amount);
  centered = width: height: area:
    rect (area.x + (area.width - width) / 2)
      (area.y + (area.height - height) / 2)
      width
      height;
  offset = x: y: area: area // { x = area.x + x; y = area.y + y; };

  sideWidth = 130.0;
  headerHeight = 100.0;

  areas = rec {
    frame = rect ((output.width - 780.0) / 2) (output.height - spacing - 260.0) 780.0 260.0;
    panel = inset gutter frame;
    content = inset gutter panel;
    columnWidth = (content.width - 2 * sideWidth - 3 * gutter) / 2;
    visualizer = rect content.x content.y sideWidth content.height;
    clock = rect (content.x + sideWidth + gutter) content.y columnWidth headerHeight;
    weather = rect (clock.x + columnWidth + gutter) content.y columnWidth headerHeight;
    media = rect (weather.x + columnWidth + gutter) content.y sideWidth content.height;
    lyrics =
      rect clock.x (content.y + headerHeight + gutter)
        (2 * columnWidth + gutter) (content.height - headerHeight - gutter);
    clockGroup = centered 165.0 76.0 clock;
    time = rect clockGroup.x clockGroup.y 135.0 clockGroup.height;
    date =
      rect (time.x + time.width + spacing)
        (clock.y + (clock.height - 40.0) / 2)
        25.0
        40.0;
  };

  placement = area: {
    box_width = area.width;
    box_height = area.height;
    cx = area.x + area.width / 2;
    cy = area.y + area.height / 2;
    output = output.name;
    placement_width = output.width;
    placement_height = output.height;
    rotation = 0.0;
  };
  widget = type: area: settings: placement area // { inherit type settings; };
  card = area:
    widget "label" area {
      background_radius = 8;
      background_opacity = 1.0;
      opacity = 1.0;
      title = "";
    };
in
{
  desktop_widgets = {
    schema_version = 2;
    widget_order = [
      "desktop-widget-0000000000000014"
      "desktop-widget-0000000000000013"
      "desktop-widget-0000000000000012"
      "desktop-widget-0000000000000010"
      "desktop-widget-0000000000000015"
      "desktop-widget-000000000000000e"
      "desktop-widget-0000000000000011"
      "desktop-widget-0000000000000018"
      "desktop-widget-0000000000000019"
      "desktop-widget-000000000000000a"
      "desktop-widget-0000000000000009"
      "desktop-widget-000000000000000c"
      "desktop-widget-000000000000000f"
    ];
    grid = {
      cell_size = 16;
      major_interval = 4;
      visible = true;
    };
    widget = {
      "desktop-widget-0000000000000014" = widget "label" areas.frame {
        background_radius = 12;
        background_opacity = 1.0;
        opacity = 1.0;
        title = "";
      };
      "desktop-widget-0000000000000013" = widget "label" areas.panel {
        background_radius = 8;
        background_color = "secondary";
        background_opacity = 0.2;
        color = "hover";
        opacity = 1.0;
        title = "";
      };
      "desktop-widget-0000000000000012" = card areas.visualizer;
      "desktop-widget-0000000000000010" = card areas.media;
      "desktop-widget-0000000000000015" = card areas.lyrics;
      "desktop-widget-0000000000000018" = card areas.weather;
      "desktop-widget-0000000000000019" = card areas.clock;
      "desktop-widget-0000000000000011" =
        widget "audio_visualizer"
          (centered (areas.visualizer.height - 2 * gutter) (areas.visualizer.width - 2 * gutter) areas.visualizer)
          {
            background = false;
            background_opacity = 1.0;
            bands = 68;
            reversed = false;
            show_wave = false;
            show_when_idle = true;
          }
        // { rotation = 1.5707963705062866; };
      "desktop-widget-0000000000000009" = widget "clock" areas.time {
        background = false;
        clock_style = "digital";
        center_text = true;
      };
      "desktop-widget-000000000000000a" = widget "clock" areas.date {
        background = false;
        center_text = true;
        format = "{:%d\\n%m}";
      };
      # Optical corrections measured from a headless render: keep the label
      # cards on the grid while centering the visible text and glyphs.
      "desktop-widget-000000000000000c" = widget "weather" (offset (-1.0) (-2.0) (centered 150.0 56.0 areas.weather)) {
        background = false;
        background_opacity = 1.0;
        forecast_days = 3;
        shadow = false;
        show_forecast = false;
      };
      "desktop-widget-000000000000000e" = widget "noctalia/lyrics:desktop" (offset 0.0 (-2.0) (inset gutter areas.lyrics)) {
        background = false;
        background_opacity = 1.0;
      };
      "desktop-widget-000000000000000f" = widget "media_player" (inset gutter areas.media) {
        album_art_background = true;
        album_art_blur = 8;
        audio_visualizer = true;
        background = true;
        background_radius = 8;
        background_opacity = 0.0;
      };
    };
  };
}
