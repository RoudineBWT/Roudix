{ ... }:
{
  wayland.windowManager.mango.settings.monitor_rule = [
    "name:^DP-3$,width:1920,height:1080,refresh:165,x:0,y:180,scale:1,vrr:0,rr:0"
    # vrr:1 so the vrr_only_fullscreen rules in _rules-gaming.nix can actually
    # engage VRR (with vrr:0 they were no-ops). If the panel flickers, set back to 0.
    "name:^DP-1$,width:2560,height:1440,refresh:240,x:1920,y:0,scale:1,vrr:1,rr:0"
  ];
}
