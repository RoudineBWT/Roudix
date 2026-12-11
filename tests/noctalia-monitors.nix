# nix-instantiate --eval --strict tests/noctalia-monitors.nix   # prints true
let
  m = import ../modules/home/desktop/noctalia/_monitors.nix;
  stats = { cpu = "cpu_usage"; cpu_temp = "cpu_temp"; ram = "ram_used"; gpu = "gpu_usage"; gpu_temp = "gpu_temp"; };
  wanted = builtins.attrNames stats;
  ok = name: cond: if cond then true else throw "FAIL: ${name}";
  missing = bar: widgets: m.missing { inherit bar widgets wanted stats; };

  roudix = import ../modules/home/desktop/noctalia/templates/roudix/30-bar.nix;
  roudixWidgets = (import ../modules/home/desktop/noctalia/templates/roudix/35-widgets.nix).widget;
  bar = builtins.head (builtins.filter builtins.isAttrs (builtins.attrValues roudix.bar));
in
builtins.all (x: x) [
  (ok "roudix template: only gpu usage is missing" (missing bar roudixWidgets == [ "gpu" ]))
  (ok "empty bar: everything is added" (missing { } { } == wanted))
  (ok "a saved template already holding them: nothing added twice"
    (missing { center = map (n: "roudix_${n}") wanted; }
      (builtins.listToAttrs (map (n: { name = "roudix_${n}"; value = { type = "sysmon"; stat = stats.${n}; }; }) wanted)) == [ ]))
]
