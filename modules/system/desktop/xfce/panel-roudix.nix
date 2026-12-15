# The "roudix" Xfce layout: one bottom panel — Whisker menu (Roudix logo),
# Docklike taskbar in the middle, tray / sound / battery / clock on the right.
# Returns the two files seeded into the user's config at first login.
{ browsers, office }:
let
  browserIds = import ../_browser-desktop-ids.nix;
  # .desktop name of the default browser (first of roudix.browsers).
  browser =
    if browsers == [ ] then [ ]
    else
      let ids = browserIds.${builtins.head browsers} or [ ];
      in if ids == [ ] then [ ] else [ (builtins.head ids) ];
  officeApp =
    if office == "libreoffice" then [ "writer.desktop" ]
    else if office == "onlyoffice" then [ "onlyoffice-desktopeditors.desktop" ]
    else [ ];

  apps = browser ++ officeApp ++ [ "thunar.desktop" "io.roudix.store.desktop" ];
  favorites = apps ++ [ "xfce4-terminal.desktop" "xfce-settings-manager.desktop" ];

  strip = id: builtins.replaceStrings [ ".desktop" ] [ "" ] id;
  int = v: ''<value type="int" value="${toString v}"/>'';
  str = v: ''<value type="string" value="${v}"/>'';
  lines = builtins.concatStringsSep "\n        ";
  separator = id: ''
    <property name="plugin-${toString id}" type="string" value="separator">
          <property name="expand" type="bool" value="true"/>
          <property name="style" type="uint" value="0"/>
        </property>'';
in
{
  panel = ''
    <?xml version="1.0" encoding="UTF-8"?>
    <channel name="xfce4-panel" version="1.0">
      <property name="configver" type="int" value="2"/>
      <property name="panels" type="array">
        ${int 1}
        <property name="dark-mode" type="bool" value="true"/>
        <property name="panel-1" type="empty">
          <property name="position" type="string" value="p=8;x=0;y=0"/>
          <property name="position-locked" type="bool" value="true"/>
          <property name="length" type="uint" value="100"/>
          <property name="size" type="uint" value="40"/>
          <property name="icon-size" type="uint" value="22"/>
          <!-- Roudix surface-variant colour (#211A15) -->
          <property name="background-style" type="uint" value="1"/>
          <property name="background-rgba" type="array">
            <value type="double" value="0.129412"/>
            <value type="double" value="0.101961"/>
            <value type="double" value="0.082353"/>
            <value type="double" value="1.000000"/>
          </property>
          <property name="plugin-ids" type="array">
            ${lines (map int [ 1 2 3 4 5 6 7 8 ])}
          </property>
        </property>
      </property>
      <property name="plugins" type="empty">
        <property name="plugin-1" type="string" value="whiskermenu">
          <property name="button-icon" type="string" value="roudix-logo"/>
          <property name="show-button-title" type="bool" value="false"/>
          <property name="menu-width" type="int" value="450"/>
          <property name="menu-height" type="int" value="520"/>
          <property name="favorites" type="array">
            ${lines (map str favorites)}
          </property>
        </property>
        ${separator 2}
        <property name="plugin-3" type="string" value="docklike"/>
        ${separator 4}
        <property name="plugin-5" type="string" value="systray">
          <property name="square-icons" type="bool" value="false"/>
        </property>
        <property name="plugin-6" type="string" value="pulseaudio"/>
        <property name="plugin-7" type="string" value="power-manager-plugin"/>
        <property name="plugin-8" type="string" value="clock">
          <property name="digital-time-format" type="string" value="%H:%M"/>
          <property name="digital-date-format" type="string" value="%a %d %b"/>
        </property>
      </property>
    </channel>
  '';

  # ~/.config/xfce4/panel/docklike-3.rc (3 = the plugin id above).
  docklike = ''
    [user]
    pinned=${builtins.concatStringsSep "" (map (a: "${strip a};") apps)}
    forceIconSize=true
    iconSize=28
    indicatorColorFromTheme=true
  '';
}
