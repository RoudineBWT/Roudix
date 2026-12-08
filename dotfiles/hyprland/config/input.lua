-- Portés depuis dotfiles/niri-noc-v5/cfg/input.kdl

hl.config({
    input = {
        kb_layout  = KB_LAYOUT or "us", -- from roudix.keyboardLayout (config/nix-apps.lua)
        kb_variant = KB_VARIANT or "intl",
        numlock_by_default = true,
        accel_profile = "flat",
        follow_mouse = 1, -- focus-follows-mouse, comme dans ton niri
        touchpad = {
            natural_scroll = true, -- niri/_input.nix : natural-scroll (tap-to-click est déjà actif par défaut)
        },
    },
    binds = {
        workspace_back_and_forth = true, -- niri : workspace-auto-back-and-forth
    },
})

-- Gestes tactiles
hl.gesture({ fingers = 4, direction = "horizontal", action = "workspace" })
hl.gesture({ fingers = 3, direction = "down",       action = "close" })
hl.gesture({ fingers = 3, direction = "up",         action = "fullscreen" })
hl.gesture({ fingers = 3, direction = "left",       action = "float" })
