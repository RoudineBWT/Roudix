## _binds-dms.nix — Umbriel: [keybinds] specific to Dux Shell (DMS).
## Same commands as the niri / MangoWC DMS variants. Merged per key with
## _binds.nix; only imported when roudix.desktop.shell = "dms".
##
## No Alt+Tab / clipboard / wallpaper binds: not verified against DMS here.
{ ... }:
{
  programs.umbriel.settings.keybinds = {
    "Mod+D" = "spawn dms ipc call spotlight toggle";
    "Mod+Alt+L" = "spawn dms ipc call lock lock";
    "Mod+Shift+Q" = "spawn dms ipc call powermenu toggle";

    # ─── Audio ───
    "XF86AudioRaiseVolume" = { action = "spawn dms ipc call audio increment 3"; allow_when_locked = true; };
    "XF86AudioLowerVolume" = { action = "spawn dms ipc call audio decrement 3"; allow_when_locked = true; };
    "XF86AudioMute" = { action = "spawn dms ipc call audio mute"; allow_when_locked = true; };
    "XF86AudioMicMute" = { action = "spawn dms ipc call audio micmute"; allow_when_locked = true; };

    # ─── Screenshots ───
    # DMS has no window switcher bind here: use Umbriel's native one.
    "Alt+Tab" = "window-switcher-hold";
    "Alt+Shift+Tab" = "window-switcher-hold reverse";

    "Ctrl+Shift+1" = "spawn dms screenshot";
    "Ctrl+Shift+2" = "spawn dms screenshot full";
    "Ctrl+Shift+3" = "spawn dms screenshot window";
  };
}
