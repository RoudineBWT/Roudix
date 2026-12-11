{ config, lib, pkgs, inputs, username, ... }:
let
  cfg         = config.roudix.gaming.gamescopeSession;
  desktopType = config.roudix.desktop.type;

  # Niveau d'overlay MangoApp au démarrage de la session (voir mangohud-presets.nix).
  mangoPresets = import ./mangohud-presets.nix;
  mangoPreset  = toString mangoPresets.ids.${config.roudix.gaming.mangohud.defaultPreset};

  # ── Per-desktop glue ──────────────────────────────────────────────────────
  # What the Gaming Mode wrapper needs to know about each desktop:
  #   env   : XDG_* variables the display manager would have set for it
  #           (our session is "Steam", so the DM set those of "Steam");
  #   start : command that runs the session and returns when it ends;
  #   quit  : soft logout that ends only the desktop, never the whole
  #           logind session (the wrapper lives in it);
  #   login : how autoStart skips the login screen. "greetd" (noctalia-
  #           greeter, dms-greeter) = greetd's initial_session; "dm" = the
  #           generic services.displayManager.autoLogin (GDM, Plasma Login).
  desktops = {
    niri = {
      login = "greetd";
      env   = "XDG_CURRENT_DESKTOP=niri XDG_SESSION_DESKTOP=niri DESKTOP_SESSION=niri";
      start = "/run/current-system/sw/bin/niri-session";
      quit  = "/run/current-system/sw/bin/niri msg action quit --skip-confirmation";
    };
    umbriel = {
      login = "greetd";
      env   = "XDG_CURRENT_DESKTOP=Umbriel XDG_SESSION_DESKTOP=umbriel DESKTOP_SESSION=umbriel";
      start = "/run/current-system/sw/bin/start-umbriel";
      quit  = "/run/current-system/sw/bin/umbriel msg session-quit skip-confirmation";
    };
    gnome = {
      login = "dm";
      env   = "XDG_CURRENT_DESKTOP=GNOME XDG_SESSION_DESKTOP=gnome DESKTOP_SESSION=gnome";
      start = "${pkgs.gnome-session}/bin/gnome-session";
      quit  = "${pkgs.gnome-session}/bin/gnome-session-quit --logout --no-prompt";
    };
    kde = {
      login = "dm";
      env   = "XDG_CURRENT_DESKTOP=KDE XDG_SESSION_DESKTOP=plasma DESKTOP_SESSION=plasma";
      start = "${pkgs.kdePackages.plasma-workspace}/libexec/plasma-dbus-run-session-if-needed ${pkgs.kdePackages.plasma-workspace}/bin/startplasma-wayland";
      quit  = "${pkgs.kdePackages.qttools}/bin/qdbus org.kde.Shutdown /Shutdown org.kde.Shutdown.logout";
    };
    hyprland = {
      login = "greetd";
      env   = "XDG_CURRENT_DESKTOP=Hyprland XDG_SESSION_DESKTOP=hyprland DESKTOP_SESSION=hyprland";
      start = "/run/current-system/sw/bin/uwsm start -- hyprland-uwsm.desktop";
      quit  = "/run/current-system/sw/bin/hyprctl dispatch 'hl.dsp.exit()'";
    };
    # cosmic-greeter runs on greetd too. It only sets its own initial_session
    # when services.displayManager.autoLogin is on, which we never touch.
    # cosmic-session exits cleanly on SIGTERM (its own handler), and
    # loginctl terminate-session (what COSMIC's Log Out does) would kill the
    # wrapper, hence the pkill. The pattern is anchored so it can't hit
    # start-cosmic or a systemd-cat -t cosmic-session wrapper.
    cosmic = {
      login = "greetd";
      env   = "XDG_CURRENT_DESKTOP=COSMIC XDG_SESSION_DESKTOP=COSMIC DESKTOP_SESSION=cosmic";
      start = "${pkgs.cosmic-session}/bin/start-cosmic";
      quit  = "${pkgs.procps}/bin/pkill -TERM -u ${username} -f '(^|/)cosmic-session( |$)'";
    };
    mangowc = {
      login = "greetd";
      env   = "XDG_CURRENT_DESKTOP=Mango XDG_SESSION_DESKTOP=mangowc DESKTOP_SESSION=mangowc";
      start = "/run/current-system/sw/bin/mango";
      quit  = "/run/current-system/sw/bin/mmsg dispatch quit";
    };
  };
  desk = desktops.${desktopType} or null;

  # time.timeZone is nullable (ISO installer...) but TZ needs a string.
  tz = if config.time.timeZone != null then config.time.timeZone else "UTC";

  # The scripts live next to this file as real .sh files (lintable with
  # shellcheck); @name@ placeholders are filled in here, at eval time.
  fill = file: subs:
    lib.replaceStrings
      (lib.mapAttrsToList (n: _: "@${n}@") subs)
      (lib.attrValues subs)
      (builtins.readFile file);

  # Steam's Decky needs its CEF remote-debugging port, off by default on a
  # desktop Steam client. The flag file is also (re)created at each launch
  # because ~/.steam/steam doesn't exist yet on a fresh install when the
  # activation script runs.
  deckySetup = ''
    if [ -d "$HOME/.steam/steam" ]; then
      touch "$HOME/.steam/steam/.cef-enable-remote-debugging"
    fi
  '';

  launcher = pkgs.writeShellApplication {
    name = "roudix-steam-gamescope";
    runtimeInputs = [ pkgs.coreutils pkgs.gnugrep pkgs.drm_info pkgs.jq pkgs.mangohud ];
    text = fill ./gamescope-session/launcher.sh {
      inherit tz;
      mango_preset = mangoPreset;
      decky_setup = if cfg.decky.enable then deckySetup else ":";
      hdr_args    = lib.optionalString cfg.hdr.enable "--hdr-enabled --hdr-itm-enabled";
      extra_args  = lib.escapeShellArgs cfg.extraArgs;
    };
  };

  sessionWrapper = pkgs.writeShellApplication {
    name = "roudix-gaming-session";
    runtimeInputs = [ pkgs.coreutils pkgs.procps pkgs.psmisc ];
    text = fill ./gamescope-session/session.sh {
      desktop_env   = desk.env;
      desktop_start = desk.start;
      launcher      = "${launcher}/bin/roudix-steam-gamescope";
    };
  };

  # Detached from steamos-session-select (see that script for why): the
  # actual Steam shutdown / gamescope fallback-kill work.
  shutdownWatchdog = pkgs.writeShellApplication {
    name = "roudix-gaming-shutdown-watchdog";
    runtimeInputs = [ pkgs.coreutils pkgs.procps pkgs.util-linux ];
    text = fill ./gamescope-session/shutdown-watchdog.sh { };
  };

  # Name imposed by Steam: it calls this binary from "Switch to Desktop".
  steamosSessionSelect = pkgs.writeShellApplication {
    name = "steamos-session-select";
    runtimeInputs = [ pkgs.coreutils pkgs.util-linux ];
    text = fill ./gamescope-session/steamos-session-select.sh {
      watchdog = "${shutdownWatchdog}/bin/roudix-gaming-shutdown-watchdog";
    };
  };

  returnToGamingMode = pkgs.writeShellApplication {
    name = "roudix-return-to-gaming-mode";
    runtimeInputs = [ pkgs.coreutils pkgs.libnotify ];
    text = fill ./gamescope-session/return-to-gaming-mode.sh {
      desktop_quit = desk.quit;
    };
  };

  returnToGamingModeItem = pkgs.makeDesktopItem {
    name = "roudix-return-to-gaming-mode";
    desktopName = "Return to Gaming Mode";
    comment = "Close the desktop and go back to Steam Big Picture";
    exec = "roudix-return-to-gaming-mode";
    icon = "steam";
    categories = [ "Game" ];
  };

  # Added next to the desktop's own session (sessionPackages is a plain list
  # that merges) instead of replacing nixpkgs' "steam" session with mkForce:
  # nothing here disturbs the sessions the desktop modules declare, and
  # programs.steam.gamescopeSession stays off. GDM/Plasma login/noctalia-
  # greeter/dms-greeter all read their session list from sessionPackages.
  sessionFile =
    (pkgs.writeTextDir "share/wayland-sessions/roudix-gaming-mode.desktop" ''
      [Desktop Entry]
      Name=Steam (Gaming Mode)
      Comment=Steam Big Picture in a gamescope session, switchable to the desktop
      Exec=${sessionWrapper}/bin/roudix-gaming-session
      Type=Application
    '').overrideAttrs
      (_: {
        passthru.providedSessions = [ "roudix-gaming-mode" ];
      });

  # greetd's initial_session doesn't go through a .desktop file, so it has to
  # set by hand what a display manager would have exported for the session.
  autoStartCommand = lib.concatStringsSep " " [
    "${pkgs.coreutils}/bin/env"
    "XDG_SESSION_TYPE=wayland"
    "XDG_SESSION_DESKTOP=roudix-gaming-mode"
    "${sessionWrapper}/bin/roudix-gaming-session"
  ];

  # Fetched via the `jovian` flake input (flake.nix), not vendored: see the
  # comment on that input for why following our own nixpkgs is safe here.
  deckyPkg = pkgs.callPackage (inputs.jovian + "/pkgs/decky-loader/stable.nix") { };
  deckyStateDir = "/var/lib/decky-loader";
  userCfg       = config.users.users.${username};
