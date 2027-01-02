"""
Single source of truth for everything the wizard collects.
Field names/values map 1:1 onto what the old bash installer already
asks for and sed-writes into hosts/roudix/local.nix — same options,
same defaults, just fed by GUI state instead of `read -p`.

Other systems found in the EFI NVRAM (`other_os`) are detected by multiboot.py and
chosen in both wizards (GTK options page, TUI); nothing chosen = boot.local.nix left empty.

RAM RGB SMBus/SKU are no longer auto-detect TODOs: local.nix.example
now ships explicit roudix.memory.smBus / roudix.memory.sku keys, so
they're tracked here as plain (still manually-entered) string fields.
"""
import re
from dataclasses import dataclass, field

# The username ends up in username.nix (a Nix string), in `chpasswd` input
# ("user:password"), in /mnt/home/<user>/ paths and in a root bash -c. Anything
# outside this whitelist ( " $ ; : / newline .. ) would be code/path injection.
_USERNAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]{0,31}$")
_HOSTNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,62}$")


# ── NVIDIA legacy driver: forced sources ───────────────────────────────
# A legacy driver (hardware.nvidiaLegacy: 580 / 470 / 390) is always built locally from
# nixpkgs, so the precompiled Chaotic-Nyx module has nothing to offer. And a module built by
# hand fits a plain gcc LTS kernel best: the newest CachyOS / clang-LTO kernels of Chaotic-Nyx
# are the ones that break old modules (legacy_390 is already broken on kernel >= 7.2). So with
# it the driver source is nixpkgs, the kernel source xddxdd, and the kernel nixpkgs-lts by
# default (still changeable in the xddxdd list). Used wherever the two sources are read.
LEGACY_KERNEL = "nixpkgs-lts"


# ── Old GPUs and Wayland ────────────────────────────────────────────────
# Every desktop but Cinnamon and Xfce is a Wayland session, which the GPUs below cannot run well
# (TeraScale / radeon: OpenGL only, no Vulkan; nouveau: Fermi and older have no Vulkan and
# crash compositors; NVIDIA legacy 470 / 390: limited / no Wayland). Only the X11 desktops
# are offered on them, Cinnamon by default. Keep in sync with modules/system/desktop/legacy-gpu.nix, roudix-hw-sync and the switcher.
WAYLAND_POOR_DESKTOP = "cinnamon"
X11_DESKTOPS = ("cinnamon", "xfce")


def wayland_poor_gpu(gpu: str, nvidia_legacy: bool = False, legacy_branch: str = "580") -> bool:
    """True for a GPU profile that runs Wayland compositors poorly or not at all."""
    if gpu in ("amd-terascale", "nouveau"):
        return True
    return gpu == "nvidia" and bool(nvidia_legacy) and legacy_branch != "580"


def effective_desktop(s) -> str:
    """roudix.desktop.type to write: on a GPU without decent Wayland, an X11 desktop."""
    if wayland_poor_gpu(s.gpu, s.nvidia_legacy, s.nvidia_legacy_branch) and s.desktop not in X11_DESKTOPS:
        return WAYLAND_POOR_DESKTOP
    return s.desktop


# Desktops that roudix.gaming.gamescopeSession supports (an assertion fails the build on
# the others). Keep in sync with `desktops` in modules/system/gaming/gamescope-session.nix.
GAMING_MODE_DESKTOPS = ("niri", "umbriel", "gnome", "kde", "hyprland", "mangowc", "cosmic")


def gaming_mode_available(s) -> bool:
    """True when the "Steam (Gaming Mode)" session can be written for the desktop that ends up installed."""
    return bool(s.gaming) and effective_desktop(s) in GAMING_MODE_DESKTOPS


def nvidia_kernel_source(s) -> str:
    """hardware.nvidiaKernelSource to use: xddxdd with a legacy NVIDIA driver."""
    return "xddxdd" if (s.gpu == "nvidia" and s.nvidia_legacy) else s.nvidia_kernel_source


def nvidia_driver_source(s) -> str:
    """hardware.nvidiaDriverSource to use: nixpkgs with a legacy NVIDIA driver."""
    return "nixpkgs" if (s.gpu == "nvidia" and s.nvidia_legacy) else s.nvidia_driver_source


def nvidia_uses_chaotic(s) -> bool:
    """True when the kernel comes from the Chaotic-Nyx list (nvidia host, chaotic kernel source,
    no legacy driver)."""
    return s.gpu == "nvidia" and nvidia_kernel_source(s) == "chaotic"


