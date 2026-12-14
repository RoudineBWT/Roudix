{ config, lib, pkgs, roudixBranding, roudix-cursor, ... }:

# Xfce (X11): the lightweight desktop for old PCs — web browsing, office work.
# Browsers and office suite stay the usual Roudix options (roudix.browsers,
# roudix.office). LightDM is configured in lightdm.nix.
let
  isXfce = config.roudix.desktop.type == "xfce";

  wallpaper = "/run/current-system/sw/share/backgrounds/roudix/roudix-vitrail.png";
  uiFont    = "RoudixSans Nerd Font Propo";
  layout    = config.roudix.desktop.xfce.layout;

  # ── GTK theme in the Roudix palette ──────────────────────────────────────
  # adw-gtk3-dark builds its colours from named colours: the last definition
  # wins, so the Roudix ones are appended to a copy of the theme.
  c = (builtins.fromJSON (builtins.readFile ../../../assets/palette/Roudix.json)).dark;
  roudixColors = pkgs.writeText "roudix-colors.css" ''

    /* Roudix palette (assets/palette/Roudix.json) */
    @define-color accent_color ${c.mPrimary};
    @define-color accent_bg_color ${c.mPrimary};
    @define-color accent_fg_color ${c.mOnPrimary};
    @define-color window_bg_color ${c.mSurface};
    @define-color window_fg_color ${c.mOnSurface};
    @define-color view_bg_color ${c.mSurface};
    @define-color view_fg_color ${c.mOnSurface};
    @define-color headerbar_bg_color ${c.mSurfaceVariant};
    @define-color headerbar_fg_color ${c.mOnSurface};
    @define-color popover_bg_color ${c.mSurfaceVariant};
    @define-color popover_fg_color ${c.mOnSurface};
    @define-color dialog_bg_color ${c.mSurfaceVariant};
    @define-color dialog_fg_color ${c.mOnSurface};
    @define-color sidebar_bg_color ${c.mSurfaceVariant};
    @define-color sidebar_fg_color ${c.mOnSurface};
    @define-color card_fg_color ${c.mOnSurface};
  '';
  roudixGtkTheme = pkgs.runCommand "roudix-xfce-gtk-theme" { } ''
    theme=$out/share/themes/Roudix-Xfce
    mkdir -p $theme
    cp -rL ${pkgs.adw-gtk3}/share/themes/adw-gtk3-dark/. $theme/
    chmod -R u+w $theme
    for css in $theme/gtk-3.0/gtk.css $theme/gtk-3.0/gtk-dark.css; do
      if [ -f "$css" ]; then cat ${roudixColors} >> "$css"; fi
    done
    test -f $theme/gtk-3.0/gtk.css
  '';

  # ── Panel layout: copied into the user's config at the FIRST login only ──
  # A seed, not a system default: the file then belongs to the user, and no
  # rebuild (or change of roudix.desktop.xfce.layout) ever touches it again.
  panelLayouts = {
    classic = { panel = ./xfce/panel-classic.xml; docklike = null; };
    roudix =
      let
        files = import ./xfce/panel-roudix.nix {
          browsers = config.roudix.browsers;
          office   = config.roudix.office;
        };
      in {
        panel    = pkgs.writeText "xfce4-panel.xml" files.panel;
        docklike = pkgs.writeText "docklike.rc" files.docklike;
      };
  };
  seed = panelLayouts.${layout};

  # Applies a layout on demand (the only way to change it after the first
  # login). Explicit user action: the previous panel is kept in a .bak file.
  layoutCommand = pkgs.writeShellApplication {
    name = "roudix-xfce-layout";
    runtimeInputs = with pkgs; [ coreutils procps util-linux xfce4-panel ];
    text = ''
      name="''${1:-${layout}}"
      case "$name" in
      ${lib.concatStringsSep "\n" (lib.mapAttrsToList (n: l: ''
        ${n})
          panel=${l.panel}
          docklike=${lib.optionalString (l.docklike != null) "${l.docklike}"}
          ;;'') panelLayouts)}
        *)
          echo "usage: roudix-xfce-layout [${lib.concatStringsSep "|" (builtins.attrNames panelLayouts)}]" >&2
          exit 2
          ;;
      esac
      if [ "$(id -u)" -eq 0 ]; then
        echo "roudix-xfce-layout: run it as your user, without sudo" >&2
        exit 1
      fi

      config="''${XDG_CONFIG_HOME:-$HOME/.config}/xfce4"
      xml="$config/xfconf/xfce-perchannel-xml/xfce4-panel.xml"
      marker="''${XDG_STATE_HOME:-$HOME/.local/state}/roudix/xfce-layout"

      # The panel and xfconfd keep the settings in memory and would write them
      # back over the new file: both are stopped first.
      xfce4-panel --quit >/dev/null 2>&1 || true
      sleep 1
      pkill -u "$(id -u)" -f '/xfconfd' || true
      sleep 1

      if [ -e "$xml" ]; then cp "$xml" "$xml.bak"; fi
      install -Dm644 "$panel" "$xml"
      if [ -n "$docklike" ]; then install -Dm644 "$docklike" "$config/panel/docklike-3.rc"; fi
      mkdir -p "$(dirname "$marker")"
      touch "$marker"

      if [ -n "''${DISPLAY:-}" ]; then setsid -f xfce4-panel >/dev/null 2>&1; fi
      echo "Xfce layout '$name' applied."
    '';
  };

  # System-wide xfconf DEFAULTS: whatever the user changes in Xfce's settings
  # is saved in ~/.config and wins. hiPrio: replaces the files Xfce ships.
  xdgDefault = path: text: lib.hiPrio (pkgs.writeTextDir "etc/xdg/${path}" text);
  channel = name: body: xdgDefault "xfce4/xfconf/xfce-perchannel-xml/${name}.xml" ''
    <?xml version="1.0" encoding="UTF-8"?>
    <channel name="${name}" version="1.0">
    ${body}
    </channel>
  '';

  # xfdesktop stores the wallpaper per monitor name, which is only known in a
  # running session: set once per user at first login, never again.
  setWallpaper = pkgs.writeShellApplication {
    name = "roudix-xfce-wallpaper";
    runtimeInputs = with pkgs; [ coreutils gawk xrandr xfconf ];
    text = ''
      marker="''${XDG_STATE_HOME:-$HOME/.local/state}/roudix/xfce-wallpaper"
      [ -e "$marker" ] && exit 0
      done_any=0
      for monitor in $(xrandr --query | awk '$2 == "connected" { print $1 }'); do
        base="/backdrop/screen0/monitor$monitor/workspace0"
        xfconf-query -c xfce4-desktop -p "$base/last-image" -n -t string -s "${wallpaper}"
        xfconf-query -c xfce4-desktop -p "$base/image-style" -n -t int -s 5
        done_any=1
      done
      if [ "$done_any" = 1 ]; then
        mkdir -p "$(dirname "$marker")"
        touch "$marker"
      fi
    '';
  };
