{ pkgs, lib, config, username, osConfig, roudixSwitcher, roudixBranding, roudix-hardware, roudix-disk, roudix-firewall, roudix-firewall-noctalia, roudix-samba, roudix-samba-noctalia, roudix-transfer, roudix-transfer-noctalia, roudixStore, ... }:
let
  desktopType = osConfig.roudix.desktop.type;
  shellType = osConfig.roudix.desktop.shell or "noctalia";
  isHyprlandOrNiri = desktopType == "hyprland" || desktopType == "niri";

  # Noctalia / Pollen shell with roudix.desktop.appStyle = "noctalia": the same
  # command and .desktop entry open the version drawn with their toolkit.
  # Everywhere else: GTK.
  toolkitUi = builtins.elem desktopType [ "niri" "hyprland" "mangowc" "umbriel" ]
    && builtins.elem shellType [ "noctalia" "pollen" ]
    && (osConfig.roudix.desktop.appStyle or "gtk") == "noctalia";
  withToolkitUi = name: gtkApp: toolkitApp:
    if !toolkitUi then gtkApp else pkgs.symlinkJoin {
      name = "${name}-auto";
      paths = [ gtkApp ]; # keeps the .desktop file, icons and translations
      postBuild = ''
        rm $out/bin/${name}
        cat > $out/bin/${name} <<'EOF'
        #!${pkgs.runtimeShell}
        # An X11 session has no Wayland socket: fall back to GTK.
        if [ -n "$WAYLAND_DISPLAY" ]; then
          exec ${lib.getExe toolkitApp} "$@"
        fi
        exec ${gtkApp}/bin/${name} "$@"
        EOF
        chmod +x $out/bin/${name}
      '';
    };
