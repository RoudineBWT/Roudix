# Offline test of modules/home/desktop/noctalia/_outputs.nix: how the screen a
# Noctalia template is laid out for is read from the compositor configuration.
#   nix-instantiate --eval --strict tests/noctalia-outputs.nix   # prints true
#
# The inputs below are the shapes of what each compositor module evaluates to
# (modules/home/desktop/<compositor>/_output.nix), plus the kind of override a
# *-custom.nix adds on top.
let
  o = import ../modules/home/desktop/noctalia/_outputs.nix;
  ok = name: cond: if cond then true else throw "FAIL: ${name}";

  first = cands: (o.pick cands);
  one = r: { inherit (r) name width height; };

  # ── niri: DP-3 1080p + DP-1 1440p, as in niri/_output.nix ──────────────────
  niri = {
    DP-3 = { mode = { width = 1920; height = 1080; refresh = 165.001; }; scale = 1.0; };
    DP-1 = { mode = { width = 2560; height = 1440; refresh = 240.0; }; scale = 1.0; variable-refresh-rate = "on-demand"; };
  };

  # ── umbriel: same screens, DP-1 flagged as the main one ────────────────────
  umbriel = {
    DP-1 = { mode = "2560x1440@240.000"; scale = 1; focus_at_startup = true; };
    DP-3 = { mode = "1920x1080@165.001"; scale = 1; };
  };

  # ── mango: monitor_rule strings ────────────────────────────────────────────
  mango = [
    "name:^DP-3$,width:1920,height:1080,refresh:165,x:0,y:180,scale:1,vrr:0,rr:0"
    "name:^DP-1$,width:2560,height:1440,refresh:240,x:1920,y:0,scale:1,vrr:1,rr:0"
  ];

  # ── hyprland: config/monitors.lua, then what hyprland-custom.nix writes ────
  luaRepo = ''
    -- Monitor config synced from niri/_output.nix
    -- hl.monitor({ output = "DP-9", mode = "7680x4320@60", position = "0x0", scale = 1 })
    hl.monitor({
        output   = "DP-3",
        mode     = "1920x1080@165",
        position = "0x0",
        scale    = 1,
        vrr      = 0,
    })

    hl.monitor({
        output   = "DP-1",
        mode     = "2560x1440@240",
        position = "1920x0",
        scale    = 1,
        vrr      = 2,
    })
  '';
  luaCustom = ''
    -- Example: change a monitor's mode
    hl.monitor({ output = "DP-1", mode = "3840x2160@144", position = "1920x0", scale = 1.5 })
  '';

  names = cands: map (c: c.name) cands;
  has = name: cands: o.byName name cands != null;
