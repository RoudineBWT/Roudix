{ config, lib, pkgs, roudixBranding, ... }:
let
  isCosmic = config.roudix.desktop.type == "cosmic";

  # Default Roudix wallpaper (installed by pkgs/roudix-branding, linked into
  # /run/current-system/sw/share/backgrounds through desktop-integration.nix).
  wallpaper = "/run/current-system/sw/share/backgrounds/roudix/roudix-vitrail.png";

  # ── Default UI font: RoudixSans ───────────────────────────────────────
  # Installed on every desktop by pkgs/roudix-mono-font (fonts.packages in
  # modules/system/nix/common.nix). Shipped as a DEFAULT only, like the
  # wallpaper and icons: a font picked in the desktop's settings wins and a
  # rebuild never puts this one back. Same family name in gnome.nix,
  # cinnamon.nix, kde.nix and cosmic.nix (kept in sync by hand).
  uiFont = "RoudixSans Nerd Font Propo";

  # ── How Roudix ships its COSMIC defaults without overriding the user ─────
  # cosmic-config (libcosmic) looks a key up in the user's own
  # ~/.config/cosmic/<id>/v<N>/<key> first, and only when that file does not
  # exist falls back to <XDG_DATA_DIRS>/cosmic/<id>/v<N>/<key>. So everything
  # below is a DEFAULT, exactly like the dconf defaults of gnome.nix and
  # cinnamon.nix: first login gets the Roudix layout, the moment the user
  # pins/unpins an app, moves the wallpaper or changes the layout in COSMIC
  # Settings their own file is written and wins, and a rebuild never touches it.
  # The values are RON, the format of the cosmic-config files.
  ron = {
    str  = s: ''"${s}"'';
    list = l: "[" + lib.concatStringsSep ", " l + "]";
  };

  mkDefault = id: key: text:
    pkgs.writeTextDir "share/cosmic/${id}/v1/${key}" text;

  # Same browser -> app id table as gnome.nix / cinnamon.nix, WITHOUT the
  # ".desktop" suffix: that is how cosmic-app-list identifies an application.
  # An id that matches no installed app is silently skipped, so a wrong guess
  # only means "not pinned".
  browserIds = {
    "brave"                = [ "brave-browser" ];
    "brave-beta"           = [ "brave-browser-beta" ];
    "brave-nightly"        = [ "brave-browser-nightly" ];
    "brave-origin"         = [ "brave-origin" ];
    "brave-origin-beta"    = [ "brave-origin-beta" ];
    "brave-origin-nightly" = [ "brave-origin-nightly" ];
    "helium"               = [ "helium" "helium-browser" ];
    "ardia"                = [ "ardia" ];
    "ardia-nightly"        = [ "ardia" ];
    "vivaldi"              = [ "vivaldi-stable" ];
    "vivaldi-snapshot"     = [ "vivaldi-snapshot" ];
    "chromium"             = [ "chromium-browser" ];
    "ungoogled-chromium"   = [ "chromium-browser" ];
    "firefox"              = [ "firefox" ];
    "librewolf"            = [ "librewolf" ];
    "google-chrome"        = [ "google-chrome" ];
    "microsoft-edge"       = [ "microsoft-edge" ];
  };
  zenIds =
    if config.roudix.zen.variant == "beta"
    then [ "zen-beta" "zen" ]
    else [ "zen-twilight" "zen" ];
  terminalIds = {
    ghostty   = [ "com.mitchellh.ghostty" ];
    kitty     = [ "kitty" ];
    alacritty = [ "Alacritty" ];
    foot      = [ "foot" ];
    wezterm   = [ "org.wezfurlong.wezterm" ];
    ptyxis    = [ "org.gnome.Ptyxis" ];
    konsole   = [ "org.kde.konsole" ];
    velocitty = [ "org.x.velocitty" ];
  };

  # Same idea as the GNOME dash and the Plasma task manager: the browser(s)
  # chosen in Roudix, the file manager, Roudix Store (replaces the software
  # center), the user's terminal and the settings. COSMIC ships its own file
  # manager and settings app, so those are the native ones.
  favoriteApps =
    lib.concatMap (b: browserIds.${b} or [ ]) config.roudix.browsers
    ++ lib.optionals config.roudix.zen.enable zenIds
    ++ [ "com.system76.CosmicFiles" ]
    ++ terminalIds.${config.roudix.terminal} or [ ]
    ++ [
      "io.roudix.store"
      "com.system76.CosmicSettings"
    ];

  # ── Roudix apps ─────────────────────────────────────────────────────────
  # They all carry Categories=...;X-Roudix; in their .desktop files (see
  # pkgs/roudix-*/default.nix). The COSMIC app library turns that tag into a
  # "Roudix" folder, like the "Roudix" folders of GNOME and KDE.
  roudixAppIds = [
    "io.roudix.config"
    "io.roudix.hw-sync"
    "io.roudix.kernel-switcher"
    "io.roudix.scheduler"
    "io.roudix.store"
    "io.roudix.switcher"
    "io.roudix.welcome"
  ];

  # The app library lists an app in every folder whose category it matches, so
  # the Roudix apps (System;Settings;...) would also show up in "System" and
  # "Utilities". They are excluded there. The three COSMIC folders are the
  # stock ones of cosmic-applibrary (src/app_group.rs), copied as they are:
  # `groups` replaces the whole default list, so they have to be repeated.
  appFolder = { name, categories, include ? [ ], exclude ? [ ] }:
    ''(name: ${ron.str name}, icon: "folder-symbolic", filter: Categories(categories: ${ron.list (map ron.str categories)}, exclude: ${ron.list (map ron.str exclude)}, include: ${ron.list (map ron.str include)}))'';

  appLibraryGroups = ron.list [
    ''(name: "Roudix", icon: "roudix-logo", filter: Categories(categories: ["X-Roudix"], exclude: [], include: []))''
    (appFolder {
      name = "cosmic-office";
      categories = [ "Office" ];
      include = [ "org.gnome.Totem" "org.gnome.eog" "simple-scan" "thunderbird" ];
    })
    (appFolder {
      name = "cosmic-system";
      categories = [ "System" ];
      include = [ "gnome-language-selector" "im-config" "org.freedesktop.IBus.Setup" "system76-driver" ];
      exclude = [ "com.system76.CosmicStore" "com.system76.CosmicTerm" ] ++ roudixAppIds;
    })
    (appFolder {
      name = "cosmic-utilities";
      categories = [ "Utility" ];
      include = [ "nm-connection-editor" ];
      exclude = [ "com.system76.CosmicEdit" "com.system76.CosmicFiles" ] ++ roudixAppIds;
    })
  ];

  # ── Keyboard layout as seen by cosmic-comp ──────────────────────────────
  # COSMIC reads its layout from its own config (Settings > Keyboard), not
  # from services.xserver.xkb, so roudix.keyboardLayout is mirrored there as a
  # default. Variant "" = base layout.
  kbOptions = config.roudix.keyboardOptions;
  xkbConfig =
    ''(rules: "", model: "pc104", layout: ${ron.str config.roudix.keyboardLayout}, variant: ${ron.str config.roudix.keyboardVariant}, options: ${if kbOptions == "" then "None" else ''Some(${ron.str kbOptions})''}, repeat_delay: 600, repeat_rate: 25)'';

  # ── Roudix colour scheme (COSMIC theme) ─────────────────────────────────
  # assets/cosmic/ holds the Roudix theme as cosmic-config files, generated
  # from assets/palette/Roudix.json by scripts/gen-cosmic-theme (libcosmic's
  # own ThemeBuilder, so the derived colours are exactly what Settings >
  # Appearance would produce). Same mechanism as the rest of this file: they
  # land in share/cosmic/<id>/v2/ as DEFAULTS, so the first login is Roudix
  # orange on warm dark, and picking another accent/theme in COSMIC Settings
  # writes the user's own file, which wins. No Home Manager involved.
  themeDefaults = pkgs.runCommand "roudix-cosmic-theme" { } ''
    mkdir -p $out/share
    cp -r ${../../../assets/cosmic} $out/share/cosmic
    chmod -R u+w $out/share/cosmic
    # Since epoch 1.12 the theme also carries the icon theme and interface font
    # shown in Settings > Appearance: keep them in line with CosmicTk below
    # (the generator only knows COSMIC's stock values).
    for dir in $out/share/cosmic/com.system76.CosmicTheme.*/v2; do
      printf '%s' ${lib.escapeShellArg (ron.str config.roudix.iconThemeName)} > "$dir/icon_theme"
      printf '%s' ${lib.escapeShellArg "(family: ${ron.str uiFont}, weight: Normal, stretch: Normal, style: Normal)"} > "$dir/font"
    done
  '';

  cosmicDefaults = pkgs.symlinkJoin {
    name  = "roudix-cosmic-defaults";
    paths = [
      themeDefaults
      # Settings > Desktop > Appearance > "Icons and toolkit theming":
      # "Apply current theme to GNOME apps" ON by default (cosmic-settings-daemon
      # then exports the COSMIC theme, i.e. the Roudix colours, as GTK 3/4 CSS and
      # Qt palettes) and the Roudix icon theme (modules/system/desktop/icon-theme.nix).
      (mkDefault "com.system76.CosmicTk" "apply_theme_global" "true")
      (mkDefault "com.system76.CosmicTk" "icon_theme" (ron.str config.roudix.iconThemeName))
      # Settings > Desktop > Appearance > Interface font (libcosmic apps: panel,
      # dock, Settings, Files...). Monospace font left to COSMIC's own default.
      (mkDefault "com.system76.CosmicTk" "interface_font"
        ''(family: ${ron.str uiFont}, weight: Normal, stretch: Normal, style: Normal)'')
      (mkDefault "com.system76.CosmicAppList" "favorites" (ron.list (map ron.str favoriteApps)))
      (mkDefault "com.system76.CosmicAppLibrary" "groups" appLibraryGroups)
      (mkDefault "com.system76.CosmicComp" "xkb_config" xkbConfig)
      # Settings > Desktop > Wallpaper only lists ONE folder: the first
      # <dir>/backgrounds found in XDG_DATA_DIRS (cosmic-settings, wallpaper/
      # config.rs). On NixOS that is not guaranteed to be the system one, which
      # left the picker empty. Pin it to the system folder, which holds both the
      # Roudix wallpapers (roudix/, from roudix-branding) and COSMIC's own
      # (cosmic/, from cosmic-wallpapers). Only a DEFAULT: picking another folder
      # in Settings writes the user's own file, which wins.
      (mkDefault "com.system76.CosmicSettings.Wallpaper" "current-folder"
        ''Some(${ron.str "/run/current-system/sw/share/backgrounds"})'')
      # Mouse: no pointer acceleration (flat profile), like niri / umbriel /
      # mangowc. The touchpad has its own key and keeps COSMIC's default.
      (mkDefault "com.system76.CosmicComp" "input_default"
        "(state: Enabled, acceleration: Some((profile: Some(Flat), speed: 0.0)))")
    ]
      # Wallpaper: the same Vitrail as the other desktops, same on all outputs.
      # Since epoch 1.12 cosmic-bg keeps one config per theme mode (.Dark and
      # .Light) and ships its own defaults for them, so the three ids are set.
      # The unsuffixed one is the pre-1.12 config.
      ++ lib.concatMap (id: [
        (mkDefault id "same-on-all" "true")
        (mkDefault id "all"
          ''(output: "all", source: Path(${ron.str wallpaper}), filter_by_theme: false, rotation_frequency: 300, filter_method: Lanczos, scaling_mode: Zoom, sampling_method: Alphanumeric)'')
      ]) [
        "com.system76.CosmicBackground"
        "com.system76.CosmicBackground.Dark"
        "com.system76.CosmicBackground.Light"
      ];
  };
