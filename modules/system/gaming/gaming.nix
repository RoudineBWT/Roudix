{ config, pkgs, lib, inputs, ... }:
let
  # tuned is force-disabled only when TLP is the laptop's power manager.
  tlpOwnsPower = config.roudix.laptop.enable && config.roudix.laptop.backend == "tlp";
  game-performance = pkgs.writeShellScriptBin "game-performance" ''
    #!${pkgs.runtimeShell}
    # Bazzite/CachyOS-style wrapper for tuned-adm, a simple proven structure
    # (no systemd-run --scope: a classic trap is enough).

    TUNED_ADM=${pkgs.tuned}/bin/tuned-adm
    GAME_PROFILE=roudix-gaming
    FALLBACK_PROFILE=balanced
    LAPTOP_MODE=${if tlpOwnsPower then "1" else "0"}

    # Hybrid-graphics laptop: the game runs on the dedicated GPU while the
    # desktop and the Steam client stay on the integrated one (battery).
    # ROUDIX_NO_DGPU=1 in the launch options opts out for a given game.
    DGPU_WRAPPER="${if config.roudix.laptop.enable then "${config.roudix.laptop.dgpuLauncher}/bin/roudix-dgpu" else ""}"
    GAME_PREFIX=()
    if [ -n "$DGPU_WRAPPER" ] && [ -z "''${ROUDIX_NO_DGPU:-}" ]; then
        GAME_PREFIX=("$DGPU_WRAPPER")
    fi

    if ! command -v "$TUNED_ADM" &>/dev/null; then
        echo "Error: tuned-adm not found" >&2
        exec "''${GAME_PREFIX[@]}" "$@"
    fi

    # tuned is force-disabled when roudix.laptop.backend = "tlp" (TLP
    # takes over, see modules/system/power/laptop.nix) — the tuned-adm
    # binary is still in the closure but the daemon isn't running, so
    # querying it would just D-Bus-timeout. Skip straight to launching the
    # game instead of waiting on a check we already know will fail.
    if [ "$LAPTOP_MODE" = "1" ]; then
        exec "''${GAME_PREFIX[@]}" "$@"
    fi

    # Don't fail if the profile doesn't exist, just run the command
    if ! "$TUNED_ADM" list | grep -q "$GAME_PROFILE"; then
        exec "''${GAME_PREFIX[@]}" "$@"
    fi

    # Save the current profile before changing it
    CURRENT_PROFILE=$("$TUNED_ADM" active | awk '{print $NF}')

    # Function to restore profile on exit
    restore_profile() {
        "$TUNED_ADM" profile "''${CURRENT_PROFILE:-$FALLBACK_PROFILE}" &>/dev/null
    }

    # Set trap to restore profile when script exits
    trap restore_profile EXIT INT TERM

    # Set performance profile and launch the game
    "$TUNED_ADM" profile "$GAME_PROFILE"

    # Launch the game with or without systemd-inhibit
    if [ -n "''${GAME_PERFORMANCE_SCREENSAVER_ON:-}" ]; then
        "''${GAME_PREFIX[@]}" "$@"
    else
        ${pkgs.systemd}/bin/systemd-inhibit --why "game-performance is running" -- "''${GAME_PREFIX[@]}" "$@"
    fi

    # Store exit code to return it properly
    EXIT_CODE=$?

    # The trap will automatically restore the profile here
    exit $EXIT_CODE
  '';
  steamCompatTools = with pkgs; [
     proton-ge-bin
     proton-cachyos-x86_64-v3
   ];

  useMillennium = config.roudix.gaming.steam.millennium.enable;

  # Without this, roudix-game-performance fails silently as soon as
  # it's invoked from the Launch Options: Steam's FHS sandbox only
  # bind-mounts a whitelist of /etc files (not /etc/tuned), so tuned-adm
  # crashes with a FileNotFoundError on tuned-main.conf.
  steamExtraBwrapArgs = [
    "--ro-bind-try /etc/tuned /etc/tuned"
  ];

  # Millennium hooks into Steam through libXtst.so.6 symlinks in the user's
  # Steam directory, which outlive the package. Drop ours at each launch:
  # stock Steam stays stock after disabling the option, and the extra links
  # made by the former Millennium flake don't linger. steamWithMillennium
  # recreates the one it needs right after this.
  millenniumCleanup = ''
    for dir in ubuntu12_32 ubuntu12_64 steamrt64; do
      link="$HOME/.local/share/Steam/$dir/libXtst.so.6"
      if [ -L "$link" ]; then
        case "$(readlink "$link")" in
          /nix/store/*millennium*) rm -f "$link" ;;
        esac
      fi
    done
  '';
in
{
  options.roudix.gaming.enable = lib.mkOption {
    description = "Enable Roudix gaming configurations";
    type = lib.types.bool;
    default = true;
  };

  # Each launcher/tool defaults to roudix.gaming.enable: on with the full
  # gaming setup (as before), off without it. They can still be switched on
  # one by one with roudix.gaming.enable = false (e.g. Heroic alone on a
  # non-gaming laptop: no Steam/Wine/Gamescope, just that launcher).
  options.roudix.gaming.apps = {
    lutris.enable = lib.mkOption {
      type = lib.types.bool;
      default = config.roudix.gaming.enable;
      defaultText = lib.literalExpression "config.roudix.gaming.enable";
      description = "Installer Lutris.";
    };
    heroic.enable = lib.mkOption {
      type = lib.types.bool;
      default = config.roudix.gaming.enable;
      defaultText = lib.literalExpression "config.roudix.gaming.enable";
      description = "Installer Heroic Games Launcher (Epic/GOG/Amazon).";
    };
    faugus.enable = lib.mkOption {
      type = lib.types.bool;
      default = config.roudix.gaming.enable;
      defaultText = lib.literalExpression "config.roudix.gaming.enable";
      description = "Installer Faugus Launcher.";
    };
    epic.enable = lib.mkOption {
      type = lib.types.bool;
      default = config.roudix.gaming.enable;
      defaultText = lib.literalExpression "config.roudix.gaming.enable";
      description = "Installer Epic Games Launcher (build Linux officiel, via roudix-caches).";
    };
    openbnet.enable = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = "Installer OpenBattlenet, un launcher Battle.net open source encore jeune (via roudix-caches).";
    };
    prismlauncher.enable = lib.mkOption {
      type = lib.types.bool;
      default = config.roudix.gaming.enable;
      defaultText = lib.literalExpression "config.roudix.gaming.enable";
      description = "Installer Prism Launcher (Minecraft).";
    };
    modrinth.enable = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = "Installer Modrinth App (alternative à Prism Launcher pour Minecraft).";
    };
    vintagestory.enable = lib.mkOption {
      type = lib.types.bool;
      default = config.roudix.gaming.enable;
      defaultText = lib.literalExpression "config.roudix.gaming.enable";
      description = "Installer Vintage Story.";
    };
    bedrock.enable = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = ''
        Installer BedrockOnLinux (Minecraft Bedrock for Windows via WineGDK,
        avec connexion Xbox, amis, serveurs et Realms). Opt-in, désactivé par
        défaut : il faut posséder Minecraft sur un compte Microsoft. Le jeu et
        le moteur Wine sont téléchargés au premier lancement.
      '';
    };
    mangohud.enable = lib.mkOption {
      type = lib.types.bool;
      default = config.roudix.gaming.enable;
      defaultText = lib.literalExpression "config.roudix.gaming.enable";
      description = "Installer MangoHud (overlay de perfs en jeu).";
    };
  };

  options.roudix.gaming.mangohud.defaultPreset = lib.mkOption {
    description = ''
      Niveau d'overlay MangoHud utilisé par défaut (il faut un rebuild pour le
      changer ici). Ce sont les mêmes 5 niveaux que le réglage « Performance
      overlay » de Steam : off, fps, compact, extended, full.

      Sur le bureau / dans les jeux lancés à la main, Shift_R+F10 passe au
      niveau suivant sans rebuild (le défaut est le premier de la boucle). En
      Gaming Mode (gamescope), c'est le niveau de départ : ensuite Steam
      pilote le niveau avec son propre réglage.
      Le rendu de chaque niveau est défini dans modules/home/theming/mangohud.nix.
    '';
    type = lib.types.enum [ "off" "fps" "compact" "extended" "full" ];
    default = "full";
  };

  options.roudix.gaming.mangohud.fpsLimits = lib.mkOption {
    description = ''
      Limites de FPS proposées par MangoHud (ligne `fps_limit` de
      MangoHud.conf). Shift_L+F1 passe de l'une à l'autre dans l'ordre de la
      liste ; la première est celle appliquée au lancement du jeu. 0 = pas de
      limite. Liste vide = aucune ligne fps_limit écrite (pas de limiteur).

      Exemples : [ 360 240 144 ], [ 144 70 ], [ 0 60 ].
      Il faut un rebuild pour changer la liste.
    '';
    type = lib.types.listOf (lib.types.ints.unsigned);
    default = [ 240 165 120 60 30 ];
    example = [ 360 144 70 ];
  };

  options.roudix.gaming.mangohud.gpuText = lib.mkOption {
    description = ''
      Libellé affiché devant les stats GPU dans l'overlay MangoHud (par
      exemple "RX 7900 XT"). null ou "" = libellé par défaut de MangoHud (« GPU »).
      MangoHud ne détecte pas ce texte tout seul ; pour afficher le nom réel de
      la carte, les niveaux « extended » et « full » ont déjà la ligne gpu_name.
    '';
    type = lib.types.nullOr lib.types.str;
    default = null;
    example = "RX 7900 XT";
  };

  options.roudix.gaming.mangohud.cpuText = lib.mkOption {
    description = ''
      Libellé affiché devant les stats CPU dans l'overlay MangoHud (par
      exemple "I5 13600KF"). null ou "" = libellé par défaut de MangoHud (« CPU »).
    '';
    type = lib.types.nullOr lib.types.str;
    default = null;
    example = "I5 13600KF";
  };

  options.roudix.gaming.steam.millennium.enable = lib.mkOption {
    description = ''
      Use Millennium (https://github.com/SteamClientHomebrew/Millennium),
      a modded Steam client that adds theme and plugin support, instead of
      the stock Steam client (opt-in, disabled by default).

      Only takes effect when roudix.gaming.enable = true. Millennium is an
      unofficial third-party mod: a Steam client update can occasionally
      break it until upstream catches up. Setting this back to false
      restores the stock client on the next rebuild.
    '';
    type = lib.types.bool;
    default = false;
  };

  options.roudix.gaming.ananicy.enable = lib.mkOption {
    description = ''
      Active ananicy-cpp au boot (opt-in, désactivé par défaut). Si false,
      roudix-kernel-switcher peut faire persister un scheduler SCX choisi
      manuellement après reboot via scx-restore-default, au lieu de
      retomber sur CFS/EEVDF à chaque démarrage.
    '';
    type = lib.types.bool;
    default = false;
  };

  config = lib.mkIf config.roudix.gaming.enable {

    warnings = lib.optional tlpOwnsPower
      "roudix.gaming.enable and roudix.laptop.enable are both true with roudix.laptop.backend = \"tlp\": tuned is force-disabled in favor of TLP, so game-performance will launch games directly without the roudix-gaming CPU profile (no crash, no error — the profile switch is just a no-op). On a gaming laptop set roudix.laptop.backend = \"tuned\" to keep it; on a non-gaming laptop set roudix.gaming.enable = false to install Lutris/Heroic/etc. as well.";

    nixpkgs.overlays = [
      inputs.nix-gaming-edge.overlays.default
    ];
  # ── Steam ────────────────────────────────────────────────────────────────
  programs.steam = {
    enable = true;
    remotePlay.openFirewall = true;
    dedicatedServer.openFirewall = false;
    gamescopeSession = {
      enable = false;
      args = [ "--prefer-output" "DP-1" ];
    };
    extraCompatPackages = steamCompatTools;
    # Stock Steam, or Millennium's modded client (from nixpkgs) when
    # roudix.gaming.steam.millennium.enable = true. Both get the
    # /etc/tuned bind-mount and the symlink cleanup (see the let block).
    package =
      (if useMillennium then pkgs.steamWithMillennium else pkgs.steam).override {
        extraBwrapArgs = steamExtraBwrapArgs;
        extraProfile = millenniumCleanup;
      };
  };

  # ── Gamescope ────────────────────────────────────────────────────────────
  programs.gamescope = {
    enable = true;
    capSysNice = true;
  };

  # ── GameMode ─────────────────────────────────────────────────────────────
  # Disabled: incompatible with ananicy-cpp in this setup. game-performance
  # (via systemd-run --scope) now handles process tracking reliably
  # without going through GameMode.
  #programs.gamemode = {
  #  enable = true;
  #  settings = {
  #    general = {
  #      renice = 10;
  #    };
  #  };
  #};

  # ── Ananicy-CPP (replaces GameMode, opt-in) ──────────────────────────────
  # If roudix.gaming.ananicy.enable = true: starts at boot, stopped by
  # scx-switch when an SCX scheduler is enabled, restarted automatically
  # on the next reboot (original behavior).
  # If false (default): ananicy-cpp isn't even installed. The SCX
  # scheduler chosen via roudix-kernel-switcher persists across reboots
  # instead (see scx-restore-default in scx.nix).
  services.ananicy = lib.mkIf config.roudix.gaming.ananicy.enable {
    enable = true;
    package = pkgs.ananicy-cpp;
    rulesProvider = pkgs.ananicy-rules-cachyos;
    settings = {
      cgroup_load = false;
      apply_cgroup = false;
      cgroup_realtime_workaround = lib.mkForce false;
    };
  };

  # ── System gaming packages ────────────────────────────────────────────────
  environment.systemPackages = with pkgs; [
    vkbasalt          # Post-processing Vulkan (sharpening, etc.)
    game-performance  # tuned CPU performance wrapper — binary: roudix-game-performance
                      # Steam Launch Options: /run/current-system/sw/bin/roudix-game-performance %command%
                      # (full path required: Steam doesn't always inherit the current profile's up-to-date PATH)
    gamescope-wsi
  ];

  # ── Controller support ─────────────────────────────────────────────────────
  hardware.steam-hardware.enable = true;
  services.udev.packages = [ pkgs.game-devices-udev-rules ];

  environment.sessionVariables = {
    OBS_VKCAPTURE = "1";
  };
  };
}
