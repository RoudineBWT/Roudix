<p align="center"><img src="io.roudix.config.svg" width="96" alt="Roudix Config"></p>

# roudix-config

GTK4/Adwaita app (with a terminal version) to configure Umbriel, Niri and
MangoWC on Roudix without writing Nix by hand.

![Screens page](../../assets/screenshot/roudix-config.png)

## What it does

| Page | What you change |
|------|-----------------|
| Appearance, Layout, Animations, Mouse/keyboard/cursor, Behavior | The compositor's settings |
| Screens | Arrangement, resolution, refresh rate, scale, orientation, VRR, workspaces |
| Rules | Window rules |
| Shortcuts | Key bindings |
| All options | Every setting the app knows about |
| File | The whole `-custom.nix` file |

Changes go to `modules/home/<compositor>-custom.nix` (`mango-custom.nix` for
MangoWC) in `~/.config/roudix`. **Save**, then **Rebuild** (`nh os switch`).

## Special workspaces (Umbriel)

A page to create temporary workspaces (`persistent = false`) or named scratchpads: show/hide shortcut, send-window shortcut,
app or command, floating or tiled, sticky, non-modal, hide when empty. The repo
keeps its own `misc` scratchpad (`Mod+Space`).

## Configuring another compositor

Pick it in the drop-down at the top of the sidebar, or run
`roudix-config-tui --wm niri` (`umbriel`, `niri`, `mangowc`). Your active
desktop is not changed: Nix only builds that compositor's config files, and
the app reads them.

The GUI prepares the inactive compositors in the background. The result is
cached in `~/.cache/roudix/ref-<compositor>` and rebuilt when the repository
changes. Another compositor's `-custom.nix` doesn't invalidate it.

Open windows and live screen detection may be missing for an inactive
compositor, and some setting lists may be shorter if it isn't installed.

## Run

```bash
roudix-config       # graphical app
roudix-config-tui   # terminal version (SSH / TTY)
```

The app also runs from GNOME, KDE, Cinnamon, XFCE, COSMIC or Hyprland: it
first asks which compositor to set up (`--wm` is required in the terminal). It
isn't installed on X11-only machines. Configuring Hyprland is not supported.

![Compositor chooser on another desktop](../../assets/screenshot/roudix-config-chooser.png)

## Translations

After changing a `tr("…")` string: `nix develop -c scripts/i18n.sh fix config`.
