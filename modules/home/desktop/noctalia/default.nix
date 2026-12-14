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
{ config, options, lib, pkgs, osConfig, roudixBranding, dotfiles, ... }:

let
  cfg = config.roudix.noctalia;

  desktopType = osConfig.roudix.desktop.type;
  shellType = osConfig.roudix.desktop.shell or "noctalia";
  active = shellType == "noctalia"
    && builtins.elem desktopType [ "niri" "hyprland" "mangowc" "umbriel" ];

  tomlFormat = pkgs.formats.toml { };

  # ── Templates: one folder per template ───────────────────────────────────
  # ./templates/ are Roudix's. ../../noctalia-templates/ (gitignored) are
  # yours: same layout, *.nix or hand-written *.toml. Same name: yours wins.
  templatesDir = ./templates;
  userTemplatesDir = ../../noctalia-templates;
  dirsIn = dir: lib.optionals (builtins.pathExists dir)
    (builtins.attrNames (lib.filterAttrs (_: t: t == "directory") (builtins.readDir dir)));
  userTemplateNames = dirsIn userTemplatesDir;
  templateNames = lib.unique (dirsIn templatesDir ++ userTemplateNames);
  templateDir = name:
    (if builtins.elem name userTemplateNames then userTemplatesDir else templatesDir) + "/${name}";

  templateSources = lib.optionals (cfg.template != "none")
    (builtins.attrNames (lib.filterAttrs
      (n: t: t != "directory" && (lib.hasSuffix ".nix" n || lib.hasSuffix ".toml" n))
      (builtins.readDir (templateDir cfg.template))));

  renderTemplateFile = file:
    let path = templateDir cfg.template + "/${file}"; in
    if lib.hasSuffix ".toml" file then builtins.fromTOML (builtins.readFile path)
    else
      let v = import path; in
      if builtins.isFunction v then v templateArgs else v;

  # Unnumbered files load as 50-*: before the toggles (98) and `settings` (99).
  targetName = file:
    let base = lib.removeSuffix ".toml" (lib.removeSuffix ".nix" file); in
    "${if builtins.match "[0-9][0-9]-.*" base != null then base else "50-${base}"}.toml";

  templateFiles = lib.listToAttrs (map
    (file:
      let out = targetName file; in
      lib.nameValuePair out
        (if lib.hasSuffix ".toml" file
         # hand-written TOML is copied as is, comments included
         then pkgs.writeText (lib.strings.sanitizeDerivationName out)
           (builtins.readFile (templateDir cfg.template + "/${file}"))
         else tomlFormat.generate out (renderTemplateFile file)))
    templateSources);

  # ── Toggles on top of the template (98-roudix-features.toml) ─────────────
  featurePaths = {
    dock = [ "dock" "enabled" ];
    desktopWidgets = [ "desktop_widgets" "enabled" ];
    lockscreenWidgets = [ "lockscreen_widgets" "enabled" ];
    screenCorners = [ "shell" "screen_corners" "enabled" ];
  };
  monitorStats = {
    cpu = "cpu_usage";
    cpu_temp = "cpu_temp";
    ram = "ram_used";
    gpu = "gpu_usage";
    gpu_temp = "gpu_temp";
  };

  # The bars the monitors are added to: the enabled ones of template + settings.
  mergedBars = (lib.foldl' lib.recursiveUpdate { }
    (map renderTemplateFile templateSources ++ [ cfg.settings ])).bar or { };
  activeBars =
    let
      names = builtins.filter
        (n: builtins.isAttrs mergedBars.${n} && (mergedBars.${n}.enabled or true))
        (builtins.attrNames mergedBars);
    in
    if names == [ ] then [ "default" ] else names;

  # ── Corners ──────────────────────────────────────────────────────────────
  radius = cfg.cornerRadius;
  # bar, its capsules (and capsule groups), dock, panels
  radiusOverrides = lib.optionals (radius != null) (
    lib.concatMap
      (bar:
        let b = mergedBars.${bar} or { }; in
        [
          { path = [ "bar" bar "radius" ]; value = radius; }
          { path = [ "bar" bar "capsule_radius" ]; value = radius; }
        ]
        ++ lib.optional (b ? capsule_group) {
          path = [ "bar" bar "capsule_group" ];
          value = map (g: g // { radius = radius * 1.0; }) b.capsule_group;
        })
      activeBars
    ++ [
      { path = [ "dock" "radius" ]; value = radius; }
      # 12 px is Noctalia's own default, i.e. scale 1
      { path = [ "shell" "corner_radius_scale" ]; value = lib.min 2.0 (radius / 12.0); }
    ]
  );

  # Radius of the bar as declared: yours, else the template's, else Noctalia's.
  barRadius =
    if radius != null then radius
    else builtins.floor ((mergedBars.${builtins.head activeBars} or { }).radius or 12);
  syncWindows =
    cfg.syncWindowRadius
    && active
    && cfg.mode == "home-manager"
    && (cfg.template != "none" || radius != null || mergedBars != { });

  # { path, value } for everything you toggled
  overrides =
    lib.concatLists (lib.mapAttrsToList
      (n: path: lib.optional (cfg.features.${n} != null) { inherit path; value = cfg.features.${n}; })
      featurePaths)
    ++ radiusOverrides
    ++ monitorOverrides;

  # Only the monitors a bar doesn't show yet are added to its center.
  monitors = import ./_monitors.nix;
  mergedWidgets = (lib.foldl' lib.recursiveUpdate { }
    (map renderTemplateFile templateSources ++ [ cfg.settings ])).widget or { };
  monitorOverrides = lib.concatMap
    (name:
      let
        bar = mergedBars.${name} or { };
        add = monitors.missing {
          inherit bar;
          widgets = mergedWidgets;
          wanted = lib.unique cfg.systemMonitor;
          stats = monitorStats;
        };
      in
      lib.optional (add != [ ]) {
        path = [ "bar" name "center" ];
        value = (bar.center or [ "clock" ]) ++ map (m: "roudix_${m}") add;
      })
    activeBars;

  featureSettings = lib.foldl' lib.recursiveUpdate { }
    (map (o: lib.setAttrByPath o.path o.value) overrides
      ++ map
        (m: { widget."roudix_${m}" = { type = "sysmon"; stat = monitorStats.${m}; }; })
        cfg.systemMonitor);

  overridesJson = builtins.toJSON (lib.listToAttrs
    (map (o: lib.nameValuePair (lib.concatStringsSep "." o.path) o.value) overrides));

  # ── The screen widgets are laid out for (see ./_outputs.nix) ─────────────
  outputs = import ./_outputs.nix;

  # Unwraps mkForce / mkIf / mkMerge found inside a raw definition.
  expand = v:
    if !(builtins.isAttrs v && v ? _type) then [ v ]
    else if v._type == "merge" then lib.concatMap expand v.contents
    else if v._type == "if" && !v.condition then [ ]
    else expand v.content;

  hyprCustomLua = config.xdg.configFile."hypr/config/custom.lua".text or null;

  # Screen names declared under `option`.`key`, split by who declares them.
  declaredScreens = optionPath: key: namesOf:
    let
      defs = (lib.attrByPath optionPath { } options).definitionsWithLocations or [ ];
      isCustom = d: lib.hasSuffix "-custom.nix" (toString d.file);
      names = ds: lib.unique (lib.concatMap
        (d: lib.concatMap
          (v: lib.concatMap namesOf (expand (v.${key} or { })))
          (expand d.value))
        ds);
    in
    {
      repoNames = names (builtins.filter (d: !(isCustom d)) defs);
      customNames = names (builtins.filter isCustom defs);
    };
  attrScreens = v: if builtins.isAttrs v then builtins.attrNames v else [ ];
  ruleScreens = v: map (c: c.name)
    (outputs.fromMango (builtins.filter builtins.isString (lib.toList v)));

  compositor =
    if desktopType == "niri" then {
      candidates = outputs.fromNiri (config.programs.niri.settings.outputs or { });
      declared = declaredScreens [ "programs" "niri" "settings" ] "outputs" attrScreens;
    } else if desktopType == "umbriel" then {
      candidates = outputs.fromUmbriel (config.programs.umbriel.settings.output or { });
      declared = declaredScreens [ "programs" "umbriel" "settings" ] "output" attrScreens;
    } else if desktopType == "mangowc" then {
      candidates = outputs.fromMango (lib.toList
        (config.wayland.windowManager.mango.settings.monitor_rule or [ ]));
      declared = declaredScreens
        [ "wayland" "windowManager" "mango" "settings" ] "monitor_rule" ruleScreens;
    } else if desktopType == "hyprland" then
      let
        repoLua = builtins.readFile (dotfiles + "/hyprland/config/monitors.lua");
        namesIn = text: map (c: c.name) (outputs.fromHyprlandLua [ text ]);
      in {
        candidates = outputs.fromHyprlandLua [ repoLua hyprCustomLua ];
        declared = { repoNames = namesIn repoLua; customNames = namesIn hyprCustomLua; };
      }
    else { candidates = [ ]; declared = { repoNames = [ ]; customNames = [ ]; }; };

  # Noctalia wants connector names (DP-1), not "Make Model Serial".
  connectors = builtins.filter (c: outputs.looksLikeConnector c.name) compositor.candidates;

  screen = outputs.resolve {
    candidates =
      # A name you set yourself is looked up among all screens.
      if cfg.output.name != null then connectors
      else outputs.preferOwn ({ candidates = connectors; } // compositor.declared);
    explicit = { inherit (cfg.output) name width height; };
  };

  usesOutput = builtins.any
    (n: lib.hasSuffix ".nix" n && builtins.isFunction (import (templateDir cfg.template + "/${n}")))
    templateSources;

  # Floats, like the TOML Noctalia itself writes for positions and sizes.
  templateArgs = {
    inherit lib;
    output = {
      inherit (screen) name;
      width = screen.width * 1.0;
      height = screen.height * 1.0;
      # the other screens, for per-monitor bar settings
      others = lib.remove screen.name (map (c: c.name) connectors);
    };
  };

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
    # Overview: start typing to open the launcher, and close the overview when an app
    # is launched from it (see docs.noctalia.dev/noctalia/compositor-settings/umbriel).
    shell.umbriel_overview_type_to_launch_enabled = true;
    shell.umbriel_overview_close_on_launch_enabled = true;
  };

  defaults = lib.recursiveUpdate
    (lib.optionalAttrs cfg.brandingDefaults brandingDefaults)
    compositorDefaults;

  declared =
    templateFiles
    // lib.optionalAttrs (cfg.settings != { }) {
      "99-roudix-settings.toml" = tomlFormat.generate "99-roudix-settings.toml" cfg.settings;
    };

  # file name (relative to ~/.config/noctalia/) -> store path
  files =
    lib.optionalAttrs (defaults != { }) {
      "00-roudix-defaults.toml" = tomlFormat.generate "00-roudix-defaults.toml" defaults;
    }
    // declared
    # Not in `declared`: flipping a toggle only resets that one setting.
    // lib.optionalAttrs (featureSettings != { }) {
      "98-roudix-features.toml" = tomlFormat.generate "98-roudix-features.toml" featureSettings;
    };

  # Changes when the template or your settings change. The defaults file is
  # left out on purpose: it embeds the branding store path, which changes with
  # unrelated updates and must not reset anything.
  # `guiOwned` is left out too: keeping one more section must not reset the rest.
  signature = builtins.hashString "sha256" (builtins.unsafeDiscardStringContext
    (lib.concatStringsSep "\n"
      (lib.mapAttrsToList (n: p: "${n}=${p}") declared)));

  # What gets copied in "unmanaged" mode (normal files, mode 0644).
  seedDir = pkgs.linkFarm "noctalia-seed"
    (lib.mapAttrsToList (name: path: { inherit name path; }) files);

  apply = pkgs.writers.writePython3Bin "roudix-noctalia-apply"
    {
      libraries = [ pkgs.python3Packages.tomli-w ];
      doCheck = false;
    }
    (builtins.readFile ./apply.py);
  # Home Manager's activation runs with a minimal PATH (no git): apply.py shells out to
  # git to repair plugin-source clones, so give it one.
  applyWrapped = pkgs.symlinkJoin {
    name = "roudix-noctalia-apply";
    paths = [ apply ];
    nativeBuildInputs = [ pkgs.makeWrapper ];
    postBuild = ''
      wrapProgram $out/bin/roudix-noctalia-apply \
        --prefix PATH : ${lib.makeBinPath [ pkgs.git ]}
    '';
  };
  applyBin = "${applyWrapped}/bin/roudix-noctalia-apply";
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

        Your own templates go in modules/home/noctalia-templates/<name>/
        (gitignored), as *.toml or *.nix files.
      '';
    };

    features = lib.mapAttrs
      (_: what: lib.mkOption {
        type = lib.types.nullOr lib.types.bool;
        default = null;
        description = "Turn ${what} on or off. null: whatever the template says.";
      })
      {
        dock = "the dock";
        desktopWidgets = "the desktop widgets";
        lockscreenWidgets = "the lock screen widgets";
        screenCorners = "the rounded screen corners";
      };

    cornerRadius = lib.mkOption {
      type = lib.types.nullOr (lib.types.ints.between 0 40);
      default = null;
      example = 4;
      description = ''
        Corner radius of the bar, its capsules, the dock and the panels, on top
        of the template. 0 is square. null: whatever the template says.
      '';
    };

    syncWindowRadius = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        Give windows the same corner radius as the bar (Noctalia shell,
        "home-manager" mode). false: windows keep Roudix's square corners, or
        what your *-custom.nix sets. A radius changed in Noctalia's own
        Settings is not seen here.
      '';
    };

    windowRadius = lib.mkOption {
      type = lib.types.int;
      internal = true;
      readOnly = true;
      description = "Window radius read by the compositor modules.";
    };

    systemMonitor = lib.mkOption {
      type = lib.types.listOf (lib.types.enum (builtins.attrNames monitorStats));
      default = [ ];
      example = [ "cpu" "cpu_temp" "ram" "gpu" ];
      description = "System monitors added to the center of the bar, in this order.";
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
        type = lib.types.nullOr lib.types.str;
        default = null;
        example = "HDMI-A-1";
        description = ''
          Screen the desktop and lock screen widgets of a template ("lysec")
          are placed on, by connector name (`wlr-randr`). null: read from your
          compositor configuration, *-custom.nix files included.
        '';
      };
      width = lib.mkOption {
        type = lib.types.nullOr lib.types.ints.positive;
        default = null;
        description = ''
          Logical width of that screen (mode divided by scale). null: read
          from your compositor configuration.
        '';
      };
      height = lib.mkOption {
        type = lib.types.nullOr lib.types.ints.positive;
        default = null;
        description = "Logical height of that screen. null: same as width.";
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

  config = lib.mkMerge [
    # Always defined: the compositor modules read it whatever the shell is.
    { roudix.noctalia.windowRadius = if syncWindows then barRadius else 0; }

    (lib.mkIf active (lib.mkMerge [
    # Hyprland reads Lua: loaded before your own config/custom.lua.
    (lib.mkIf (desktopType == "hyprland" && syncWindows) {
      xdg.configFile."hypr/config/nix-radius.lua".text = ''
        hl.config({ decoration = { rounding = ${toString barRadius} } })
      '';
    })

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
          --seed ${seedDir} --gui-owned ${lib.concatStringsSep "," cfg.guiOwned} \
          --overrides ${lib.escapeShellArg overridesJson}
      '';
    }

    # ── `roudix-noctalia-save <name>`: current setup -> your own template
    {
      home.packages = [
        (pkgs.writeShellScriptBin "roudix-noctalia-save" ''
          exec ${applyBin} save "$@"
        '')
      ];
    }

    # ── widgets on a screen: say so when it can't be right
    (lib.mkIf usesOutput {
      warnings =
        lib.optional (screen.source == "fallback") ''
          roudix.noctalia: no resolution found for the widgets' screen, using
          ${screen.name} ${toString screen.width}x${toString screen.height}. Set roudix.noctalia.output.
        ''
        ++ lib.optional
          (cfg.output.name == null
            && builtins.length connectors != builtins.length compositor.candidates) ''
          roudix.noctalia: screens declared as "Make Model Serial" are ignored,
          Noctalia needs connector names. Set roudix.noctalia.output.name.
        '';

      # Evaluation can't see the hardware: check what is plugged in now.
      home.activation.noctaliaScreenCheck = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
        if ${pkgs.gnugrep}/bin/grep -qsx connected /sys/class/drm/card*-*/status \
          && ! ${pkgs.gnugrep}/bin/grep -qsx connected /sys/class/drm/card*-${lib.escapeShellArg screen.name}/status; then
          echo "noctalia: the widgets are set for screen "${lib.escapeShellArg screen.name}", which is not connected." >&2
          echo "noctalia: pick yours in Roudix Customizer > Noctalia, or set roudix.noctalia.output." >&2
        fi
      '';
    })

    # ── wallpaper folder: only created, never filled or emptied
    (lib.mkIf cfg.brandingDefaults {
      home.activation.noctaliaWallpaperDir = lib.hm.dag.entryAfter
        [ "writeBoundary" ] ''
        run mkdir -p "${wallpaperDir}"
      '';
    })
    ]))
  ];
}