def valid_username(name: str) -> bool:
    return bool(_USERNAME_RE.fullmatch(name or "")) and name != "root" and ".." not in name


def valid_hostname(name: str) -> bool:
    return bool(_HOSTNAME_RE.fullmatch(name or ""))


# Free text typed by the user ends up inside a Nix string ("…") of local.nix, written
# without escaping: refuse anything that could close the string or open an
# interpolation ( " ' $ { } \\ backtick newline ).
_SAFE_TEXT_RE = re.compile(r"^[\w .+:,@/-]*$")


def safe_nix_text(text: str) -> bool:
    return bool(_SAFE_TEXT_RE.fullmatch(text or ""))


@dataclass
class DiskChoice:
    device: str = ""                # e.g. /dev/vda — used in "simple" mode
    mode: str = "simple"             # "simple" | "advanced" | "manual"
    filesystem: str = "ext4"         # "ext4" | "btrfs" | "xfs" — only used in "simple" mode
    boot_size_gb: int = 4            # CachyOS + several Limine generations
                                      # quickly fill a 512M /boot — 4G recommended, 2G minimum
    enable_swap: bool = False        # off by default: zram already covers this role
    swap_size_gb: int = 8            # only used if enable_swap
    # Suspend-to-disk. Needs an on-disk swap at least as big as the RAM that is NOT
    # encrypted with a random key (the key would be gone after the reboot, so the image
    # could never be read back). zram keeps working next to it: it has the higher
    # priority, the disk swap is only the overflow + the place the hibernation image goes.
    # In "simple" mode it forces enable_swap; in "manual" mode it needs a partition
    # mapped to "swap"; written as roudix.boot.hibernation.enable (config_gen.py).
    hibernation: bool = False
    advanced_disko_path: str = ""    # path to a custom disko.nix if mode == advanced
    # mode == "manual": partitions the user made themselves in GParted,
    # mapped to mountpoints. e.g. {"/dev/vda1": "/boot", "/dev/vda2": "swap", "/dev/vda3": "/"}
    manual_partitions: dict = field(default_factory=dict)
    # mode == "manual": partitions to (re)format before mounting, {"/dev/vda3": "ext4"}. Values:
    # ext4 | btrfs | xfs | vfat | swap. A partition not listed here is mounted as it is.
    manual_format: dict = field(default_factory=dict)
    # True when the live ISO was booted in legacy BIOS mode (no /sys/firmware/efi):
    # simple mode then adds a 1M BIOS boot partition (EF02) and Limine goes on
    # `device` itself. Set by the disk page from hardware_detect.is_bios_boot().
    bios: bool = False