in
{
  # Your personal flakes, within easy reach (real files in /etc/roudix-user).
  xdg.configFile."roudix-user".source = config.lib.file.mkOutOfStoreSymlink "/etc/roudix-user";

  home.username = username;
  home.homeDirectory = "/home/${username}";
  home.stateVersion = "26.11";

  imports = [
    # Roudix.json palette -> config.roudix.palette / roudixPalette (see theming/palette.nix)
    ./theming/palette.nix
    # Roudix palette as a Dux Shell (DMS) custom theme, selected by default
    # on the dms shell only (see theming/dms-theme.nix).
    ./theming/dms-theme.nix
    # Roudix colours for the chosen terminal (ghostty/kitty/alacritty/foot/wezterm)
    ./theming/terminal-theme.nix
    ./shell
    ./gaming
    # GTK theme/icons/cursor + dconf for GSettings-reading apps (GTK3/4,
    # Chromium-family browsers incl. Helium). Imported unconditionally;
    # a no-op on gnome/kde, which theme themselves natively.
    ./theming/gtk-theme.nix
    # Roudix icon theme: per-user generation at login + Roudix-Noctalia.
    ./theming/roudix-icons.nix
    # Live recolour of the cursor from the Noctalia palette (bare compositors +
    # Noctalia only; no-op elsewhere). Static theme: pkgs/roudix-cursor.
    ./theming/cursor.nix
    # Noctalia / Pollen palette for the apps using their toolkit (pkgs/roudix-ui).
    ./theming/roudix-ui.nix
    # App-selection implementations (which package for each roudix.*
    # choice — discord, terminal, editor, browsers, content creation...).
    # Mirrors modules/system/apps/, which only declares the options.
    ./apps
    # roudix-welcome: écran de bienvenue au premier démarrage de session
    # (roudix.welcome.enable, default true — voir roudix-welcome.nix).
    ./roudix-welcome.nix
    ./roudix-config.nix
  ] ++ lib.optional (builtins.pathExists ./dev/ssh.nix) ./dev/ssh.nix
    ++ lib.optional (builtins.pathExists ./dev/gitwatch.nix) ./dev/gitwatch.nix
    ++ lib.optional (builtins.pathExists ./dev/git.nix) ./dev/git.nix
    ++ lib.optional (builtins.pathExists ./local.nix) ./local.nix;

  # ── Default branding wallpaper ───────────────────────────────────────────
  # Write the Roudix wallpaper only on first install (file absent).
  # Rebuilds never overwrite the user's own wallpaper choice.
  home.activation.defaultWallpaper = lib.mkIf isHyprlandOrNiri (
    lib.hm.dag.entryAfter [ "writeBoundary" ] (
      lib.optionalString (shellType == "noctalia") ''
        if [ ! -f "$HOME/.cache/noctalia/wallpapers.json" ]; then
          mkdir -p "$HOME/.cache/noctalia"
          printf '%s' '{"defaultWallpaper":"${roudixBranding}/share/backgrounds/roudix/roudix-dark.png","wallpapers":{}}' \
            > "$HOME/.cache/noctalia/wallpapers.json"
        fi
      ''
      + lib.optionalString (shellType == "dms") ''
        # Dux Shell 2.0 renamed DankMaterialShell/ -> dms/ (and migrates on first
        # launch). Only seed the legacy dir if it is the only one that exists,
        # otherwise we would recreate a conflicting pair.
        if [ -d "$HOME/.local/state/DankMaterialShell" ] && [ ! -e "$HOME/.local/state/dms" ]; then
          dms_state="$HOME/.local/state/DankMaterialShell"
        else
          dms_state="$HOME/.local/state/dms"
        fi
        if [ ! -f "$dms_state/session.json" ]; then
          mkdir -p "$dms_state"
          printf '%s' '{"wallpaperPath":"${roudixBranding}/share/backgrounds/roudix/roudix-dark.png","wallpaperFillMode":"PreserveAspectCrop"}' \
            > "$dms_state/session.json"
        fi
      ''
      + lib.optionalString (shellType == "caelestia") ''
        if [ ! -f "$HOME/.config/caelestia/shell.json" ]; then
          mkdir -p "$HOME/.config/caelestia"
          printf '%s' '{"paths":{"wallpaperDir":"${roudixBranding}/share/backgrounds/roudix"}}' \
            > "$HOME/.config/caelestia/shell.json"
        fi
      ''
    )
  );

  home.packages = (with pkgs; [
    # Common apps
    roudixSwitcher
    roudix-hardware
    roudix-disk
    (withToolkitUi "roudix-firewall" roudix-firewall roudix-firewall-noctalia)
    (withToolkitUi "roudix-samba" roudix-samba roudix-samba-noctalia)
    (withToolkitUi "roudix-transfer" roudix-transfer roudix-transfer-noctalia)
    roudixStore
    btop
    ffmpeg
    nh
    nvd
    capitaine-cursors
    starship
  ])
  ++ [ pkgs.xdg-user-dirs ]
  ++ lib.optional (desktopType != "kde") pkgs.xdg-user-dirs-gtk;

  # Do NOT enable home-manager's xdg.userDirs: it writes ~/.config/user-dirs.dirs
  # with hardcoded English names (Documents, Downloads, ...) and creates them,
  # whatever the system language. xdg-user-dirs-update picks the names from the
  # session locale instead (Documents -> Documents, Downloads -> Téléchargements...).
  xdg.userDirs.enable = false;

  # xdg-user-dirs-gtk only runs through XDG autostart, which niri / mangowc /
  # hyprland sessions do not reliably honour — so run it ourselves at login.
  # Idempotent: it never renames existing folders or overrides a user's
  # ~/.config/user-dirs.dirs.
  systemd.user.services.xdg-user-dirs-update = {
    Unit.Description = "Create XDG user directories in the session language";
    Service = {
      Type = "oneshot";
      ExecStart = "${pkgs.xdg-user-dirs}/bin/xdg-user-dirs-update";
    };
    Install.WantedBy = [ "default.target" ];
  };

  # On GNOME this key is a system dconf *default* instead (see
  # modules/system/desktop/gnome.nix), so that changing it in Tweaks sticks
  # across rebuilds. home-manager's dconf.settings would reset it every switch.
  dconf.settings = lib.mkIf (desktopType != "gnome") {
    "org/gnome/desktop/interface" = {
      gtk-enable-primary-paste = true;
    };
  };

  programs.home-manager.enable = true;
}
