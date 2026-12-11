# Ly-sec's Noctalia config, adapted for Roudix (credits: see THIRD_PARTY.md).
# Lock screen widgets: login box at the bottom, clock top right, audio
# visualizer. Positioned from roudix.noctalia.output (name / width / height).
{ output, ... }:
let
  w = output.width;
  h = output.height;
  loginBox = "lockscreen-login-box@${output.name}";
  placement = {
    output = output.name;
    placement_width = w;
    placement_height = h;
    rotation = 0.0;
  };
in
{
  lockscreen_widgets = {
    enabled = true;
    schema_version = 2;
    widget_order = [
      loginBox
      "lockscreen-widget-0000000000000002"
      "lockscreen-widget-0000000000000001"
    ];
    grid = {
      cell_size = 16;
      major_interval = 4;
      visible = true;
    };
    widget = {
      ${loginBox} = placement // {
        box_height = 196.0;
        box_width = 810.0;
        cx = w / 2;
        cy = h - 114.0858154296875;
        type = "login_box";
        settings = {
          background_color = "surface_container";
          background_opacity = 1.0;
          background_radius = 12.0;
          center_password_text = true;
          input_opacity = 1.0;
          input_radius = 6.0;
          layout = "regular";
          show_caps_lock = true;
          show_keyboard_layout = true;
          show_login_button = true;
          show_media = true;
          show_session_buttons = true;
          show_unlock_hint = false;
          show_weather = true;
          show_media_controls = true;
          show_password_reveal = true;
        };
      };
      "lockscreen-widget-0000000000000001" = placement // {
        box_height = 0.0;
        box_width = 0.0;
        cx = w - 80.0;
        cy = 48.0;
        type = "clock";
        settings = {
          background = false;
          clock_style = "digital";
        };
      };
      "lockscreen-widget-0000000000000002" = placement // {
        box_height = 96.0;
        box_width = 672.0;
        cx = w / 2 - 15.39453125;
        cy = h - 208.2578125;
        type = "audio_visualizer";
        settings = {
          background = false;
          bands = 32;
          show_when_idle = true;
        };
      };
    };
  };
}
