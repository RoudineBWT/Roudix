<p align="center"><img src="roudix-switcher.svg" width="96" alt="Roudix Customizer"></p>

# roudix-switcher

GTK4/Adwaita app to customize a Roudix system without editing Nix by hand
(shown as **Roudix Customizer** in the menu). Pick your desktop, shell, apps
and system tweaks, hit apply, and it rebuilds the system for you.

![Preview](../../assets/screenshot/roudix-switcher.png)

## What it does

- Writes your choices into the gitignored `local.nix` files, then runs
  `nh os switch` / `nh os boot` with `--elevation-strategy pkexec`:
  - system options → `~/.config/roudix/hosts/<host>/local.nix`
  - Home Manager options → `~/.config/roudix/modules/home/local.nix`
- The host name is the machine's hostname (= its `hosts/<name>/` directory).
  Override it with `ROUDIX_HOST=<name>` to test against another host's `local.nix`.
- Can also switch the Roudix git branch (`main` / `testing` / `dev`).
- Bilingual: French or English, picked from `LC_ALL` / `LANG`.

## Pages

| Page | What you pick |
|------|---------------|
| Desktop | Compositor / DE (Niri, Hyprland, GNOME, KDE, Cinnamon, MangoWC, Umbriel) and shell (Noctalia, DMS, Caelestia on Hyprland, Umbriel variants), plus the Umbriel shader/animation setup (`roudix.umbriel.effects`) |
| Noctalia | Only with Noctalia as shell on Niri / Hyprland / MangoWC / Umbriel: the settings template (Roudix, Ly-sec, minimal, none) and who manages the config (Home Manager, or traditional: the template is copied once). For templates with widgets (Ly-sec), the screen they sit on (automatic, or a detected one); the Roudix starting theme; and the settings kept across a template change. Switching to Home Manager backs up your own config, switching back restores it; theme and wallpapers are never touched. Written to `modules/home/local.nix` through `roudix.noctalia.*` |
| Gaming | Launchers and tools (Lutris, Heroic, Faugus, Prism, MangoHud...), Ananicy, Decky, gamescope session (and its HDR switch)... |
| Content Creation | OBS Studio, its plugins, virtual camera, video editor |
| Editor / Terminal / Browser / Login Shell / File Manager | Default app of each kind (Browser also has the Zen and Firefox tweaks, each applied to a profile you pick) |
| Fastfetch | Roudix config on/off (off = fastfetch keeps your own `~/.config/fastfetch/config.jsonc`), layout preset, install-age line (challenge / OS age / none), footer line (with your own custom text), logo (ASCII or PNG, both with thumbnails, or a random one at each run) and image protocol. Home Manager options: written to `modules/home/local.nix` through `roudix.fastfetch.*` |
| Default Apps | Niri / Hyprland / MangoWC / Umbriel only: which browser opens links (among the ticked ones, or Zen) and which app opens text files. The file manager, video player, mail and torrent clients follow their own page. Written to `mimeapps.list` through `roudix.defaultApps.*` |
| Chat Client | Matrix, Discord, Telegram clients |
| Apps | Optional apps (GIMP, Inkscape, EasyEffects, Signal, ZapZap, Fluxer, Cressida...), media players, mail, torrent, password manager |
| System | Flatpak, virtualization, Waydroid, auto-update (and its check interval), laptop/TLP, Podman, Distrobox, boot splash (Plymouth, with thumbnails)... |
| Integration | GNOME / KDE app integration for the tiling compositors |
| Icon Theme | Papirus, Tela, Qogir, WhiteSur, Colloid — with live folder-icon previews |

Some options only appear for the compositors that support them.

## Per-host option filter

A host can restrict what the app offers by putting `# roudix-installer: only-listed`
in its `hosts/<name>/local.nix.example`: only the options listed in that file are
shown and written. A line tagged `# roudix-installer: fixed` is specific to that
machine and is never offered. Without the marker, everything is shown.
This is the same contract as `roudix-installer`.

## Files

| File | Role |
|------|------|
| `roudix-switcher.py` | The app |
| `roudix-switcher.svg` / `roudix-switcher-light.svg` | App icon (dark / light) |
| `io.roudix.switcher.policy` | Polkit action for the rebuild |
| `icons/` | App icons shown in the selectors |
| `default.nix` | Package; also pulls the icon-theme packages used for the Icon Theme previews |

## Run

```bash
roudix-switcher
```
