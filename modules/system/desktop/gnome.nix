{ config, lib, pkgs, inputs, roudixBranding, roudix-cursor, ... }:
let
  isGnome = config.roudix.desktop.type == "gnome";
  cfg = config.roudix.gnome;

  # ── GTK3 theme in the Roudix palette (on by default) ─────────────────────────
  # adw-gtk3-dark uses named colours: the last definition wins, so the Roudix
  # ones are appended to a copy of the theme (same method as xfce.nix).
  roudixColors = pkgs.writeText "roudix-colors.css" (import ../../home/theming/_gtk-named-colors.nix {
    inherit lib;
    p = {
      primary = palette.mPrimary;
      onPrimary = palette.mOnPrimary;
      error = palette.mError;
      onError = palette.mOnError;
      surface = palette.mSurface;
      onSurface = palette.mOnSurface;
      surfaceVariant = palette.mSurfaceVariant;
      outline = palette.mOutline;
    };
  });
  palette = (builtins.fromJSON (builtins.readFile ../../../assets/palette/Roudix.json)).dark;
  roudixGtkTheme = pkgs.runCommand "roudix-gnome-gtk-theme" { } ''
    theme=$out/share/themes/Roudix-Gnome
    mkdir -p $theme
    cp -rL ${pkgs.adw-gtk3}/share/themes/adw-gtk3-dark/. $theme/
    chmod -R u+w $theme
    for css in $theme/gtk-3.0/gtk.css $theme/gtk-3.0/gtk-dark.css; do
      if [ -f "$css" ]; then cat ${roudixColors} >> "$css"; fi
    done
    test -f $theme/gtk-3.0/gtk.css
  '';

  # ── Default enabled UUIDs ──────────────────────────────────────────────
  defaultEnabledUUIDs = [
    "appindicatorsupport@rgcjonas.gmail.com"
    # "arcmenu@arcmenu.com" — disabled by default: the Activities button of
    # Dash to Panel is used instead. The package is still installed
    # (_extensions.nix) and its defaults are kept below, so it can be turned
    # back on from Extension Manager.
    "caffeine@patapon.info"
    "dash-to-dock@micxgx.gmail.com"
    "dash-to-panel@jderose9.github.com"
    "gsconnect@andyholmes.github.io"
    "quick-settings-audio-panel@rayzeq.github.io"
    "rounded-window-corners@fxgn"
    "user-theme@gnome-shell-extensions.gcampax.github.com"
    "Vitals@CoreCoding.com"
  ];

  # Active UUIDs = defaults - disabled + extras
  activeUUIDs =
    (lib.filter (u: !builtins.elem u cfg.disabledExtensions) defaultEnabledUUIDs)
    ++ (map (e: e.extensionUuid or "") cfg.extraExtensions);

  # ── Dock favorites ─────────────────────────────────────────────────────
  # Desktop-file ids per installed browser / terminal. GNOME silently
  # ignores ids that don't exist, so a wrong guess just means "not pinned".
  browserDesktopIds = {
    "brave"                = [ "brave-browser.desktop" ];
    "brave-beta"           = [ "brave-browser-beta.desktop" ];
    "brave-nightly"        = [ "brave-browser-nightly.desktop" ];
    "brave-origin"         = [ "brave-origin.desktop" ];
    "brave-origin-beta"    = [ "brave-origin-beta.desktop" ];
    "brave-origin-nightly" = [ "brave-origin-nightly.desktop" ];
    "helium"               = [ "helium.desktop" "helium-browser.desktop" ];
    "ardia"                = [ "ardia.desktop" ];
    "ardia-nightly"        = [ "ardia.desktop" ];
    "vivaldi"              = [ "vivaldi-stable.desktop" ];
    "vivaldi-snapshot"     = [ "vivaldi-snapshot.desktop" ];
    "chromium"             = [ "chromium-browser.desktop" ];
    "ungoogled-chromium"   = [ "chromium-browser.desktop" ];
    "firefox"              = [ "firefox.desktop" ];
    "librewolf"            = [ "librewolf.desktop" ];
    "google-chrome"        = [ "google-chrome.desktop" ];
    "microsoft-edge"       = [ "microsoft-edge.desktop" ];
  };
  zenDesktopIds =
    if config.roudix.zen.variant == "beta"
    then [ "zen-beta.desktop" "zen.desktop" ]
    else [ "zen-twilight.desktop" "zen.desktop" ];
  terminalDesktopIds = {
    ghostty   = [ "com.mitchellh.ghostty.desktop" ];
    kitty     = [ "kitty.desktop" ];
    alacritty = [ "Alacritty.desktop" ];
    foot      = [ "foot.desktop" ];
    wezterm   = [ "org.wezfurlong.wezterm.desktop" ];
    ptyxis    = [ "org.gnome.Ptyxis.desktop" ];
    konsole   = [ "org.kde.konsole.desktop" ];
    velocitty = [ "org.x.velocitty.desktop" ];
  };

  # Same layout as vanilla GNOME / Fedora Workstation (gnome-shell
  # data/default-apps/dash.txt: browser, Calendar, Files, Software, Text
  # Editor, Calculator — Fedora only swaps Epiphany for Firefox). Differences:
  # the browser(s) are the ones selected in Roudix, GNOME Software (excluded
  # on Roudix) becomes Roudix Store, and the user's terminal is added.
  favoriteApps =
    lib.concatMap (b: browserDesktopIds.${b} or [ ]) config.roudix.browsers
    ++ lib.optionals config.roudix.zen.enable zenDesktopIds
    ++ [
      "org.gnome.Calendar.desktop"
      "org.gnome.Nautilus.desktop"
      "io.roudix.store.desktop"
      "org.gnome.TextEditor.desktop"
      "org.gnome.Calculator.desktop"
    ]
    ++ terminalDesktopIds.${config.roudix.terminal} or [ ];

  # ── Default UI font: RoudixSans ───────────────────────────────────────
  # Installed on every desktop by pkgs/roudix-mono-font (fonts.packages in
  # modules/system/nix/common.nix). Shipped as a DEFAULT only, like the
  # wallpaper and icons: a font picked in the desktop's settings wins and a
  # rebuild never puts this one back. Same family name in gnome.nix,
  # cinnamon.nix, kde.nix and cosmic.nix (kept in sync by hand).
  uiFont = "RoudixSans Nerd Font Propo";

  # ── Dash to Panel: one layout for every screen ────────────────────────
  # Dash to Panel stores element positions per monitor, looked up as
  # settings[<vendor-serial id>] || settings[<monitor index>] || fallback
  # (src/panelSettings.js, getMonitorSetting). There is no wildcard key, so the
  # same layout is written under the indexes 0..7: any monitor without an entry
  # of its own (any EDID, VM or not) lands on its index entry and gets this
  # layout. The Activities button is visible; Show Apps and the taskbar stay
  # hidden (Dash to Dock + the overview already cover them).
  d2pElements = [
    { element = "showAppsButton";   visible = false; position = "stackedTL"; }
    { element = "activitiesButton"; visible = true;  position = "stackedTL"; }
    { element = "leftBox";          visible = true;  position = "stackedTL"; }
    { element = "taskbar";          visible = false; position = "stackedTL"; }
    { element = "centerBox";        visible = true;  position = "centerMonitor"; }
    { element = "dateMenu";         visible = true;  position = "centerMonitor"; }
    { element = "rightBox";         visible = true;  position = "stackedBR"; }
    { element = "systemMenu";       visible = true;  position = "stackedBR"; }
    { element = "desktopButton";    visible = true;  position = "stackedBR"; }
  ];
  d2pMonitorIndexes = map toString (lib.range 0 7);
  d2pElementPositions =
    builtins.toJSON (lib.genAttrs d2pMonitorIndexes (_: d2pElements));

  # ── Category folders of the app grid ──────────────────────────────────
  # Filled from the Categories= of each .desktop file. GNOME puts an app in
  # EVERY folder that matches, hence the `excluded` lists to avoid doubles.
  # Names are translated through a .directory file (categoryFolderNames).
  categoryFolders = {
    Gaming = {
      fr = "Gaming";
      categories = [ "Game" ];
      # Gaming tools that don't declare the "Game" category
      apps = [
        "com.vysp3r.ProtonPlus.desktop"
        "net.davidotek.pupgui2.desktop"
        "winetricks.desktop"
      ];
    };
    Internet = {
      fr = "Internet";
      categories = [ "Network" ];
      excluded = [
        "steam.desktop"                  # → Gaming
        "org.gnome.Connections.desktop"  # → Utilities
        "nm-connection-editor.desktop"   # → System
      ];
    };
    Multimedia = {
      fr = "Multimédia";
      categories = [ "AudioVideo" ];
      excluded = [ "org.gnome.Decibels.desktop" "org.gnome.Showtime.desktop" ]; # → Utilities
    };
    Graphics = {
      fr = "Graphisme";
      categories = [ "Graphics" ];
      excluded = [
        "org.gnome.Loupe.desktop"   # → Utilities
        "org.gnome.Papers.desktop"  # → Utilities
        "draw.desktop"              # LibreOffice Draw → Office
      ];
    };
    Office = {
      fr = "Bureautique";
      categories = [ "Office" ];
      excluded = [ "org.gnome.Papers.desktop" ]; # → Utilities
    };
    Development = {
      fr = "Développement";
      categories = [ "Development" ];
    };
  };

  categoryFolderNames = lib.mapAttrsToList (id: f:
    pkgs.writeTextDir "share/desktop-directories/roudix-${lib.toLower id}.directory" ''
      [Desktop Entry]
      Type=Directory
      Name=${id}
      Name[fr]=${f.fr}
    ''
  ) categoryFolders;

  categoryFolderSettings = lib.mapAttrs' (id: f:
    lib.nameValuePair "org/gnome/desktop/app-folders/folders/${id}" ({
      name = "roudix-${lib.toLower id}.directory";
      translate = true;
      inherit (f) categories;
    }
    // lib.optionalAttrs (f ? apps) { inherit (f) apps; }
    // lib.optionalAttrs (f ? excluded) { excluded-apps = f.excluded; })
  ) categoryFolders;

  # ── Roudix look & feel, as dconf DEFAULTS ─────────────────────────────
  # Written to the *system* dconf database (/etc/dconf/db/user.d), NOT to
  # the user's own database. dconf reads the user db first and falls back
  # to the system db only for keys the user never touched, so:
  #   - first login: the user gets exactly this look,
  #   - user changes a setting (Settings, Tweaks, extension prefs...): it
  #     goes to their own db and wins forever — a rebuild never touches it,
  #   - we change a default in a later Roudix update: only users who never
  #     changed that key pick it up.
  # (home-manager's `dconf.settings` is the opposite: it re-runs
  # `dconf load` on every switch and overwrites the user's choices.)
  gnomeDefaults = {
    "org/gnome/shell" = {
      always-show-log-out = true;
      enabled-extensions = activeUUIDs;
      # Pinned apps (Dash to Dock / Dash to Panel / overview), see
      # favoriteApps above. A default like the rest: once the user
      # pins/unpins anything, their own list wins.
      favorite-apps = favoriteApps;
    };

    "org/gnome/desktop/background" = {
      picture-uri      = "file:///run/current-system/sw/share/backgrounds/roudix/roudix-vitrail.png";
      picture-uri-dark = "file:///run/current-system/sw/share/backgrounds/roudix/roudix-vitrail.png";
      picture-options  = "zoom";
    };
    "org/gnome/desktop/screensaver" = {
      picture-uri = "file:///run/current-system/sw/share/backgrounds/roudix/roudix-vitrail.png";
    };
    "org/gnome/desktop/interface" = {
      color-scheme = "prefer-dark";
      icon-theme   = config.roudix.iconThemeName;   # Papirus-Roudix by default (icon-theme.nix)
      gtk-theme    = if cfg.roudixTheme then "Roudix-Gnome" else "adw-gtk3-dark";
      cursor-theme = roudix-cursor.themeName;
      cursor-size  = lib.gvariant.mkInt32 (24);
      gtk-enable-primary-paste = true;
      font-name          = "${uiFont} 11";
      document-font-name = "${uiFont} 11";
    };
    "org/gnome/desktop/wm/preferences" = {
      titlebar-font = "${uiFont} Bold 11";
    };

    # ── App-grid folders ──────────────────────────────────────────────────
    # GNOME Shell only creates its stock folders (System, Utilities — plus
    # YaST/Pardus, useless here — see DEFAULT_FOLDERS in js/ui/appDisplay.js)
    # when folder-children is EMPTY. Since we set folder-children for our own "Roudix" folder, the
    # stock ones have to be declared here too, copied from the shell:
    # same names, same categories, same default app lists
    # (gnome-shell data/default-apps/{system,utilities}-folder.txt).
    # Roudix apps (Store, Customizer, Kernel Switcher, Scheduler, Welcome)
    # carry Categories=...;X-Roudix; in their .desktop and are collected by
    # that category.
    "org/gnome/desktop/app-folders" = {
      folder-children =
        [ "Gaming" "Internet" "Multimedia" "Graphics" "Office" "Development" ]
        ++ [ "System" "Utilities" "Roudix" ];
    };
    "org/gnome/desktop/app-folders/folders/System" = {
      name = "X-GNOME-Shell-System.directory";
      translate = true;
      apps = [
        "nm-connection-editor.desktop"
        "org.gnome.DejaDup.desktop"
        "org.gnome.baobab.desktop"
        "org.gnome.DiskUtility.desktop"
        "org.gnome.Logs.desktop"
        "org.freedesktop.MalcontentControl.desktop"
        "org.freedesktop.GnomeAbrt.desktop"
        "org.gnome.Sysprof.desktop"
        "org.gnome.SystemMonitor.desktop"
        "org.gnome.tweaks.desktop"
      ];
    };
    "org/gnome/desktop/app-folders/folders/Utilities" = {
      name = "X-GNOME-Shell-Utilities.directory";
      translate = true;
      apps = [
        "org.gnome.Decibels.desktop"
        "org.gnome.Connections.desktop"
        "org.gnome.Papers.desktop"
        "org.gnome.FileRoller.desktop"
        "org.gnome.font-viewer.desktop"
        "org.gnome.Loupe.desktop"
        "org.gnome.seahorse.Application.desktop"
        "org.gnome.Seahorse.desktop"
        "org.gnome.Showtime.desktop"
      ];
    };
    "org/gnome/desktop/app-folders/folders/Roudix" = {
      name = "Roudix";
      translate = false;
      categories = [ "X-Roudix" ];
    };
    # The category folders are merged in below (categoryFolderSettings).

    # ── Shell theme (User Themes) ─────────────────────────────────────────
    # Roudix-Dark / Roudix-Light ship in roudix-branding (share/themes), generated
    # from assets/palette/Roudix.json. Switch to Roudix-Light in Tweaks > Appearance.
    "org/gnome/shell/extensions/user-theme" = {
      name = "Roudix-Dark";
    };

    # ── ArcMenu ───────────────────────────────────────────────────────────
    # Not enabled by default (see defaultEnabledUUIDs). These defaults only
    # apply if the user turns the extension on.
    "org/gnome/shell/extensions/arcmenu" = {
      custom-menu-button-icon = "/run/current-system/sw/share/icons/hicolor/scalable/apps/roudix-logo.svg";
      custom-menu-button-text = "Roudix";
      dash-to-panel-standalone = false;
      menu-button-appearance = "Icon_Text";
      menu-button-icon = "roudix-logo";
      menu-button-text = "Roudix";
      menu-layout = "gnome-overview";
      multi-monitor = true;
      search-entry-border-radius = lib.gvariant.mkTuple [ true (lib.gvariant.mkInt32 25) ];
      show-activities-button = false;
    };

    # ── Blur My Shell ─────────────────────────────────────────────────────
    "org/gnome/shell/extensions/blur-my-shell" = {
      settings-version = lib.gvariant.mkInt32 (2);
    };
    "org/gnome/shell/extensions/blur-my-shell/appfolder" = {
      brightness = 0.6;
      sigma = lib.gvariant.mkInt32 (30);
    };
    "org/gnome/shell/extensions/blur-my-shell/dash-to-dock" = {
      blur = true;
      brightness = 0.6;
      sigma = lib.gvariant.mkInt32 (30);
      static-blur = true;
      style-dash-to-dock = lib.gvariant.mkInt32 (0);
    };
    "org/gnome/shell/extensions/blur-my-shell/panel" = {
      brightness = 0.6;
      sigma = lib.gvariant.mkInt32 (30);
    };
    "org/gnome/shell/extensions/blur-my-shell/window-list" = {
      brightness = 0.6;
      sigma = lib.gvariant.mkInt32 (30);
    };

    # ── Caffeine ──────────────────────────────────────────────────────────
    "org/gnome/shell/extensions/caffeine" = {
      cli-toggle = false;
      indicator-position-max = lib.gvariant.mkInt32 (1);
    };

    # ── Dash to Dock ──────────────────────────────────────────────────────
    "org/gnome/shell/extensions/dash-to-dock" = {
      background-opacity = 0.8;
      dash-max-icon-size = lib.gvariant.mkInt32 (48);
      dock-position = "BOTTOM";
      height-fraction = 0.9;
      preferred-monitor = lib.gvariant.mkInt32 (-2);
      scroll-to-focused-application = true;
      show-mounts = false;
      show-trash = false;
    };

    # ── Dash to Panel ─────────────────────────────────────────────────────
    "org/gnome/shell/extensions/dash-to-panel" = {
      appicon-margin = lib.gvariant.mkInt32 (4);
      dot-position = "BOTTOM";
      hotkeys-overlay-combo = "TEMPORARILY";
      # Panel size / position / anchor: the schema's own fallbacks are used
      # (panel-size, panel-position — marked "deprecated" but still read by
      # v74 when panel-sizes / panel-positions have no entry for a monitor),
      # so they apply to EVERY screen. panel-anchors defaults to MIDDLE.
      # Per-monitor values only appear once the user edits a screen in the
      # extension's preferences.
      panel-size = lib.gvariant.mkInt32 32;
      panel-position = "TOP";
      # Element order/visibility: see d2pElements above (Activities visible).
      panel-element-positions-monitors-sync = true;
      panel-element-positions = d2pElementPositions;
      stockgs-keep-dash = true;
      window-preview-title-position = "TOP";
    };

    # ── Quick Settings Audio Panel ────────────────────────────────────────
    "org/gnome/shell/extensions/quick-settings-audio-panel" = {
      version = lib.gvariant.mkInt32 (2);
    };

    # ── Rounded Window Corners Reborn ─────────────────────────────────────
    "org/gnome/shell/extensions/rounded-window-corners-reborn" = {
      settings-version = lib.gvariant.mkUint32 7;
    };
  } // categoryFolderSettings;
