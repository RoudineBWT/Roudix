{ config, lib, pkgs, roudixBranding, roudix-cursor, ... }:
let
  isCinnamon = config.roudix.desktop.type == "cinnamon";

  # Default Roudix wallpaper (installed by pkgs/roudix-branding, linked into
  # /run/current-system/sw/share/backgrounds through desktop-integration.nix).
  defaultWallpaperPath = "/run/current-system/sw/share/backgrounds/roudix/roudix-amber-repose.png";
  wallpaper   = "file://${defaultWallpaperPath}";

  # ── LightDM (slick-greeter) wallpaper ─────────────────────────────────
  # slick-greeter has no settings app, it only reads `background=` from its
  # config. That config lives in the Nix store, so the path it points to is
  # a mutable file instead: by default a symlink to the Amber Repose wallpaper,
  # replaced by `roudix-lightdm-wallpaper <image>` — no rebuild needed.
  lightdmBgDir = "/var/lib/roudix/lightdm";
  lightdmBg    = "${lightdmBgDir}/background.png";

  roudixLightdmWallpaper = pkgs.writeShellApplication {
    name = "roudix-lightdm-wallpaper";
    runtimeInputs = with pkgs; [ coreutils file imagemagick ];
    text = ''
      usage() {
        cat <<'EOF'
      Usage: roudix-lightdm-wallpaper <image>   set the LightDM login wallpaper
             roudix-lightdm-wallpaper --reset   restore the Roudix Amber Repose default
      EOF
      }

      if [ $# -ne 1 ]; then usage >&2; exit 2; fi
      case "$1" in -h|--help) usage; exit 0 ;; esac

      # Writing to /var/lib needs root; keep the cwd so relative paths work.
      if [ "$(id -u)" -ne 0 ]; then
        exec /run/wrappers/bin/sudo "$0" "$@"
      fi

      dest="${lightdmBg}"

      if [ "$1" = "--reset" ]; then
        ln -sfn "${defaultWallpaperPath}" "$dest"
        echo "LightDM wallpaper reset to Roudix Amber Repose."
        exit 0
      fi

      src="$1"
      if [ ! -f "$src" ] || [ ! -r "$src" ]; then
        echo "roudix-lightdm-wallpaper: cannot read '$src'" >&2
        exit 1
      fi
      case "$(file --brief --mime-type -- "$src")" in
        image/*) ;;
        *) echo "roudix-lightdm-wallpaper: '$src' is not an image" >&2; exit 1 ;;
      esac

      mkdir -p "$(dirname "$dest")"
      tmp="$(mktemp "$(dirname "$dest")/.background.XXXXXX")"
      trap 'rm -f "$tmp"' EXIT
      # Same normalisation as roudix-branding (8-bit RGB, no alpha, no
      # metadata): avoids the gdk-pixbuf/libpng crashes on odd PNGs. Written
      # to a temp file then moved, so the default symlink is replaced instead
      # of being followed into the read-only store.
      magick "''${src}[0]" -strip -depth 8 "PNG24:$tmp"
      chmod 0644 "$tmp"
      mv -f "$tmp" "$dest"
      trap - EXIT
      echo "LightDM wallpaper updated (visible at the next login screen)."
    '';
  };

  # Same browser -> .desktop id table as gnome.nix (kept in sync by hand;
  # an unknown id is silently ignored by Cinnamon's menu, so a wrong guess
  # only means "not pinned").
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
    "chromium"             = [ "chromium-browser.desktop" ];
    "ungoogled-chromium"   = [ "chromium-browser.desktop" ];
    "firefox"              = [ "firefox.desktop" ];
    "librewolf"            = [ "librewolf.desktop" ];
    "google-chrome"        = [ "google-chrome.desktop" ];
    "microsoft-edge"       = [ "microsoft-edge.desktop" ];
  };

  favoriteApps =
    lib.concatMap (b: browserDesktopIds.${b} or [ ]) config.roudix.browsers
    ++ [
      "nemo.desktop"
      "io.roudix.store.desktop"
      "cinnamon-settings.desktop"
    ];

  # Panel (grouped-window-list) pinned apps: the default browser (first of
  # roudix.browsers), Nemo, Roudix Store and Cinnamon Settings.
  pinnedApps =
    lib.optionals (config.roudix.browsers != [ ])
      (browserDesktopIds.${lib.head config.roudix.browsers} or [ ])
    ++ [
      "nemo.desktop"
      "io.roudix.store.desktop"
      "cinnamon-settings.desktop"
    ];

  # ── Default UI font: RoudixSans ───────────────────────────────────────
  # Installed on every desktop by pkgs/roudix-mono-font (fonts.packages in
  # modules/system/nix/common.nix). Shipped as a DEFAULT only, like the
  # wallpaper and icons: a font picked in the desktop's settings wins and a
  # rebuild never puts this one back. Same family name in gnome.nix,
  # cinnamon.nix, kde.nix and cosmic.nix (kept in sync by hand).
  uiFont = "RoudixSans Nerd Font Propo";

  # ── Roudix look & feel, as dconf DEFAULTS ─────────────────────────────
  # Same mechanism as gnome.nix: written to the *system* dconf database, so
  # it only applies to keys the user never touched. A rebuild never reverts
  # a choice made in Cinnamon Settings.
  cinnamonDefaults = {
    "org/cinnamon" = {
      # Favorites of the Cinnamon menu (the browser(s) chosen in Roudix, Nemo,
      # Roudix Store, Settings). The panel's window-list pinning and the menu
      # icon are NOT dconf keys but per-applet defaults, see modules/home/desktop/cinnamon.
      favorite-apps = favoriteApps;
      # Logo of the "System Info" page in Cinnamon Settings (absolute path:
      # the page scales it to 100px).
      system-icon = "/run/current-system/sw/share/icons/hicolor/256x256/apps/roudix-logo.png";
    };
    "org/gnome/libgnomekbd/keyboard" = {
      layouts = [
        (if kbVariant == "" then kbLayout else "${kbLayout}\t${kbVariant}")
      ];
    } // lib.optionalAttrs (kbOptions != [ ]) {
      options = map (o: "${lib.head (lib.splitString ":" o)}\t${o}") kbOptions;
    };
    "org/cinnamon/desktop/background" = {
      picture-uri     = wallpaper;
      picture-options = "zoom";
    };
    "org/cinnamon/desktop/interface" = {
      gtk-theme    = "Mint-Y-Dark-Aqua";
      icon-theme   = config.roudix.iconThemeName;   # Papirus-Roudix by default (icon-theme.nix)
      cursor-theme = roudix-cursor.themeName;
      cursor-size  = lib.gvariant.mkInt32 24;
      font-name    = "${uiFont} 10";
    };
    # Fonts, continued: window titles and the desktop icon labels. The
    # interface font above is mirrored in org/gnome/desktop/interface below
    # (like gtk-theme / color-scheme) for the GTK4 apps.
    "org/cinnamon/desktop/wm/preferences".titlebar-font = "${uiFont} Bold 10";
    "org/nemo/desktop".font = "${uiFont} 10";
    # Settings > General > "Disable compositing for full-screen windows"
    # (X11 session): on by default, for games/video at full speed.
    "org/cinnamon/muffin".unredirect-fullscreen-windows = true;
    "org/cinnamon/theme".name = "Mint-Y-Dark-Aqua";
    "org/cinnamon/desktop/wm/preferences".theme = "Mint-Y-Dark-Aqua";
    # libadwaita / GTK4 apps follow the color-scheme, which they get from the
    # settings portal. On Cinnamon that portal is xdg-desktop-portal-xapp,
    # which reads its own key (org.x.apps.portal) — not the GNOME one — so
    # both are set: otherwise GTK4 apps stay light with a dark theme.
    "org/gnome/desktop/interface" = {
      color-scheme = "prefer-dark";
      gtk-theme    = "Mint-Y-Dark-Aqua";
      font-name    = "${uiFont} 10";
    };
    "org/x/apps/portal".color-scheme = "prefer-dark";
    # Terminal chosen in Roudix (gnome-terminal is excluded below).
    "org/cinnamon/desktop/default-applications/terminal" = {
      exec     = config.roudix.terminal;
      exec-arg = "-e";
    };
  };

  # ── Keyboard layout as seen by Cinnamon ───────────────────────────────
  # services.xserver.xkb only sets the X11 keymap at startup (LightDM and
  # the first session). Once running, cinnamon-settings-daemon applies the
  # layouts from dconf (libgnomekbd) and overrides it, so the Roudix layout
  # must be mirrored there. Entries are "layout<TAB>variant"; options are
  # "group<TAB>option".
  kbLayout  = config.roudix.keyboardLayout;
  kbVariant = config.roudix.keyboardVariant;
  kbOptions = lib.filter (o: o != "")
    (lib.splitString "," config.roudix.keyboardOptions);

  # Same "Roudix" application-menu category as kde.nix: Roudix apps carry
  # Categories=...;X-Roudix; and this merged menu groups them in one folder.
  roudixMenu = {
    text = ''
      <!DOCTYPE Menu PUBLIC "-//freedesktop//DTD Menu 1.0//EN"
        "http://www.freedesktop.org/standards/menu-spec/menu-1.0.dtd">
      <Menu>
        <Name>Applications</Name>
        <Menu>
          <Name>System</Name>
          <Exclude><Category>X-Roudix</Category></Exclude>
        </Menu>
        <Menu>
          <Name>Settingsmenu</Name>
          <Exclude><Category>X-Roudix</Category></Exclude>
        </Menu>
        <Menu>
          <Name>Roudix</Name>
          <Directory>roudix.directory</Directory>
          <Include><Category>X-Roudix</Category></Include>
        </Menu>
      </Menu>
    '';
  };
in
{
  options.roudix.desktop.cinnamon.pinnedApps = lib.mkOption {
    type = lib.types.listOf lib.types.str;
    default = pinnedApps;
    description = ''
      .desktop ids pinned in the Cinnamon panel window list at first login
      (default browser, Nemo, Roudix Store, Settings). Applied once per user, never
      re-applied afterwards. Override in local.nix.
    '';
  };

  config = lib.mkIf isCinnamon {
    # ── X11 session + LightDM ────────────────────────────────────────────────
    # Cinnamon is an X11 desktop (its Wayland session is still experimental).
    # That is the point of choosing it on older hardware: GNOME 49 is
    # Wayland-only. The nixpkgs module only configures the slick greeter, it
    # does not turn LightDM on.

    services.xserver.enable = true;
    services.xserver.displayManager.lightdm.enable = true;
    # Mutable file (default: Amber Repose) — change it with roudix-lightdm-wallpaper.
    services.xserver.displayManager.lightdm.background = lightdmBg;
    systemd.tmpfiles.rules = [
      "d /var/lib/roudix 0755 root root -"
      "d ${lightdmBgDir} 0755 root root -"
      # `L` (not `L+`): created once, never replaces a wallpaper the user set.
      "L ${lightdmBg} - - - - ${defaultWallpaperPath}"
    ];
    services.displayManager.defaultSession = "cinnamon";
    services.xserver.desktopManager.cinnamon.enable = true;

    # X11 keyboard layout (greeter + initial session). Cinnamon itself then
    # reads its layouts from dconf: mirrored in cinnamonDefaults above.
    # Other DEs get theirs through their own compositor/greeter settings,
    # see keyboard.nix.
    services.xserver.xkb = {
      layout  = config.roudix.keyboardLayout;
      variant = config.roudix.keyboardVariant;
      options = config.roudix.keyboardOptions;
    };

    # ── Dark GTK4 ─────────────────────────────────────────────────────────────
    # The settings portal backend that serves color-scheme to libadwaita apps
    # (gtk reads org.gnome.desktop.interface, see the dconf defaults), plus
    # the GTK4 fallback for apps that do not use libadwaita.
    xdg.portal.extraPortals = [ pkgs.xdg-desktop-portal-gtk ];
    environment.etc."xdg/gtk-4.0/settings.ini".text = ''
      [Settings]
      gtk-application-prefer-dark-theme=1
    '';

    # ── Keyring ───────────────────────────────────────────────────────────────
    # The nixpkgs Cinnamon module already enables gnome-keyring; unlock it at
    # the LightDM login.
    security.pam.services.lightdm.enableGnomeKeyring = true;

    # ── Look & feel (dconf defaults) ──────────────────────────────────────────
    programs.dconf.enable = true;
    programs.dconf.profiles.user.databases = [
      { settings = cinnamonDefaults; }
    ];

    # ── Menu: "Roudix" category ──────────────────────────────────────────────
    # Dropped in both merge dirs, as in kde.nix, because the directory name
    # depends on XDG_MENU_PREFIX.
    environment.etc."xdg/menus/applications-merged/roudix.menu"          = roudixMenu;
    environment.etc."xdg/menus/cinnamon-applications-merged/roudix.menu" = roudixMenu;

    # Roudix provides its own terminal; warpinator opens LAN ports nobody
    # asked for on a hands-off family machine.
    # gnome-system-monitor and gnome-calendar are replaced by the new XApps
    # of Linux Mint 27 / Cinnamon 6.8 (Superlight, Clockenstein), added to
    # systemPackages below. Excluding a package the module does not ship is
    # harmless, so a stale entry never breaks the evaluation.
    environment.cinnamon.excludePackages = with pkgs; [
      gnome-terminal
      warpinator
      gnome-system-monitor
      gnome-calendar
    ];

    environment.systemPackages = with pkgs; [
      (writeTextDir "share/desktop-directories/roudix.directory" ''
        [Desktop Entry]
        Type=Directory
        Name=Roudix
        Icon=roudix-logo
      '')
      (lib.hiPrio roudixBranding)
      papirus-icon-theme
      capitaine-cursors
      roudix-cursor
      roudixLightdmWallpaper

      # New XApps of Linux Mint 27 "Adrien" (all in nixpkgs, top-level):
      superlight    # system monitor (replaces gnome-system-monitor)
      unfold        # archive manager (replaces file-roller as the app)
      clockenstein  # calendar: local, Google, CalDAV (replaces gnome-calendar)
      xepub         # ePub reader (xreader stays for PDF and the rest)
      velocitty     # terminal (replaces gnome-terminal, already excluded above;
                    # roudix.terminal stays the default for Ctrl+Alt+T)
    ];
  };
}