in
{
  options.roudix.gaming.gamescopeSession = {
    enable = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = ''
        Console-like "Steam (Gaming Mode)" session: pick it on the login
        screen to boot straight into Steam Big Picture inside gamescope.
        "Switch to Desktop" in Steam opens your normal desktop, and the
        "Return to Gaming Mode" app (or `roudix-return-to-gaming-mode`) goes
        back, without passing through the login screen.

        Supported desktops: niri, umbriel, gnome, kde, hyprland, mangowc, cosmic.
        Based on GLF-OS' gamescope module.
      '';
    };

    autoStart = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = ''
        Steam Deck behavior: boot straight into Gaming Mode, with no login
        screen. The "Steam (Gaming Mode)" session stays available and
        unchanged; this only logs you in to it automatically at boot
        (greetd's initial_session on niri/umbriel/hyprland/mangowc, the
        display manager's autologin on gnome/kde).

        "Switch to Desktop" and "Return to Gaming Mode" work as usual. If you
        log out of the desktop, or if gamescope fails 3 times in a row, you
        land on the normal login screen (autologin only fires once per boot).

        Needs enable = true. Security: nobody types a password at boot, so
        anyone with physical access gets your session, and the keyring /
        KWallet is not unlocked by the login.
      '';
    };

    hdr.enable = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        Start gamescope with HDR support (--hdr-enabled --hdr-itm-enabled),
        which is what makes Steam's "Enable HDR" toggle appear. Turn it off
        on a display without HDR, or as the first thing to try if games
        misbehave (hang on launch, black screen) in Gaming Mode.
      '';
    };

    extraArgs = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      example = [ "--prefer-output" "DP-1" ];
      description = ''
        Extra gamescope arguments for the Gaming Mode session, appended to
        the defaults (VRR, MangoApp, detected refresh rate, and HDR unless
        hdr.enable is false).
      '';
    };

    decky.enable = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = ''
        Decky Loader (plugins for Steam's Big Picture / Steam Deck UI).
        Fetched from Jovian-NixOS's flake input (only pkgs/decky-loader, not
        their overlay/modules). No binary cache exists for it: the first
        rebuild compiles it locally (pnpm frontend + Python). Works on its
        own, but its UI lives in Big Picture, so it's mostly useful with the
        Gaming Mode session.
      '';
    };
  };

  config = lib.mkMerge [
    (lib.mkIf (config.roudix.gaming.enable && cfg.enable) (lib.mkMerge [
      {
        assertions = [
          {
            assertion = desk != null;
            message = ''
              roudix.gaming.gamescopeSession.enable: roudix.desktop.type = "${desktopType}" isn't supported yet.
              Supported: ${lib.concatStringsSep ", " (lib.attrNames desktops)}.
            '';
          }
        ];
      }
      (lib.mkIf (desk != null) {
        programs.gamescope.enable = true;

        environment.systemPackages = [
          steamosSessionSelect
          returnToGamingMode
          returnToGamingModeItem
        ];

        # Steam looks for steamos-session-select inside its FHS sandbox.
        programs.steam.extraPackages = [ steamosSessionSelect ];

        services.displayManager.sessionPackages = [ sessionFile ];
      })
      (lib.mkIf (desk != null && cfg.autoStart && desk.login == "dm") {
        services.displayManager.autoLogin = {
          enable = true;
          user = username;
        };
        # autoLogin starts defaultSession (kde.nix sets "plasma" at normal
        # priority, hence mkForce).
        services.displayManager.defaultSession = lib.mkForce "roudix-gaming-mode";
      })
      (lib.mkIf (desk != null && cfg.autoStart && desk.login == "greetd") {
        # initial_session runs once when greetd starts; when it ends, greetd
        # falls back to the normal greeter (default_session).
        services.greetd.settings.initial_session = {
          command = autoStartCommand;
          user = username;
        };
      })
    ]))

    (lib.mkIf (cfg.autoStart && !(config.roudix.gaming.enable && cfg.enable)) {
      warnings = [
        "roudix.gaming.gamescopeSession.autoStart has no effect unless roudix.gaming.enable and roudix.gaming.gamescopeSession.enable are both true."
      ];
    })

    (lib.mkIf (config.roudix.gaming.enable && cfg.decky.enable) {
      users.users.decky = {
        group = "decky";
        home = deckyStateDir;
        isSystemUser = true;
      };
      users.groups.decky = { };

      # Decky Loader has to run as root (it drops to the unprivileged user
      # to run plugins); running it unprivileged is unsupported upstream.
      systemd.services.decky-loader = {
        description = "Steam Deck Plugin Loader";
        wantedBy = [ "multi-user.target" ];
        after = [ "network.target" ];
        environment = {
          UNPRIVILEGED_USER = "decky";
          UNPRIVILEGED_PATH = deckyStateDir;
          PLUGIN_PATH = "${deckyStateDir}/plugins";
        };
        preStart = ''
          mkdir -p "${deckyStateDir}"
          chown -R decky: "${deckyStateDir}"
        '';
        serviceConfig = {
          ExecStart = "${deckyPkg}/bin/decky-loader";
          KillMode = "process";
          TimeoutStopSec = 45;
        };
      };

      # Open Steam's CEF debug port (Decky injects through it). Only if Steam
      # already ran once; the Gaming Mode launcher covers the fresh-install case.
      system.activationScripts.deckyLoaderCefDebug.text = ''
        if [ -d "${userCfg.home}/.steam/steam" ]; then
          touch "${userCfg.home}/.steam/steam/.cef-enable-remote-debugging"
          chown ${username}:${userCfg.group} "${userCfg.home}/.steam/steam/.cef-enable-remote-debugging"
        fi
      '';
    })
  ];
}