in
{
  # ── User-facing options ────────────────────────────────────────────────
  options.roudix.gnome = {
    roudixTheme = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Roudix palette for GTK and libadwaita apps on GNOME.";
    };
    extraExtensions = lib.mkOption {
      type    = lib.types.listOf lib.types.package;
      default = [];
      description = "Additional GNOME extensions to install and enable.";
    };
    disabledExtensions = lib.mkOption {
      type    = lib.types.listOf lib.types.str;
      default = [];
      description = "UUIDs of default extensions to disable.";
    };
  };

  config = lib.mkIf isGnome {
    # ── Greeter & keyring ──────────────────────────────────────────────
    services.displayManager.gdm.enable = true;
    services.gnome.gnome-keyring.enable = true;
    security.pam.services.gdm.enableGnomeKeyring = true;
    services.desktopManager.gnome.enable = true;

    # See `gnomeDefaults` above: Roudix look & feel + "Log Out" always
    # visible (GNOME hides it on single-user/single-session installs; Ubuntu
    # has forced it on since 2017). All of it is a default, not a lock —
    # the user can change any of it and a rebuild will never revert it.
    programs.dconf.enable = true;
    environment.pathsToLink = [ "/share/themes" "/share/desktop-directories" ];
    programs.dconf.profiles.user.databases = [
      { settings = gnomeDefaults; }
    ];

    xdg.portal = {
      enable = true;
      extraPortals = with pkgs; [
        xdg-desktop-portal-gnome
        xdg-desktop-portal-gtk
      ];
      config.common.default = "gnome";
    };

    programs.nautilus-open-any-terminal = {
      enable = true;
      terminal = "ghostty";
    };

    environment.systemPackages = with pkgs; [
      (lib.hiPrio roudixBranding)
      gnome-tweaks
      gnome-extension-manager
      gtk3
      gsettings-desktop-schemas
      adw-gtk3
      capitaine-cursors
      roudix-cursor
    ] ++ categoryFolderNames ++ cfg.extraExtensions
      ++ lib.optional cfg.roudixTheme roudixGtkTheme;

    environment.gnome.excludePackages = with pkgs; [
      tali
       iagno
       hitori
       atomix
       yelp
       geary
       xterm
       totem

       epiphany
       packagekit

       gnome-tour
       gnome-software
       gnome-contacts
       gnome-user-docs
       gnome-packagekit
       gnome-font-viewer
       gnome-music

    ];
  };
}