@dataclass
class InstallState:
    # "fresh" (live ISO: partition + nixos-install) or "existing" (already
    # installed NixOS: no partitioning, ~/.config/roudix + nixos-rebuild boot).
    # Set once at startup from existing_nixos.detect_mode().
    mode: str = "fresh"
    # True = the "Simulate" button on the Summary page: go through every step
    # that can be checked, write nothing to the real system.
    dry_run: bool = False
    # Reinstalling: bring back local.nix / *-custom.nix of a previous Roudix
    # (import_local.py). `import_source` = the tree to read them from; they are
    # copied to a temp dir before anything destructive and written back after
    # the wizard's own files.
    import_local: bool = False
    import_source: str = ""
    # "dir" | "git" | "archive": only for display / the log (a git clone and an extracted archive
    # are plain temp directories by the time the runner reads them).
    import_kind: str = "dir"
    import_label: str = ""         # what the user picked ("github.com/me/dotfiles", "backup.tar.gz"…)
    # Temp dir made by the wizard for a git / archive source: removed by the runner once the files
    # have been copied, or at exit when the install never starts.
    import_cleanup: str = ""
    # The files may come from ANOTHER PC: the hardware questions are still asked on this one, and
    # their answers (GPU, CPU, laptop, RGB, BIOS disk…) win over what the old local.nix says. The
    # Limine "other systems" file (PARTUUIDs of the old disk) is not imported then either.
    import_keep_hardware: bool = True
    username: str = "roudine"
    password: str = ""  # plaintext, in-memory only — only the hash is ever written to disk
    hostname: str = "roudix"  # matches hosts/<hostname>/ in the repo AND becomes
                               # networking.hostName — nh/nixos-rebuild pick the
                               # nixosConfigurations attribute to build from the
                               # running machine's own hostname, so these two must
                               # stay equal. Must be an existing hosts/<hostname>/
                               # directory (with configuration.nix already committed
                               # on the selected branch) — this installer patches
                               # local.nix/username.nix into it, it does not invent
                               # a new host profile from scratch.

    disk: DiskChoice = field(default_factory=DiskChoice)

    # Best guess of where the machine is (geo_detect.GeoGuess) — filled once, in the
    # background, by the welcome page / the TUI. None = unknown (offline, opted out).
    # Only ever used to pre-fill the language / timezone / keyboard answers.
    geo: object = None

    # ── Hardware ──────────────────────────────────────────────────────────
    gpu: str = "amd"                 # amd | amd-igpu | amd-legacy | amd-terascale | nvidia | nouveau | intel
    nvidia_laptop: bool = False
    laptop: bool = False             # roudix.laptop.enable — TLP, force-disables tuned
    laptop_thinkpad: bool = False    # roudix.laptop.thinkpad — 40/80% charge thresholds
    laptop_backend: str = "tlp"      # roudix.laptop.backend — tlp | tuned
    undervolt_enable: bool = False   # roudix.undervolt.only-amd.enable — AMD/AMD-legacy only (lact)
    cpu: str = "amd"                 # amd | intel
    kernel: str = "cachyos-latest-v3"        # hardware.myKernel (xddxdd) — used when gpu != "nvidia"
    kernel_chaotic: str = "cachyos"          # hardware.myKernelChaotic (Chaotic-Nyx) — used when gpu == "nvidia"
                                              # (ships nvidia_cachyos precompiled, no local module rebuild).
                                              # NOTE: local.nix.example currently only has a hardware.myKernel
                                              # line — the myKernelChaotic key exists in the module system and
                                              # is actively sed-patched by the old bash installer, but has no
                                              # placeholder line in this particular example file to substitute
                                              # into. Worth checking upstream / adding the line back.

    # ── Browser ───────────────────────────────────────────────────────────
    browser: str = "none"            # none (default → roudix.browsers = []) | brave(-beta/-nightly/-origin-*) | helium | ardia(-nightly) | vivaldi(-snapshot)
                                      # | firefox | librewolf | google-chrome | microsoft-edge
                                      # | ungoogled-chromium | chromium
    zen_browser: bool = False
    zen_variant: str = "twilight"    # roudix.zen.variant — twilight | beta
    zen_sine_enable: bool = False    # roudix.zen.sine.enable
    zen_mods: list = field(default_factory=list)       # roudix.zen.mods
    zen_sine_mods: list = field(default_factory=list)  # roudix.zen.sine.mods

    # ── Desktop ───────────────────────────────────────────────────────────
    desktop: str = "niri"            # niri | gnome | kde | cinnamon | cosmic | hyprland | mangowc | umbriel
    desktop_shell: str = "noctalia"  # noctalia | dms | caelestia | pollen (niri/hyprland/mangowc/umbriel; caelestia: hyprland only; pollen: umbriel only)
    # roudix.desktop.latest.<id> — False (default) = nixpkgs version,
    # True = latest version built from the project's flake. Only the
    # compositor / shell actually chosen matter (see options.py).
    app_style: str = "gtk"           # gtk | noctalia (roudix.desktop.appStyle, noctalia/pollen shells)
    latest_noctalia: bool = False
    latest_dms: bool = False
    latest_caelestia: bool = False
    default_shell: str = "fish"      # fish | bash
    editor: str = "none"             # roudix.editor — vscode | zed | neovim | none
    desktop_integration: str = "gnome"  # roudix.desktopIntegration — gnome | kde
                                         # only meaningful for niri/hyprland/mangowc/umbriel
                                         # (gnome/kde manage their own keyring/portal)

    # ── System behaviour ─────────────────────────────────────────────────
    vm_guest: bool = False
    gaming: bool = False
    gaming_apps_lutris: bool = False        # roudix.gaming.apps.lutris.enable
    gaming_apps_heroic: bool = False        # roudix.gaming.apps.heroic.enable
    gaming_apps_faugus: bool = False        # roudix.gaming.apps.faugus.enable
    gaming_apps_epic: bool = False          # roudix.gaming.apps.epic.enable
    gaming_apps_openbnet: bool = False      # roudix.gaming.apps.openbnet.enable
    gaming_apps_prismlauncher: bool = False # roudix.gaming.apps.prismlauncher.enable
    gaming_apps_modrinth: bool = False      # roudix.gaming.apps.modrinth.enable — alt. to Prism
    gaming_apps_vintagestory: bool = False  # roudix.gaming.apps.vintagestory.enable
    gaming_apps_bedrock: bool = False       # roudix.gaming.apps.bedrock.enable — Minecraft Bedrock (BedrockOnLinux)
    gaming_apps_mangohud: bool = False      # roudix.gaming.apps.mangohud.enable
    gaming_steam_millennium: bool = False   # roudix.gaming.steam.millennium.enable — modded Steam client, off by default
    gaming_gamescope_session: bool = False  # roudix.gaming.gamescopeSession.enable — "Steam (Gaming Mode)" login session
    gaming_gamescope_autostart: bool = False  # roudix.gaming.gamescopeSession.autoStart — boot straight into it (needs the session)
    timezone: str = "Europe/Brussels"
    locale: str = "fr_BE.UTF-8"
    keymap: str = "be-latin1"         # console.keyMap — TTY only, before the graphical session
    keyboard_layout: str = "us"       # roudix.keyboardLayout — XKB layout for the graphical
                                       # (Wayland) session: niri/hyprland/mangowc/umbriel.
                                       # Distinct from `keymap` above (console/TTY-only).
                                       # No effect on gnome/kde.
    keyboard_variant: str = "intl"    # roudix.keyboardVariant — XKB variant ("", "intl",
                                       # "nodeadkeys", "bepo", "dvorak", "colemak"...)

    # ── RGB ───────────────────────────────────────────────────────────────
    rgb: str = "none"                # openlinkhub | openrgb | none
    memory_rgb_enable: bool = False
    memory_type: str = "ddr5"        # ddr5 | ddr4
    memory_smbus: str = ""           # roudix.memory.smBus — find via: i2cdetect -l
    memory_sku: str = ""             # roudix.memory.sku — find via: sudo dmidecode -t memory | grep 'Part Number'

    # ── Extras ────────────────────────────────────────────────────────────
    gta_fix: bool = False
    flatpak: bool = False
    virtualization: bool = False
    autoupdate: bool = True
    autoupdate_interval: str = "1h"
    branch: str = "main"             # roudix.autoupdate.branch — main | testing | dev (also the branch cloned)
    bootloader: str = "limine"       # limine | systemd-boot
    # Other systems to list in Limine's menu: [(label, partuuid, efi_path), ...] — written to
    # modules/system/boot/boot.local.nix (multiboot.py). Empty = NixOS only.
    other_os: list = field(default_factory=list)
    boot_aspect: str = "16x9"        # roudix.boot.wallpaperAspect — 16x9 | 16x10 | 21x9 | 4x3 (Limine wallpaper, main screen)
    boot_resolution: str = "auto"    # roudix.boot.menuResolution — "auto" | "<w>x<h>" (Limine menu; main screen with several screens)
    secure_boot: bool = False        # roudix.boot.secureBoot.enable — sign the bootloader (Limine with sbctl, systemd-boot with lanzaboote; UEFI only). Keys are created at install, enrolling them in the firmware stays manual
    eac_enable: bool = False         # roudix.boot.eac.enable — separate "NixOS EAC" boot entry for EAC Linux v2 (experimental, Limine only)
    eac_vendor: str = "opensuse"     # roudix.boot.eac.vendor — opensuse | cachyos
    # Already-installed NixOS only (nothing is partitioned for it): hibernate into a swap FILE
    # (roudix.boot.hibernation.enable + swapFile.enable/size, written by config_gen.py). Needs a
    # second rebuild once the file exists (its resume offset) — runner._run_existing says so.
    hibernation_swapfile: bool = False
    hibernation_swapfile_gb: int = 0  # swapFile.size in GiB; 0 = the RAM rounded up (swap.hibernation_swap_gb)
    plymouth_theme: str = "roudix"   # roudix.boot.plymouth.theme — roudix | roudix-spin | roudix-gradient | roudix-ember | roudix-panda | roudix-dots | roudix-orbit | roudix-sonar | roudix-light | none (= plymouth.enable false)
    matrix_client: str = "none"      # none | element | cinny
    discord: str = "none"            # roudix.discord — vencord | vanilla | vesktop | none
    telegram: str = "none"           # roudix.telegram — none | telegram | ayugram
    video_player: str = "none"       # roudix.videoPlayer — vlc | clapper | mpv | celluloid | none
    torrent_client: str = "none"     # roudix.torrentClient — none | qbittorrent | fragments | deluge
    music_player: str = "none"       # roudix.musicPlayer — spotify | ytmdesktop | sonora | none
    waydroid_enable: bool = False

    # ── Optional common apps (roudix.apps.*, all off by default) ───────────
    app_gimp: bool = False
    app_inkscape: bool = False
    app_songrec: bool = False
    app_easyeffects: bool = False    # + rnnoise-plugin
    app_signal: bool = False
    app_zapzap: bool = False
    app_fluxer: bool = False
    app_fluxer_channel: str = "stable"   # roudix.apps.fluxer.channel — stable | canary
    app_cressida: bool = False
    mail_client: str = "none"
    password_manager: str = "none"
    office: str = "none"             # roudix.office — libreoffice | onlyoffice | none
    office_dictionaries: list = field(default_factory=list)  # roudix.officeDictionaries — subset of OFFICE_DICTIONARIES
    printing_enable: bool = False    # roudix.printing.enable — CUPS + Avahi + common drivers
    printing_scanners: bool = False  # roudix.printing.scanners.enable — SANE (sane-airscan + HPLIP)
    vpn_openvpn: bool = False        # roudix.vpn.openvpn.enable — NetworkManager OpenVPN plugin

    # ── Spicetify (only meaningful if music_player == "spotify") ────────────
    spicetify_theme: str = "colorful"        # roudix.spicetify.theme — colorful | comfy
    spicetify_color_scheme: str = ""         # roudix.spicetify.colorScheme — "" = theme default (null)
    spicetify_adblock: bool = True
    spicetify_hide_podcasts: bool = True
    spicetify_marketplace: bool = True

    terminal: str = "ghostty"        # ghostty | kitty | alacritty | foot | wezterm
    file_manager: str = "nautilus"   # roudix.fileManager — dolphin | thunar | nautilus | nemo | luciole (Noctalia shell only) | dux-files (DMS only)
    ananicy_enable: bool = False     # roudix.gaming.ananicy.enable — opt-in, only meaningful if gaming.enable
    mesa_use_git: bool = False       # roudix.mesa.useGit — false = mesa stable
    mesa_git_source: str = "chaotic"  # roudix.mesa.gitSource — chaotic | gaming-edge (only when mesa_use_git)
    nvidia_kernel_source: str = "chaotic"  # hardware.nvidiaKernelSource — chaotic | xddxdd (nvidia only)
    nvidia_driver_source: str = "chaotic"  # hardware.nvidiaDriverSource — chaotic | nixpkgs (nvidia only)
    nvidia_open: bool = True         # hardware.nvidiaOpen — open kernel modules (Turing+: GTX 16xx / RTX 20xx and newer; nvidia only)
    nvidia_legacy: bool = False      # hardware.nvidiaLegacy — closed-source legacy branch (see nvidia_legacy_branch), overrides open/beta (nvidia only)
    nvidia_legacy_branch: str = "580"  # hardware.nvidiaLegacyBranch — 580 Maxwell/Pascal/Volta (GTX 750 Ti/9xx/10xx) | 470 Kepler (GTX 6xx/7xx) | 390 Fermi (GTX 4xx/5xx); only written when nvidia_legacy
    nvidia_beta: bool = False        # hardware.nvidiaBeta — beta driver, built locally (nvidia only)

    # ── Content creation ─────────────────────────────────────────────────
    content_creation_enable: bool = False  # roudix.contentCreation.enable
    obs_enable: bool = False               # roudix.contentCreation.obs.enable
    # roudix.contentCreation.obs.plugins.<id>.enable — one boolean per plugin.
    # Aitum Multistream replaces obs-multi-rtmp (multistreaming plugin
    # maintained by the Aitum team, independent encoders/bitrate per platform).
    obs_plugin_vkcapture: bool = False
    obs_plugin_pipewire_audio_capture: bool = False
    obs_plugin_background_removal: bool = False
    obs_plugin_move_transition: bool = False
    obs_plugin_aitum_multistream: bool = False
    obs_plugin_gstreamer: bool = False
    obs_plugin_composite_blur: bool = False
    obs_plugin_advanced_scene_switcher: bool = False
    obs_plugin_input_overlay: bool = False
    obs_plugin_waveform: bool = False
    video_editor: str = "none"             # roudix.contentCreation.videoEditor —
                                            # kdenlive | davinci-resolve | davinci-resolve-studio | shotcut | none
    virtual_camera_enable: bool = False    # roudix.contentCreation.virtualCamera.enable
    chatterino_enable: bool = False        # roudix.contentCreation.streaming.chatterino.enable
