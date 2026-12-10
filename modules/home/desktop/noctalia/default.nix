# roudix.noctalia — settings templates for the Noctalia shell.
#
# How Noctalia layers its configuration (docs.noctalia.dev/noctalia/configuration):
#
#   1. built-in defaults
#   2. every ~/.config/noctalia/*.toml, merged in alphabetical order
#   3. ~/.local/state/noctalia/settings.toml
#                                         written by the Settings app, LOADED
#                                         LAST so it always wins; hot-reloaded
#
# Theme and wallpapers live in layer 3 and nothing here ever overwrites them:
# you change them live in Noctalia's Settings, no rebuild, and they survive
# every rebuild, every template switch and every mode switch.
#
# A template is a folder of numbered Nix files in ./templates/<name>/, one per
# section (10-shell.nix, 30-bar.nix, 32-dock.nix...). Each file is an attrset,
# or a function `{ output, ... }: attrset` when it needs the screen size. They
# are rendered to NN-name.toml and placed in ~/.config/noctalia/, and Noctalia
# merges them itself. Around them this module adds two generated files:
#
#   00-roudix-defaults.toml   Roudix palette + wallpaper (brandingDefaults)
#   99-roudix-settings.toml   roudix.noctalia.settings, last of ours, so it wins
#
# To add a template: drop a new folder in ./templates/. It becomes a valid value
# of roudix.noctalia.template, nothing else to register.
#
#   roudix.noctalia.mode
#     "home-manager"  the template is the config. Files are read-only links
#                     managed by Home Manager, and whenever the template (or
#                     the mode) changes, settings.toml is reset to its
#                     GUI-owned sections (theme + wallpaper) so the template
#                     really applies instead of being masked by older GUI
#                     tweaks. Your own previous config is backed up when you
#                     switch to this mode.
#     "unmanaged"     Home Manager writes nothing. The template is copied ONCE
#                     as normal writable files, only if you have no *.toml
#                     there yet. If you come from "home-manager", your backed
#                     up config is restored instead (current theme and
#                     wallpaper kept).
#
# The helper that does the backup / restore / reset at activation time is
# ./apply.py; it is exercised end to end in tests/.
#
# Only applies when roudix.desktop.shell = "noctalia" on niri / hyprland /
# mangowc / umbriel. The per-compositor modules keep doing
# `programs.noctalia.enable = true`; this file only provides the settings files.
{ config, lib, pkgs, osConfig, roudixBranding, ... }:

let
  cfg = config.roudix.noctalia;

  desktopType = osConfig.roudix.desktop.type;
  shellType = osConfig.roudix.desktop.shell or "noctalia";
  active = shellType == "noctalia"
    && builtins.elem desktopType [ "niri" "hyprland" "mangowc" "umbriel" ];

  tomlFormat = pkgs.formats.toml { };

  # ── Templates: one folder per template, numbered *.nix files inside ──────
  templatesDir = ./templates;
  templateNames = builtins.attrNames
    (lib.filterAttrs (_: t: t == "directory") (builtins.readDir templatesDir));

  # Floats, like the TOML Noctalia itself writes for positions and sizes.
  templateArgs = {
    inherit lib;
    output = {
      inherit (cfg.output) name;
      width = cfg.output.width * 1.0;
      height = cfg.output.height * 1.0;
    };
  };
  renderTemplateFile = path:
    let v = import path; in
    if builtins.isFunction v then v templateArgs else v;

  templateFiles = name:
    if name == "none" then { } else
    let dir = templatesDir + "/${name}"; in
    lib.mapAttrs'
      (n: _:
        let base = lib.removeSuffix ".nix" n; in
        lib.nameValuePair "${base}.toml"
          (tomlFormat.generate "${base}.toml" (renderTemplateFile (dir + "/${n}"))))
      (lib.filterAttrs (n: t: t == "regular" && lib.hasSuffix ".nix" n)
        (builtins.readDir dir));

  # ── Out-of-the-box look, as DEFAULTS only ────────────────────────────────
  # The Settings app writes its choices to settings.toml, which wins over this,
  # so changing theme / wallpaper in the GUI always works and a rebuild never
  # reverts it. (One corner case, inherent to Noctalia: if you pick in the GUI
  # exactly the value set here, Noctalia drops the redundant key from
  # settings.toml, and that setting then follows this default if it changes in
  # a later Roudix release. Turn brandingDefaults off to opt out entirely.)
  wallpaperDir = "${config.home.homeDirectory}/Pictures/wallpapers";
  brandingDefaults = {
    theme = {
      mode = "dark";
      source = "custom";
      # ~/.config/noctalia/palettes/Roudix.json, see theming/palette.nix
      custom_palette = "Roudix";
    };
    wallpaper = {
      directory = wallpaperDir;
      default.path = "${roudixBranding}/share/backgrounds/roudix/roudix-dark.png";
    };
  };

  # Umbriel-only key, kept out of the shared templates.
  compositorDefaults = lib.optionalAttrs (desktopType == "umbriel") {
    shell.umbriel_audio_provider_enabled = true;
  };

  defaults = lib.recursiveUpdate
    (lib.optionalAttrs cfg.brandingDefaults brandingDefaults)
    compositorDefaults;

  declared =
    templateFiles cfg.template
    // lib.optionalAttrs (cfg.settings != { }) {
      "99-roudix-settings.toml" = tomlFormat.generate "99-roudix-settings.toml" cfg.settings;
    };

  # file name (relative to ~/.config/noctalia/) -> store path
  files =
    lib.optionalAttrs (defaults != { }) {
      "00-roudix-defaults.toml" = tomlFormat.generate "00-roudix-defaults.toml" defaults;
    }
    // declared;

  # Changes when the template or your settings change. The defaults file is
  # left out on purpose: it embeds the branding store path, which changes with
  # unrelated updates and must not reset anything.
  signature = builtins.hashString "sha256" (builtins.unsafeDiscardStringContext
    (lib.concatStringsSep "\n"
      (lib.mapAttrsToList (n: p: "${n}=${p}") declared
        ++ [ "guiOwned=${lib.concatStringsSep "," cfg.guiOwned}" ])));

  # What gets copied in "unmanaged" mode (normal files, mode 0644).
  seedDir = pkgs.linkFarm "noctalia-seed"
    (lib.mapAttrsToList (name: path: { inherit name path; }) files);

  apply = pkgs.writers.writePython3Bin "roudix-noctalia-apply"
    {
      libraries = [ pkgs.python3Packages.tomli-w ];
      doCheck = false;
    }
    (builtins.readFile ./apply.py);
  applyBin = "${apply}/bin/roudix-noctalia-apply";
