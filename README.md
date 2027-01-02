**🇬🇧** · [🇫🇷](README.fr.md "Français") · [🇪🇸](README.es.md "Español") · [🇧🇷](README.pt_BR.md "Português (Brasil)") · [🇷🇺](README.ru.md "Русский") · [🇨🇳](README.zh_CN.md "简体中文") · [🇮🇳](README.hi.md "हिन्दी") · [🇸🇦](README.ar.md "العربية")

<div align="center">
<img src="assets/logo/roudix-logo.png" width="250"/>

# Roudix
### NixOS, tuned for gaming & creating — your desktop, your kernel, your rules.

<sub>8 desktops · CachyOS kernel · Gaming Mode · graphical customization tools</sub>

![NixOS](https://img.shields.io/badge/NixOS-unstable-5277C3?style=for-the-badge&logo=nixos&logoColor=white)
![Wayland](https://img.shields.io/badge/Wayland-Niri%20%2F%20Hyprland%20%2F%20MangoWC%20%2F%20Umbriel-FFB800?style=for-the-badge&logo=wayland&logoColor=black)
![Kernel](https://img.shields.io/badge/Kernel-CachyOS-FF4500?style=for-the-badge&logo=linux&logoColor=white)

<br/>

| Preview |
|:---:|
| <img src="assets/screenshot/preview-slideshow.webp" alt="Roudix preview slideshow: Umbriel (Pollen, Noctalia), GNOME, KDE Plasma, COSMIC, Cinnamon and Xfce" width="900"/> |

<sub>Personal customization — yours will look different depending on your setup 👀</sub><br/>
<sub>The Wayland compositors are left for you to customize: Roudix only ships the default config of Noctalia, Dux Shell and (Hyprland only) Caelestia.</sub>

</div>

---

## Quick start

| I have… | Do this |
|---------|---------|
| A blank PC | Flash the **Roudix ISO** and follow the graphical installer → [Installation › Option A](docs/installation.md#option-a--roudix-iso-recommended-for-a-fresh-install) |
| NixOS already installed | `nix run "github:RoudineBWT/Roudix?dir=iso/roudix-installer"` → [Option B](docs/installation.md#option-b--already-have-nixos-installed) |
| A desire to do everything by hand | [Manual installation](docs/installation.md#option-c--manual-installation) |

Once installed: `update` pulls and rebuilds, `roudix-switch <de>` changes desktop, **Roudix Customizer** changes almost everything else without touching Nix.

---

## Hardware

| Component | Model |
|-----------|-------|
| CPU | Intel Core i5-13600KF |
| GPU | AMD Radeon RX 7900 XT |

---

## Stack

| Layer | Choice |
|-------|--------|
| OS | Roudix (NixOS unstable) |
| Kernel | CachyOS (Choose your kernel variant see [Features](docs/features.md) or in [Installation](docs/installation.md) ) |
| Bootloader | Limine (default) · systemd-boot |
| Compositor | Niri (scrollable tiling) · Hyprland (dynamic tiling) · MangoWC · Umbriel (scrollable tiling, Noctalia-native) |
| Graphical shell | Noctalia · Dux Shell · Caelestia |
| Desktop Environment | KDE Plasma · GNOME · Cinnamon · Xfce · COSMIC |
| Display Manager | Noctalia Greeter (Noctalia) · DMS Greeter (DMS) · DMS Greeter (DMS / Caelestia) · plasma-login-manager (KDE) · GDM (GNOME) · LightDM (Cinnamon / Xfce) · cosmic-greeter (COSMIC) |
| Terminal | Configurable (Ghostty, Kitty, Alacritty, Foot, WezTerm, Konsole, Ptyxis, Velocitty) |
| Shell | Fish · Bash |
| Browser | Configurable (Brave, Helium, Ardia, Vivaldi, Firefox, LibreWolf, Chromium, Ungoogled Chromium, Chrome, Edge — Zen via `roudix.zen`) |
| File Manager | Configurable (Nautilus, Thunar, Dolphin, Nemo) |
| Editor | Configurable (Zed, VS Code, Neovim, none) |
| Chat | Discord (Vencord · vanilla · none) + Matrix (Element · Cinny · none) |
| Music | Configurable (Spotify + Spicetify, YouTube Music Desktop, Sonora, none) |

---

## Documentation

| | |
|-|-|
| 🖥️ [Desktop & shells](docs/desktop.md) | Switch compositors and graphical shells, personal overrides (Niri, Hyprland, GNOME, KDE) |
| ⚡ [Aliases & functions](docs/aliases.md) | All shell aliases and functions — `roudix-switch`, `roudix-shell-switch`, `rebuild`… |
| 🚀 [Installation](docs/installation.md) | Automated and manual installation guide |
| ✨ [Features](docs/features.md) ([FR](docs/features.fr.md)) | Full feature list by desktop environment |
| 🔄 [Auto-update](docs/autoupdate.md) | Automatic git pull + rebuild configuration |
| 🎛️ [Noctalia templates](docs/noctalia.md) | Ready-made Noctalia bar / dock / widgets, switchable live |
| 🛡️ [Secure Boot & EAC](docs/secure-boot-eac.md) | Opt-in Secure Boot and the Easy Anti-Cheat Linux v2 boot entry |

---

## Structure

```
roudix/
├── flake.nix / flake.lock           # Inputs & outputs (one nixosConfigurations entry per hosts/<name>/)
├── version.nix / branding.nix       # Roudix OS branding (os-release, distroName)
├── Justfile                         # Dev tasks (`just ci`)
├── docs/                            # Documentation
│   └── desktop / aliases / installation / features / autoupdate (.md + .<lang>.md) · noctalia.md · secure-boot-eac.md
│
├── hosts/                           # One directory per machine — each becomes a nixosConfigurations.<name>
│   ├── roudix/ · nixie/             # DE selected via roudix.desktop.type
│   │   ├── configuration.nix
│   │   ├── username.nix             # gitignored — your username (see installation)
│   │   ├── local.nix                # gitignored — your personal system overrides
│   │   ├── local.nix.example        # copy it to local.nix to get started
│   │   ├── firewall.local.nix       # gitignored — written by roudix-firewall
│   │   └── hardware-configuration.nix  # gitignored
│
├── dotfiles/                        # Raw config files managed by Home Manager
│   ├── easyeffects/ · fastfetch/    # EasyEffects presets, fastfetch logo (roudix-ascii.txt)
│   ├── hyprland/                    # Hyprland config (Lua) — one tree for every graphical shell
│   │   ├── hyprland.lua             # Entry point: loads the config/ modules
│   │   └── config/                  # shell.lua, shells/, binds/, rules/, ws.lua, monitors.lua… (nix-plugins.lua / nix-apps.lua are generated by Nix)
│   └── perso/                       # Personal config (gitignored)
│
├── iso/                             # Live ISO + graphical installer
│   └── roudix-installer/            # GTK4/libadwaita installer (disko, "existing NixOS" mode, gettext translations)
├── scripts/                         # CI / tooling (i18n.sh, release.sh, check-path-refs.py, ai-commit.py…)
│
├── pkgs/
│   ├── roudix-branding / roudix-config / roudix-welcome
│   ├── roudix-switcher/             # Roudix Customizer/Settings GUI (desktop, gaming, editor, terminal, browser, shell, file manager, chat, system, integration)
│   ├── roudix-hardware
│   ├── roudix-firewall/             # Firewall GUI (ports, trusted interfaces → hosts/<host>/firewall.local.nix)
│   ├── roudix-samba/                # Samba shares (mount and serve)
│   ├── roudix-disk/ · roudix-store/ # Disk tool · software center (Nix + Flatpak)
│   └── nemo-terminal/
│
└── modules/
    ├── desktop-pkgs.nix             # niri/mango/umbriel/shell package selection (nixpkgs or flake)
    ├── system/                      # NixOS system-level modules
    │   ├── desktop/                 # One module per DE + shared desktop settings
    │   │   ├── default.nix          # roudix.desktop.type / .shell / .latest
    │   │   ├── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic .nix
    │   │   └── keyboard.nix · icon-theme.nix · desktop-integration.nix
    │   ├── boot/                    # Bootloader, kernel & CPU
    │   │   └── boot.nix · secure-boot.nix · boot.local.nix (gitignored) · kernel.nix · cpu.nix · bootloader/
    │   ├── apps/                    # App-selection modules (one roudix.* option each)
    │   │   └── browser/ communication/ creation/ media/ utilities/ apps.nix
    │   ├── packaging/               # appimage.nix · flatpak.nix · store.nix
    │   ├── nix/                     # Nix settings, caches, auto-update, `update` command
    │   │   └── autoupdate.nix · binary-caches.nix · common.nix · update.nix · roudix-update.{nix,sh} · completions/
    │   ├── core/                    # environment, fstrim, default shell, tuning (ZRAM/sysctl)
    │   ├── audio/                   # pipewire.nix
    │   ├── gaming/                  # Steam, Gamescope, Gaming Mode session, SCX, GTA hosts fix
    │   ├── gpu/                     # AMD / NVIDIA / Intel / VM + mesa-git, undervolt
    │   ├── rgb/                     # roudix.rgb (openlinkhub / openrgb / none)
    │   ├── power/                   # laptop.nix
    │   └── virtualization/          # QEMU/KVM, containers, VM guest, Waydroid
    │
    └── home/                        # Home Manager user-level modules
        ├── common.nix               # Shared home config
        ├── local.nix                # gitignored
        ├── niri-custom.nix / umbriel-custom.nix / mango-custom.nix / hyprland-custom.nix  # gitignored (personal compositor overrides)
        ├── shell/                   # bash/fish/fastfetch + roudix-switch / -kernel-switch / -shell-switch
        ├── dev/                     # git, ssh, gitwatch (git.nix / ssh.nix are gitignored — copy the .example)
        ├── apps/                    # Home-side app config (browser/zen, media/spicetify, store…)
        ├── theming/                 # GTK, icons (Papirus/Tela), palette, MangoHud, terminal theme
        ├── gaming/                  # gaming-home.nix
        └── desktop/                 # One folder per DE, mirror of modules/system/desktop/
            ├── default.nix          # Imports all eight (each is guarded by lib.mkIf)
            └── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic
```

---

## Flake inputs

| Input | Source |
|-------|--------|
| nixpkgs | [nixos-unstable](https://github.com/NixOS/nixpkgs/tree/nixos-unstable) |
| nixpkgs-stable | [nixos-26.11](https://github.com/NixOS/nixpkgs/tree/nixos-26.11) |
| niri | [epireyn/niri-flake](https://github.com/epireyn/niri-flake) |
| home-manager | [nix-community/home-manager](https://github.com/nix-community/home-manager) |
| noctalia | [noctalia-dev/noctalia](https://github.com/noctalia-dev/noctalia) |
| umbriel | [noctalia-dev/umbriel](https://github.com/noctalia-dev/umbriel) |
| caelestia-shell | [caelestia-dots/shell](https://github.com/caelestia-dots/shell) |
| dms | [duxlabs-dev/dux-shell](https://github.com/duxlabs-dev/dux-shell) |
| nix-cachyos-kernel | [xddxdd/nix-cachyos-kernel](https://github.com/xddxdd/nix-cachyos-kernel) |
| chaotic | [chaotic-cx/nyx](https://github.com/chaotic-cx/nyx) |
| zen-browser | [0xc000022070/zen-browser-flake](https://github.com/0xc000022070/zen-browser-flake) |
| spicetify-nix | [Gerg-L/spicetify-nix](https://github.com/Gerg-L/spicetify-nix) |
| nix-flatpak | [gmodena/nix-flatpak](https://github.com/gmodena/nix-flatpak) |
| plasma-manager | [nix-community/plasma-manager](https://github.com/nix-community/plasma-manager) |
| roudix-browser | [RoudineBWT/Roudix-browser](https://github.com/RoudineBWT/Roudix-browser) |
| roudix-caches | [RoudineBWT/Roudix-caches](https://github.com/RoudineBWT/Roudix-caches) |
| nix-gaming-edge | [powerofthe69/nix-gaming-edge](https://github.com/powerofthe69/nix-gaming-edge) |
| betterbird-nix | [TheAnachronism/betterbird-nix](https://github.com/TheAnachronism/betterbird-nix) |
| cressida | [Ly-sec/Cressida](https://github.com/Ly-sec/Cressida) |
| nixpkgs-master / nixpkgs-staging-next | [NixOS/nixpkgs](https://github.com/NixOS/nixpkgs) — only for nixpkgs kernels (`hardware.myKernelSource`) |
| mango | [mangowm/mango](https://github.com/mangowm/mango) |
| noctalia-greeter | [noctalia-dev/noctalia-greeter](https://github.com/noctalia-dev/noctalia-greeter) |
| dank-greeter | [duxlabs-dev/dux-greeter](https://github.com/duxlabs-dev/dux-greeter) |
| jovian | [Jovian-Experiments/Jovian-NixOS](https://github.com/Jovian-Experiments/Jovian-NixOS) — Decky Loader only |
| nixos-appstream-data | [vlinkz/nixos-appstream-data](https://github.com/vlinkz/nixos-appstream-data) — Roudix Store catalog |
| sonora | [sonorahq/sonora](https://github.com/sonorahq/sonora) |
| roudix-icon-theme | [RoudineBWT/Roudix-icon-theme](https://github.com/RoudineBWT/Roudix-icon-theme) — native Roudix icon themes |
| roudix-wallpapers | [RoudineBWT/roudix-wallpapers](https://github.com/RoudineBWT/roudix-wallpapers) — every wallpaper |
| luciole | [noctalia-dev/luciole](https://github.com/noctalia-dev/luciole) — Noctalia's file manager |
| dux-files | [duxlabs-dev/dux-files](https://github.com/duxlabs-dev/dux-files) — Dux Shell's file manager |
| bedrock-on-linux | [Wyze3306/BedrockOnLinux](https://github.com/Wyze3306/BedrockOnLinux) — only with `roudix.gaming.apps.bedrock.enable` |
| lanzaboote | [nix-community/lanzaboote](https://github.com/nix-community/lanzaboote) — Secure Boot with systemd-boot |
| roudix-eac | [RoudineBWT/roudix-eac](https://github.com/RoudineBWT/roudix-eac) — pinned commit, only used with `roudix.boot.eac.enable` |
---

## See also

| Project | Description |
|---------|-------------|
| [GLF OS](https://framagit.org/gaming-linux-fr/glf-os/glf-os) | NixOS-based gaming distro by Gaming Linux FR |

---

## Personal dotfiles

Personal config files live in `dotfiles/perso/` — they are gitignored (except for `dotfiles/perso/README.md`) and never touched by `git pull` or the auto-updater.

See [`dotfiles/perso/README.md`](dotfiles/perso/README.md) for structure and usage.

For compositor-level overrides (monitors, keybinds, gaps…), use the generated user override files instead — they are managed by home-manager and safe from `git pull`. See [Desktop & shells](docs/desktop.md#personal-compositor-overrides) for details.

## Development

```bash
nix develop     # dev shell: just, ruff, statix, deadnix, shellcheck, gettext
just            # list the tasks
just ci         # everything CI checks (evaluates every host, lint, Python, translations)
```

The installer is translated with gettext — see [Installer › Translations](iso/roudix-installer/README.md#traductions).

## License
   MIT — see [LICENSE](LICENSE). The Roudix Store is GPL-2.0-only and some
   third-party files keep their own licenses: see [THIRD_PARTY.md](THIRD_PARTY.md).

---

<div align="center">

<img src="assets/mascot/stickers/pandoudix-sleepy.png" alt="Pandoudix — Sleepy" width="190"/>
<img src="assets/mascot/stickers/pandoudix-bonjour.png" alt="Pandoudix — Hello" width="190"/>
<img src="assets/mascot/stickers/pandoudix-miam.png" alt="Pandoudix — Yum" width="190"/>
<img src="assets/mascot/stickers/pandoudix-gamer.png" alt="Pandoudix — Gamer" width="190"/>
<br/>
<img src="assets/mascot/stickers/pandoudix-confus.png" alt="Pandoudix — Confused" width="190"/>
<img src="assets/mascot/stickers/pandoudix-fete.png" alt="Pandoudix — Party" width="190"/>
<img src="assets/mascot/stickers/pandoudix-timide.png" alt="Pandoudix — Shy" width="190"/>
<img src="assets/mascot/stickers/pandoudix-cozy.png" alt="Pandoudix — Cozy" width="190"/>

</div>
