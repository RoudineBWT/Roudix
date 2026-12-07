hl.config({
    dwindle = {
        preserve_split = true,
    },
    general = {
        gaps_in = 3,
        gaps_out = 9, -- correspond au `gaps 9` de layout.kdl
    },
    misc = {
        col = { splash = ROUDIX_ACCENT },
        middle_click_paste = false,
        enable_swallow = true,
        swallow_regex = "(ghostty|kitty|com\\.mitchellh\\.ghostty)",
        -- niri gère la VRR par sortie ("on-demand" sur le Legion 27Q-10 seulement).
        -- Valeur globale par défaut (écrans inconnus / portables) ; monitors.lua la
        -- surcharge par sortie via `vrr` (-1 = suivre ce global, 0 off, 1 on,
        -- 2 plein écran, 3 plein écran vidéo/jeu uniquement). vrr = 2 = "activé
        -- seulement en plein écran", le plus proche du comportement on-demand.
        vrr = 2,
        -- Pas de fond d'écran / logo Hyprland par défaut : le fond est géré par le
        -- shell (Noctalia/DMS/Caelestia), sinon le fond Hyprland clignote au démarrage.
        force_default_wallpaper = 0,
        disable_hyprland_logo = true,
        -- Mod+Shift+P éteint les écrans (DPMS) : sans ces deux options, rien ne les
        -- rallume (niri, lui, les réveille au moindre input).
        mouse_move_enables_dpms = true,
        key_press_enables_dpms = true,
    },
    -- direct_scanout=2 (repris de CachyOS) : laisse le compositeur bypasser le compositing
    -- pour les surfaces plein écran quand possible -> moins de latence en jeu/vidéo.
    render = {
        direct_scanout = 2,
    },
    xwayland = {
        force_zero_scaling = true,
    },
    ecosystem = {
        no_update_news = true,
        no_donation_nag = true,
    },
})