in
{
  options.roudix.desktop.xfce.layout = lib.mkOption {
    type = lib.types.enum (builtins.attrNames panelLayouts);
    default = "classic";
    description = ''
      Xfce panel layout given to a user at their first Xfce login:
        "classic"  the Xfce default (top bar + bottom dock), Roudix logo.
        "roudix"   one bottom panel: Whisker menu, Docklike taskbar in the
                   middle, tray and clock on the right.
      Never re-applied afterwards: changing this option does nothing for a
      user who already logged in. They run `roudix-xfce-layout [name]`
      (without a name: the configured one).
    '';
  };

  config = lib.mkIf isXfce {
    # Runs before the session starts, so before xfconfd reads anything.
    services.xserver.displayManager.sessionCommands = ''
      roudix_marker="''${XDG_STATE_HOME:-$HOME/.local/state}/roudix/xfce-layout"
      roudix_panel="''${XDG_CONFIG_HOME:-$HOME/.config}/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml"
      if [ ! -e "$roudix_marker" ]; then
        if [ ! -e "$roudix_panel" ]; then
          ${pkgs.coreutils}/bin/install -Dm644 ${seed.panel} "$roudix_panel"
          ${lib.optionalString (seed.docklike != null) ''
            ${pkgs.coreutils}/bin/install -Dm644 ${seed.docklike} "''${XDG_CONFIG_HOME:-$HOME/.config}/xfce4/panel/docklike-3.rc"
          ''}
        fi
        ${pkgs.coreutils}/bin/mkdir -p "$(${pkgs.coreutils}/bin/dirname "$roudix_marker")"
        ${pkgs.coreutils}/bin/touch "$roudix_marker"
      fi
    '';

    services.xserver.desktopManager.xfce.enable = true;
    services.xserver.displayManager.lightdm.greeters.slick.enable = true;
    services.displayManager.defaultSession = "xfce";

    # Where Roudix-Xfce (and the xfwm4 themes) are looked up.
    environment.pathsToLink = [ "/share/themes" ];

    # Dark by default for the GTK4 / libadwaita apps (Customizer, Store…):
    # they ignore the GTK theme below and ask the settings portal, which is
    # xdg-desktop-portal-xapp (org.x.apps.portal) on Xfce, else the GNOME key.
    # System dconf DEFAULTS: a user's own choice wins.
    programs.dconf.profiles.user.databases = [
      {
        settings = {
          "org/x/apps/portal".color-scheme = "prefer-dark";
          "org/gnome/desktop/interface" = {
            color-scheme = "prefer-dark";
            gtk-theme    = "Roudix-Xfce";
          };
        };
      }
    ];

    services.blueman.enable = lib.mkDefault config.hardware.bluetooth.enable;

    environment.systemPackages = [
      (lib.hiPrio roudixBranding)
      roudixGtkTheme
      layoutCommand
      # Panel plugins of the two layouts.
      pkgs.xfce4-whiskermenu-plugin
      pkgs.xfce4-docklike-plugin
      pkgs.xfce4-pulseaudio-plugin
      pkgs.xfce4-power-manager
      pkgs.papirus-icon-theme
      roudix-cursor
      setWallpaper

      (channel "xsettings" ''
        <property name="Net" type="empty">
          <property name="ThemeName" type="string" value="Roudix-Xfce"/>
          <property name="IconThemeName" type="string" value="${config.roudix.iconThemeName}"/>
        </property>
        <property name="Gtk" type="empty">
          <property name="CursorThemeName" type="string" value="${roudix-cursor.themeName}"/>
          <property name="CursorThemeSize" type="int" value="24"/>
          <property name="FontName" type="string" value="${uiFont} 10"/>
        </property>
      '')
      # Compositing off: lighter on old GPUs (Window Manager Tweaks turns it on).
      (channel "xfwm4" ''
        <property name="general" type="empty">
          <property name="theme" type="string" value="Default"/>
          <property name="title_font" type="string" value="${uiFont} Bold 10"/>
          <property name="use_compositing" type="bool" value="false"/>
        </property>
      '')
      (xdgDefault "autostart/roudix-xfce-wallpaper.desktop" ''
        [Desktop Entry]
        Type=Application
        Name=Roudix wallpaper
        Exec=roudix-xfce-wallpaper
        OnlyShowIn=XFCE;
        NoDisplay=true
      '')
    ];
  };
}