in
{
  config = lib.mkIf isCosmic {
    # ── Session + greeter ─────────────────────────────────────────────────
    # COSMIC is a Wayland desktop (cosmic-comp), with its own greeter.
    services.desktopManager.cosmic.enable = true;
    services.displayManager.cosmic-greeter.enable = true;

    # The greeter shows each user's last wallpaper (Roudix Vitrail by default,
    # see cosmicDefaults) and theme; its built-in fallback image is only used
    # before the very first login. cosmic-greeter-daemon reads each user's
    # COSMIC config to paint it. Without XDG_DATA_DIRS a systemd service only
    # looks in /usr/share, so it would never see the Roudix defaults above.
    systemd.services.cosmic-greeter-daemon.environment.XDG_DATA_DIRS =
      "/run/current-system/sw/share";
    services.displayManager.defaultSession = "cosmic";

    # ── Keyring ───────────────────────────────────────────────────────────
    # cosmic-greeter runs on greetd: same PAM service as the other greetd
    # desktops (niri.nix, umbriel.nix), unlocked at login.
    services.gnome.gnome-keyring.enable = true;
    security.pam.services.greetd.enableGnomeKeyring = true;

    # ── Polkit agent ──────────────────────────────────────────────────────
    # COSMIC's own agent lives in cosmic-osd, which cosmic-session spawns
    # itself (not a systemd unit). It is not running on Roudix, so pkexec /
    # GUI auth prompts (roudix-disk, Roudix Store...) never show a dialog.
    # Same unit as niri.nix: cosmic-session.target BindsTo
    # graphical-session.target, so this starts with the session.
    # If cosmic-osd ever registers as the agent again, drop this block: only
    # one agent can own a session, the second one fails and restarts in a loop.
    systemd.user.services.polkit-agent = {
      description = "GNOME Polkit authentication agent";
      wantedBy = [ "graphical-session.target" ];
      after    = [ "graphical-session.target" ];
      partOf   = [ "graphical-session.target" ];
      serviceConfig = {
        Type       = "simple";
        ExecStart  = "${pkgs.polkit_gnome}/libexec/polkit-gnome-authentication-agent-1";
        Restart    = "on-failure";
        RestartSec = "1s";
      };
    };

    # ── Look & feel defaults (see the top of this file) ───────────────────
    environment.pathsToLink = [ "/share/cosmic" "/share/desktop-directories" ];

    # COSMIC has no GTK font setting: GTK apps (the Roudix apps, browsers...)
    # read org.gnome.desktop.interface. System dconf DEFAULT, like gnome.nix:
    # gtk-theme.nix only writes the theme / icon / cursor keys to the user's
    # db, so it never shadows this one, and anything the user sets wins.
    programs.dconf.profiles.user.databases = [
      { settings."org/gnome/desktop/interface".font-name = "${uiFont} 10"; }
    ];

    # Roudix has its own scheduler stack (SCX, optional ananicy-cpp): two
    # process schedulers fighting over priorities help nobody. The nixpkgs
    # COSMIC module turns system76-scheduler on with mkDefault, so this needs
    # a priority just above it (a second mkDefault would be a conflict); a
    # plain `services.system76-scheduler.enable = true;` in local.nix still
    # wins over both.
    services.system76-scheduler.enable = lib.mkOverride 900 false;

    # The portal stack (cosmic + gtk) comes with the nixpkgs COSMIC module.
    # Roudix Store replaces the COSMIC Store (the Flatpak side lives in Roudix
    # Store's Flatpak tab).
    environment.cosmic.excludePackages = with pkgs; [
      cosmic-store
    ];

    environment.systemPackages = with pkgs; [
      # hiPrio: Roudix's defaults win over any file with the same path
      # shipped by a COSMIC package.
      polkit_gnome
      # COSMIC's own wallpapers (share/backgrounds/cosmic): not part of the
      # nixpkgs COSMIC module's core packages, so without this only Roudix's
      # show up in the picker.
      cosmic-wallpapers
      (lib.hiPrio cosmicDefaults)
      (lib.hiPrio roudixBranding)
      (writeTextDir "share/desktop-directories/roudix.directory" ''
        [Desktop Entry]
        Type=Directory
        Name=Roudix
        Icon=roudix-logo
      '')
      capitaine-cursors
    ];
  };
}
