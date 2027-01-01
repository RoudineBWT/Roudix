**🇬🇧** · [🇫🇷](features.fr.md "Français") · [🇪🇸](features.es.md "Español") · [🇧🇷](features.pt_BR.md "Português (Brasil)") · [🇷🇺](features.ru.md "Русский") · [🇨🇳](features.zh_CN.md "简体中文") · [🇮🇳](features.hi.md "हिन्दी") · [🇸🇦](features.ar.md "العربية")

> Kernel Switcher, SCX Scheduler and Hardware Sync are now one app: **Roudix Hardware**.

<img src="../assets/mascot/stickers/pandoudix-gamer.png" align="right" width="110" alt="Pandoudix"/>

# Features

> **Jump to:** [Kernel](#kernel--performance) · [Boot](#boot) · [Gaming](#gaming) · [Desktops](#desktop-niri) · [Music](#music) · [Optional apps](#optional-common-apps) · [Browser](#browser) · [Other](#other)

## Kernel & Performance

- CachyOS kernel with NTSync enabled (`ntsync` module)
- Two kernel providers, selected automatically by `hardware.myGpu`:
  - AMD/Intel → [xddxdd/nix-cachyos-kernel](https://github.com/xddxdd/nix-cachyos-kernel), 36 variants (`hardware.myKernel`)
  - Nvidia → Chaotic-Nyx by default, 4 variants (`hardware.myKernelChaotic`) — ships `nvidia_cachyos`, a precompiled driver matched to their kernel, so no local Nvidia module rebuild on kernel bumps
  - Nvidia can opt into the xddxdd kernels instead with `hardware.nvidiaKernelSource = "xddxdd"` (same list as AMD/Intel, `hardware.myKernel`); the Nvidia module is then built locally on every kernel / driver bump
  - `hardware.nvidiaBeta = true` switches Nvidia hosts to the beta driver (always built locally, no precompiled module)
- Plain nixpkgs kernels also selectable on both providers, outside the CachyOS overlay entirely — `zen` (`linuxPackages_zen`), `nixpkgs-lts`, `nixpkgs-latest`, `nixpkgs-testing` (RC/mainline), `xanmod-lts` / `xanmod-latest` (XanMod). On Nvidia these fall back to a locally-rebuilt Nvidia module (no `nvidia_cachyos` cache)
- `hardware.myKernelSource` (`nixpkgs` / `master` / `staging-next`) takes only those nixpkgs kernels from a fresher nixpkgs for earlier kernel bumps, without touching the rest of the system
- ZRAM enabled (100% RAM, zstd, swappiness 150)
- zswap disabled
- CPU microcode auto-configured (Intel or AMD)
- Intel: `split_lock_detect=off` applied automatically
- ananicy-cpp (process priority daemon, CachyOS rules) — opt-in, off by default: `roudix.gaming.ananicy.enable = true`
- SCX scheduler support — live switching, no reboot required (bpfland, lavd, flash, p2dq, rusty…) via the Kernel Switcher GUI — a single password prompt via `scx-switch` handles ananicy-cpp stop/start and scheduler switching in one shot — **note:** SCX is not persistent across reboots; after a reboot ananicy-cpp restarts automatically and the scheduler must be re-applied via the Kernel Switcher GUI

## Boot

- Limine bootloader (default) — modern, fast, multi-disk support — or systemd-boot, selectable via `roudix.boot.bootloader`
- Limine boot wallpaper in 4 formats (16:9, 16:10, 21:9, 4:3), picked with `roudix.boot.wallpaperAspect` — both installers and `roudix-switcher` detect your main screen (the one with the highest resolution) and suggest the right one, handy after swapping screens. With several screens of different sizes, `roudix.boot.menuResolution` forces the Limine menu to your main screen's resolution (otherwise Limine may pick the smaller one)
- Automatic UEFI entry rename to "Roudix"
- Multi-OS boot menu (Windows, other Linux distros on separate ESPs)
- Boot label shows Roudix name + NixOS release version
- Opt-in Secure Boot (`roudix.boot.secureBoot.enable`, Limine signed with sbctl) and an optional separate "NixOS EAC" boot entry for Easy Anti-Cheat Linux v2 (`roudix.boot.eac.enable`) — both off by default, see [secure-boot-eac.md](secure-boot-eac.md)

## Gaming

- Steam + Proton-GE + Proton-CachyOS (x86_64-v3) + Gamescope (gamescope-wsi, session disabled by default)
- OBS capture env vars pre-configured (`OBS_VKCAPTURE` via `environment.sessionVariables`)
- Custom horizontal MangoHud overlay (`Powered By Roudix` label)
- Controller support (Steam Hardware + game-devices-udev-rules)
- 32-bit support for Wine/Steam
- `game-performance` wrapper — switches to a dedicated `tuned-adm` performance profile for the duration of a game, tracked via a `systemd-run --user --scope` cgroup (so it survives Steam re-forking/detaching) and restored on exit (usage: `game-performance %command%` in Steam launch options) — GameMode is disabled on purpose (incompatible with ananicy-cpp here)
- `ffmpegthumbnailer` available system-wide (video thumbnails in file managers)
- `protonup-qt` on KDE, `protonplus` on other DEs
- Heroic, Lutris, Faugus Launcher, Epic Games Launcher, Prism Launcher (Minecraft, or Modrinth App as an alternative — `roudix.gaming.apps.modrinth.enable`) and Vintage Story (via roudix-caches), plus Minecraft Bedrock as an opt-in via BedrockOnLinux (`roudix.gaming.apps.bedrock.enable`, off by default — Xbox sign-in, friends, Realms; you must own the game)
- Each gaming app individually toggleable via `roudix.gaming.apps.<lutris|heroic|faugus|epic|prismlauncher|vintagestory|mangohud>.enable` (all `true` by default)
- OpenBattlenet, an open-source Battle.net launcher (still early), is opt-in: `roudix.gaming.apps.openbnet.enable` (`false` by default)
- Hybrid-graphics laptops (AMD or NVIDIA dedicated GPU, with `roudix.laptop.enable`): the integrated GPU keeps the desktop and apps, the dedicated one is used on demand. `game-performance %command%` in Steam launch options runs the game on the dedicated GPU (`ROUDIX_NO_DGPU=1` opts a game out); `roudix-dgpu <command>` does the same for anything else (it wraps `switcherooctl launch`), and GNOME/KDE offer "Launch using dedicated GPU". The Steam client itself stays on the integrated GPU. For Minecraft, set Prism Launcher's *Settings → Custom commands → Wrapper command* to `roudix-dgpu`: only Java runs on the dedicated GPU, the launcher stays on the integrated one (Prism's own "Use discrete GPU" instance option is reported unreliable with AMD + AMD laptops). Same wrapper command for Heroic / Lutris. If a Vulkan game still picks the integrated GPU, add `DRI_PRIME=1!` to its launch options (the `!` hides the other GPU from Vulkan)
- Optional [Millennium](https://github.com/SteamClientHomebrew/Millennium) modded Steam client (themes + plugins) — off by default, enable with `roudix.gaming.steam.millennium.enable = true` (or from the installer). Unofficial mod; the `game-performance` sandbox tweak and the Proton compat tools keep working, and setting it back to `false` restores stock Steam
- Optional console-like Gaming Mode: `roudix.gaming.gamescopeSession.enable` adds a "Steam (Gaming Mode)" session on the login screen (Steam Big Picture in gamescope, VRR/HDR/MangoApp, refresh rate detected at launch). "Switch to Desktop" in Steam opens your desktop, and the "Return to Gaming Mode" app goes back without passing through the login screen. Based on GLF-OS; supports niri, umbriel, GNOME, KDE, Hyprland, MangoWC and COSMIC
- Optional Steam Deck-style autostart: `roudix.gaming.gamescopeSession.autoStart = true` boots straight into Gaming Mode with no login screen (greetd `initial_session` on niri/umbriel/Hyprland/MangoWC/COSMIC, display-manager autologin on GNOME/KDE). The "Steam (Gaming Mode)" login-screen session stays available; logging out of the desktop or a gamescope that fails 3 times in a row lands on the normal login screen
- Optional Decky Loader (Steam plugins) via `roudix.gaming.gamescopeSession.decky.enable`, fetched from Jovian-NixOS' flake input (`nix flake update jovian` to bump it, no sha to maintain by hand); no binary cache, so it is compiled locally on the first rebuild

## Desktop (Niri)

- Niri scrollable tiling Wayland compositor — provided via [niri-flake](https://github.com/epireyn/niri-flake) (epireyn), using `niri-unstable` by default, with the `niri-epireyn.cachix.org` binary cache pre-configured
- Config is Nix-native (`programs.niri.settings`), split by topic (general, animations, input, layout, outputs, binds, rules) and validated at build time via `niri validate` — a broken config fails the build instead of the compositor at login
- Noctalia/DMS live theme sync (matugen/DMS-generated colors, alt-tab, blur) is preserved by appending an `include` to the generated config rather than baking it in statically
- Noctalia (v5) modern shell
- xdg-desktop-portal-gnome + gtk (screencast + remote desktop portals configured)
- Roudix cursor: Material Cursors in the Roudix colours (24 px)
- adw-gtk3 + Papirus icons + Papirus Folders
- Element Desktop with gnome-libsecret / kwallet6 (auto-detected per DE)
- GNOME Polkit agent
- Login screen: Noctalia Greeter (default shell) or DMS Greeter (greetd) with the DMS shell

## Desktop (MangoWC)

- MangoWC Wayland compositor
- Noctalia / Dux Shell
- xdg-desktop-portal-gtk
- Roudix cursor: Material Cursors in the Roudix colours (24 px)
- GNOME Polkit agent
- Login screen: Noctalia Greeter with Noctalia, DMS Greeter (greetd) with Dux Shell
- adw-gtk3 + Papirus icons + Papirus Folders
- Zoom open animation + official bezier curves
- VRR + tearing enabled on gaming monitor (DP-1 1440p@240)
- Screenshots through the shell's own tool (`noctalia msg screenshot-*` or `dms screenshot`) — 3 keybinds
- rofi window switcher (Alt+Tab)
- XDG Desktop Portal env vars pre-configured (Pipewire screen capture, OBS, Discord Go Live)
- force_tearing + idleinhibit_when_focus on all gaming apps (Steam, Heroic, Minecraft, Lutris, Bottles)
- Unfocused window opacity (0.85)
- Hotarea overview (corner mouse gesture)
- Floating snap + drag tile-to-tile
- Scratchpad support: a generic pool for any window (move/toggle/restore),
  plus an opt-in (`roudix.mangowc.scratchpadApps`) named scratchpad per
  app for Discord/Element/Telegram/Spotify — each with its own toggle key

## Desktop (Umbriel)

- Umbriel scrollable tiling Wayland compositor — Noctalia's own native compositor, provided via [noctalia-dev/umbriel](https://github.com/noctalia-dev/umbriel) (Noctalia by default, Dux Shell/DMS as an alternative)
- Config is Nix-native (`programs.umbriel.settings`), split by topic (general, appearance, animation, input, layout, outputs, binds, rules) and validated at build time (`validateConfig = true`)
- Noctalia's live theme sync (matugen-generated colors) preserved via Umbriel's native `include.files` mechanism, no static color snapshot
- Roudix cursor: Material Cursors in the Roudix colours (24 px)
- adw-gtk3 + Papirus icons + Papirus Folders
- Hot corners (overview on mouse-to-corner) and a workspace overview (Mod+O)
- Scratchpad support (move/toggle/restore a floating window on demand)
- Per-workspace layout overrides (e.g. no gap on the gaming workspace)

## Desktop (Hyprland)

- Hyprland dynamic tiling Wayland compositor launched via UWSM
- Noctalia (default), Dux Shell or Caelestia — one Lua config tree (`dotfiles/hyprland/`), the shell is picked from `roudix.desktop.shell`
- xdg-desktop-portal-hyprland + gtk portal
- Roudix cursor: Material Cursors in the Roudix colours (24 px)
- GNOME Polkit agent (started via systemd user service)
- awww wallpaper daemon
- Screenshots through the shell's own tool (Noctalia, DMS or Caelestia) — 3 keybinds; satty is installed for annotation
- Personal overrides in `modules/home/hyprland-custom.nix` (loaded last, see [Desktop](desktop.md))

## Desktop (GNOME)

- GNOME (follows nixos-unstable branch)
- Curated extension set (blur, tiling, vitals...) — enabled via dconf
- Dash to Panel top bar with the GNOME Activities button, identical on every screen (ArcMenu is installed but disabled by default)
- Bloat removed via `environment.gnome.excludePackages`
- Papirus-Roudix icon theme (Papirus-Dark with folders in the Roudix colour — see `roudix.iconTheme`)
- adw-gtk3-dark GTK theme (dark mode by default)
- Roudix cursor: Material Cursors in the Roudix colours (24 px)
- Roudix wallpaper (light/dark based on system theme)
- `color-scheme = prefer-dark` applied via dconf
- Extension settings (ArcMenu, Dash to Dock, Dash to Panel, Blur My Shell...) pre-configured via `modules/home/desktop/gnome/_extensions.nix`
- Add/remove extensions without editing core files via `roudix.gnome.extraExtensions` / `roudix.gnome.disabledExtensions`
- Override wallpaper, theme, icons, cursor in `modules/home/local.nix`

## Desktop (KDE)

- KDE Plasma 6 with plasma-login-manager (Plasma 6.6+, nixpkgs unstable)
- KDE Connect enabled
- xdg-desktop-portal-kde
- Papirus-Roudix icon theme (Papirus-Dark with folders in the Roudix colour — see `roudix.iconTheme`)
- Breeze Dark look & feel + color scheme
- Roudix Dark wallpaper on login screen and desktop
- Curated packages: partitionmanager, kcalc, digikam, vlc...
- Bloat removed (Discover excluded)
- Override wallpaper, panels, icon theme in `modules/home/local.nix`

## Desktop (Cinnamon)

- Cinnamon with X11 session + LightDM (slick-greeter) — classic desktop, suited to older hardware
- Roudix Kaede Shrine wallpaper on the desktop and login screen (login wallpaper changeable with `roudix-lightdm-wallpaper`)
- Roudix logo as menu icon; default browser, Nemo, Roudix Store and Settings pinned in the panel (`roudix.desktop.cinnamon.pinnedApps`)
- Papirus-Roudix icons, dark theme for GTK4/libadwaita apps
- All of these are defaults: they never override what you changed

## Desktop (COSMIC)

- COSMIC (System76) with cosmic-comp + cosmic-greeter, Roudix Kaede Shrine wallpaper
- Roudix colour scheme as the native COSMIC theme (`assets/cosmic/`, generated from `assets/palette/Roudix.json`)
- Dock pinned with your browser(s), COSMIC Files, terminal, Roudix Store and Settings; Roudix apps grouped in a **Roudix** folder of the app library
- Keyboard layout taken from `roudix.keyboardLayout` / `roudix.keyboardVariant` / `roudix.keyboardOptions`
- COSMIC Store not installed (Roudix Store replaces it); `system76-scheduler` off by default (SCX)

## Noctalia templates

- Ready-made Noctalia settings (bar, dock, widgets, lock screen): `roudix.noctalia.template` = `"roudix"` (default), `"lysec"`, `"minimal"` or `"none"`, plus your own in `modules/home/noctalia-templates/`
- Theme and wallpapers are changed live in Noctalia's Settings and are never overwritten by a rebuild or a template switch
- Switch with `roudix-noctalia-switch <template>` or in **Roudix Customizer → Noctalia**; modes `home-manager` (template is the config) or `unmanaged` (copied once)
- Full guide: [noctalia.md](noctalia.md)

## Default apps (tiling compositors)

- On niri / Hyprland / MangoWC / Umbriel, `roudix.defaultApps.*` writes `~/.config/mimeapps.list` so links, folders, text, images, videos, `mailto:` and magnet links open in the apps you picked. Off on GNOME / KDE / Cinnamon / COSMIC (their own settings do it)

## Boot splash, icons & system

- Plymouth boot splash with nine themes (`roudix.boot.plymouth.theme`: `roudix`, `roudix-spin`, `roudix-gradient`, `roudix-ember`, `roudix-panda`, `roudix-dots`, `roudix-orbit`, `roudix-sonar`, `roudix-light`) — `roudix-panda` is Pandoudix waving at boot and sleeping at shutdown 🐼
- Native Roudix and Roudix-Light icon themes (separate repo `roudix-icon-theme`), next to Papirus-Roudix
- Kernel CVE mitigations (`roudix.security.mitigations`, on by default), monthly btrfs scrub (`roudix.btrfs.autoScrub`, on by default), optional hibernation (`roudix.boot.hibernation.enable`)

## Music

Pick one via `roudix.musicPlayer` — `"spotify"` (default), `"ytmdesktop"`,
`"sonora"` or `"none"`.

- `"spotify"` — Spotify patched with Spicetify. Local theme, "colorful" by
  default (or "comfy"), plus adblock + hide podcasts extensions — see
  toggles below.
- `"ytmdesktop"` — YouTube Music Desktop App (unofficial, Electron-based
  YouTube Music client).
- `"sonora"` — [Sonora](https://github.com/sonorahq/sonora), a native
  (Rust/GPUI) client for Spotify, YouTube Music, Apple Music, Deezer and
  Subsonic in a single app. Optional `roudix.sonora.provider` picks the
  provider it starts on (`"youtube"` = YouTube Music). It doesn't bypass
  subscriptions: if a service requires one, so does Sonora.

## Optional common apps

GIMP, Inkscape, SongRec and EasyEffects (+ rnnoise-plugin) ship by default but
can each be turned off individually via `roudix.apps.<name>.enable` (`gimp`,
`inkscape`, `songrec`, `easyeffects`).

Signal and ZapZap (an unofficial, native-feeling WhatsApp desktop client)
have no real alternative to switch between, so they're plain opt-in booleans,
off by default: `roudix.apps.signal.enable` and `roudix.apps.zapzap.enable`.

Fluxer, a self-hostable Discord alternative, is the same kind of opt-in
boolean: `roudix.apps.fluxer.enable`. It isn't in nixpkgs yet, so it's
pulled straight from the `nix-gaming-edge` flake input's prebuilt
`fluxer-desktop` package. It's deliberately independent of `roudix.discord`
and `roudix.gaming.enable` — nothing stops you from wanting both Discord
and Fluxer, or Fluxer without any gaming setup. `roudix.apps.fluxer.channel` picks the release channel: `"stable"` (default) or `"canary"` (fresher builds that are more likely to break; it installs as `fluxer-canary`, with its own app id).

Cressida is an unofficial, native (C++ / Wayland) Discord client, and another opt-in boolean: `roudix.apps.cressida.enable`. It isn't in nixpkgs either, so it comes from its own `cressida` flake input ([Ly-sec/Cressida](https://github.com/Ly-sec/Cressida)). It's independent of `roudix.discord`, Fluxer and `roudix.gaming.enable`. Two caveats from its own documentation: it's in early development (no video calls yet, some settings incomplete) and, like any third-party Discord client, it can get an account flagged or restricted — keep that in mind before using your main account. Wayland only, no X11 backend.

A mail client and a password manager are also available, opt-in (off by
default): `roudix.mailClient` — `"thunderbird"` (full-featured),
`"betterbird"` (a fine-tuned Thunderbird fork, pulled from the
[betterbird-nix](https://github.com/TheAnachronism/betterbird-nix) flake
input — not in nixpkgs yet) or `"geary"` (lightweight GNOME client);
`roudix.passwordManager` —
`"bitwarden"` (cloud-synced), `"keepassxc"` (local, offline vault) or
`"protonpass"` (cloud-synced, Proton account).

Also available, opt-in (off by default): a torrent client via
`roudix.torrentClient` — `"qbittorrent"` (feature-rich, Qt-based),
`"fragments"` (minimal GNOME/libadwaita client), `"deluge"` (plugin-based) or
`"none"` (default).

Also opt-in (off by default): an office suite via `roudix.office` — `"libreoffice"` (Writer, Calc, Impress), `"onlyoffice"` (ONLYOFFICE Desktop Editors, built around .docx / .xlsx / .pptx) or `"none"` (default). On NixOS LibreOffice ships without spell-check dictionaries, so `roudix.officeDictionaries` installs them system-wide (hunspell + hyphenation): a list among `"en"`, `"fr"`, `"es"`, `"de"`, `"it"` and `"pt"`, e.g. `[ "fr" "en" ]`.

`roudix.printing.scanners.enable` turns on scanner support through SANE — network scanners via `sane-airscan` (driverless, eSCL/AirScan) and HP scanners via HPLIP — and adds your user to the `scanner` and `lp` groups. It's independent from `roudix.printing.enable` (CUPS): a standalone scanner works without it. Brother and legacy Epson backends aren't included; add them to `hardware.sane.extraBackends` in `local.nix`.

`roudix.vpn.openvpn.enable` adds the NetworkManager OpenVPN plugin so `.ovpn` files can be imported from the network settings. WireGuard already works natively in NetworkManager and needs nothing.

## Spicetify

- Theme: `roudix.spicetify.theme` — `"colorful"` (default, sanoojes/spicetify-colorful) or `"comfy"` (bundled Comfy theme)
- Color scheme: `roudix.spicetify.colorScheme` — `null` (default) uses the theme's own default ("noctalia" for colorful, "Comfy" for comfy)
- Extensions toggleable individually: `roudix.spicetify.extensions.adblock.enable`, `roudix.spicetify.extensions.hidePodcasts.enable` (both default `true`)
- Marketplace custom app: `roudix.spicetify.marketplace.enable` (default `true`)

## Browser

- Configurable browser list via `roudix.browsers` option
- Supports `brave` (also `brave-beta`, `brave-nightly`, `brave-origin`, `brave-origin-beta`, `brave-origin-nightly`), `helium` (via Roudix-browser — Helium downloads Widevine itself, on request, when a site needs DRM), `ardia` or `ardia-nightly` (via Roudix-browser, one channel at a time), `vivaldi` or `vivaldi-snapshot` (via Roudix-browser, with proprietary codecs and Widevine; `vivaldi-snapshot` is the weekly snapshot / nightly channel and can be installed next to `vivaldi`), `firefox`, `librewolf`, `chromium`, `ungoogled-chromium`, `google-chrome`, `microsoft-edge`, or `[]` for none
- Zen Browser available separately via `roudix.zen.enable = true` (disabled by default); channel selectable via `roudix.zen.variant` — `"twilight"` (default) or `"beta"`

## Other

- Discord selectable via `roudix.discord` — `"vencord"` (patched client, default), `"vanilla"` (unpatched), `"vesktop"` (standalone Vencord client, native Wayland) or `"none"` (not installed)
- Telegram selectable via `roudix.telegram` — `"telegram"` (official Telegram Desktop), `"ayugram"` (unofficial fork: ghost mode, anti-recall, local message history...) or `"none"` (default, not installed)
- Code editor selectable via `roudix.editor` — `"zed"` (default), `"vscode"`, `"neovim"` or `"none"` (manage your own, e.g. AppImage/Flatpak)
- Graphical (Wayland) keyboard layout via `roudix.keyboardLayout` / `roudix.keyboardVariant` (XKB, e.g. `"be"` / `"intl"`) — independent from `console.keyMap`, which only covers the TTY before the graphical session starts; has no effect on GNOME/KDE, which manage their own layout
- Keyring + xdg-desktop-portal stack for "bare" compositors (Niri, Hyprland, MangoWC, Umbriel) selectable via `roudix.desktopIntegration` — `"gnome"` (gnome-keyring + xdg-desktop-portal-gtk/-gnome, default) or `"kde"` (KWallet + xdg-desktop-portal-kde + polkit-kde-agent, and the GNOME apps swapped for Kate / Gwenview / KDE Partition Manager / Dolphin; adw-gtk3, nwg-look, qt6ct and gvfs are kept so GTK apps stay themed); no effect on GNOME/KDE sessions, which keep their native stack
- `nix-ld` enabled system-wide — run unpatched dynamic binaries without a FHS environment (pre-configured with common libraries: glibc, openssl, zlib, libGL, X11, libxkbcommon, dbus, glib and more)
- OBS Studio, individually toggleable via `roudix.contentCreation.obs.enable` (default `true`), plugins toggled one by one via `roudix.contentCreation.obs.plugins.<name>.enable` (`vkcapture` + `pipewireAudioCapture` on by default; also available: `backgroundRemoval`, `moveTransition`, `aitumMultistream`, `gstreamer`, `compositeBlur`, `advancedSceneSwitcher`, `inputOverlay`, `waveform`)
- Video editor selectable via `roudix.contentCreation.videoEditor` — `"kdenlive"` (default), `"davinci-resolve"` (free), `"davinci-resolve-studio"` (paid, needs a license), `"shotcut"` or `"none"`; DaVinci Resolve gets an AMD OpenCL ICD automatically when `hardware.myGpu = "amd"`
- `v4l2loopback` virtual camera set up automatically for OBS/DaVinci (`roudix.contentCreation.virtualCamera.enable`, default `true`)
- Chatterino2 Twitch chat client, opt-in via `roudix.contentCreation.streaming.chatterino.enable`
- Whole content-creation group toggleable via `roudix.contentCreation.enable`
- GPU Screen Recorder
- Mesa Git option for AMD — enable experimental/bleeding-edge Mesa via `roudix.mesa.useGit = true` in `local.nix` (default: stable nixpkgs Mesa) — ⚠️ **experimental**, the build may fail depending on nixpkgs state
  - `roudix.mesa.gitSource` picks where mesa-git comes from: `"chaotic"` (default, Chaotic-Nyx) or `"gaming-edge"` (nix-gaming-edge, adds a `stable-mesa` fallback boot entry)
- Nvidia driver source — `hardware.nvidiaDriverSource = "chaotic"` (default, precompiled `nvidia_cachyos` on a Chaotic-Nyx kernel) or `"nixpkgs"` (always built locally)
- AMD GPU stability kernel params applied automatically (`mem_sleep_default=deep`, `amdgpu.gpu_recovery=1`, `amdgpu.lockup_timeout=1000`, `amdgpu.runpm=0`, `amdgpu.sg_display=0`) — fixes random freezes and wake-from-sleep issues on RDNA2/RDNA3
- RGB controller selectable via `roudix.rgb` — `openlinkhub` (Corsair iCUE Link / Commander, auto-updated via CI), `openrgb` (multi-brand: Razer, ASUS, MSI…), or `none`
- OpenLinkHub web UI available at [http://127.0.0.1:27003](http://127.0.0.1:27003) once the service is running
- DDR4/DDR5 RAM RGB control via OpenLinkHub — enable with `roudix.memory.enable = true`, configure `roudix.memory.type`, `roudix.memory.smBus`, and `roudix.memory.sku` (see `installation.md`)
- PipeWire with its upstream defaults (like Fedora), plus opt-in extras under `roudix.pipewire.*`: `lowLatency` (48 kHz, quantum 128), `realtimeTweaks` (CachyOS-style rtprio for the `audio` group), `usbNoAutosuspend`, `elgatoWave3Fix`. EasyEffects + the rnnoise plugin are separate (`roudix.apps.easyeffects.enable`)
- Flatpak with Flathub remote + daily auto-update (via nix-flatpak)
- Blueman Bluetooth manager
- Matrix client — configurable via `roudix.matrixClient` (`element`, `cinny`, or `none`) — Element auto-selects kwallet6 on KDE, gnome-libsecret elsewhere
- Video player selectable via `roudix.videoPlayer` — `"vlc"` (widest format support, default), `"clapper"` (modern GTK4 player), `"mpv"` (+ yt-dlp, minimal/streaming), `"celluloid"` (GTK front-end for mpv) or `"none"`; applies on every desktop (used to be Clapper hardcoded on bare compositors only, plus a separate DE-agnostic mpv toggle)
- AppImage support enabled via `modules/system/packaging/appimage.nix`
- Roudix Firewall GUI (`roudix-firewall`): ports, ranges and trusted interfaces, written to the gitignored `hosts/<host>/firewall.local.nix`
- Waydroid (Android container) — optional, `roudix.waydroid.enable = true`
- QEMU/KVM + Virt-Manager (optional, `roudix.virtualization.enable`)
- vm-curator (optional, `roudix.virtualization.vmCurator.enable`) — Rust TUI alternative to virt-manager, drives QEMU directly (no libvirt), with 3D acceleration and GPU passthrough support; can be enabled independently or alongside the libvirt stack
- VM guest optimizations module (clipboard sharing, auto-resize, QEMU agent, Spice)

## More options

Other `roudix.*` options you can set in `local.nix` (see the option descriptions in `modules/` for details): `roudix.zen.tweaks.*` and `roudix.firefox.tweaks.*` (privacy/performance prefs, optional profile), `roudix.umbriel.effects` (shader effects), `roudix.gaming.gamescopeSession.hdr.enable`, `roudix.laptop`, `roudix.undervolt.only-amd.enable`, `roudix.tuning`, `roudix.palette`, `roudix.gitwatch`, `roudix.distrobox.enable`, `roudix.podman.enable`, `roudix.terminal` (`ghostty`, `kitty`, `alacritty`, `foot`, `wezterm`, `ptyxis`, `konsole`) and `roudix.fileManager` (`nautilus`, `dolphin`, `thunar`, `nemo`, `pcmanfm-qt`, or `luciole` — Noctalia's file manager, only with `roudix.desktop.shell = "noctalia"`).
