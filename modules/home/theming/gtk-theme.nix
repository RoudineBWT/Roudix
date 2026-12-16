{ lib, pkgs, osConfig, roudix-cursor, roudix-icon-theme, ... }:

let
  desktopType = osConfig.roudix.desktop.type;

  # GNOME (modules/home/desktop/gnome), KDE (modules/home/desktop/kde) and
  # Cinnamon (modules/system/desktop/cinnamon.nix) already apply their own
  # native theming (dconf for GNOME/Cinnamon, plasma-manager for KDE). This module only needs to fill the gap for the "bare" compositors
  # (niri, hyprland, mangowc, umbriel), which otherwise ship no GTK theme
  # at all — see the "not applied automatically" note in
  # theming/papirus-icon.nix / theming/tela-icon.nix.
  #
  # COSMIC is deliberately NOT in the exclusion list below: it themes its own
  # libcosmic apps, but has no GTK theming of its own, so GTK apps get the
  # same adw-gtk3 / dconf / icon / cursor setup as on the bare compositors.
  # No extra GTK CSS is layered on top: adw-gtk3-dark is left as is.
  needsGtkTheme = desktopType != "gnome" && desktopType != "kde" && desktopType != "cinnamon" && desktopType != "xfce";

  # roudix.iconTheme (modules/system/desktop/icon-theme.nix), set via roudix-switcher
  # ("Icon Theme" page, same non-gnome/kde scope) or hosts/roudix/local.nix.
  requestedIcon = osConfig.roudix.iconTheme or "papirus";
   hasNoctalia =
     (osConfig.roudix.desktop.shell or "noctalia") == "noctalia"
     && builtins.elem desktopType [ "niri" "hyprland" "mangowc" "umbriel" ];
   # Roudix-Noctalia without Noctalia falls back to the static Roudix theme.
   iconThemeChoice =
     if lib.toLower requestedIcon != "roudix-noctalia" then requestedIcon
     else if hasNoctalia then "roudix-noctalia"
     else "roudix";
  shellType       = osConfig.roudix.desktop.shell or "noctalia";

  # "tela" on shell = "noctalia" points at the recolored variant that
  # modules/home/theming/tela-icon.nix generates in ~/.icons (package = null: it's
  # not a Nix-store package, just files on disk — first recolor happens on
  # the next Noctalia theme/accent change, not immediately on switch). Any
  # other shell has nothing to generate that variant, so it falls back to
  # plain Tela-dark from nixpkgs.
  #
  # "roudix" / "roudix-light": the native Roudix theme (github:RoudineBWT/roudix-icon-theme).
  # It falls back to Papirus-Dark / Papirus-Light, which the compositor modules
  # (niri, hyprland, mangowc, umbriel) already install.
  iconThemes = {
    roudix       = { name = "Roudix";       package = roudix-icon-theme; };
    roudix-light = { name = "Roudix-Light"; package = roudix-icon-theme; };
    roudix-noctalia = { name = "Roudix-Noctalia"; package = roudix-icon-theme; };
    papirus  = { name = "Papirus-Dark"; package = pkgs.papirus-icon-theme; };
    tela =
      if shellType == "noctalia"
      then { name = "Tela-dark-noctalia"; package = null; }
      else { name = "Tela-dark"; package = pkgs.tela-icon-theme; };
    qogir    = { name = "Qogir-dark";    package = pkgs.qogir-icon-theme; };
    whitesur = { name = "WhiteSur-dark"; package = pkgs.whitesur-icon-theme; };
    colloid  = { name = "Colloid-dark";  package = pkgs.colloid-icon-theme; };
  };

  # Anything not in the curated set above is a name roudix-switcher's scan
  # found already on disk (nixpkgs package added by hand in
  # modules/home/local.nix, or dropped into ~/.icons) — just set the name,
  # no package to install. An unknown/mistyped name can't break a rebuild
  # this way: worst case it silently falls back to hicolor at runtime.
  #
  # COSMIC (like GNOME / KDE / Cinnamon) takes the name resolved on the system
  # side (modules/system/desktop/icon-theme.nix: Papirus-Roudix / Tela-Roudix,
  # provided by a system package, hence package = null).
  chosenIcon =
    if desktopType == "cosmic"
    then { name = osConfig.roudix.iconThemeName; package = null; }
    else iconThemes.${iconThemeChoice} or { name = iconThemeChoice; package = null; };

  # The Roudix themes inherit from Papirus-Dark / Papirus-Light for what they
  # don't draw. That base used to be hardcoded in each compositor module; now
  # it is only installed when a Roudix theme is the one in use. COSMIC gets its
  # theme from the system side (icon-theme.nix).
  extraIconPackages =
    lib.optional
      (desktopType != "cosmic" && lib.hasPrefix "roudix" (lib.toLower iconThemeChoice))
      pkgs.papirus-icon-theme;

  themeName  = "adw-gtk3-dark";
  cursorName = roudix-cursor.themeName;   # Material Cursors, Roudix palette (pkgs/roudix-cursor)
  cursorSize = 24;
