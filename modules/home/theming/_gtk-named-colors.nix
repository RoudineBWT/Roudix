# Roudix palette as GTK / libadwaita named colours (user gtk.css).
# Shared by the Cinnamon and GNOME modules.
{ lib, p }:

lib.concatStrings (lib.mapAttrsToList (n: v: "@define-color ${n} ${v};\n") {
    accent_color           = p.primary;
    accent_bg_color        = p.primary;
    accent_fg_color        = p.onPrimary;
    destructive_color      = p.error;
    destructive_bg_color   = p.error;
    destructive_fg_color   = p.onError;
    window_bg_color        = p.surface;
    window_fg_color        = p.onSurface;
    view_bg_color          = p.surface;
    view_fg_color          = p.onSurface;
    headerbar_bg_color     = p.surfaceVariant;
    headerbar_fg_color     = p.onSurface;
    headerbar_border_color = p.outline;
    card_bg_color          = p.surfaceVariant;
    card_fg_color          = p.onSurface;
    sidebar_bg_color       = p.surfaceVariant;
    sidebar_fg_color       = p.onSurface;
    popover_bg_color       = p.surfaceVariant;
    popover_fg_color       = p.onSurface;
    dialog_bg_color        = p.surfaceVariant;
    dialog_fg_color        = p.onSurface;
  })
