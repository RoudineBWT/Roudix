# Ly-sec's Noctalia config, adapted for Roudix (credits: see THIRD_PARTY.md).
# Widget definitions (media / audio).
{
  widget = {
    input_volume = {
      glyph_position = "after";
      peek = true;
      peek_delay_ms = 350;
    };
    media = {
      glyph_position = "before";
      peek = true;
      peek_delay_ms = 350;
      show_glyph = false;
    };
    volume = {
      glyph_position = "after";
      peek = true;
      peek_delay_ms = 350;
    };
    volume_input_minimal = {
      device = "input";
      type = "volume";
    };
    volume_minimal = {
      font_family = "JetBrains Mono";
      type = "volume";
    };
  };
}
