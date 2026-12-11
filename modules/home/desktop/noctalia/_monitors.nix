# Which of the monitors you asked for are not already shown on a bar?
# A template (Roudix's has cpu, temp, ram and gpu temp) or a saved one must not
# get the same monitor twice. Builtins only: see tests/noctalia-monitors.nix.
let
  # Noctalia's named widgets that need no definition
  aliases = { cpu = "cpu_usage"; temp = "cpu_temp"; ram = "ram_used"; };
  # two ways of showing the same thing
  same = stat: if stat == "ram_pct" then "ram_used" else stat;

  # the stat a widget shows, null if it is not a system monitor
  statOf = widgets: name:
    let
      def = widgets.${name} or { };
      type = def.type or name;
    in
    if type == "sysmon" then same (def.stat or "cpu_usage")
    else if aliases ? ${type} then same (def.stat or aliases.${type})
    else null;

  # every widget of a bar, capsule groups opened
  widgetsOn = bar:
    let
      listed = (bar.start or [ ]) ++ (bar.center or [ "clock" ]) ++ (bar.end or [ ]);
      members = entry:
        builtins.concatMap
          (g: if "group:${g.id or ""}" == entry then g.members or [ ] else [ ])
          (bar.capsule_group or [ ]);
    in
    builtins.concatMap
      (e: if builtins.substring 0 6 e == "group:" then members e else [ e ])
      listed;
in
{
  # wanted: names from systemMonitor; stats: name -> Noctalia stat
  missing = { bar, widgets, wanted, stats }:
    let shown = map (statOf widgets) (widgetsOn bar); in
    builtins.filter (m: !(builtins.elem stats.${m} shown)) wanted;
}
