<img src="../assets/mascot/stickers/pandoudix-fete.png" align="right" width="110" alt="Pandoudix"/>

# Noctalia settings templates

Roudix ships ready-made settings for the Noctalia shell (bar, widgets, dock,
panels, desktop and lock screen widgets) with two guarantees:

- **Theme and wallpapers are changed live, in Noctalia's Settings.** No rebuild.
- **Nothing here ever overwrites them**: not a rebuild, not a template switch,
  not a switch between the two modes below.

It only applies with `roudix.desktop.shell = "noctalia"` on niri, hyprland,
mangowc or umbriel. You can pick the template and the mode in
**Roudix Customizer → Noctalia**, or in `modules/home/local.nix`.

## How it works

Noctalia reads its configuration in layers, the last one winning:

1. built-in defaults
2. every `~/.config/noctalia/*.toml`, merged in alphabetical order
3. `~/.local/state/noctalia/settings.toml`: written by the Settings app

Roudix (through Home Manager) only writes layer 2. Everything you change in the
Settings app lands in layer 3, which wins over layer 2 and which a rebuild never
touches. Noctalia reloads both live. The templates contain no `theme` and no
`wallpaper` (`tests/noctalia-templates.nix` enforces it); the Roudix palette and
wallpaper are only *defaults* in layer 2 (`brandingDefaults`, below).

## Options (in `modules/home/local.nix`)

```nix
roudix.noctalia.mode = "home-manager";   # or "unmanaged"
roudix.noctalia.template = "roudix";     # or "lysec", "minimal", "none"
roudix.noctalia.brandingDefaults = true; # Roudix palette + wallpaper as defaults
roudix.noctalia.guiOwned = [ "theme" "wallpaper" ];
roudix.noctalia.output.name = null;      # null: read from the compositor config
roudix.noctalia.settings = { };          # your own overrides
```

### Templates

A template is a folder of numbered **Nix files** in
`modules/home/desktop/noctalia/templates/<name>/`, one per section
(`10-shell.nix`, `30-bar.nix`, `32-dock.nix`...). Each file is an attrset, or a
function `{ output, ... }: attrset` when it needs the screen size. They are
rendered to `NN-name.toml` in `~/.config/noctalia/`, and Noctalia merges them
itself. Two generated files surround them:

| file | content |
|---|---|
| `00-roudix-defaults.toml` | Roudix palette and wallpaper (`brandingDefaults`) |
| `10-…` to `98-…` | the template |
| `99-roudix-settings.toml` | `roudix.noctalia.settings`, last of ours so it wins |

Files of your own named with letters (like `config.toml`) load after all the
numbered ones and win over them.

- `roudix`: the Roudix bar, dock and panels. Built-in widgets only.
- `lysec`: Ly-sec's setup, adapted (credits in `THIRD_PARTY.md`): its bar, its
  desktop widgets and its lock screen. It enables a few Noctalia plugins
  (screen recorder, lyrics, nix-monitor...) that Noctalia downloads from git at
  first start. Telemetry is off. Its widgets follow your screen (see below).
- `minimal`: a small bar; Noctalia's own defaults for everything else.
- `none`: nothing; only `settings` (and `brandingDefaults`) apply.

To add a template, drop a new folder in `templates/`: it becomes a valid value
of `roudix.noctalia.template`, and shows up in the Customizer and in
`roudix-noctalia-switch <template>` (which rewrites the option and rebuilds).

### Toggles

On top of any template, without editing it:

```nix
roudix.noctalia.features.dock = true;             # also: desktopWidgets,
roudix.noctalia.features.screenCorners = false;   # lockscreenWidgets
roudix.noctalia.systemMonitor = [ "cpu" "cpu_temp" "ram" "gpu" "gpu_temp" ];
```

Left out, the template decides. Changing a toggle resets only that setting in
`settings.toml`; your other GUI tweaks stay. Monitors go to the center of the
enabled bars; one that
a bar of the template already shows is not added again. Same for one you added in
Noctalia's Settings (checked at rebuild). Home Manager mode only (`unmanaged` copies the files once).

### Corners

```nix
roudix.noctalia.cornerRadius = 4;          # bar, capsules, dock, panels (0: square)
roudix.noctalia.syncWindowRadius = false;  # default: true
```