in
{
  options.roudix.noctalia = {
    mode = lib.mkOption {
      type = lib.types.enum [ "home-manager" "unmanaged" ];
      default = "home-manager";
      description = ''
        Who owns the files in ~/.config/noctalia/.

        "home-manager": the template is the configuration. The files are
        read-only links managed by Home Manager (change them with
        roudix.noctalia.settings). When the template or this mode changes,
        settings.toml is reset to its GUI-owned sections (see `guiOwned`) so
        the template really applies; a copy of the old file is kept. The
        config you had in "unmanaged" mode is backed up when you switch here.

        "unmanaged": Home Manager writes nothing. The template is copied once
        as normal editable files when ~/.config/noctalia has no *.toml yet,
        and never again. If you come from "home-manager", the config backed up
        earlier is restored instead, keeping your current theme and wallpaper.

        Either way, theme and wallpapers are changed live in Noctalia's
        Settings, and no rebuild or switch ever overwrites them.
      '';
    };

    template = lib.mkOption {
      type = lib.types.enum (templateNames ++ [ "none" ]);
      default = "roudix";
      description = ''
        Settings template used as the base: "roudix" (Roudix bar, dock and
        panels), "lysec" (Ly-sec's setup: its bar, desktop widgets and lock
        screen, which enables a few Noctalia plugins), "minimal" (a small bar,
        Noctalia defaults for the rest) or "none". Templates never contain
        [theme] or [wallpaper]; see brandingDefaults for the out-of-the-box
        look.
      '';
    };

    brandingDefaults = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        Start with the Roudix palette and wallpaper, and ~/Pictures/wallpapers
        as the wallpaper folder. These are defaults only: anything chosen in
        Noctalia's Settings overrides them. Disable to keep Noctalia's own
        theme and wallpaper defaults.
      '';
    };

    guiOwned = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ "theme" "wallpaper" ];
      description = ''
        Top-level settings.toml sections that stay yours in "home-manager"
        mode: they are never reset when the template changes. Add for example
        "location" to keep your city out of Nix. Do not also set these tables
        in `settings`.
      '';
    };

    output = {
      name = lib.mkOption {
        type = lib.types.str;
        default = "DP-1";
        description = ''
          Name of your main monitor (see `niri msg outputs` or `wlr-randr`).
          Only used by templates that place widgets on a screen (the desktop
          and lock screen widgets of "lysec").
        '';
      };
      width = lib.mkOption {
        type = lib.types.ints.positive;
        default = 2560;
        description = "Width in pixels of that monitor.";
      };
      height = lib.mkOption {
        type = lib.types.ints.positive;
        default = 1440;
        description = "Height in pixels of that monitor.";
      };
    };

    settings = lib.mkOption {
      type = tomlFormat.type;
      default = { };
      example = lib.literalExpression ''
        {
          bar.default.margin_edge = 8;
          location.address = "Brussels";
          plugins.enabled = [ "noctalia/screen_recorder" ];
        }
      '';
      description = ''
        Your own Noctalia settings (same keys as the TOML files), written to
        99-roudix-settings.toml: it loads after every template file, so it
        wins over them. Noctalia does the merging; check the result with
        `noctalia config export`.
      '';
    };
  };

  config = lib.mkIf active (lib.mkMerge [
    # ── home-manager mode: the files are read-only links
    (lib.mkIf (cfg.mode == "home-manager") {
      xdg.configFile = lib.mapAttrs'
        (name: path: lib.nameValuePair "noctalia/${name}" { source = path; })
        files;
    })

    # ── backup / restore / reset around the Home Manager linking step
    {
      # Before Home Manager links its files: on a switch to "home-manager",
      # move the user's own config out of the way (and back it up).
      home.activation.noctaliaPrepare = lib.hm.dag.entryBefore [ "checkLinkTargets" ] ''
        run ${applyBin} prepare --mode ${cfg.mode}
      '';
      # After linkGeneration, so that links left by a previous home-manager
      # generation have been removed: reset / restore / seed.
      home.activation.noctaliaFinalize = lib.hm.dag.entryAfter [ "writeBoundary" "linkGeneration" ] ''
        run ${applyBin} finalize --mode ${cfg.mode} --signature ${signature} \
          --seed ${seedDir} --gui-owned ${lib.concatStringsSep "," cfg.guiOwned}
      '';
    }

    # ── wallpaper folder: only created, never filled or emptied
    (lib.mkIf cfg.brandingDefaults {
      home.activation.noctaliaWallpaperDir = lib.hm.dag.entryAfter
        [ "writeBoundary" ] ''
        run mkdir -p "${wallpaperDir}"
      '';
    })
  ]);
}
