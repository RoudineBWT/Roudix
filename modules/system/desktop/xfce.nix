{ config, lib, pkgs, roudixBranding, roudix-cursor, ... }:

# Xfce (X11): the lightweight desktop for old PCs — web browsing, office work.
# Browsers and office suite stay the usual Roudix options (roudix.browsers,
# roudix.office). LightDM is configured in lightdm.nix.
let
  isXfce = config.roudix.desktop.type == "xfce";

  wallpaper = "/run/current-system/sw/share/backgrounds/roudix/roudix-vitrail.png";
  uiFont    = "RoudixSans Nerd Font Propo";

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
  config = lib.mkIf isXfce {
    services.xserver.desktopManager.xfce.enable = true;
    services.xserver.displayManager.lightdm.greeters.slick.enable = true;
    services.displayManager.defaultSession = "xfce";

    services.blueman.enable = lib.mkDefault config.hardware.bluetooth.enable;

    environment.systemPackages = [
      (lib.hiPrio roudixBranding)
      pkgs.greybird
      pkgs.papirus-icon-theme
      roudix-cursor
      setWallpaper

      (channel "xsettings" ''
        <property name="Net" type="empty">
          <property name="ThemeName" type="string" value="Greybird-dark"/>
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
          <property name="theme" type="string" value="Greybird-dark"/>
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
