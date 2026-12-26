## _animation.nix — Umbriel: [animation] and its per-event sub-tables.
##
## niri has no equivalent granular animation system, so these settings
## are Umbriel-specific, chosen to be subtle and consistent with each other.
##
## Two selectable effect setups (roudix.umbriel.effects, declared in
## modules/system/desktop/umbriel.nix):
##   "none"             — clean: no shader, no [effects]; every animation falls
##                        back to Umbriel's built-in one (see `noEffects` below)
##   "roudix"           — subtle default (_effects/roudix/)
##   "roudix-plus"      — "roudix" + original shaders: accent border, cursor
##                        halo, workspace/layer/focus transitions
##                        (_effects/roudix-plus/). Follows the Noctalia palette.
##   "roudix-wobbly"    — "roudix-plus" + a light jelly wobble when windows
##                        move/re-tile and real drag physics (windows_drag).
##   "roudix-aurora"    — "roudix-plus" with a different border: one thin,
##                        slightly irregular stem (Sakura-like line, no leaves)
##                        through which a Peach/Maroon light flows (no comet),
##                        tiny light-driven snowflake glints, a faint inner
##                        glow, and a "zip" of light around the border on focus
##                        (aurora.glsl, aurora-inner.glsl, focus-zip.glsl).
##                        Follows the Noctalia palette.
##   "roudix-logo"      — "roudix-plus" + windows open/close through the Roudix
##                        logo shape (_effects/roudix-plus/logo.glsl). Fixed
##                        Roudix palette colors = the logo's own Peach/Maroon.
##   "roudix-logo-wobbly" — the same + the jelly wobble of "roudix-wobbly".
##   "roudix-orbit"     — "roudix-plus" with a different border: a "snowflake
##                        braid" (two interlaced Peach/Maroon strands, logo-
##                        shaped glints, a comet with a snowflake flare), its
##                        inner glow on the window edge and light spill, plus a
##                        short sweep on focus change (orbit.glsl,
##                        orbit-inner.glsl, focus-sweep.glsl). Follows the
##                        Noctalia palette.
##   "roudix-full"      — everything: logo open/close + jelly wobble + the
##                        aurora border with its focus zip, a glide workspace switch
##                        (workspace-glide.glsl) and a richer scratchpad
##                        (scratchpad-plus.glsl). Fixed Roudix palette colors
##                        (the logo needs them).
##   "roudix-full-noctalia" — same as "roudix-full" (logo + wobble + aurora border
##                        + focus zip) but WITHOUT the forced Mocha colors: every
##                        shader reads [colors] from Noctalia's included
##                        noctalia.toml, so it follows the active Noctalia
##                        scheme/wallpaper. The logo outline then takes
##                        accent_primary / accent_secondary instead of Peach/Maroon.
##   "roudix-supernova" — a full theme of its own (_effects/roudix-supernova/):
##                        star-blast open / ember implosion close, shockwave
##                        workspace reveal, corona border + focus flash,
##                        iris scratchpad, panel glint, colour split on move,
##                        stardust pointer wake. Roudix oranges.
##   "roudix-supernova-noctalia" — the same, following the Noctalia palette.
##   "sakura-overdrive" — Ly-sec's full shader suite: animated border, screen
##                        and cursor effects + per-event animations
##                        (_effects/sakura-overdrive/, from Ly-sec/nixos).
##                        Its presets read Umbriel's palette, supplied by the
##                        Noctalia include, so it only looks right on Noctalia.
##
## Drag physics tuning (umbriel e045d63): `windows_drag` (used by the wobbly
## and sakura setups with `physics = true`) also takes stiffness (36.0,
## 1..10000), damping (6.5, 1..100), coupling (100.0), pointer_response (2.0,
## 0..10), max_displacement_px (200.0, 1..4000) and settle_after_pause_s
## (0.25, 0.1..5). Defaults are the values the simulation shipped with, so
## nothing is set here; override from umbriel-custom.nix with lib.mkForce.
##
## Docs: https://docs.noctalia.dev/umbriel/animation/
{ lib, pkgs, osConfig, ... }:
let
  setup = osConfig.roudix.umbriel.effects or "roudix";

  # ── Roudix palette (fixed colors) ────────────────────────────────
  # Used by the setups that must not follow the wallpaper (roudix-logo*,
  # roudix-full: the logo IS Roudix primary + secondary). Presets with
  # `palette = true` read [colors].accent_primary, accent_secondary, warning
  # and error (umbriel_palette_at 0.0/0.25/0.5/0.75). Values in the main config
  # override the ones Noctalia's included file provides.
  mocha = {
    accent_primary   = "#ff8c42"; # Roudix primary
    accent_secondary = "#f2b05e"; # Roudix secondary
    warning          = "#ffc878"; # Roudix bright yellow
    error            = "#ff8c42"; # Roudix primary
  };

  sakuraSrc = ./_effects/sakura-overdrive;

  # Config of the sakura-overdrive setup.
  sakuraCommon = {
    appearance.outer_border_width = 0;
    effects = {
      border = "sakura-vine";
      window = "";
      screen = "sakura-dream";
      cursor = "mahou-twinkle";
      max_fps = 60;
      in_capture = false;
    };
    animation = {
      beziers = {
        window_flow = [ 0.20 0.75 0.25 1.0 ];
      };
      windows_in = {
        effect = "sakura-materialize";
        duration_ms = 620;
        curve = "linear";
      };
      windows_out = {
        effect = "sakura-materialize";
        duration_ms = 500;
        curve = "linear";
      };
      windows_move = {
        duration_ms = 240;
        curve = "window_flow";
        effect = "sakura-rush";
      };
      workspaces.effect = "sakura-shift";
      scratchpad.effect = "magic-summon";
      border = {
        enabled = true;
        duration_ms = 210;
        curve = "linear";
        effect = "sakura-focus";
      };
      windows_drag.physics = true;
    };
  };

  # Every effect.toml is copied to the store with its directory, so the
  # relative `shader = "x.glsl"` paths inside it resolve.
  setups = {
    none = {
      files = [ ];
      animation = { };
    };

    roudix = {
      files = [ "${./_effects/roudix}/effect.toml" ];
      animation = { };
    };

    # "roudix" + the roudix-plus presets. Light on purpose: one border, one
    # static cursor halo, three short post-process transitions. No screen
    # effect (it would disable direct scanout); roudix-vignette is opt-in.
    roudix-plus = {
      files = [
        "${./_effects/roudix}/effect.toml"
        "${./_effects/roudix-plus}/effect.toml"
      ];
      effects = {
        border = "roudix-edge";
        cursor = "roudix-halo";
        max_fps = 60;
      };
      animation = {
        workspaces.effect = "roudix-workspace";
        layers.effect = "roudix-layer";
        border.effect = "roudix-focus";
      };
    };

    # "roudix-plus" + wobbly windows: a damped jelly shader on windows_move
    # (_effects/roudix-plus/wobble.glsl) and the compositor's own spring
    # physics while dragging a window. Wobble strength: STRENGTH in wobble.glsl.
    roudix-wobbly = setups.roudix-plus // {
      animation = setups.roudix-plus.animation // {
        windows_move = {
          enabled = true;
          duration_ms = 350;
          curve = "snappy";
          effect = "roudix-wobble";
        };
        windows_drag.physics = true;
      };
    };

    # Windows open/close through the Roudix logo (logo.glsl, one shared
    # direction-aware shader). Colors are forced to Roudix palette because
    # the logo IS Roudix primary (#ff8c42) + secondary (#f2b05e); wallpaper colors would
    # make the outline stop matching it.
    roudix-logo = setups.roudix-plus // {
      colors = mocha;
      animation = setups.roudix-plus.animation // {
        windows_in = {
          enabled = true;
          duration_ms = 520;
          curve = "easeout";
          effect = "roudix-logo";
        };
        windows_out = {
          enabled = true;
          duration_ms = 400;
          curve = "easeout";
          effect = "roudix-logo";
        };
      };
    };

    roudix-logo-wobbly = setups.roudix-wobbly // {
      colors = mocha;
      animation = setups.roudix-wobbly.animation // {
        inherit (setups.roudix-logo.animation) windows_in windows_out;
      };
    };

    # Same as roudix-plus, but the border is the "orbit" one (snowflake braid + comet)
    # and focus changes trigger a short sweep around it.
    roudix-orbit = setups.roudix-plus // {
      effects = setups.roudix-plus.effects // { border = "roudix-orbit"; };
      animation = setups.roudix-plus.animation // {
        border = {
          enabled = true;
          duration_ms = 450;
          curve = "easeout";
          effect = "roudix-focus-sweep";
        };
      };
    };

    # Logo open/close + wobble (roudix-logo-wobbly) + the aurora border and its
    # focus zip (roudix-aurora). Colors stay Mocha, inherited from the logo. The
    # braid/comet border is still available as "roudix-orbit".
    #
    # It also gets its own workspace switch and scratchpad transitions (the other
    # setups keep roudix-workspace / roudix-scratchpad):
    #   workspaces → roudix-workspace-glide (workspace-glide.glsl): step-back +
    #                Peach/Maroon band of light following the move + edge glow
    #   scratchpad → roudix-scratchpad-plus (scratchpad-plus.glsl): rise + scale
    #                from the bottom, light sweep and accent rim, tighter close
    # Only `effect` / timings are set here: the rest of the event (enabled,
    # dim, blur…) still comes from baseAnimation. roudix-full-noctalia inherits
    # both. disabledEffects "transitions" / "scratchpad" still switch them off.
    roudix-full = setups.roudix-logo-wobbly // {
      effects = setups.roudix-logo-wobbly.effects // { border = "roudix-aurora"; };
      animation = setups.roudix-logo-wobbly.animation // {
        inherit (setups.roudix-aurora.animation) border;
        workspaces = {
          duration_ms = 300;
          curve = "easeout";
          effect = "roudix-workspace-glide";
        };
        scratchpad = {
          duration_ms = 260;
          curve = "easeout";
          effect = "roudix-scratchpad-plus";
        };
      };
    };

    # roudix-full, but the colors are NOT forced to Mocha: `colors` is dropped so
    # Umbriel keeps the [colors] provided by the included noctalia.toml. All the
    # shaders involved (logo, aurora, aurora-inner, halo) already read
    # umbriel_palette_at(), so they follow Noctalia as-is. Only needs Noctalia
    # as the shell (the include is only loaded when isNoctalia).
    roudix-full-noctalia = removeAttrs setups.roudix-full [ "colors" ];

    # roudix-plus with the "aurora" border: thin stem + flowing light + glints, and
    # a short zip of light around the border when a window gets focus.
    roudix-aurora = setups.roudix-plus // {
      effects = setups.roudix-plus.effects // { border = "roudix-aurora"; };
      animation = setups.roudix-plus.animation // {
        border = {
          enabled = true;
          duration_ms = 600;
          curve = "easeout";
          effect = "roudix-focus-zip";
        };
      };
    };

    # Supernova (_effects/roudix-supernova/): windows ignite from a star and
    # implode into embers, shockwave workspace reveal, corona border, stardust
    # pointer wake. Self-contained: does not build on roudix-plus. The shaders
    # that time themselves (supernova) use a linear curve.
    roudix-supernova = {
      files = [ "${./_effects/roudix-supernova}/effect.toml" ];
      colors = mocha;
      effects = {
        border = "roudix-supernova-corona";
        cursor = "roudix-supernova-stardust";
        max_fps = 60;
      };
      # Nebula behind Ghostty (nebula.glsl). disabledEffects "window" drops it.
      window_rule = [
        {
          match.app_id = "^com\\.mitchellh\\.ghostty$";
          backdrop_effect = "roudix-supernova-nebula";
        }
      ];
      animation = {
        windows_in = {
          duration_ms = 650;
          curve = "linear";
          effect = "roudix-supernova";
        };
        windows_out = {
          duration_ms = 480;
          curve = "linear";
          effect = "roudix-supernova";
        };
        windows_move.effect = "roudix-supernova-drift";
        windows_drag.physics = true;
        workspaces = {
          style = "reveal";
          duration_ms = 450;
          curve = "easeout";
          effect = "roudix-supernova-warp";
        };
        scratchpad = {
          duration_ms = 380;
          curve = "easeout";
          effect = "roudix-supernova-eclipse";
        };
        layers = {
          duration_ms = 260;
          effect = "roudix-supernova-flare";
        };
        border = {
          duration_ms = 500;
          curve = "easeout";
          effect = "roudix-supernova-pulse";
        };
      };
    };

    # Same, but colors follow the Noctalia palette.
    roudix-supernova-noctalia = removeAttrs setups.roudix-supernova [ "colors" ];

    sakura-overdrive = sakuraCommon // {
      files = [ "${sakuraSrc}/effect.toml" ];
    };
  };

  selected = setups.${setup} or (throw "unknown roudix.umbriel.effects: ${setup}");

  # roudix.umbriel.disabledEffects: switch parts of the selected setup off.
  # [effects] slots: "" = no effect (the default). Animation events: drop the
  # `effect` key so the event falls back to Umbriel's built-in animation.
  disabled = osConfig.roudix.umbriel.disabledEffects or [ ];
  off = name: builtins.elem name disabled;

  offSlots = lib.genAttrs (lib.filter off [ "border" "window" "screen" "cursor" ]) (_: "");

  stripEffect = events: anim:
    anim // lib.genAttrs (lib.filter (e: anim ? ${e}) events)
      # `style = "reveal"` needs a shader, so it goes away with the effect.
      (e: builtins.removeAttrs anim.${e} [ "effect" "style" ]);

  applyDisabled = anim:
    let
      a2 = if off "transitions" then stripEffect [ "workspaces" "layers" "border" ] anim else anim;
      a3 = if off "window-motion" then stripEffect [ "windows_in" "windows_out" "windows_move" ] a2 else a2;
      a4 = if off "window-motion" && a3 ? windows_drag
           then a3 // { windows_drag = a3.windows_drag // { physics = false; }; }
           else a3;
    in if off "scratchpad" then stripEffect [ "scratchpad" ] a4 else a4;

  # roudix.umbriel.cursorEffect: one of the Roudix cursor effects (_effects/
  # roudix-cursor), whatever the setup is. "default" keeps the setup's own
  # cursor slot. roudix.umbriel.disabledEffects = [ "cursor" ] still wins.
  cursorChoice = osConfig.roudix.umbriel.cursorEffect or "default";
  customCursor = cursorChoice != "default" && !(off "cursor");
  cursorPresets = {
    trail = "roudix-trail";
    shake = "roudix-shake";
    trail-shake = "roudix-trail-shake";
  };

  finalEffects = (selected.effects or { })
    // lib.optionalAttrs customCursor { cursor = cursorPresets.${cursorChoice}; }
    // offSlots;

  # "none": keep the timings/curves but drop every `effect` key, so each event
  # uses Umbriel's built-in animation and no shader file has to be loaded.
  noEffects = setup == "none";
  stripAllEffects = anim:
    lib.mapAttrs (_: v: if builtins.isAttrs v then builtins.removeAttrs v [ "effect" ] else v) anim;

  baseAnimation = {
    enabled = true;
    duration_ms = 250;
    curve = "easeout";

    windows_in = {
      enabled = true;
      duration_ms = 150;
      curve = "easeout";
      effect = "roudix-window-in"; # _effects/roudix/windows-in.glsl (replaces popin)
    };

    windows_out = {
      enabled = true;
      duration_ms = 150;
      curve = "easeout";
      effect = "roudix-window-out"; # _effects/roudix/windows-out.glsl (replaces fade)
    };

    windows_move = {
      enabled = true;
      duration_ms = 250;
      curve = "snappy";
    };

    workspaces = {
      enabled = true;
      duration_ms = 250;
      curve = "easeout";
    };

    overview = {
      enabled = true;
      duration_ms = 250;
      curve = "easeout";
    };

    # Applies to the 3 named scratchpads (misc/communication/music, see
    # _binds.nix and _rules.nix): a small fade + background dim, without
    # forcing size/state.
    # Umbriel 7b9ad2ed: animation.scratchpad only accepts the show/hide
    # transition + dim/blur now. The old `scale` / `maximize` / `fullscreen`
    # keys were removed (config warning "unknown key"); a scratchpad window's
    # size/position/fullscreen/maximize now come from its window rule
    # (default_floating_size[_px], default_position, default_fullscreen,
    # default_maximize_to_edges — see _rules.nix).
    scratchpad = {
      enabled = true;
      duration_ms = 200;
      curve = "easeout";
      effect = "roudix-scratchpad"; # _effects/roudix/scratchpad.glsl (slide+fade)
      dim = 0.5;
      blur = true;
      # Strength of the backdrop blur, 0.0 (none) to 1.0 (the full
      # [appearance.blur] strength). Only used while `blur` is true.
      blur_strength = 1.0;
    };

    border = {
      enabled = true;
      duration_ms = 150;
      curve = "easeout";
    };

    # No niri equivalent: slightly dims unfocused windows to reinforce
    # the current focus visually.
    dim_unfocused = {
      enabled = false;
      duration_ms = 200;
      curve = "easeout";
      dim = 0.15;
    };

    layers = {
      enabled = true;
      duration_ms = 200;
      curve = "easeout";
    };
  };
in
{
  programs.umbriel.settings = {
    # Required includes (effect presets). Noctalia's generated file is in
    # include.optional (see _include-noctalia.nix).
    include.files = selected.files
      ++ lib.optional customCursor "${./_effects/roudix-cursor}/effect.toml";
    animation = applyDisabled (lib.recursiveUpdate (if noEffects then stripAllEffects baseAnimation else baseAnimation) selected.animation);
  }
  // lib.optionalAttrs (selected ? window_rule && !(off "window")) { inherit (selected) window_rule; }
  // lib.optionalAttrs (selected ? appearance) { inherit (selected) appearance; }
  // lib.optionalAttrs (finalEffects != { }) { effects = finalEffects; }
  // lib.optionalAttrs (selected ? colors) { inherit (selected) colors; };
}
