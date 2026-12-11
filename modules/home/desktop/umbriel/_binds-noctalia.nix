## _binds-noctalia.nix — Umbriel: [keybinds] specific to the Noctalia shell.
## Merged per key with _binds.nix (attrsOf) by the module system; only
## imported when roudix.desktop.shell = "noctalia" (see default.nix).
##
## Docs: https://docs.noctalia.dev/umbriel/keybinds/
{ ... }:
{
  programs.umbriel.settings.keybinds = {
    "Mod+D" = "spawn noctalia msg panel-toggle launcher";
    "Mod+Alt+L" = "spawn noctalia msg session lock";
    "Mod+Shift+Q" = "spawn noctalia msg panel-toggle session";

    # ─── Additional Noctalia panels ───
    # From the official "Noctalia shell integration" example in the
    # keybinds doc.
    "Mod+V" = "spawn noctalia msg panel-toggle clipboard";  # clipboard manager
    "Mod+W" = "spawn noctalia msg panel-toggle wallpaper";  # wallpaper picker
    "Mod+Z" = "spawn noctalia msg panel-toggle launcher /emo"; # emoji picker
    "Mod+N" = "spawn noctalia msg panel-toggle noctalia/notes:panel"; # notes panel

    # ─── Audio ───
    "XF86AudioRaiseVolume" = { action = "spawn noctalia msg volume-up"; allow_when_locked = true; };
    "XF86AudioLowerVolume" = { action = "spawn noctalia msg volume-down"; allow_when_locked = true; };
    "XF86AudioMute" = { action = "spawn noctalia msg volume-mute"; allow_when_locked = true; };
    "XF86AudioMicMute" = { action = "spawn noctalia msg mic-mute"; allow_when_locked = true; };

    # `hold`: a quick Alt+Tab tap switches to the previous window and no longer
    # leaves the switcher overlay stuck open (noctalia 5.2.1).
    "Alt+Tab" = "spawn noctalia msg window-switcher hold";

    # ─── Screenshots ───
    "Ctrl+Shift+1" = "spawn noctalia msg screenshot-region";
    "Ctrl+Shift+2" = "spawn noctalia msg screenshot-fullscreen";
    # Noctalia annotation editor: freeze the screen and draw on it / live
    # transparent drawing overlay for presentations (noctalia 5.1+).
    "Mod+Shift+A" = "spawn noctalia msg screenshot-annotate";
    "Mod+Ctrl+A" = "spawn noctalia msg annotate";
    # Active-window capture via grim+slurp with manual targeting (click on
    # the window) — Umbriel has no native "focused window" action.
    "Ctrl+Shift+3" = "spawn noctalia msg screenshot-window";
  };
}