in
builtins.all (x: x) [
  # ── niri ───────────────────────────────────────────────────────────────────
  (ok "niri: both screens read" (builtins.length (o.fromNiri niri) == 2))
  (ok "niri: biggest screen is the main one" (one (o.resolve { candidates = o.fromNiri niri; explicit = { name = null; width = null; height = null; }; })
    == { name = "DP-1"; width = 2560; height = 1440; }))
  (ok "niri: focus-at-startup beats size"
    ((first (o.fromNiri (niri // { DP-3 = niri.DP-3 // { focus-at-startup = true; }; }))).name == "DP-3"))
  (ok "niri: a custom mkForce'd mode is what gets used"
    (let patched = niri // { DP-1 = niri.DP-1 // { mode = { width = 3840; height = 2160; refresh = 144.0; }; }; }; in
     (first (o.fromNiri patched)).width == 3840))
  (ok "niri: scale 2 gives the logical size"
    (let c = first (o.fromNiri { DP-1 = { mode = { width = 3840; height = 2160; refresh = null; }; scale = 2.0; }; }); in
     c.width == 1920 && c.height == 1080))
  (ok "niri: fractional scale rounds"
    (let c = first (o.fromNiri { eDP-1 = { mode = { width = 2880; height = 1800; refresh = null; }; scale = 1.5; }; }); in
     c.width == 1920 && c.height == 1200))
  (ok "niri: a rotated screen swaps width and height"
    (let c = first (o.fromNiri { DP-2 = { mode = { width = 1920; height = 1080; refresh = null; }; transform.rotation = 90; }; }); in
     c.width == 1080 && c.height == 1920))
  (ok "niri: disabled screens and screens without a mode are skipped"
    (o.fromNiri { DP-2 = { enable = false; mode = { width = 1920; height = 1080; refresh = null; }; }; DP-4 = { mode = null; }; } == [ ]))
  (ok "niri: name option wins over the key"
    ((first (o.fromNiri { somekey = { name = "HDMI-A-1"; mode = { width = 1920; height = 1080; refresh = null; }; }; })).name == "HDMI-A-1"))

  # ── umbriel ────────────────────────────────────────────────────────────────
  (ok "umbriel: focus_at_startup picks DP-1" ((first (o.fromUmbriel umbriel)).name == "DP-1"))
  (ok "umbriel: refresh suffix is ignored" ((first (o.fromUmbriel umbriel)).height == 1440))
  (ok "umbriel: scale and quarter-turn transform"
    (let c = first (o.fromUmbriel { DP-1 = { mode = "3840x2160@60"; scale = 2; transform = "270"; }; }); in
     c.width == 1080 && c.height == 1920))
  (ok "umbriel: preferred mode means unknown, skipped"
    (o.fromUmbriel { DP-1 = { scale = 1; }; DP-2 = { mode = "preferred"; }; } == [ ]))

  # ── mango ──────────────────────────────────────────────────────────────────
  (ok "mango: both rules read" (builtins.length (o.fromMango mango) == 2))
  (ok "mango: biggest is DP-1" ((first (o.fromMango mango)).name == "DP-1"))
  (ok "mango: first rule for a name wins (mango applies the first match)"
    (let c = o.byName "DP-1" (o.fromMango (mango ++ [ "name:^DP-1$,width:3840,height:2160,scale:1" ])); in c.width == 2560))
  (ok "mango: a regex name is not an output" (o.fromMango [ "name:^DP-.*$,width:1920,height:1080" ] == [ ]))
  (ok "mango: rr 1 swaps, scale applies"
    (let c = first (o.fromMango [ "name:^DP-2$,width:3840,height:2160,scale:2,rr:1" ]); in c.width == 1080 && c.height == 1920))

  # ── hyprland (Lua) ─────────────────────────────────────────────────────────
  (ok "hyprland: both monitors read, commented example ignored"
    (let c = o.fromHyprlandLua [ luaRepo ]; in names c == [ "DP-1" "DP-3" ] || names c == [ "DP-3" "DP-1" ]))
  (ok "hyprland: no DP-9 from the comment" (!(has "DP-9" (o.fromHyprlandLua [ luaRepo ]))))
  (ok "hyprland: biggest is DP-1" ((first (o.fromHyprlandLua [ luaRepo ])).name == "DP-1"))
  (ok "hyprland: custom block replaces the repo's (3840x2160 at 1.5 = 2560x1440)"
    (let c = o.byName "DP-1" (o.fromHyprlandLua [ luaRepo luaCustom ]); in c.width == 2560 && c.height == 1440))
  (ok "hyprland: custom block with a bigger logical size"
    (let c = o.byName "DP-1" (o.fromHyprlandLua [ luaRepo (builtins.replaceStrings [ "1.5" ] [ "1" ] luaCustom) ]); in c.width == 3840))
  (ok "hyprland: a later preferred mode drops the earlier resolution"
    (!(has "DP-1" (o.fromHyprlandLua [ luaRepo ''hl.monitor({ output = "DP-1", mode = "preferred", position = "auto", scale = 1 })'' ]))))
  (ok "hyprland: a missing file / non-string is just empty" (o.fromHyprlandLua [ null "" ] == [ ]))
  (ok "hyprland: transform 1 swaps"
    (let c = first (o.fromHyprlandLua [ ''hl.monitor({ output = "DP-2", mode = "1920x1080@60", scale = 1, transform = 1 })'' ]); in c.width == 1080))

  # ── resolve ────────────────────────────────────────────────────────────────
  (ok "resolve: nothing known gives the fallback"
    (let r = o.resolve { candidates = [ ]; explicit = { name = null; width = null; height = null; }; }; in
     one r == o.fallback && r.source == "fallback"))
  (ok "resolve: all three set is taken as is"
    (let r = o.resolve { candidates = o.fromNiri niri; explicit = { name = "HDMI-A-1"; width = 1920; height = 1080; }; }; in
     one r == { name = "HDMI-A-1"; width = 1920; height = 1080; } && r.source == "options"))
  (ok "resolve: only the name set -> its size comes from the compositor"
    (let r = o.resolve { candidates = o.fromNiri niri; explicit = { name = "DP-3"; width = null; height = null; }; }; in
     one r == { name = "DP-3"; width = 1920; height = 1080; } && r.source == "compositor"))
  (ok "resolve: only the size set -> the name is the main screen's"
    (let r = o.resolve { candidates = o.fromNiri niri; explicit = { name = null; width = 1000; height = 500; }; }; in
     r.name == "DP-1" && r.width == 1000 && r.height == 500))
  (ok "resolve: an unknown name falls back for the size"
    (let r = o.resolve { candidates = o.fromNiri niri; explicit = { name = "DP-7"; width = null; height = null; }; }; in
     r.name == "DP-7" && r.width == 2560 && r.source == "fallback"))

  # ── screens added by a -custom.nix ─────────────────────────────────────────
  (ok "custom: a screen the repo doesn't have wins over the repo's bigger one"
    (let c = o.fromNiri (niri // { eDP-1 = { mode = { width = 1920; height = 1200; refresh = null; }; }; });
     in (o.pick (o.preferOwn { candidates = c; repoNames = [ "DP-1" "DP-3" ]; customNames = [ "eDP-1" ]; })).name == "eDP-1"))
  (ok "custom: tweaking a repo screen keeps the main one"
    ((o.pick (o.preferOwn { candidates = o.fromNiri niri; repoNames = [ "DP-1" "DP-3" ]; customNames = [ "DP-3" ]; })).name == "DP-1"))

  # ── connector names ────────────────────────────────────────────────────────
  (ok "connector names" (builtins.all o.looksLikeConnector [ "DP-1" "HDMI-A-1" "eDP-1" "DVI-D-1" "Virtual-1" "DP-1-2" ]))
  (ok "identities are not connectors"
    (!(builtins.any o.looksLikeConnector [ "Lenovo Group Limited Legion 27Q-10 UNA07260" "HKC 24E4" "" ])))
]