<div align="center">

<img src="assets/logo/roudix-logo.png" width="140" alt="Roudix"/>

# 📜 Changelog

**Everything that changes in Roudix, release by release.**

![Releases](https://img.shields.io/badge/releases-1st%20%26%2015th-FF7A18?style=for-the-badge)
![Format](https://img.shields.io/badge/format-Keep%20a%20Changelog-5277C3?style=for-the-badge)

`✨ Added` · `🔄 Changed` · `🐛 Fixed` · `🗑️ Removed`

</div>

> Changes land on `dev`, move to `testing` once they build, then to `main`. An entry gets a date when it reaches `main`.

## [Unreleased]

### ✨ Added

- **Noctalia versions of the Roudix apps** · the Roudix logo and app icons in Welcome, and each app’s icon in the header of Samba, Firewall and Transfer.
- **Roudix Disks · Noctalia version** · used with `roudix.desktop.appStyle = "noctalia"`; same disk logic as the GTK app.
- **Roudix Hardware · Noctalia version** · kernel, SCX scheduler and hardware sync, with the same logic as the GTK app.
- **Roudix Customizer · Noctalia version** · every page of `roudix-switcher`, writing `local.nix` with the same code as the GTK app. Same previews as the GTK app (Fastfetch ASCII and PNG logos, MangoHud levels, boot splash) and app icons from your icon theme.
- **Noctalia versions of the Roudix apps** · icons come from your icon theme; kernel search (Hardware), preset search and log copy (Firewall), folder chooser for local shares (Samba).
- **Umbriel · Pollen** (opt-in) · `roudix.desktop.shell = "pollen"` installs the [Pollen](https://github.com/noctalia-dev/pollen) desktop with its own Umbriel. Umbriel only, built from source.

---

## [2027.01.01] - 2027-01-01

### ✨ Added

- **roudix** · Add your own flakes in `/etc/roudix-user/flake.nix` (linked as `~/.config/roudix-user`): `git pull` never touches it, and `update` takes their latest version. NixOS modules go in `modules/`, Home Manager modules in `home/`, and your inputs are available as `userInputs`
- **Plymouth: `roudix-supernova`** boot splash: a star ignites into the logo, six-arc shock wave and sparks, thin progress bar.
- **roudix** · OpenBattlenet, an open-source Battle.net launcher, as an opt-in gaming app (`roudix.gaming.apps.openbnet.enable`, off by default), from roudix-caches

---

## [2026.12.26] - 2026-12-26

### ✨ Added

- **Fastfetch · more presets and logos** · new `compact`, `specs`, `nix` and `bars` presets, five ASCII and four PNG variants of the Roudix emblem.
- **Fastfetch · random logo** (opt-in) · `roudix.fastfetch.logo.random.enable` draws a new logo at each run; `logo.random.pool` limits the choice.
- **Fastfetch · animated logo** · the planets of `roudix-orbit` move when fastfetch starts, until a key is pressed (`logo.animation.*`). With the PNG logo, kitty and ghostty 1.4+ play it without blocking the shell.
- **Umbriel: Roudix Supernova effects** — `roudix.umbriel.effects = "roudix-supernova"` (or `"roudix-supernova-noctalia"`): star-blast window open, ember implosion close, shockwave workspace reveal, solar corona border, iris scratchpad, stardust pointer wake. Original shaders.
- **Umbriel · liquid glass** (opt-in) · `roudix.umbriel.liquidGlass` puts a glass effect behind Noctalia's bar and panels.
- **Roudix Config · private workspace** · a temporary workspace can be hidden from screenshots and screen sharing. New setting for the style of Umbriel's window switcher.
- **Umbriel · title bars** (opt-in, Roudix Config → Title bar) · minimize, maximize and close buttons, coloured from the Noctalia palette. GTK apps get the same buttons; dialogs only get close. New "Darken unfocused windows" setting.
- **Roudix Config · special workspaces** (Umbriel) · create scratchpads, or temporary workspaces that only exist while used, with shortcuts, an app that opens there, a command run when empty, tiling, sticky and more.
- **Umbriel · native screenshots** · `Print` (region), `Shift+Print` (screen), `Ctrl+Print` (window). With Noctalia, `Ctrl+Shift+1/2/3` now use Umbriel's capture too. With DMS, `Alt+Tab` opens Umbriel's window switcher.
- **Umbriel · scratchpad** · the generic one is now named `misc`. In hand-written binds, `scratchpad-toggle` becomes `scratchpad-toggle misc` (same for the other scratchpad actions).
- **Roudix Config · shortcuts** · changing `Mod+Return`, `Mod+B` or `Mod+E` no longer conflicts with the repo's own binds at rebuild.
- **`roudix-samba`** · a new window for Samba shares. Mount the shares of a NAS or another PC (on first access, read-only, guest or with credentials), find servers on the network and list their shares, and share your own folders. Settings go to the gitignored `hosts/<host>/samba.local.nix`; mount passwords stay in root-only files under `/etc/roudix-samba/`, never in the Nix store. Translated into every Roudix language, with a tile in Welcome. The installer and `roudix-transfer` carry `samba.local.nix` over, but not the passwords.
- **Samba services** · `roudix.samba.server.enable` (Samba + `wsdd`) and `roudix.samba.discovery.enable` (Avahi), both off by default and switchable from `roudix-samba`. Mounting a share needs neither.
- **GNOME and Cinnamon · Roudix palette** · `roudix.gnome.roudixTheme` and `roudix.desktop.cinnamon.roudixTheme` (on by default) recolour GTK and libadwaita apps; Cinnamon gets `Roudix` and `Roudix-Mint` themes.
- **Fastfetch** · new layout presets (`minimal`, `tree`, `boxed` next to `roudix` and `panda-head`) and a NixOS logo in Roudix colours; the PNG logo width follows the preset.
- **Roudix Config · other compositors** · set up Umbriel, Niri or MangoWC before switching to it (drop-down in the window, `--wm` in a terminal), including from the other desktops.
- **Umbriel settings** · per-workspace tiling mode, skipping empty workspaces, direct keyboard layout keybinds, tab bar and backdrop blur options, window rules matching a workspace by name or position.
- **Installer · manual partitioning** · partitions can now be formatted (ext4, btrfs, XFS, FAT32, swap) from the disk page.
- **Website** · full-screen screenshot viewer with zoom.

### 🔄 Changed

- **Roudix Hardware** · Kernel Switcher, SCX Scheduler and Hardware Sync are now one app with a sidebar. The old commands still work and open the matching page.
- **Roudix Firewall** · service names, port counts and warnings on rules, services listening right now, search, preview of the Nix file and log; a TCP and a UDP rule on the same ports show as one.
- **Roudix Disks** · follows the Roudix accent colours and scrolls properly.
- **Installer** · step bar adapted to existing NixOS installs (no Disk step), slightly larger window.

### 🐛 Fixed

- **Installer** · file dialogs did not open on the live ISO (the installer runs as root).
- **Niri** · an empty keyboard variant is handled.
- **Roudix Config** · screens are detected from the kernel, and screen settings already changed are no longer dropped on the next save.

---

## [2026.12.17] - 2026-12-17

### ✨ Added

- **Icon themes · `roudix.iconThemeInstall`** (every desktop): a list of curated icon themes (`"tela"`, `"papirus"`, `"qogir"`, `"whitesur"`, `"colloid"`, `"roudix"`, `"roudix-light"`) to install next to the default one, so you can switch between them in the desktop's own settings (GNOME Tweaks, KDE System Settings, nwg-look...) with no rebuild. Empty by default, and a new *Icon themes to install* list on the *Icon Theme* page of `roudix-switcher`, shown on every desktop.

- **Zen · low memory** · new `roudix.zen.tweaks.lowMemory` (off by default, also a toggle in `roudix-switcher`): a lighter-on-RAM set of prefs applied on top of `performance` (256 MiB memory cache instead of 1 GiB, smaller media and canvas caches, disk cache back on, 4 content processes, 2 back/forward pages). `performance` itself is unchanged.

### 🔄 Changed

- **Icon themes are no longer all pre-installed**: only `roudix.iconTheme` is installed, plus what it needs to work (Papirus for the Roudix themes, which inherit from it). Papirus-Roudix, Tela-Roudix, Papirus and Tela are no longer added on every install, nor are the Noctalia recolor scripts of Papirus / Tela unless that theme is the one in use. The others you want go in `roudix.iconThemeInstall` (*Icon Theme* page of `roudix-switcher`). The default theme itself is chosen in `roudix-switcher` on niri / Hyprland / MangoWC / Umbriel; on the other desktops it is only where the desktop starts, you then switch in its own settings.
- **Default icon theme is now `roudix`** (the native Roudix theme) instead of `papirus`.

---

## [2026.12.15] - 2026-12-15

### ✨ Added

- **Installer: bring back your local.nix / \*-custom.nix from a Git repository or a backup archive**, not only from a mounted disk. The "Previous Roudix" block now sits at the top of the Options page (it was on the Summary page): the imported files answer the desktop / apps / system questions, so those are hidden, and only the hardware of the PC being installed is still asked — and *replaces* the hardware lines of the old files, so the same files work on another PC (the Limine `boot.local.nix`, tied to the old disk's PARTUUIDs, is not imported then). Git sources are https-only (a read-only token for a private repo), archives are read file by file (nothing but the personal files is ever extracted).
- **`roudix-transfer`** (CLI + window): saves those files to a `.tar.gz`, to a folder / USB stick, or into your own Git repository (`roudix-transfer push`), and restores them on an installed system (`roudix-transfer restore`, yours kept as `*.pre-restore.bak`). It ships the installer's own `import_local.py`, so what is saved is exactly what the installer reads.

- **Installer · import of a previous Roudix** · reinstalling (or converting a NixOS that already runs Roudix) no longer loses `hosts/<host>/local.nix`, `firewall.local.nix`, `modules/home/local.nix`, `modules/home/*-custom.nix` and `boot.local.nix`. The installer looks for them (`~/.config/roudix`, `/etc/nixos`, an old disk or USB key mounted on the live ISO) and offers to copy them back as they are, after its own files (which stay next to them as `*.installer.bak`). `--import-from PATH` points it at any folder. They are read before anything is partitioned or moved aside, and force-added to git so a fresh install builds with them. `hardware-configuration.nix` and `username.nix` are never imported.

- **Vivaldi Snapshot** · new `roudix.browsers = [ "vivaldi-snapshot" ]`, the weekly snapshot (nightly) channel of Vivaldi, from Roudix-browser (`vivaldi-snapshot`, proprietary codecs and Widevine built in). It has its own binary, profile and `.desktop` file, so it can be installed next to `"vivaldi"`. Also offered by the installer and `roudix-switcher`; x86_64 and aarch64.

- **Switcher desktop list** · a host can limit the desktops `roudix-switcher` offers (`roudix.desktop.switcherChoices`). `nixie` offers Cinnamon and Xfce only.

- **Xfce** · new `roudix.desktop.type = "xfce"`, a lightweight X11 desktop for old PCs: LightDM, dark theme in the Roudix palette, two panel layouts, `classic` and `roudix` (`roudix.desktop.xfce.layout`, seeded at first login only), Roudix icons, cursor, font and wallpaper, compositing off. Available in both installers, `roudix-switcher` and `roudix-switch`.

### 🔄 Changed

- **Cursor · Material Cursors** · the Roudix cursor is no longer Bibata Modern: it is now [Material Cursors](https://github.com/varlesh/material-cursors) re-coloured with the Roudix palette (orange fill, dark outline, hands, badges and spinners in the Roudix colours). Theme name is now `Material-Roudix` (was `Bibata-Modern-Roudix`); it is rendered from the SVG sources with `rsvg-convert` + `xcursorgen` by one shared builder (`roudix-cursor.builder`), used by the static `pkgs/roudix-cursor` and by the live Noctalia recolour (`modules/home/theming/cursor.nix`, formerly `bibata-cursor.nix`). The `bibata-cursors` package is no longer installed.

- **Old GPUs** · Xfce can be chosen on the GPUs that run Wayland poorly or not at all; Cinnamon stays the default there. The LightDM setup shared by the two desktops moved to `modules/system/desktop/lightdm.nix`.

---

## [2026.12.13] - 2026-12-13

### ✨ Added

- **Dux Files** · new `roudix.fileManager = "dux-files"` choice, only with `roudix.desktop.shell = "dms"` (asserted by the module; `roudix-switcher` and the installers only list it with DMS). Comes from nixpkgs, or from the new `dux-files` flake input when `roudix.desktop.latest.dms = true`. Its Open/Save dialog is used through the portal. `nix flake lock` is needed once.
- **Umbriel** · DMS is also started from the compositor autostart (`systemctl --user start dms.service`).
- **Secure Boot for the live ISO** · `scripts/sign-iso-secureboot.sh` turns the built ISO into one that boots with Secure Boot ON: it replaces the GRUB EFI image (GRUB cannot boot a kernel under Secure Boot without shim, even built with `--disable-shim-lock`) by **Limine** (default: signed, config hash enrolled, kernel and initrd checked by BLAKE2B, ISO wallpaper) or **systemd-boot** (signed, signed kernels), keeping the menu entries of the Nix build. The standard ISO now boots with **Limine** instead of GRUB on UEFI (same script, `--no-sign`; falls back to the GRUB ISO if the swap fails; BIOS stays syslinux). The signed variant is optional and manual: workflow `build-iso-secureboot.yml` (secrets `ISO_SB_KEY` / `ISO_SB_CERT`, keys from `scripts/gen-iso-secureboot-keys.sh`; the loader is a choice of the run); the regular ISO is unchanged and stays the recommended one (Setup Mode before installing). The firmware must trust the Roudix certificate once (shipped on the ISO as `ROUDIX-SECURE-BOOT.cer`). Tested in VMs: see `docs/secure-boot-iso.md`.
- **XFS in the installer** · new root filesystem choice next to ext4 and btrfs (GTK and terminal wizards). `/boot` stays FAT, so the bootloader never reads XFS. `xfsprogs` is on the live ISO.
- **Hibernation next to zram** · the disk step has a *Hibernation* switch (and a matching question in manual mode). It creates a swap partition at least as big as the RAM **without** random encryption (a random key would make the image unreadable after reboot), writes `roudix.boot.hibernation.enable = true`, and makes sure the swap is listed in `hardware-configuration.nix`. zram keeps priority 100 and stays the first swap in use; the disk swap only takes the overflow and the hibernation image.
- **Location guess** · language, timezone and keyboard answers are pre-filled from the keyboard the live session booted with, then from the country (public IP lookup, 3 s, silent on failure; Belgium / Switzerland / Canada split by region). On an installed NixOS the system's own settings are used and nothing goes on the network. Opt out with `--no-geoip` or `ROUDIX_NO_GEOIP=1`. More timezones, locales and keyboard layouts are offered.
- **ISO GRUB wallpaper** · the live ISO's GRUB menu has its own background, `iso/roudix-grub-wallpaper.png` (replace it with any 16:9 PNG; `scripts/gen-iso-grub-wallpaper.py` makes the default).
- **TPM 2.0 and Secure Boot in vm-curator** · with `roudix.virtualization.vmCurator.enable`, `swtpm` is now installed and the Secure Boot firmware (`OVMFFull`: SMM, TPM2, Microsoft keys enrolled) is linked in `/usr/share/OVMF/` under the names vm-curator looks for. Turn on **TPM 2.0** in the vm-curator creation wizard (or use a Windows 11 profile): it starts `swtpm` and boots with Secure Boot on (q35, `smm=on`). Other UEFI VMs keep the plain OVMF.
- **Hibernation with a swap file, for existing installs** · new `roudix.boot.hibernation.swapFile.{enable,size,path,resumeOffset}` options, for systems installed without a swap partition (needs `roudix.boot.hibernation.enable`; `size` in GiB, default 16, at least your RAM; default path `/var/lib/swapfile`). It takes two rebuilds: the first creates the file, then `sudo roudix-hibernation offset` prints the number to put in `resumeOffset` before rebuilding again (a warning reminds you while it is missing). `sudo roudix-hibernation status` shows the resume device, the offset and the active swaps. The steps are in the `local.nix.example` of both hosts.
- **MangoHud FPS limits and GPU / CPU labels** · `roudix.gaming.mangohud.fpsLimits` (default `[ 240 165 120 60 30 ]`, cycled with `Shift_L+F1`, the first one applies at launch, `0` = unlimited, `[ ]` = no limiter), `gpuText` and `cpuText`. All three can be edited in **Roudix Customizer → Gaming**.

### 🔄 Changed

- **Default wallpaper** · **Roudix Vitrail** (`roudix-vitrail.png`, the red panda in an amber stained-glass window) replaces Roudix Amber Repose on GNOME, KDE (desktop and Plasma login), COSMIC, Cinnamon/LightDM and the live ISO. Amber Repose stays available in the picker. New KDE package `RoudixVitrail` in `roudix-branding`.
- **Boot menu backgrounds** · new art for the Limine wallpaper (16:9, 16:10, 21:9 and 4:3) and for the live ISO's syslinux splash.
- **MangoHud overlay labels** · the hardcoded `RX 7900 XT` and `I5 13600KF` labels are gone: the overlay shows `GPU` / `CPU` unless you set `gpuText` / `cpuText`.
- **Installer translations** · the new installer texts are translated (French, Spanish, Portuguese (Brazil), Russian, Chinese, Hindi and Arabic).

### 🗑️ Removed

- **GNOME** · the Open Bar extension is no longer installed.

---

## [2026.12.11] - 2026-12-11

### ✨ Added

- **Gaming Mode autostart, and COSMIC support for the Gaming Mode session** · `roudix.gaming.gamescopeSession.autoStart` (default `false`): Steam Deck behavior, boots straight into Gaming Mode with no login screen. The "Steam (Gaming Mode)" session on the login screen is unchanged and still works the same. niri/umbriel/Hyprland/MangoWC/COSMIC use greetd's `initial_session` (noctalia-greeter, dms-greeter and cosmic-greeter all run on greetd), GNOME and KDE use `services.displayManager.autoLogin` with `defaultSession` set to the Gaming Mode session. Autologin only fires once per boot: logging out of the desktop, or gamescope failing 3 times in a row, lands on the normal login screen. Warns if set without `gamescopeSession.enable`. Also in **Roudix Customizer → Gaming** and in **roudix-installer** (GUI and terminal): two new switches, the Gaming Mode session and the autostart, shown with gaming on a desktop that supports it (not Cinnamon / COSMIC, nor the Cinnamon forced on old GPUs); autostart is only written together with the session. Translations added in the installer and the Customizer.
- **Noctalia settings templates** · new `roudix.noctalia.*` options (`modules/home/desktop/noctalia/`). `template` picks the base (`roudix`, `lysec` (Ly-sec's setup, adapted: bar, desktop widgets, lock screen), `minimal` or `none`); a template is a folder of numbered Nix files (`10-shell.nix`, `30-bar.nix`…) rendered to TOML in `~/.config/noctalia/`, and adding a folder adds a template. `settings` is written to a last `99-roudix-settings.toml` so it wins, and `output` gives the monitor name and size that the `lysec` widgets are laid out for. `mode` decides who owns the files: `"home-manager"` (default: the template is the config, read-only, and a template or mode change resets the GUI tweaks of everything but theme and wallpaper, so a leftover bar can't show on top) or `"unmanaged"` (copied once as normal files). Switching from `unmanaged` to `home-manager` backs up your own config and settings, switching back restores them, keeping the current theme and wallpaper. Theme and wallpapers are never in the templates: they are changed live in Noctalia's Settings, stored in `~/.local/state/noctalia/settings.toml` (loaded last by Noctalia), and nothing overwrites them. `brandingDefaults` (on by default) only provides the Roudix palette and wallpaper as defaults under that. Pick the template and the mode in **Roudix Customizer → Noctalia**, or switch template with `roudix-noctalia-switch <template>`. Tests: `tests/noctalia-templates.nix`, `tests/noctalia-apply.py`. See `docs/noctalia.md`.
- Nine more wallpapers, **Roudix Forge**, **Kirigami**, **Amber**, **Relic**, **Basalt**, **Vortex**, **Honey**, **Filament** and **Dawn** (`roudix-<name>.png`, 2560×1440: the Roudix emblem in metal, paper, glass and stone, plus abstract ribbons and waves in the orange/cream palette), in the GNOME picker and as KDE wallpapers (`RoudixForge`, `RoudixKirigami`, `RoudixAmber`, `RoudixRelic`, `RoudixBasalt`, `RoudixVortex`, `RoudixHoney`, `RoudixFilament`, `RoudixDawn`). Same dark orange palette; none is the default.
- Five more wallpapers, **Roudix Rooftop**, **Charge**, **Hero**, **Ready** and **Harvest** (`roudix-<name>.png`, 2560×1440, upscaled with Real-ESRGAN: the Roudix red panda in a comic-book style on a skyline, running, pointing and ready to fight, plus an autumn paper-craft emblem), in the GNOME picker and as KDE wallpapers (`RoudixRooftop`, `RoudixCharge`, `RoudixHero`, `RoudixReady`, `RoudixHarvest`). They live in [`roudix-wallpapers`](https://github.com/RoudineBWT/roudix-wallpapers) and are also listed in `roudix-branding`. None is the default.
- **Umbriel** · Dux Shell (`roudix.desktop.shell = "dms"`) is now an alternative to Noctalia: DMS keybinds (`_binds-dms.nix`) and layer rules (`_rules-dms.nix`), Noctalia-only binds moved to `_binds-noctalia.nix`, `noctalia` autostart only with Noctalia, and `roudix-shell-switch` available on Umbriel. Effects that follow the Noctalia palette print a warning with DMS. The login screen stays noctalia-greeter (dms-greeter has no Umbriel session).
- **Roudix-Noctalia icon theme** · `roudix.iconTheme = "roudix-noctalia"` follows the live Noctalia palette on niri, Hyprland, MangoWC and Umbriel (elsewhere it falls back to the static **Roudix** theme).
- **Icons for your installed apps** · with a Roudix icon theme, a user service (`roudix-icons-regen`) draws the apps the static theme does not have, plus the Roudix-Tinted / -Themed / -Color variants, at login and when apps are installed or removed (`roudix-icons-regen --force` redraws everything).

### 🔄 Changed

- **COSMIC defaults** · Frosted glass is on for the panel, applets, system interface and windows; mouse acceleration is off (flat profile, the touchpad is unchanged); Settings → Appearance shows the Roudix icon theme and interface font; the default wallpaper is also set for COSMIC 1.12's separate dark and light configs. Your own changes in Settings still win.

- **Vivaldi now comes from Roudix-browser** (`vivaldi-stable`): it follows new stable releases without waiting for nixpkgs, with proprietary codecs and Widevine built into the browser (the codecs package was installed next to it, but not wired into it). `roudix.browsers = [ "vivaldi" ]` is unchanged.

- **Plymouth** · all nine splashes now scale to the screen (1080p design, sharp up to 4K, readable on small panels), fade in, and ease their progress instead of jumping. `roudix-spin` and `roudix-ember` turn the logo with 48 pre-rendered anti-aliased frames (no more jagged `Image.Rotate`). `roudix-light` gets a light password box, dark bullets and a soft shadow so the logo stands out on cream. The password prompt shows a `ask-question` answer too, shrinks/centres long prompts and messages, hides messages when Plymouth asks, and the bullets no longer overflow the box. `roudix-sonar` is now the logo itself sending the pings: a halo flashes around it and bright rings leave its outline, thinning and fading as they spread. Shared code moved to `common.script` / `prompt.script` (no more nine copies).

- **Wallpapers moved to their own repo** · [`RoudineBWT/roudix-wallpapers`](https://github.com/RoudineBWT/roudix-wallpapers) (flake input `roudix-wallpapers`) now holds every wallpaper: the PNG/JPEG ones (Amber Repose, Kaede Shrine, Ember Cove, Ember Halo, Bamboo Dusk, Emberlit Valley, Emblem, Solstice, Moonrise and the nine new ones) and the SVG ones (Roudix, Cosmos, Logo, Orbit, Drift). `roudix-branding` takes the repo as its `wallpapers` argument (`"${inputs.roudix-wallpapers}/wallpapers"`) and reads every image from it instead of `assets/wallpapers/`, which is removed. The same input is passed in `iso/flake.nix`, so the live ISO still ships the default wallpaper. The default (Roudix Amber Repose), the KDE package ids and the GNOME picker entries are unchanged, and the repo has its own `update-flake-lock` workflow.

- **Icon theme moved to its own repo** · [`RoudineBWT/Roudix-icon-theme`](https://github.com/RoudineBWT/Roudix-icon-theme) (flake input `roudix-icon-theme`) now holds the native **Roudix** and **Roudix-Light** icon themes, with their tools, previews and licences. Roudix uses the repo's `roudix-icon-theme` package instead of building `pkgs/roudix-icon-theme/`, which is removed. The same input is used in `iso/flake.nix`, so the live ISO still offers the theme. The input does not follow Roudix's `nixpkgs`, so the package built by the repo's CI is downloaded from `roudix.cachix.org` instead of being built on your machine. The theme names and the `roudix` / `roudix-light` choices are unchanged, and the repo has its own `update-flake-lock` workflow.


### 🗑️ Removed

- **Helium Widevine workaround** (`modules/home/apps/browser/helium-widevine.nix`): Helium 0.23.1.1 and later downloads Widevine itself when a site asks for it (accept its prompt, then reload the page).

---

## [2026.12.09] - 2026-12-09

### ✨ Added

- **Ardia browser** (from Roudix-browser): `roudix.browsers` accepts `"ardia"` or `"ardia-nightly"` (one at a time: same binary and `.desktop` file). Also offered by the installer and `roudix-switcher`. x86_64 only.

### 🔄 Changed

- **Millennium now comes from nixpkgs** (`steamWithMillennium`): upstream removed its Nix flake, so the `millennium` flake input and its overlay are gone. `roudix.gaming.steam.millennium.enable` works as before. At each launch Steam removes the `libXtst.so.6` links left by Millennium (old flake, or after disabling the option). The Millennium entry leaves the store's flake list.

### 🗑️ Removed

- **Umbriel: the `*-mocha` effect variants and `sakura-roudix`** (`roudix-plus-mocha`, `roudix-aurora-mocha`, `roudix-wobbly-mocha`, `roudix-orbit-mocha`, `sakura-roudix`) of `roudix.umbriel.effects`. Use the setup of the same name without the suffix (or `sakura-overdrive`): it follows the Noctalia palette. `roudix-logo`, `roudix-logo-wobbly` and `roudix-full` keep their fixed Roudix palette (the logo needs it); `roudix-full-noctalia` follows Noctalia. A `local.nix` still setting a removed value no longer evaluates.

---

## [2026.12.08] - 2026-12-08

### ✨ Added

- **Hyprland: `modules/home/hyprland-custom.nix`** (copy `hyprland-custom.nix.example`; gitignored and auto-imported by `local.nix` like `niri-custom.nix` / `umbriel-custom.nix` / `mango-custom.nix`). Its Lua block is written to `~/.config/hypr/config/custom.lua` and loaded last by `hyprland.lua`, so personal `hl.config()` / `hl.monitor()` / `hl.bind()` / `hl.window_rule()` no longer require editing the read-only copy of `dotfiles/hyprland/`. A syntax error in it now raises a notification instead of being swallowed.
- Hyprland autostarts `openrgb` when `roudix.rgb = "openrgb"` (same as MangoWC).
- **Default apps on the tiling compositors** (niri, Hyprland, MangoWC, Umbriel): new `roudix.defaultApps.*` options write `~/.config/mimeapps.list` (home-manager `xdg.mimeApps`, in `modules/home/apps/default-apps.nix`), so links, folders, text files, images, videos / audio, `mailto:` and magnet links open in the apps you picked instead of whatever the system found first. The file manager, video player, mail client and torrent client simply follow `roudix.fileManager` / `roudix.videoPlayer` / `roudix.mailClient` / `roudix.torrentClient`, the image viewer follows `roudix.desktopIntegration` (Loupe or Gwenview). Two real choices: `roudix.defaultApps.browser` (one of `roudix.browsers`, or `"zen"`; `null` = `roudix.browser.default`) and `roudix.defaultApps.textEditor` (`"text-editor"` or `"code-editor"` = `roudix.editor`). Off on GNOME / KDE / Cinnamon / COSMIC (their own settings panel does it); `roudix.defaultApps.enable = false` keeps `mimeapps.list` yours. A user's own `xdg.mimeApps.defaultApplications` overrides ours. `roudix-switcher` gets a "Default Apps" page (hidden on the full desktop environments) whose browser list follows the browsers ticked on the Browser page.
- **Roudix Config: new “Screens” page** (GUI and TUI; Umbriel, Niri and MangoWC). The GUI draws the screens to scale on a canvas: drag one to arrange them (it snaps to the edges of the others, never overlaps, and the layout stays in the positive quadrant), then per screen: resolution and refresh rate as two lists built from the detected modes (plus a custom `WxH@Hz` field), scale slider (0.5× to 4×), rotation and flip, variable refresh rate (`vrr`: Umbriel `off` / `on` / `fullscreen`, Niri `variable-refresh-rate` `false` / `true` / `"on-demand"`, Mango `vrr:0|1`) and exact X / Y position. The position is new in the stored overrides (`overrides.output.<name>.position`, written as Umbriel `position = [x y]`, Niri `position { x; y }` and Mango `x:` / `y:` in the `monitor_rule`). Edits are kept until "Save", then "Rebuild". The TUI form gets the same position and VRR fields so editing a screen there never drops them. `pycairo` joins the app's Python environment for the canvas.

### 🔄 Changed

- Brave channels and Helium now both come from the `roudix-browser` flake input, which replaces the `brave` and `helium` inputs. `roudix.store.systemFlakePackages` entries starting with `brave#` or `helium#` keep working.
- **Hyprland** · the media player bind (`Mod+M`) follows `roudix.videoPlayer` (`vlc`, `clapper`, `mpv`, `celluloid`; not registered with `"none"`) instead of a hardcoded Clapper, which is not installed with the default `vlc`.
- **Hyprland** · `papirus-icon.nix` (Noctalia-synced folder recolor) replaces the static `papirus-folders.nix`, like niri / Umbriel / MangoWC.
- **Hyprland** · VRR is set per output like niri (Legion `DP-1` fullscreen-only, HKC `DP-3` off); touchpad natural scroll and `workspace_back_and_forth` match niri; `NIXOS_OZONE_WL=1` is exported (native Wayland for the nixpkgs Chromium/Brave/Helium wrappers); the browser, Spotify and EasyEffects window rules cover every `roudix.browser.*` choice and both EasyEffects app ids.

### 🐛 Fixed

- Host configurations no longer import the removed `brave` input, and the browser module no longer asks for the undefined `brave-previews` argument (both stopped the system from evaluating).
- **Hyprland** · `Mod+Shift+P` (monitors off) could not be undone by moving the mouse or pressing a key (`mouse_move_enables_dpms` / `key_press_enables_dpms` were left at their `false` default). Also disables Hyprland's default wallpaper and logo, which flashed behind the shell's wallpaper at login.
- **Roudix icon theme** · the Papirus fallback no longer leaks through. Every place, device and file-type name that Papirus-Dark has and Roudix lacked is now drawn in the Roudix palette — 42 folders (`folder-projects`, which showed up in Catppuccin / Papirus blue, `folder-code`, `folder-applications`, `folder-books`, `folder-backup`, `folder-github`, `folder-gitlab`, `folder-steam`, `folder-wine`, `folder-torrent`, `folder-linux`…, plus the `-open` variants and `user-home-open`), 17 devices (`blockdevice`, `bus-usb`, `soundcard`…), ~240 file types (game ROMs and retro disks, VirtualBox / VMware images, KiCad, Wolfram, Typst, Zig, Vue…, aliased to an existing Roudix page or given a glyph page) and 4 small apps. New `pkgs/roudix-icon-theme/tools/extras_missing.py` (with a `--check` mode), run after `extras_complete.py`; the theme now reports 0 missing places / devices / file types against Papirus-Dark.

### 🗑️ Removed

- **Hyprland** · the dead `dotfiles/hyprland/config/colors.lua` (never copied: the palette comes from the generated `config/colors.lua`) and the empty `modules/home/desktop/hyprland/_include-noctalia.nix`.

---

## [2026.12.05] - 2026-12-05

### ✨ Added

- **plymouth,switcher** · Add new Plymouth themes and CachyOS icons

### 🐛 Fixed

- Add Velocitty palette and drop unused binding i18n: translate legacy GPU and Velocitty strings

---

## [2026.12.04] - 2026-12-04

### ✨ Added

- **gaming** · Add Minecraft Bedrock as an opt-in gaming app

### 🐛 Fixed

- **flake** · Update helium-nix URL because another one does not get update anymore

---

## [2026.12.01] - 2026-12-01

### ✨ Added

- **icon-theme** · Add symbolic icons and update index.theme
- **cosmic** · Add Polkit agent for GUI authentication prompts
- **roudix-icon-theme** · Add Roudix and Roudix-Light icon themes

### 🐛 Fixed

- **hosts** · Correct typo in console keyMap

---

## [2026.11.21] - 2026-11-21

### ✨ Added

- **roudix-store** · Add dynamic featured app list
- **roudix-store** · Add featured app support
- **pipewire** · Add Elgato Wave:3 microphone fix
- **roudix** · Add Luciole as a file manager choice
- **roudix-cursor** · Add cursor theme and live recolouring support

### 🐛 Fixed

- **roudix-installer** · Add a temporary zram/swap file for nixos-install on low-memory machines
- **roudix-installer** · Re-run through the Nix wrapper when restarting as root
- **roudix-installer** · Restart as root on installer images before installing feat(roudix-installer): pick list entries with the arrow keys in the TUI
- **roudix-installer** · Detect stock NixOS live ISOs so the disk and user steps show up
- **roudix-installer** · Fix nix build, add UI choice, fill missing translations

---

## [2026.11.15] - 2026-11-15

### ✨ Added

- **office** · Add ONLYOFFICE Desktop Editors as a second office suite
- **roudix** · Add new features and translations for Roudix modules
- **roudix** · Add optional office suite, scanners, and OpenVPN support

---

## [2026.11.12] - 2026-11-12

### 🐛 Fixed

- **roudix-switcher** · Update icon for Vesktop option

---

## [2026.11.11] - 2026-11-11

### ✨ Added

- **roudix** · Add options for Mesa-git and Nvidia driver sources
- **roudix-mono-font** · Add RoudixMono and RoudixSans Nerd Fonts
- **system/gaming** · Add MangoHud preset management
- **roudix-installer** · Add support for hybrid-graphics laptops

### 🐛 Fixed

- **umbriel** · Update documentation and blur settings

---

## [2026.11.05] - 2026-11-05

### ✨ Added

- **roudix-plymouth** · Add "roudix-ember" theme
- **boot** · Add Roudix Plymouth boot splash first take

---

## [2026.11.04] - 2026-11-04

### ✨ Added

- **boot** · Secure Boot for systemd-boot, hidden on legacy BIOS + fix(iso): brand the BIOS (syslinux) boot menu
- **secure-boot** · Add guided Secure Boot setup script
- **roudix** · Add printing module and disable it by default
- **roudix** · Add Cressida as an optional app

### 🐛 Fixed

- **gaming** · Correct typo in gamescope-session.nix

---

## [2026.10.30] - 2026-10-30

### ✨ Added

- **Cinnamon: the new XApps of Linux Mint 27 "Adrien" (Cinnamon 6.8)** are installed: `superlight` (system monitor), `unfold` (archive manager), `clockenstein` (calendar), `xepub` (ePub reader) and `velocitty` (terminal), all packaged in nixpkgs. `gnome-system-monitor` and `gnome-calendar` are added to `environment.cinnamon.excludePackages` since Superlight and Clockenstein replace them. `file-roller` is kept as the backend of Nemo's "Extract here" (nemo-fileroller); `roudix.terminal` stays the default terminal.
- **`roudix.terminal = "velocitty"`** · Velocitty (the XApp terminal of Linux Mint 27, `pkgs.velocitty`) as a terminal choice, also in `roudix-switcher`, the panel / dash pins on GNOME, KDE and COSMIC (`org.x.velocitty`), `roudix-welcome` and the rebuild window of `roudix-config` (`velocitty -e`). It has no Roudix colour palette yet and no window rules in the tiling compositors (like Foot, Alacritty and WezTerm). Not offered in the installers (like Ptyxis and Konsole).
- **Cinnamon (X11) is forced on the old GPUs that run Wayland poorly or not at all**: `hardware.myGpu = "amd-terascale"` or `"nouveau"`, and NVIDIA with `hardware.nvidiaLegacy` on the `470` (Kepler) or `390` (Fermi) branch. Every other desktop of Roudix is a Wayland session, which those cards cannot carry (OpenGL only and no Vulkan on TeraScale, no Vulkan and unstable compositors on nouveau for Fermi and older, limited / no Wayland on the 470 / 390 drivers). The new `modules/system/desktop/legacy-gpu.nix` overrides `roudix.desktop.type` with `"cinnamon"` (so it also holds when a `local.nix` still says `niri` after `roudix-hw-sync` changed the GPU); `roudix.desktop.forceCinnamonOnLegacyGpu = false` opts out. Maxwell / Pascal / Volta (legacy 580), `amd-legacy`, Intel and recent GPUs keep the free choice. The installers (GTK and `--tui`) do not ask for the desktop on those GPUs, the GTK row is locked on Cinnamon with an explanation (and gets the previous choice back when the GPU changes), `roudix-switcher` greys out the other desktops, and `roudix-hw-sync` prints a note.
- GPU profiles for the older cards that had none (all available on nixos-unstable): **`hardware.myGpu = "amd-terascale"`** (Radeon HD 2xxx–6xxx, X1xxx and the pre-Kaveri APUs: Llano / Trinity / Richland; `radeon` + Mesa r600 / r300, OpenGL only, no Vulkan; before, `roudix-hw-sync` only warned that "no profile fits"), **`hardware.myGpu = "nouveau"`** (NVIDIA open-source driver, for Fermi and older: GeForce 8/9, GT 1xx–3xx, GeForce 4xx/5xx, where no proprietary branch builds on a recent kernel; also an opt-in alternative on Kepler and newer; an Optimus laptop with `hardware.nvidiaLaptop` still gets its Intel / AMD iGPU stack) and **`hardware.nvidiaLegacyBranch`** (`"580"` Maxwell / Pascal / Volta as before, `"470"` Kepler GeForce 6xx/7xx → `nvidiaPackages.legacy_470`, `"390"` Fermi → `nvidiaPackages.legacy_390`), used with `hardware.nvidiaLegacy`. `legacy_390` has no PRIME offload nor driver power management (hybrid laptops fall back to PRIME sync) and is refused by an assertion on kernel >= 7.2, where nixpkgs marks it broken; the 470 / 390 branches also skip Dynamic Boost, accept NVIDIA's legacy licence automatically and do not install `nvidia-settings` (its GTK2 build is broken in nixpkgs). `legacy_340` (Tesla) is broken on kernel >= 6.19 in nixpkgs, so those cards go to `nouveau`. `roudix-hw-sync` (app and terminal; new `--nvidia-branch`, `--gpu amd-terascale|nouveau`) and the installers (GTK and `--tui`) pick the profile and branch from the card's PCI ID (new Fermi / Kepler table generated by `scripts/gen-nvidia-gpu-ids.py`, like the AMD one), and `roudix-switcher` gets a legacy branch selector. In the installer and the switcher the legacy driver and the open kernel modules now exclude each other: legacy on greys out "Open kernel modules" and the beta driver, open modules on greys out "legacy". A legacy driver is always built locally from nixpkgs, so with it the installer (GTK and `--tui`) forces the driver source to `nixpkgs` and the kernel source to `xddxdd` with `nixpkgs-lts` as the proposed kernel (plain gcc LTS: the CachyOS / clang-LTO kernels of Chaotic-Nyx are what breaks old modules), the switcher greys out the driver source, and `roudix-hw-sync` writes the same sources and moves a cachyos `hardware.myKernel` to `nixpkgs-lts`. The `nouveau` GPU choice is labelled "Nouveau (NVIDIA open source)" in the installers and `roudix-hw-sync`.
- Two more wallpapers, **Roudix Ember Halo** (`roudix-ember-halo.png`, the red panda in a glowing emblem ring above a misty autumn lake) and **Roudix Amber Repose** (`roudix-amber-repose.png`, the red panda resting by a torii under the Roudix emblem sun), in the GNOME picker and as KDE wallpapers (`RoudixEmberHalo`, `RoudixAmberRepose`). Same dark orange palette as Ember Cove.
- **Default wallpaper** · **Roudix Amber Repose** () replaces Roudix Kaede Shrine on GNOME, KDE (desktop and Plasma login), COSMIC, Cinnamon/LightDM and the live ISO. Kaede Shrine stays available in the picker. Only fresh installs and  pick up the new default; an existing wallpaper choice is never overwritten.
- Two more wallpapers, **Roudix Kaede Shrine** (`roudix-kaede-shrine.png`, a maple tree, a torii and a pagoda over a misty lake) and **Roudix Solstice** (`roudix-solstice.png`, the Roudix emblem as a sun above ember mountains), in the GNOME picker and as KDE wallpapers (`RoudixKaedeShrine`, `RoudixSolstice`). Same dark orange palette as Ember Cove.
- Four more boot splashes (`roudix.boot.plymouth.theme`): `"roudix-dots"` (logo with five bouncing dots), `"roudix-orbit"` (logo inside a ring of dots, a comet running around it), `"roudix-sonar"` (rings spreading from the logo, thin progress bar) and `"roudix-light"` (cream background, progress line along the bottom of the screen, dark prompt text). Previews in `roudix-switcher`, listed in the GTK / terminal installers. They share their password prompt and message code (`pkgs/roudix-plymouth/prompt.script`, appended to each theme's script at build time).
- Minecraft Bedrock as an opt-in gaming app (`roudix.gaming.apps.bedrock.enable`, off by default) through [BedrockOnLinux](https://github.com/Wyze3306/BedrockOnLinux) (Minecraft Bedrock for Windows run with WineGDK: Xbox sign-in, Friends, servers and Realms), from the new `bedrock-on-linux` flake input (follows our `nixpkgs`, as its README recommends). The package is only the launcher: the Wine engine and the game itself are downloaded at first launch, under your own Microsoft account, so you must own Minecraft. Listed next to the other launchers in the GTK installer and `roudix-switcher`, and in `docs/features*.md` / `docs/installation*.md`. `nix flake lock` is needed once to record the new input.
- `Roudix` / `Roudix-Light` icon themes (`pkgs/roudix-icon-theme`, `nix build .#roudix-icon-theme`), a complete theme drawn for Roudix next to Papirus-Roudix / Tela-Roudix, which stay as they are. Dark (or cream) tiles with orange glyphs in the style of the Roudix Store icon; ~220 brand logos (Simple Icons, recentred and recoloured; Word / Excel / PowerPoint / Outlook / OneNote / Office / Teams / Skype / Messenger / VS Code / Slack / Edge / Chromium redrawn by hand), ~700 more app icons converted from Tela / Papirus into the Roudix palette, Roudix folders, file-type pages, device and category icons, and the Roudix logo as `start-here`. Pick it with `roudix.iconTheme = "roudix"` / `"roudix-light"` (also on the `roudix-switcher` "Icon Theme" page); the default stays `"papirus"`. Symbolic UI icons and anything not drawn fall back to Papirus-Dark / Papirus-Light, which is installed with it. The icons converted from Tela / Papirus are GPL-3.0 (see `THIRD_PARTY.md`); `ROUDIX_NO_IMPORT=1 python3 pkgs/roudix-icon-theme/tools/build_roudix.py …` regenerates a fully permissive build. The ISO's `iso/flake.nix` passes the new package to `icon-theme.nix`.
- Luciole (`github:noctalia-dev/luciole`, Noctalia's native Wayland file manager) as a `roudix.fileManager` choice (`"luciole"`), from the new `luciole` flake input (no `nixpkgs.follows`: its package pins its own glycin / gdk-pixbuf). Only available with `roudix.desktop.shell = "noctalia"`: the NixOS module asserts it, `roudix-switcher` and the GTK / terminal installers only list it while Noctalia is the selected shell (and fall back to Nautilus when the shell changes), and the installer never writes the invalid pair. Not the default. `nix flake lock` is needed once to record the new input.
- **`roudix-installer --tui`** · the terminal wizard, now part of the Python installer and replacing `roudix-installer.sh` (same screens as the GTK one: language, profile, disk, user, options, summary, *Simulate* / *Edit the options*, install; standard library only, no GTK needed). `roudix-installer` alone picks the GTK wizard when a display is available and the terminal one otherwise; `--gui`, `--tui`, `--dry-run` and `--lang` are available. The old script's extras came along: other systems in the EFI NVRAM offered as Limine entries (written to `boot.local.nix`, also in the GTK wizard), VM detection pre-enabling `roudix.vmGuest`, and the RAM SMBus / part number detection. Free text typed in the wizard is refused when it could break out of the Nix string it is written into.
- **`roudix.office = "onlyoffice"`** · ONLYOFFICE Desktop Editors (`onlyoffice-desktopeditors`) as a second office suite beside LibreOffice, in the GTK installer, `roudix-installer.sh` and `roudix-switcher`. The switcher's office selector now shows LibreOffice / ONLYOFFICE icons.
- Scanners, office suite and OpenVPN, all opt-in and off by default: `roudix.printing.scanners.enable` (SANE with `sane-airscan` + HPLIP, adds the user to `scanner` / `lp`), `roudix.office = "libreoffice"` with `roudix.officeDictionaries` (`"en"`, `"fr"`, `"es"`, `"de"`, `"it"`, `"pt"`), and `roudix.vpn.openvpn.enable` (NetworkManager OpenVPN plugin; WireGuard already worked). Available in the GTK installer, `roudix-installer.sh`, `roudix-switcher` and `docs/features*.md`.
- **`roudix-secureboot`** · guided Secure Boot setup, installed on every system (Limine and systemd-boot). It shows the keys, firmware mode, Secure Boot state, the bootloader's signature (Limine, or systemd-boot and its signed kernel images) and the EAC entry (Limine), runs `create-keys` and `enroll` (refusing outside Setup Mode, with a BitLocker reminder) and tells you the next step. Covered by an offline test (`scripts/test-roudix-secureboot.sh`). On Limine, from the EAC entry, it also reports MOKs that aren't well-known (through `eacnix-check`) and what to do about them ("Third-party keys" in `docs/secure-boot-eac.md`, e.g. Ventoy).
- Secure Boot with `roudix.boot.bootloader = "systemd-boot"`: `roudix.boot.secureBoot.enable` now signs it through lanzaboote (new pinned `lanzaboote` flake input; same sbctl keys as Limine), at parity with Limine: `roudix-secureboot` (status/verify check systemd-boot and the kernel images in `EFI/Linux`), the GTK installer, `roudix-installer.sh` and `roudix-switcher` now offer the Secure Boot switch with systemd-boot too ("Secure Boot (sign the bootloader)", translated into all supported languages). `roudix.boot.eac` stays Limine-only when Secure Boot is on. The Secure Boot and EAC options are hidden in the installers and `roudix-switcher` on a legacy BIOS machine (UEFI only).
- `roudix.apps.fluxer.channel` (`"stable"` by default, or `"canary"`) picks which Fluxer build is installed (`fluxer-desktop` / `fluxer-desktop-canary` from nix-gaming-edge; canary has its own app id, so it never overwrites stable). Also in the GTK installer and `roudix-switcher`, translated into all supported languages.
- Cressida, an unofficial native (C++ / Wayland) Discord client, as an opt-in app (`roudix.apps.cressida.enable`, off by default) from the new `cressida` flake input, next to Fluxer: also in the GTK installer and `roudix-switcher`, translated into all supported languages. Early development, Wayland only; like any third-party Discord client it can get an account flagged.
- Umbriel (synced with upstream up to `e0da106`, see the next entry for what is new after `55655e4`): `Mod+Ctrl+Alt+Left/Right/Up/Down` place the focused stacking window in a half of the screen and `Mod+Ctrl+Alt+C` restores it (`window-set-region` / `window-clear-region`, which replace `window-snap`); `virt-manager`, `virt-viewer` and `remote-viewer` no longer grab compositor shortcuts (`allow_shortcuts_inhibit = false`). `modules/home/umbriel-custom.nix.example` and `_general.nix` document `xwayland_primary_output`, `nvidia_sync_workaround` and scrolling columns wider than the output (extents up to `4.0`).
- Umbriel upstream changes `55655e4..e0da106` (nothing to migrate in Roudix; documented in `modules/home/umbriel-custom.nix.example`): `block_capture` window rule (hides a window from screenshots and screen shares, and raw export-dmabuf is no longer advertised), `effects.screen_cast` / `output.<name>.screen_cast_effect` (screen effect only while an output is shared), `workspace-move-to-output-*` now moves the whole workspace (new `-next` / `-previous` variants and `workspace-move-to-output <dest> [ws] [--output o]`), `proportional_size` on named scratchpads, `[animation.windows_opacity]` (window-rule opacity / blur now fades on focus change, on by default), title bar `button_glyph = "always" | "hover" | "never"` (replaces `button_icons` / `button_icons_on_hover`), DRM leasing of non-desktop (VR) displays, `umbriel config validate --json`. Many tab-group, workspace and xwayland-focus fixes.
- **Roudix Config (Umbriel)** · window rules get a "Screenshots and recordings" choice (`block_capture`, hidden from captures and screen shares; GUI and TUI, Umbriel only), the Settings tab gets "Fade window opacity and blur on focus change" (`animation.windows_opacity.enabled`, on upstream so it now shows as on even when the key is absent from `config.toml`) and "Title bar button symbols" (`button_glyph`), and the default layout choice now offers `stacking`. Translated into all supported languages.
- Secure Boot / EAC options in the GTK installer, `roudix-installer.sh` and `roudix-switcher` (off by default; the EAC entry is Limine only; the installer creates the sbctl keys, enrolling them in the firmware stays manual), translated into all supported languages.
- Opt-in Secure Boot and EAC Linux v2 boot path (`modules/system/boot/secure-boot.nix`, `docs/secure-boot-eac.md`), everything **off by default**. `roudix.boot.secureBoot.enable` signs Limine with sbctl (the Limine wallpaper and your kernel stay, no bootloader change); `roudix.boot.eac.enable` adds a separate "NixOS EAC" boot entry through the new `eacnix` flake input (pinned to an audited commit): NixOS on Fedora's or Bazzite's signed kernel behind Fedora's Microsoft-signed shim, with `vendor`, `addToBootOrder` and `generations` options. Epic has not confirmed that EAC accepts this setup yet; the doc covers the limits and the order of steps to enable it on an existing install. `nix flake lock` is needed once to record the new input.
- Umbriel (synced with upstream up to `76477c2`): `Mod+M` minimizes the focused floating window, `Mod+Shift+M` restores the latest minimized one and `Mod+Shift+D` minimizes/restores every floating window of the workspace. `modules/home/umbriel-custom.nix.example` documents the new server-side title bar (`appearance.title_bar`, `title_bar` window rule), `is_maximized_to_edges` / `is_cast_target` matches and the `windows_drag` physics tuning keys.
- Limine boot wallpaper in 4 formats — `roudix.boot.wallpaperAspect` = `"16x9"` (default, 1920x1080 / 2560x1440 / 4K), `"16x10"`, `"21x9"` or `"4x3"` (`modules/system/boot/bootloader/wallpaper-<format>.png`) — so the stretched image is no longer distorted on non-16:9 screens. The format follows the **main screen** (the connected one with the highest resolution): `scripts/detect-boot-aspect.sh` finds it, `roudix-installer` and `roudix-installer.sh` pre-select it (asked with Limine only), and `roudix-switcher` (System page) flags the matching format and says so when it no longer matches, to switch after changing screens. The wallpapers are generated by `scripts/gen-boot-wallpapers.py`. With several screens of different sizes Limine could pick the smaller one for its menu and wallpaper: `roudix.boot.menuResolution` (`"auto"` by default, or `"<width>x<height>"` → Limine's `interface_resolution`) forces the main screen's resolution; the installers recommend it when 2+ screens are connected and `roudix-switcher` offers it on the System page.
- `Papirus-Roudix` and `Tela-Roudix` icon themes (`modules/system/desktop/icon-theme.nix`): only the "places" icons (folders, home...) recolored with the Roudix primary, everything else inherited from the stock Papirus-Dark / Tela-dark. Built by Nix from `assets/palette/Roudix.json`, and the new default (`roudix.iconTheme = "papirus"` / `"tela"`) on GNOME, KDE, Cinnamon and COSMIC, as a default the user can still change in the desktop's own settings (KDE users still on the stock Papirus-Dark are moved once). The bare compositors are unchanged.
- COSMIC as a desktop choice (`roudix.desktop.type = "cosmic"`, also in `roudix-switch`, `roudix-switcher` and both installers): cosmic-comp + cosmic-greeter, Roudix Ember Cove wallpaper, keyboard layout from `roudix.keyboard*`, dock pinned like GNOME / KDE (browser(s), COSMIC Files, terminal, Roudix Store, Settings) and a **Roudix** folder in the app library for the Roudix apps (`X-Roudix`). All of it is a cosmic-config default (never overrides what the user changed). COSMIC's native theme is the Roudix colour scheme by default (`assets/cosmic/`, generated from `Roudix.json` by `scripts/gen-cosmic-theme`, shipped as system defaults, no Home Manager); the greeter follows the user's wallpaper (Kitsune by default). "Apply current theme to GNOME apps" is on by default (`com.system76.CosmicTk`), so GTK apps get the Roudix colours from COSMIC's own export, with no `gtk.extraCss`. `system76-scheduler` is off by default (SCX).
- `roudix-installer` (Python / GTK) can now convert an already installed NixOS: no
  disk page, config cloned to `~/.config/roudix`, applied with `nixos-rebuild boot`
  (the previous generation stays in the boot menu), privileged steps through
  polkit. `/etc/nixos` is copied to `/var/backups/roudix/nixos-<date>/` with a
  `RESTORE.txt`, `hardware-configuration.nix` is reused instead of regenerated over
  `/etc/nixos`, and a pre-flight warns about a small `/boot`, a bootloader change
  or an older `stateVersion`. `roudix-installer.sh` stays as the TTY fallback.
- *Simulate* button on the installer's summary page (the dry run, no longer an
  environment variable): generates the config in a temp dir, verifies every written
  option (as `roudix-installer.sh` did, the Python installer did not) and, on an
  installed NixOS, makes Nix evaluate the whole system.
- **Releases** · `scripts/release.sh` promotes `[Unreleased]` to a dated release
  (`v<YYYY.MM.DD>`) when `sync-main.yml` merges testing into main, then tags it and
  publishes a GitHub Release with those notes (feat/fix commit subjects as fallback
  if `[Unreleased]` is empty).
- `roudix-autoupdate` remembers the feat/fix commits each update brings: the
  "Rebuild scheduled" notification lists the first ones and `update --changes`
  shows them all, after the package diff.
- `roudix-switcher` now exposes options it was missing: password manager (`roudix.passwordManager`), Signal / ZapZap / Fluxer, the Umbriel effects (`roudix.umbriel.effects`), the Zen tweaks (`roudix.zen.tweaks.*`), the Gaming Mode HDR switch (`roudix.gaming.gamescopeSession.hdr.enable`) and the auto-update check interval (`roudix.autoupdate.interval`).
- Zen tweaks can target a chosen existing profile (`roudix.zen.tweaks.profile`, ~/.zen or ~/.config/zen) and Firefox gets the same tweaks as a user.js in a chosen profile (`roudix.firefox.tweaks.*`, ~/.mozilla/firefox or ~/.config/mozilla/firefox); `roudix-switcher` lists the profiles found. Umbriel effects are shown without icons.
- `roudix-hw-sync` (app and terminal) is translated like the other Roudix apps, via gettext
  (`po/<lang>.po`, compiled to `share/locale` by the package): French, Spanish, Brazilian
  Portuguese, Russian, Simplified Chinese, Hindi and Arabic, with the `.desktop` comment. The CLI's
  messages are translated too; the `--detect` key=value output stays untouched.
- `roudix-kernel-switcher` is translated the same way (same seven languages, `.desktop` comment
  included): kernel descriptions, group headings and every message of the app. Kernel names
  (`cachyos-lto-v3`, …) and the log file stay in English.
- GNOME Shell themes `Roudix-Dark` / `Roudix-Light`, generated from
  `assets/palette/Roudix.json` by `scripts/gen-gnome-shell-theme.py` (gnome-shell's
  own stylesheet recoloured, so layout tracks upstream) and shipped by
  `roudix-branding` (`share/themes/`). `Roudix-Dark` is the default shell theme on
  GNOME through the User Themes extension (now enabled by default); the shell keeps
  the Roudix orange whatever accent colour is picked in Settings.
- KDE Plasma colour schemes `RoudixDark` / `RoudixLight`, generated from
  `assets/palette/Roudix.json` by `scripts/gen-kde-colorscheme.py` and shipped by
  `roudix-branding` (`share/color-schemes/`). `RoudixDark` is now the default
  colour scheme on KDE (first login, and once for existing users still on the stock
  BreezeDark); `RoudixLight` is selectable in System Settings.
- **Terminal colour schemes from the same palette** · Konsole (`RoudixDark` /
  `RoudixLight` + default `Roudix` profile, always on KDE or when
  `roudix.terminal = "konsole"`), Ptyxis (`Roudix` palette, light + dark), and
  ghostty / kitty / alacritty / foot / wezterm through
  `modules/home/theming/terminal-theme.nix`. Theme files are managed by
  Roudix; the terminal's own config file is only created if absent, so existing
  configs are never overwritten.
- Definitive colour palette `assets/palette/Roudix.json` (dark + light), exposed to
  every Home Manager module through `modules/home/theming/palette.nix`
  (`config.roudix.palette.{dark,light,active,lib}` / `roudixPalette`), also
  installed as `~/.config/roudix/palette.json` and as a Noctalia colour scheme
  (`~/.config/noctalia/colorschemes/Roudix/Roudix.json`).
- `Justfile` (`just check`, `just ci`, …) and `scripts/ci-stubs.sh` to evaluate
  every host locally the same way CI does.
- **`check-eval.yml`** · every push / PR now evaluates all hosts and runs `ruff`
  (errors only), before the full build gate of the sync workflows.
- Issue templates (bug report, feature request).

### 🔄 Changed

- **Default wallpaper** · **Roudix Kaede Shrine** (`roudix-kaede-shrine.png`) replaces Roudix Ember Cove on GNOME, KDE (desktop and Plasma login), COSMIC, Cinnamon/LightDM and the live ISO (KDE package `RoudixEmberCove` → `RoudixKaedeShrine`; `roudix-lightdm-wallpaper --reset` now restores Kaede Shrine). Ember Cove stays available as an extra wallpaper in the GNOME picker and as the KDE `RoudixEmberCove` package. Docs updated.
- GPU detection in `roudix-hw-sync` (app and terminal) and the GTK / terminal installer now picks the right `hardware.myGpu` for AMD too, not only the NVIDIA generation: from the card's PCI device ID, a discrete RDNA / GCN 3+ card is `amd`, an APU (Ryzen, Carrizo, Steam Deck…) is `amd-igpu` and a GCN 1.x/2.x card (HD 7xxx, R7/R9 2xx, Kaveri) is `amd-legacy`; with several AMD GPUs the discrete modern one wins (an APU next to an RX card stays `amd`). TeraScale cards (HD 5xxx/6xxx, Trinity) and AMD IDs missing from the table get a warning instead of a guess (`roudix-hw-sync` keeps an `amd-igpu` / `amd-legacy` already chosen for an unknown ID). `roudix-hw-sync` also detects virtual GPUs (virtio-gpu, QXL, VMware SVGA, Bochs, VirtualBox, Hyper-V) as `hardware.myGpu = "vm"` (`--gpu vm` too), and its app shows the detected PCI IDs. The ID table is generated from the kernel's amdgpu / radeon lists by `scripts/gen-amd-gpu-ids.py`. New strings translated into all supported languages (the Arabic and Hindi ones would benefit from a native review).
- File picker (xdg-desktop-portal `FileChooser`) now follows `roudix.fileManager` on niri / hyprland / mangowc / umbriel: Nautilus → GNOME portal, Dolphin → KDE portal, Luciole → its own picker, pcmanfm-qt → LXQt portal, Nemo / Thunar → GTK. GTK stays as a fallback. Computed once in `filemanager.nix` (`roudix.filePicker`, internal) and read by the compositor modules; `config.hyprland` is now always defined so the packaged `hyprland-portals.conf` no longer overrides it. `roudix.desktopIntegration` still decides the rest of the portal stack (Settings, keyring, polkit).
- `roudix-installer` on a live ISO, including the stock minimal NixOS ISO: it is now detected as a live system (`/nix/.ro-store`, `/iso`), so the disk and user steps show up instead of the "already runs NixOS" mode, and a real install restarts itself as root through the Nix wrapper. `nixos-install` gets a temporary zram device and swap file on machines with less than ~15 GiB of RAM + swap, so the build is no longer OOM-killed. The TUI lists can be driven with the arrow keys (a number or text still works), `roudix-installer` run by hand from a terminal on a desktop asks for the graphical or terminal wizard, prompts no longer show stray characters (readline), the terminal wizard is translated into all supported languages, and `nix build` works again with recent nixpkgs (`makeWrapperArgs` as separate arguments). `scripts/i18n.sh fix` runs `update` then `check`.
- **`docs/installation*.md`** · the command to run the installer without the experimental features enabled (`nix --extra-experimental-features 'nix-command flakes' run …`, default branch, no `ref=`), and how to enable them permanently, in all supported languages.
- **Installer code shared by both front-ends** · the install steps are in `runner.py` (no GTK), the option lists in `choices.py`, the summary in `summary_rows.py`, the disk listing in `disks.py`; `main.py` is now the entry point choosing GTK or terminal (the GTK window moved to `gui.py`). `zram` devices are no longer offered as install disks. Terminal sessions use `sudo` (credentials cached once at the start) instead of polkit, and `sudo` now keeps the wrapper's `PATH`.
- MangoWC with the DMS or Caelestia shell now logs in through `dms-greeter` (`compositor.name = "mango"`), like niri and Hyprland, instead of ly. On Hyprland and MangoWC the keyring is wired to the `greetd` PAM service for both greeters.
- **Default wallpaper** · the red panda **Roudix Ember Cove** (`roudix-ember-cove.png`) replaces Roudix Kitsune on GNOME, KDE, COSMIC, Cinnamon/LightDM and the live ISO (KDE package `RoudixKitsune` → `RoudixEmberCove`). Dark `#14100D` surface and the Roudix orange logo, so it stays on the palette. New extra wallpaper **Roudix Bamboo Dusk** (`roudix-bamboo-dusk.png`, GNOME picker + KDE `RoudixBambooDusk`), a misty bamboo forest with the sleeping Pandoudix; it is a scenic picture, not palette-built, so it is not the default.
- Umbriel config follows the upstream action syntax change (`e8ab5b0`): actions with an argument now use a space instead of a colon (`spawn ghostty`, `workspace-switch 1`, `scratchpad-toggle music`). With the old `spawn:...` form every such keybind was rejected and the whole config was reported invalid. `input.window_snapping` (removed) is replaced by `layout.stacking.drop_zones = false`, and the `floating` layout is now called `stacking`.
- **Umbriel** · `input.focus.hover_raises = false` (hovering focuses without raising, so a floating ghostty/chat window is no longer buried by sweeping the pointer over the window below) and `input.window_snapping = false` is pinned — upstream now enables edge/corner snapping by default, Roudix keeps drops exactly where released.
- Roudix identity moved from Catppuccin Mocha Peach to the Roudix palette: logo
  (SVG + PNG), all app icons (switcher, store, config, hw-sync, kernel/scheduler
  switchers, installer), wallpapers SVG, installer CSS, ISO GRUB theme, fastfetch,
  `roudix-kitsune.png` (hue-remapped), the `*-mocha` / `sakura-roudix` Umbriel
  presets (names kept, colours now Roudix), Hyprland `colors.lua` and GTK (adw-gtk3) accent/surfaces now follow
  `assets/palette/Roudix.json`.
- README preview is now a slideshow (animated WebP: 3 Umbriel · Noctalia, GNOME,
  KDE Plasma, COSMIC, Cinnamon) built by `scripts/gen-preview-slideshow.py`.
  `assets/screenshot/preview.png` is removed; the desktop screenshots were
  replaced by new ones (`noctalia-1..3`, `cinnamon` added). The website hero is
  now a slideshow too, using lighter WebP copies in `assets/screenshot/web/`. The READMEs also state that compositor customization
  is left to the user (Roudix only ships the default Noctalia / DMS / Caelestia configs).
- Shell packages follow the nixpkgs Dux Labs rename: `pkgs.dux-shell` / `pkgs.dux-greeter` replace the `dms-shell` / `dms-greeter` aliases (evaluation warning). Flake module and option names (`programs.dank-material-shell`, `programs.dms-greeter`) are unchanged upstream.
- **Caelestia on Hyprland** · volume, mute and mic-mute keys use `wpctl`; the `caelestia:volumeUp` / `volumeDown` / `mute` global shortcuts never existed, so those keys did nothing.

### 🐛 Fixed

- **Plymouth themes** · the status / error message is now centred under the password box and clamped to the screen (it used to start 150 px left of centre and overlap the LUKS prompt in `roudix`, `roudix-spin`, `roudix-gradient` and `roudix-panda`).
- **Roudix icon theme** · the Desktop folder (`user-desktop`) is now a Roudix folder with a monitor glyph like the other places folders (it was a tile); zip and the other compressed archives (tar, gz, 7z, rar…) use a new zipper page icon (`application-zip`) while `.deb`/`.rpm`/`.jar` keep the package box; `.nix` files get a Roudix-coloured NixOS snowflake page (`text-x-nix`) instead of Papirus' blue one; ~50 missing app names are now covered in the Roudix palette (Brave channels, Zen, AyuGram, Chatterino, Cinny, Proton Pass, ZapZap, YTMDesktop, SongRec, LACT, Oversteer, vm-curator, DaVinci Resolve Studio, Betterbird, Ptyxis…) and the Roudix apps (`io.roudix.store`, `config`, `firewall`, `scheduler`, `roudix-installer`) ship in both variants (`tools/extras.py`, `tools/extras_apps.py`). Every remaining icon name drawn by Tela or Papirus is now covered too (`tools/extras_complete.py`): ~3,200 more app icons converted to the Roudix palette (+ ~9,400 alias names), and the missing places (folders, home, trash, network), file types and devices mapped to the matching Roudix icons, so nothing falls back to Papirus' blue/coloured icons any more; the theme grows from ~6 MB to ~28 MB per variant.
- French translation of the two `roudix-switcher` icon-theme subtitles (`Made for Roudix…`), in `pkgs/roudix-switcher/po/fr.po` and `scripts/i18n-compendium/fr.po`, so `scripts/i18n.sh check` passes again.

### 🗑️ Removed

- **`roudix-installer.sh`** · use `nix run "github:RoudineBWT/Roudix?dir=iso/roudix-installer" -- --tui` (docs updated).
- ly display manager (`modules/system/desktop/ly.nix`): it was enabled on every Hyprland setup next to the Noctalia/DMS greeter (two display managers at once) and pointed to a `hyprland-uwsm-fixed.desktop` session that nothing defines. The UWSM `nixos-fake-graphical-session` override moved to `hyprland.nix`.
- GRUB as a bootloader choice (`roudix.boot.bootloader = "grub"`, `roudix.boot.grub.*`, `grubExtraEntries`): nixpkgs has no Secure Boot path for it. Keep Limine (themed, Secure Boot) or systemd-boot. The UEFI-only restriction now applies to every remaining bootloader, so legacy BIOS machines are no longer covered.
