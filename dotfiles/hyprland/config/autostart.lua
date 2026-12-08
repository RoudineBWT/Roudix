-- Roudix autostart.
-- Noctalia/Caelestia are compositor-owned. DMS is owned by its systemd user service.
local shell = os.getenv("ROUDIX_HYPR_SHELL") or "noctalia"

hl.on("hyprland.start", function()
    hl.exec_cmd("dbus-update-activation-environment --systemd --all")

    if shell == "noctalia" then
        hl.exec_cmd("noctalia")
    elseif shell == "caelestia" then
        hl.exec_cmd("caelestia-shell")
    end

    if os.getenv("ROUDIX_HYPR_START_DISCORD") == "1" then
        hl.exec_cmd("discord")
    end

    -- roudix.rgb = "openrgb" (comme mangowc/default.nix)
    if os.getenv("ROUDIX_HYPR_START_OPENRGB") == "1" then
        hl.exec_cmd("openrgb")
    end
end)
