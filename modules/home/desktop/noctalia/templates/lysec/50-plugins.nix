# Ly-sec's Noctalia config, adapted for Roudix (credits: see THIRD_PARTY.md).
# Plugins enabled by this template. Noctalia downloads them from git on first start.
{
  plugins = {
    auto_update = "all";
    enabled = [
      "noctalia/kaomoji"
      "noctalia/notes"
      "noctalia/bongocat"
      "avivbintangaringga/nix-monitor"
      "noctalia/timer"
      "radimous/prismlauncher-instances"
      "noctalia/bitwarden"
      "noctalia/screen_recorder"
      "noctalia/world_clock"
      "noctalia/translator"
      "noctalia/umbriel-companion"
      "shangshui0302/github-kanban"
      "noctalia/lyrics"
    ];
    source = [
      {
        kind = "git";
        location = "https://github.com/noctalia-dev/official-plugins";
        name = "official";
      }
      {
        kind = "git";
        location = "https://github.com/noctalia-dev/community-plugins";
        name = "community";
      }
    ];
  };
  plugin_settings = {
    "noctalia/bitwarden".gen_special = true;
    "shangshui0302/github-kanban" = {
      bar_display_mode = "icon";
      kanban_placement = "floating";
    };
  };
}