in
{
  config = lib.mkIf needsGtkTheme {
    home.packages = lib.unique extraIconPackages;

    # Writes ~/.config/gtk-3.0/settings.ini and gtk-4.0/settings.ini —
    # what most native GTK apps (and some Chromium builds) check directly.
    gtk = {
      enable = true;
      theme = {
        name    = themeName;
        package = pkgs.adw-gtk3;
      };
      iconTheme = {
        name    = chosenIcon.name;
        package = chosenIcon.package;
      };
      cursorTheme = {
        name    = cursorName;
        package = roudix-cursor;
        size    = cursorSize;
      };
    };

    # COSMIC: "Apply current theme to GNOME apps" (on by default, see
    # modules/system/desktop/cosmic.nix) makes cosmic-settings-daemon replace
    # ~/.config/gtk-{3,4}.0/gtk.css with a symlink to the Roudix COSMIC theme.
    # Home Manager must therefore not own gtk-4.0/gtk.css (it writes it as soon
    # as a GTK 4 theme is set, to import the theme from there).
    gtk.gtk4.theme = lib.mkIf (desktopType == "cosmic") null;

    # Not home.pointerCursor: it makes Home Manager own
    # ~/.icons/<name> and ~/.local/share/icons/<name> as store symlinks, which
    # is exactly where theming/cursor.nix puts the live-recoloured
    # revision of the same theme name on Noctalia sessions. So set by hand what
    # it would have set (gtk.cursorTheme above already installs the package).
    home.sessionVariables = {
      XCURSOR_THEME = cursorName;
      XCURSOR_SIZE  = toString cursorSize;
    };

    home.file.".icons/default/index.theme".text = ''
      [Icon Theme]
      Name=Default
      Inherits=${cursorName}
    '';
    xdg.dataFile."icons/default/index.theme".text = ''
      [Icon Theme]
      Name=Default
      Inherits=${cursorName}
    '';

    xresources.properties = {
      "Xcursor.theme" = cursorName;
      "Xcursor.size"  = cursorSize;
    };

    # Chromium-family browsers (Helium, Brave, Chromium itself) read the
    # theme via GSettings/dconf, not settings.ini — this is the piece that
    # was entirely missing outside GNOME. Requires
    # modules/system/desktop/desktop-integration.nix's
    # `programs.dconf.enable` to actually be on.
    dconf.settings."org/gnome/desktop/interface" = {
      color-scheme = "prefer-dark";
      gtk-theme    = themeName;
      icon-theme   = chosenIcon.name;
      cursor-theme = cursorName;
      cursor-size  = cursorSize;
    };

    # Belt-and-suspenders fallback: some Chromium builds (Helium included,
    # depending on how it's built) only ever check $GTK_THEME and ignore
    # GSettings on non-GNOME sessions.
    home.sessionVariables.GTK_THEME = themeName;
  };
}
