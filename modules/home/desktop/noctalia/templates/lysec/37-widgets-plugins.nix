# Ly-sec's Noctalia config, adapted for Roudix (credits: see THIRD_PARTY.md).
# Widget definitions that need a plugin (see 50-plugins.toml).
{
  widget = {
    cat.type = "noctalia/bongocat:cat";
    cat_2.type = "noctalia/bongocat:cat";
    cat_3.type = "noctalia/bongocat:cat";
    cat_4.type = "noctalia/bongocat:cat";
    nix-monitor = {
      colorize_glyph = false;
      show_text = false;
      type = "avivbintangaringga/nix-monitor:nix-monitor";
    };
    nix_monitor_2 = {
      checking_color = "on_surface";
      show_text = false;
      type = "avivbintangaringga/nix-monitor:nix-monitor";
      up_to_date_color = "on_surface";
      update_available_color = "on_surface";
    };
    notes.type = "noctalia/notes:notes";
    recorder.type = "noctalia/screen_recorder:recorder";
    recorder_2.type = "noctalia/screen_recorder:recorder";
    recorder_3.type = "noctalia/screen_recorder:recorder";
    recorder_4.type = "noctalia/screen_recorder:recorder";
    bar = {
      display_mode = "lyrics";
      hide_when_no_lyrics = true;
      show_glyph = false;
      type = "noctalia/lyrics:bar";
    };
    bar_2 = {
      hide_when_idle = true;
      hide_when_loading = true;
      hide_when_no_lyrics = true;
      show_glyph = false;
      type = "noctalia/lyrics:bar";
    };
  };
}
