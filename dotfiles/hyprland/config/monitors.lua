-- Monitor config synced from niri/_output.nix
-- Run `hyprctl monitors` to verify output names match
-- VRR : comme niri, seulement sur le Legion (DP-1, plein écran uniquement) ;
-- le HKC (DP-3) reste sans VRR. Valeur globale de repli : config/misc.lua.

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
