-- Roudix Hyprland 0.55+ (Lua configuration)
-- Nix generates config/nix-plugins.lua so packaged plugins are loaded first.
require("config.nix-plugins")
-- Modularized for Roudix: common settings + common/apps/gaming rules + shell-specific binds.
require("config.colors")
require("config.defaults")
-- Généré par hyprland/default.nix depuis roudix.terminal / roudix.fileManager /
-- roudix.browser.* — TERMINAL/FILE_MANAGER/BROWSER/BROWSER_ALT/EXTRA_BROWSERS
-- réassignés ici gagnent sur config.defaults (pas de merge attrsOf à forcer
-- en Lua, contrairement à umbriel/niri/mangowc : la dernière affectation
-- l'emporte simplement). pcall : no-op silencieux si le fichier n'existe pas
-- encore (première évaluation avant que home-manager ne l'ait écrit).
pcall(require, "config.nix-apps")
require("config.animations")
require("config.autostart")
require("config.decorations")
require("config.environment")
require("config.input")
require("config.layout")
require("config.misc")
require("config.monitors")
require("config.workspaces")
require("config.binds.common")
require("config.rules.common")
require("config.rules.apps")
require("config.rules.gaming")
require("config.shell")
-- Noctalia's hyprland template (apply.sh) appends `require("noctalia")` here
-- unless that literal string is already present anywhere in this file. The
-- theme is loaded by config.nix-noctalia below, so this comment is only there
-- to keep the hook from editing this file: require("noctalia")
-- Couleurs Noctalia (matugen) live, écrites par Noctalia dans
-- ~/.config/hypr/noctalia.lua. pcall : no-op si le shell actif n'est pas
-- Noctalia (fichier jamais généré) ou si Noctalia n'a pas encore tourné.
pcall(require, "config.nix-noctalia")
-- Window corners following Noctalia's bar (roudix.noctalia.syncWindowRadius)
pcall(require, "config.nix-radius")

-- Surcharges personnelles (équivalent Hyprland de niri-custom.nix / umbriel-custom.nix /
-- mango-custom.nix) : ~/.config/hypr/config/custom.lua est écrit par
-- modules/home/hyprland-custom.nix (copie de hyprland-custom.nix.example, ignoré par git).
-- Chargé EN DERNIER : un hl.config() / hl.monitor() / hl.window_rule() ici passe après
-- ceux du dépôt. Le fichier est optionnel ; mais s'il existe et qu'il plante, on le
-- signale au lieu de l'avaler en silence comme le ferait un simple pcall.
local ok, err = pcall(require, "config.custom")
if not ok and not tostring(err):find("module 'config.custom' not found", 1, true) then
    local msg = tostring(err):gsub("[%c']", " "):sub(1, 220)
    hl.exec_cmd("hyprctl notify 3 10000 'rgb(ff5555)' 'config/custom.lua : " .. msg .. "'")
end