With `syncWindowRadius`, windows get the radius of the bar (niri, Hyprland,
MangoWC, Umbriel). It is computed at rebuild: a radius changed in Noctalia's
Settings is not seen. A `*-custom.nix` that forces its own radius still wins.

### Your own template

Folders in `modules/home/noctalia-templates/<name>/` are templates too. They are
gitignored, so updates never touch them. Ways to make one:

- **from an existing one**: `roudix-noctalia-save mine --from lysec` (or the
  Customizer) copies it so you can edit any value;
- **by hand**: copy `modules/home/noctalia-templates.example/` and edit the TOML;
- **from the GUI**: set Noctalia up as you like, then run
  `roudix-noctalia-save <name>` (or the button in the Customizer). Theme,
  wallpaper and credentials are left out.

To rename or remove one of **your** templates (Roudix's are protected), use the
Customizer or:

```bash
roudix-noctalia-save mine --rename work
roudix-noctalia-save work --remove
```

`local.nix` follows (removing the template in use goes back to the default one);
rebuild afterwards. A removed template is kept in
`~/.local/state/roudix/noctalia/removed-templates/`.

If you would rather skip templates entirely, use `mode = "unmanaged"` and edit
`~/.config/noctalia/*.toml` directly.

### Screen of the widgets

Name and size are read from the evaluated compositor configuration, your
`*-custom.nix` included. If that file declares a screen Roudix doesn't have, the
choice is made among its screens; otherwise the `focus-at-startup` screen wins,
then the biggest. Evaluation cannot see the hardware: if the result is not
plugged in, the rebuild says so. Pick yours in **Roudix Customizer → Noctalia**
or set `roudix.noctalia.output` (logical size, mode divided by scale).

### `mode`

| mode | `~/.config/noctalia/` | settings.toml |
|---|---|---|
| `home-manager` (default) | read-only links managed by Home Manager | when the template or the mode changes, reset to `guiOwned` (theme, wallpaper) so the template really applies |
| `unmanaged` | the template copied **once** as normal files, only if there is no `*.toml` yet | yours, never touched |

**`home-manager`** means the template is your config. Choosing another template
replaces the previous one completely, and also clears your old GUI tweaks of
everything except `guiOwned`: otherwise a leftover `bar.default` from a previous
setup would show a second bar on top of the template's. A rebuild that does not
change the template leaves your GUI tweaks alone.

**Switching modes keeps your stuff:**

- `unmanaged` → `home-manager`: your own `*.toml` files and your `settings.toml`
  are backed up to `~/.local/state/roudix/noctalia/unmanaged-backup/`, then the
  template applies.
- `home-manager` → `unmanaged`: that backup is restored (your current theme and
  wallpaper are kept, not the old ones). If there is no backup (you never had a
  config of your own), the template is copied once instead.
- Every time `settings.toml` is reset, the previous copy is kept (five newest) in
  `~/.local/state/roudix/noctalia/settings-backups/`.

In `unmanaged` mode, to get a fresh copy of the template: delete the files in
`~/.config/noctalia/` and rebuild.

### `settings`

Your overrides, same keys as the TOML files, written to
`99-roudix-settings.toml`. Noctalia does the merging, so check what it actually
loads with `noctalia config export`.

```nix
roudix.noctalia.settings = {
  bar.default.margin_edge = 8;
  location.address = "Brussels";
};
```

### `guiOwned`

The `settings.toml` sections that stay yours in `home-manager` mode and are never
reset. Default: `theme` and `wallpaper`. Add `"location"` for instance to keep
your city out of Nix.

### `brandingDefaults`

A first start with the Roudix palette, the Roudix wallpaper and
`~/Pictures/wallpapers` as the wallpaper folder. Defaults only. Set it to
`false` to keep Noctalia's own theme and wallpaper defaults.

One quirk of Noctalia, not specific to Roudix: if you pick in the GUI exactly
the value that is the default, Noctalia removes the redundant key from
`settings.toml`, and that setting then follows the default if a later Roudix
release changes it.

## Things worth knowing

- **Validate** with Noctalia installed: render a template to a folder and run
  `noctalia config validate <folder>`; `tests/noctalia-templates.nix` and
  `python3 tests/noctalia-apply.py` run offline.
- The backup / restore / reset logic is `modules/home/desktop/noctalia/apply.py`,
  run by Home Manager's activation (`noctaliaPrepare` before linking,
  `noctaliaFinalize` after).
