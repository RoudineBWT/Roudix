# Which screen are the widgets of a Noctalia template laid out for?
#
# Templates that place things on a screen (lysec's desktop and lock screen
# widgets) need that screen's connector name and size. Instead of asking you to
# type them, they are read from the compositor configuration that is actually
# evaluated, which already contains your personal overrides: whatever you put
# in niri-custom.nix / umbriel-custom.nix / mango-custom.nix / hyprland-custom.nix
# is merged into it, so a resolution changed there is picked up here too.
#
#   niri      programs.niri.settings.outputs.<name>.{mode,scale,transform,focus-at-startup}
#   umbriel   programs.umbriel.settings.output.<name>.{mode,scale,transform,focus_at_startup}
#   mangowc   wayland.windowManager.mango.settings.monitor_rule  ("name:^DP-1$,width:...")
#   hyprland  hl.monitor({ ... }) in config/monitors.lua + your hyprland-custom.nix
#
# Sizes are LOGICAL (mode / scale, width and height swapped for a rotated
# screen): that is the coordinate space Noctalia places widgets in.
#
# The main screen is the one flagged focus-at-startup, else the biggest one.
# Builtins only (no nixpkgs), so tests/noctalia-outputs.nix can run it offline.
let
  inherit (builtins)
    attrNames concatMap elem elemAt filter floor foldl' fromJSON head isAttrs
    isList isString listToAttrs map match sort split;

  nameValue = name: value: { inherit name value; };
  splitOn = sep: s: filter isString (split sep s);

  # "12" / "1.25" -> number, anything else -> null
  num = s:
    if isString s && match "(0|[1-9][0-9]*)(\\.[0-9]+)?" s != null then fromJSON s else null;

  # "2560x1440@240.000" / "2560x1440" -> { w; h }, "preferred" & co -> null
  parseMode = s:
    let m = if isString s then match "([1-9][0-9]*)x([1-9][0-9]*)(@.*)?" s else null; in
    if m == null then null
    else { w = fromJSON (elemAt m 0); h = fromJSON (elemAt m 1); };

  # One screen, in logical pixels.
  mk = { name, w, h, scale ? null, swap ? false, focus ? false }:
    let
      s = if scale == null || scale <= 0 then 1.0 else scale * 1.0;
      pw = if swap then h else w;
      ph = if swap then w else h;
      round = n: floor (n * 1.0 / s + 0.5);
    in
    { inherit name focus; width = round pw; height = round ph; };

  # Same output defined twice: the last one wins (Hyprland), or the first one
  # (Mango applies the first matching rule).
  lastWins = xs: foldl' (acc: x: acc // { ${x.name} = x; }) { } xs;
  firstWins = xs: foldl' (acc: x: if acc ? ${x.name} then acc else acc // { ${x.name} = x; }) { } xs;
  values = set: map (n: set.${n}) (attrNames set);

  # ── niri ─────────────────────────────────────────────────────────────────
  fromNiri = outputs:
    concatMap
      (key:
        let
          o = outputs.${key};
          mode = o.mode or null;
          rotation = (o.transform or { }).rotation or 0;
        in
        if (o.enable or true) == false || !(isAttrs mode) || !(mode ? width && mode ? height) then [ ]
        else [
          (mk {
            name = if (o.name or null) == null then key else o.name;
            w = mode.width;
            h = mode.height;
            scale = o.scale or null;
            swap = rotation == 90 || rotation == 270;
            focus = o.focus-at-startup or false;
          })
        ])
      (attrNames outputs);

  # ── umbriel ──────────────────────────────────────────────────────────────
  fromUmbriel = outputs:
    concatMap
      (key:
        let
          o = outputs.${key};
          m = parseMode (o.mode or null);
          transform = toString (o.transform or "normal");
        in
        if m == null then [ ]
        else [
          (mk {
            name = key;
            inherit (m) w h;
            scale = o.scale or null;
            swap = match "(flipped-)?(90|270)" transform != null;
            focus = o.focus_at_startup or false;
          })
        ])
      (attrNames outputs);

  # ── mangowc ──────────────────────────────────────────────────────────────
  # "name:^DP-1$,width:2560,height:1440,refresh:240,x:1920,y:0,scale:1,vrr:1,rr:0"
  # `rr` is a wl_output transform: odd values are a quarter turn.
  parseMangoRule = rule:
    let
      kv = listToAttrs (concatMap
        (p:
          let m = match "([a-z_]+):(.*)" p; in
          if m == null then [ ] else [ (nameValue (elemAt m 0) (elemAt m 1)) ])
        (splitOn "," rule));
      # a regex like "DP-.*" is not one output: skipped
      name = if kv ? name then match "\\^?([A-Za-z0-9_-]+)\\$?" kv.name else null;
      int = k: if kv ? ${k} && match "[1-9][0-9]*" kv.${k} != null then fromJSON kv.${k} else null;
      w = int "width";
      h = int "height";
    in
    if name == null || w == null || h == null then [ ]
    else [
      (mk {
        name = head name;
        inherit w h;
        scale = if kv ? scale then num kv.scale else null;
        swap = elem (kv.rr or "0") [ "1" "3" "5" "7" ];
      })
    ];

  fromMango = rules: values (firstWins (concatMap parseMangoRule rules));

  # ── hyprland (Lua) ───────────────────────────────────────────────────────
  stripLuaComments = text:
    builtins.concatStringsSep "\n"
      (filter (l: match "[ \t]*--.*" l == null) (splitOn "\n" text));

  luaBlocks = text:
    concatMap (x: if isList x then [ (head x) ] else [ ])
      (split "hl[.]monitor[(][{]([^}]*)[}][)]" (stripLuaComments text));

  luaStr = key: body:
    let m = match ".*[^A-Za-z_]${key}[ \t]*=[ \t]*\"([^\"]*)\".*" "\n${body}"; in
    if m == null then null else head m;
  luaNum = key: body:
    let m = match ".*[^A-Za-z_]${key}[ \t]*=[ \t]*([0-9.]+).*" "\n${body}"; in
    if m == null then null else num (head m);

  # Several Lua sources, in load order (the repo's monitors.lua, then yours).
  # A later hl.monitor() on the same output replaces the earlier one, even when
  # it gives no usable resolution ("preferred"): then nothing is known for it.
  fromHyprlandLua = texts:
    let
      entries = concatMap
        (text: concatMap
          (body:
            let out = luaStr "output" body; in
            if out == null then [ ] else [{
              name = out;
              cand =
                let m = parseMode (luaStr "mode" body); in
                if m == null then null
                else mk {
                  name = out;
                  inherit (m) w h;
                  scale = luaNum "scale" body;
                  swap = elem (luaNum "transform" body) [ 1 3 5 7 ];
                };
            }])
          (luaBlocks (if isString text then text else "")))
        texts;
    in
    filter (c: c != null) (map (e: e.cand) (values (lastWins entries)));

  # ── choosing ─────────────────────────────────────────────────────────────
  # focus-at-startup first, else the biggest; ties go to the first by name.
  pick = cands:
    let
      sorted = sort (a: b: a.name < b.name) cands;
      focused = filter (c: c.focus) sorted;
      area = c: c.width * c.height;
    in
    if focused != [ ] then head focused
    else foldl' (best: c: if best == null || area c > area best then c else best) null sorted;

  byName = name: cands:
    let m = filter (c: c.name == name) cands; in
    if m == [ ] then null else head m;

  # A -custom.nix that declares a screen the repo doesn't know (a laptop's
  # eDP-1...) means the repo's screens are probably not yours: choose among the
  # screens your file declares. A file that only tweaks the repo's screens
  # changes nothing about which one is the main one.
  preferOwn = { candidates, repoNames, customNames }:
    if filter (n: !(elem n repoNames)) customNames == [ ] then candidates
    else
      let own = filter (c: elem c.name customNames) candidates; in
      if own == [ ] then candidates else own;

  # Used only when nothing could be read from the compositor configuration.
  fallback = { name = "DP-1"; width = 2560; height = 1440; };

  # explicit = { name; width; height }, each null when you did not set it.
  # Whatever you set wins; the rest comes from the screen it designates (or the
  # main one), then from the fallback. `source` says where the values came from:
  #   "options"     you set all three
  #   "compositor"  at least one value was read from the compositor config
  #   "fallback"    nothing could be read: the defaults above fill the gaps
  resolve = { candidates, explicit }:
    let
      chosen =
        if explicit.name != null then byName explicit.name candidates
        else pick candidates;
      from = key:
        if explicit.${key} != null then explicit.${key}
        else if chosen != null then chosen.${key}
        else fallback.${key};
      allSet = explicit.name != null && explicit.width != null && explicit.height != null;
    in
    {
      name = from "name";
      width = from "width";
      height = from "height";
      source =
        if allSet then "options"
        else if chosen != null then "compositor"
        else "fallback";
    };

  # DP-1, HDMI-A-1, eDP-1, DP-1-2 (MST), Virtual-1...: connector names, as
  # opposed to a "Make Model Serial" identity.
  looksLikeConnector = name: match "[A-Za-z0-9]+(-[A-Za-z])?(-[0-9]+)+" name != null;
in
{
  inherit fromNiri fromUmbriel fromMango fromHyprlandLua pick byName resolve
    fallback looksLikeConnector preferOwn;
}