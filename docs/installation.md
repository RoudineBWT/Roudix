**🇬🇧** · [🇫🇷](installation.fr.md "Français") · [🇪🇸](installation.es.md "Español") · [🇧🇷](installation.pt_BR.md "Português (Brasil)") · [🇷🇺](installation.ru.md "Русский") · [🇨🇳](installation.zh_CN.md "简体中文") · [🇮🇳](installation.hi.md "हिन्दी") · [🇸🇦](installation.ar.md "العربية")

<img src="../assets/mascot/stickers/pandoudix-bonjour.png" align="right" width="110" alt="Pandoudix"/>

# Installation

There are three ways to get Roudix running, depending on your starting point:

| Situation | Use |
|-----------|-----|
| Fresh machine, nothing installed yet | **Roudix ISO** — boots straight into a graphical installer (partitioning included) |
| NixOS already installed (stock ISO, another distro's NixOS install, a VM…) | **`roudix-installer`** — graphical or terminal wizard, bootstraps the Roudix flake onto your existing install |
| You want full control over every step, or the script doesn't cover your case | **Manual installation** (below) |

## Option A — Roudix ISO (recommended for a fresh install)

The ISO ships our own GTK4/libadwaita graphical installer (`roudix-installer`) on top of a live GNOME session, and handles disk partitioning for you via [disko](https://github.com/nix-community/disko) — you don't need a NixOS install beforehand.

1. Download the latest ISO: [`roudix-latest.iso`](https://pub-4f0391d93cb141a491829b0dc28c73aa.r2.dev/roudix-latest.iso) (hosted on Cloudflare R2, rebuilt on every release). If you want a fresh build, go to the repo's **Actions** tab → **💿 Build Roudix ISO** → run it (`workflow_dispatch`).
2. Flash it to a USB drive (e.g. `dd`, Ventoy, Rufus…) and boot from it.
3. The installer window opens automatically on login (it re-execs itself with `sudo` — the live session needs root for disko/`nixos-install`). Walk through the pages: disk selection, kernel, desktop, browser, editor, Discord, gaming apps, locale, timezone, keyboard layout, RGB controller, and optional modules.
4. On confirmation it partitions the disk (disko), copies the Roudix flake embedded in the ISO to `/mnt/etc/nixos`, and runs `nixos-install --flake /mnt/etc/nixos#roudix`.

> **Note:** the boot menu also offers keyboard-layout specializations (US/BE/FR/DE/CH/UK) if your live session keyboard doesn't match your physical one — pick one before starting the installer.

This path replaces the two steps below entirely (no need for the Option B installers or the manual steps) — skip to whatever comes after installation once it reboots.

## Option B — Already have NixOS installed

If NixOS is already installed (via the official stable/unstable ISO, or any other means) and you just want to bootstrap Roudix on top of it, the same installer comes in two flavours: graphical (from a desktop session) and terminal (works from a bare TTY or over SSH).

> **Note:** install NixOS first with the [stable or unstable ISO](https://nixos.org/download/), then run the installer below or follow the manual installation.

### B1 — Graphical installer (recommended on a desktop)

The same wizard as the ISO, minus the disk page. Run it from the account you want to keep:

```bash
nix run "github:RoudineBWT/Roudix?dir=iso/roudix-installer"
```

> **Flakes not enabled?** If `nix run` answers `experimental Nix feature 'nix-command' is disabled`, pass the features on the command line: nothing to configure, and no branch to pick (the default branch is used).

```bash
nix --extra-experimental-features 'nix-command flakes' run "github:RoudineBWT/Roudix?dir=iso/roudix-installer"
# terminal version:
nix --extra-experimental-features 'nix-command flakes' run "github:RoudineBWT/Roudix?dir=iso/roudix-installer" -- --tui
```

To enable them for good, run `mkdir -p ~/.config/nix && echo "experimental-features = nix-command flakes" >> ~/.config/nix/nix.conf` (on NixOS: `nix.settings.experimental-features = [ "nix-command" "flakes" ];`). `sudo` does not read your `~/.config`: for a root run, put `export NIX_CONFIG="experimental-features = nix-command flakes"` on its **own line** first, then use `sudo -E nix run …`.

- **Nothing is wiped.** The configuration goes to `~/.config/roudix` (an existing folder is moved aside, never deleted), then `nixos-rebuild boot` builds Roudix and schedules it for the next boot. Your current system stays in the boot menu.
- **Your `/etc/nixos` is backed up** to `/var/backups/roudix/nixos-<date>/` together with a `RESTORE.txt` (previous generation, bootloader, `stateVersion`, and the exact commands to go back). `hardware-configuration.nix` is reused as is, never overwritten.
- **Simulate first.** The *Simulate* button on the summary page generates the configuration in a temporary folder, checks that every option was written, and makes Nix evaluate the whole system. Nothing on your machine is modified.
- **Other systems** (Windows, another Linux…) found in the EFI NVRAM can be added to Limine's boot menu: a switch per system under the *Bootloader* option (UEFI + Limine).
- Pre-flight warnings: little free space in `/boot` (a 512 MB EFI partition fills quickly), a bootloader change, an older `system.stateVersion`.
- Asks for your administrator password through a polkit dialog (it needs a polkit agent, i.e. any normal desktop session).

**Going back:** pick the previous generation in the boot menu, then `sudo nixos-rebuild switch --rollback`. If the machine does not boot at all, `RESTORE.txt` explains how to restore your old configuration from a live USB.

### B2 — Terminal installer (TTY / no graphical session)

The same wizard, in your terminal (it replaces the former `roudix-installer.sh` script). Run it from the account you want to keep:

```bash
nix run "github:RoudineBWT/Roudix?dir=iso/roudix-installer" -- --tui
```

Everything said for B1 applies — nothing is wiped, `/etc/nixos` is backed up, *Simulate* before installing — except that the administrator password is asked once in the terminal (`sudo`) instead of through a polkit dialog. Without a graphical session `roudix-installer` starts the terminal wizard by itself; `--tui` / `--gui` force one or the other, `--dry-run` only generates and checks the configuration.

- Enter keeps the default shown in `[brackets]`, a number picks from a list, text filters a long list (timezones, locales…). On the summary screen, *Edit the options* goes back over every question with your answers as defaults.
- Asks which branch to install and follow (`main` = stable, `testing`, `dev`), clones it, reuses your `hardware-configuration.nix`, writes all local config files
- **Detects other OSes automatically** via EFI NVRAM (`efibootmgr`) and offers them as Limine entries (UEFI + Limine) — no manual PARTUUID lookup needed
- **Detects GPU and CPU automatically** (`lspci` / `/proc/cpuinfo`) — pre-selects, you can change it
- **Detects if running in a VM** (`systemd-detect-virt`) — pre-enables VM guest mode
- Asks about kernel, desktop, browser, editor, Discord, gaming apps, locale, timezone, keymap, RGB controller, and optional modules
- Builds and applies the configuration

---

## Option C — Manual Installation

> ⚠️ **Follow every step carefully before rebuilding.**

### 1. Clone the repo

> **If `git` is not installed** (fresh NixOS install):

```bash
nix-shell -p git --run "git clone https://github.com/RoudineBWT/Roudix.git ~/.config/roudix"
```

> **Otherwise:**

```bash
git clone https://github.com/RoudineBWT/Roudix.git ~/.config/roudix
cd ~/.config/roudix
```

### 2. Set your username

Create the `username.nix` file with your username:

```bash
echo '"yourusername"' > ~/.config/roudix/hosts/roudix/username.nix
```

> This file is gitignored — it will never be overwritten by a `git pull`.

### 3. Replace hardware-configuration.nix

```bash
sudo cp /etc/nixos/hardware-configuration.nix ~/.config/roudix/hosts/roudix/hardware-configuration.nix
```

### 4. Create your local configs

**Never edit `configuration.nix` or `modules/home/common.nix` directly** — they get overwritten on `git pull`.
Instead, create your local override files (all gitignored):

```bash
cp hosts/roudix/local.nix.example hosts/roudix/local.nix
cp modules/home/local.nix.example modules/home/local.nix
cp modules/system/boot/boot.local.nix.example modules/system/boot/boot.local.nix
```

Edit `hosts/roudix/local.nix` to match your hardware:

```nix
{ lib, ... }:
{
  roudix.desktop.type = "niri";               # "niri", "hyprland", "mangowc", "umbriel", "gnome", "kde", "cinnamon" or "cosmic"
  hardware.myGpu      = "amd";                # "amd", "amd-igpu", "amd-legacy", "amd-terascale", "nvidia", "nouveau", "intel" or "vm" — roudix-hw-sync detects it
  hardware.myCpu      = "intel";              # "intel" or "amd"
  hardware.myKernel        = "cachyos-lts-lto-v3"; # xddxdd kernel — used when hardware.myGpu != "nvidia"
  hardware.myKernelChaotic = "cachyos";            # Chaotic-Nyx kernel — used only when hardware.myGpu == "nvidia"
  roudix.boot.bootloader = "limine";          # "limine" or "systemd-boot"
  roudix.boot.wallpaperAspect = "16x9";       # Limine boot wallpaper: "16x9", "16x10", "21x9" or "4x3" — the closest to your main screen (./scripts/detect-boot-aspect.sh)
  roudix.boot.menuResolution = "auto";       # Limine menu resolution: "auto", or "<width>x<height>" — with several screens set your main screen's (Limine may pick the smaller one)
  roudix.browsers     = [ "helium" ];         # "brave", "helium", "ardia", "ardia-nightly", "vivaldi", "vivaldi-snapshot", "firefox", "librewolf", "chromium", "ungoogled-chromium", "google-chrome", "microsoft-edge" (+ brave-beta/-nightly/-origin*) or []
  roudix.zen.enable   = false;                # set to true to also install Zen Browser (Twilight)
  roudix.rgb          = "openlinkhub";        # "openlinkhub", "openrgb" or "none" — see below
  roudix.mesa.useGit  = false;                # true = mesa-git (experimental, build may fail), false = nixpkgs stable
  roudix.matrixClient = "none";               # "element", "cinny" or "none"
  roudix.discord      = "vencord";            # "vencord", "vanilla", "vesktop" or "none"
  roudix.editor       = "zed";                # "zed", "vscode", "neovim" or "none"

  # ── Gaming apps (all true by default — disable what you don't want) ────────
  # roudix.gaming.apps.lutris.enable        = false;
  # roudix.gaming.apps.heroic.enable        = false;
  # roudix.gaming.apps.faugus.enable        = false;
  # roudix.gaming.apps.epic.enable          = false;
  # roudix.gaming.apps.openbnet.enable      = false;
  # roudix.gaming.apps.prismlauncher.enable = false;
  # roudix.gaming.apps.vintagestory.enable  = false;
  # roudix.gaming.apps.bedrock.enable       = false;
  # roudix.gaming.apps.mangohud.enable      = false;

  # ── Bare-compositor integration (niri/hyprland/mangowc/umbriel only) ───────
  roudix.desktopIntegration = "gnome";        # "gnome" or "kde" — keyring + xdg-desktop-portal stack; no effect on gnome/kde sessions

  # ── Locale / Timezone ───────────────────────────────────────────────────────
  time.timeZone                   = "Europe/Brussels"; # see https://en.wikipedia.org/wiki/List_of_tz_database_time_zones
  environment.sessionVariables.TZ = "Europe/Brussels"; # must match time.timeZone
  i18n.defaultLocale              = "en_US.UTF-8";     # system locale
  console.keyMap                  = "us";              # console keyboard layout — TTY only, before the graphical session starts

  # ── Graphical (Wayland) keyboard layout — independent from console.keyMap ─
  # No effect on GNOME/KDE, which manage their own layout via their settings daemon.
  roudix.keyboardLayout  = "us";              # "us", "be", "fr", "de", "ch", "nl", "es", "it", "pt", "pl", "ru", "gb", "jp"...
  roudix.keyboardVariant = "intl";            # "intl", "nodeadkeys", "bepo", "dvorak", "colemak", "" (none)
}
```

**RGB controller options:**

| Value | Description |
|-------|-------------|
| `openlinkhub` | OpenLinkHub — full Corsair setup (iCUE Link, Commander...) |
| `openrgb` | OpenRGB — mixed brands (Razer, ASUS, MSI...) |
| `none` | No RGB management |

**RAM RGB (OpenLinkHub only):**

If you selected `openlinkhub`, you can also enable RGB control for your Corsair DDR4/DDR5 RAM. Add these lines to `hosts/roudix/local.nix`:

```nix
roudix.memory.enable = true;                  # enable RAM RGB via SMBus
roudix.memory.type   = "ddr5";                # "ddr4" or "ddr5"
roudix.memory.smBus  = "i2c-9";              # find with: sudo i2cdetect -l (look for "SMBus")
roudix.memory.sku    = "CMH64GX5M2B5200C40"; # find with: sudo dmidecode -t memory | grep 'Part Number'
```

To find the correct values before setting them:

```bash
# Install the required tools if not available (fresh NixOS install)
nix-env -iA nixos.i2c-tools
nix-env -iA nixos.dmidecode

# Find your SMBus (look for a line with "SMBus", "i801", "piix4" or "nforce")
sudo i2cdetect -l

# Find your RAM part number
sudo dmidecode -t memory | grep 'Part Number'
```

> **Note:** `roudix.memory.enable` automatically applies `acpi_enforce_resources=lax` as a kernel parameter and blacklists `spd5118` (DDR5) or `ee1004` (DDR4) to free the SMBus. The `config.json` of OpenLinkHub is patched automatically on activation.

**Common timezone values:**

| Timezone | Region |
|----------|--------|
| `Europe/Brussels` | Belgium |
| `Europe/Paris` | France |
| `Europe/London` | United Kingdom |
| `Europe/Berlin` | Germany |
| `Europe/Amsterdam` | Netherlands |
| `America/New_York` | US East |
| `America/Los_Angeles` | US West |
| `Asia/Tokyo` | Japan |
| `UTC` | Universal |

**Common locale values:**

| Locale | Language |
|--------|----------|
| `en_US.UTF-8` | English (US) |
| `en_GB.UTF-8` | English (UK) |
| `fr_BE.UTF-8` | Français (Belgique) |
| `fr_FR.UTF-8` | Français (France) |
| `de_DE.UTF-8` | Deutsch |
| `nl_BE.UTF-8` | Nederlands (België) |
| `nl_NL.UTF-8` | Nederlands |
| `es_ES.UTF-8` | Español |
| `pt_BR.UTF-8` | Português (Brasil) |
| `it_IT.UTF-8` | Italiano |
| `ru_RU.UTF-8` | Русский |
| `ja_JP.UTF-8` | 日本語 |
| `zh_CN.UTF-8` | 中文 (简体) |
| `ko_KR.UTF-8` | 한국어 |

**Common console keymap values:**

| Keymap | Layout |
|--------|--------|
| `us` | English (US) QWERTY |
| `us-acentos` | English (US) International |
| `uk` | English (UK) QWERTY |
| `be-latin1` | Belge AZERTY |
| `fr` | Français AZERTY |
| `de` | Allemand QWERTZ |
| `nl` | Néerlandais QWERTY |
| `es` | Espagnol QWERTY |
| `dvorak` | Dvorak (US) |
| `colemak` | Colemak |

> **Note:** `environment.sessionVariables.TZ` must always match `time.timeZone` — they both control the timezone, one at the system level and one at the session level.

Edit `modules/home/local.nix` for personal home-manager overrides (extra packages, dotfiles, aliases, fastfetch...):

```nix
{ pkgs, lib, osConfig, ... }:
{
  # home.packages = with pkgs; [ vlc telegram-desktop ];
}
```

> See `modules/home/local.nix.example` for all available override options including fastfetch customization.

### 5. Configure kernel

Roudix uses **two different kernel providers** depending on your GPU:

- **`hardware.myGpu != "nvidia"`** (AMD or Intel) → kernel from [xddxdd/nix-cachyos-kernel](https://github.com/xddxdd/nix-cachyos-kernel), selected via `hardware.myKernel`. No Nvidia module to worry about, so the full 36-variant set is available.
- **`hardware.myGpu == "nvidia"`** → kernel from **Chaotic-Nyx**, selected via `hardware.myKernelChaotic`. This is required to get **`nvidia_cachyos`**, a precompiled Nvidia driver matched to their kernel — otherwise the Nvidia kernel module rebuilds locally on every kernel bump. The variant set is smaller here on purpose (Chaotic-Nyx doesn't publish as many flavors, and `-lto` variants are more prone to breaking out-of-tree modules like Nvidia's).

Both options also accept a handful of **plain nixpkgs kernels**, entirely outside their respective CachyOS overlay — useful if you just want a stock kernel without any CachyOS patching: `zen`, `nixpkgs-lts`, `nixpkgs-latest`, `nixpkgs-testing`, `xanmod-lts`, `xanmod-latest`. On the Nvidia path these skip the `nvidia_cachyos` cache and rebuild the Nvidia module locally instead (see `nvidia.nix`).

**Fresher nixpkgs kernels — `hardware.myKernelSource`:** these nixpkgs kernels follow the main `nixpkgs` input (nixos-unstable) by default. Set `hardware.myKernelSource` to `"master"` or `"staging-next"` to take **only the kernel** (and the out-of-tree modules built against it, e.g. Nvidia) from that branch of NixOS/nixpkgs and get kernel bumps sooner — the rest of the system is untouched. Values: `"nixpkgs"` (default), `"master"`, `"staging-next"`. Caveats: such a kernel may not be in a binary cache yet, so expect a long local build; `staging-next` also carries toolchain changes in flight, so it is the riskiest of the three. Has no effect on `cachyos-*` kernels (a warning is shown). After setting it, run `nix flake lock` once so the new input is locked.

**`hardware.myKernel` variants (xddxdd — AMD/Intel only):**

| Variant | Description |
|---------|-------------|
| `zen` | Plain `linuxPackages_zen` (nixpkgs) — outside the xddxdd overlay |
| `nixpkgs-lts` | Plain nixpkgs default LTS kernel — outside the xddxdd overlay |
| `nixpkgs-latest` | Plain nixpkgs latest mainline kernel — outside the xddxdd overlay |
| `nixpkgs-testing` | Plain nixpkgs `linux_testing` (RC/mainline candidate) — outside the xddxdd overlay |
| `xanmod-lts` | XanMod LTS branch (`linuxPackages_xanmod`, nixpkgs) — performance governor, lazy preemption, BBRv3 |
| `xanmod-latest` | XanMod main branch (`linuxPackages_xanmod_latest`, nixpkgs) |
| `cachyos-latest` | Standard latest CachyOS kernel |
| `cachyos-latest-v2` | x86_64-v2 optimized |
| `cachyos-latest-v3` | x86_64-v3 optimized (recommended for modern CPUs) |
| `cachyos-latest-v4` | x86_64-v4 optimized (AVX-512, very recent CPUs only) |
| `cachyos-latest-zen4` | AMD Zen 4 optimized |
| `cachyos-latest-lto` | LTO build for better performance |
| `cachyos-latest-lto-v2` | LTO + x86_64-v2 |
| `cachyos-latest-lto-v3` | LTO + x86_64-v3 (best performance, modern CPUs only) |
| `cachyos-latest-lto-v4` | LTO + x86_64-v4 (AVX-512) |
| `cachyos-latest-lto-zen4` | LTO + AMD Zen 4 |
| `cachyos-lts` | Long-term support CachyOS kernel |
| `cachyos-lts-v2` | LTS + x86_64-v2 |
| `cachyos-lts-v3` | LTS + x86_64-v3 optimized |
| `cachyos-lts-v4` | LTS + x86_64-v4 (AVX-512) |
| `cachyos-lts-zen4` | LTS + AMD Zen 4 |
| `cachyos-lts-lto` | LTS + LTO |
| `cachyos-lts-lto-v2` | LTS + LTO + x86_64-v2 |
| `cachyos-lts-lto-v3` | LTS + LTO + x86_64-v3 (stable + performance) |
| `cachyos-lts-lto-v4` | LTS + LTO + x86_64-v4 (AVX-512) |
| `cachyos-lts-lto-zen4` | LTS + LTO + AMD Zen 4 |
| `cachyos-bmq` | BMQ scheduler |
| `cachyos-bmq-lto` | BMQ scheduler + LTO |
| `cachyos-bore` | BORE scheduler (better interactivity) |
| `cachyos-bore-lto` | BORE scheduler + LTO |
| `cachyos-deckify` | Steam Deck optimized |
| `cachyos-deckify-lto` | Steam Deck optimized + LTO |
| `cachyos-eevdf` | EEVDF scheduler |
| `cachyos-eevdf-lto` | EEVDF scheduler + LTO |
| `cachyos-hardened` | Security hardened kernel |
| `cachyos-hardened-lto` | Security hardened + LTO |
| `cachyos-rc` | Release candidate — bleeding edge, potentially unstable |
| `cachyos-rc-lto` | Release candidate + LTO |
| `cachyos-rt-bore` | Real-time + BORE scheduler |
| `cachyos-rt-bore-lto` | Real-time + BORE + LTO |
| `cachyos-server` | Server optimized (no desktop tuning) |
| `cachyos-server-lto` | Server optimized + LTO |

**`hardware.myKernelChaotic` variants (Chaotic-Nyx — Nvidia only):**

| Variant | Description |
|---------|-------------|
| `cachyos` | Default — LTO + BORE scheduler, comes with matching `nvidia_cachyos` |
| `cachyos-lts` | Long-term support |
| `cachyos-server` | Server optimized (no desktop tuning) |
| `cachyos-hardened` | Security hardened |
| `zen` | Plain `linuxPackages_zen` (nixpkgs) — Nvidia module rebuilt locally |
| `nixpkgs-lts` | Plain nixpkgs LTS — Nvidia module rebuilt locally |
| `nixpkgs-latest` | Plain nixpkgs latest mainline — Nvidia module rebuilt locally |
| `nixpkgs-testing` | Plain nixpkgs `linux_testing` (RC) — Nvidia module rebuilt locally |
| `xanmod-lts` | XanMod LTS (nixpkgs) — Nvidia module rebuilt locally |
| `xanmod-latest` | XanMod main branch (nixpkgs) — Nvidia module rebuilt locally |

> **NVIDIA note:** GTX 16xx / RTX 20xx and newer (Turing+) use the open drivers, enabled by default. Older cards run on a legacy driver instead (`hardware.nvidiaLegacy` + `hardware.nvidiaLegacyBranch`, picked automatically from your card's PCI ID): `580` for GTX 750 Ti, 9xx, 10xx (Maxwell / Pascal) and Titan V, `470` for Kepler (GTX 6xx / 7xx). They are closed-source and built locally, and the legacy driver and the open kernel modules exclude each other. Fermi (GTX 4xx / 5xx) and older (GeForce 8/9, GT 1xx–3xx) have no proprietary driver that builds on a recent kernel: they get the open-source `nouveau` profile (`hardware.myGpu = "nouveau"`). Fermi can still be forced onto the `390` branch (X11 only, not on kernel 7.2+).
>
> **Old GPUs and Wayland:** every desktop but Cinnamon is a Wayland session. On the GPUs that run Wayland compositors poorly or not at all (`amd-terascale`, `nouveau`, NVIDIA legacy `470` / `390`), Cinnamon (X11) is forced: the installer does not ask for the desktop, and `roudix.desktop.type` is overridden whatever `local.nix` says. Set `roudix.desktop.forceCinnamonOnLegacyGpu = false` to choose freely anyway (for example a recent card on `nouveau`).
>
> **AMD note:** Radeon HD 2xxx–6xxx and the pre-Kaveri APUs (Llano, Trinity, Richland) use the `amd-terascale` profile (`radeon` driver, OpenGL only, no Vulkan); GCN 1.x/2.x cards (HD 7xxx, R7/R9 2xx, Kaveri) use `amd-legacy` (amdgpu, with Vulkan).

> **Spicetify Comfy theme note:** After your first build, copy the color.ini manually:
> ```bash
> cp ~/.config/spicetify/Themes/Comfy/color.ini ~/.config/roudix/modules/home/apps/media/spicetify/Comfy/color.ini
> ```
> Then run `rebuild` to apply.

### 6. Update the disk mount

In `hosts/roudix/local.nix`, add a `lib.mkForce` block with your own UUID (or skip if no secondary disk):

```bash
lsblk -f  # find your disk UUID
```

```nix
fileSystems."/mnt/gaming" = lib.mkForce {
  device = "/dev/disk/by-uuid/YOUR-UUID-HERE";
  fsType = "btrfs";
  options = [ "defaults" "nofail" ];
};
```

### 7. Configure Limine multi-boot (optional)

> Skip this step if you only have NixOS on your machine.

Limine can boot other operating systems on separate disks. `boot.local.nix` controls the extra entries — it is gitignored and never overwritten by `git pull`.

**Never edit `modules/system/boot/boot.nix` directly** — it gets overwritten on `git pull`.

#### If you used the automated installer

The installer detected your other OSes automatically from the EFI NVRAM (`efibootmgr`) and wrote `boot.local.nix` for you — no manual action needed. You can review the result:

```bash
cat modules/system/boot/boot.local.nix
```

#### If you are installing manually

**Get your PARTUUIDs:**

```bash
lsblk -o NAME,FSTYPE,SIZE,PARTLABEL,PARTUUID
```

Look for partitions with `vfat` filesystem type and `EFI system partition` label — those are your ESPs.

**Edit `modules/system/boot/boot.local.nix`** and add your entries:

```nix
{
  extraEntries = ''
    /+Other systems and bootloaders
    //Windows
      protocol: efi
      path: uuid(YOUR-WINDOWS-ESP-PARTUUID):/EFI/Microsoft/Boot/bootmgfw.efi
    //CachyOS
      protocol: efi
      path: uuid(YOUR-CACHYOS-ESP-PARTUUID):/EFI/limine/BOOTX64.EFI
  '';
}
```

> **Tip:** The EFI path after the UUID depends on the bootloader used by the other OS. Common paths:
> - Windows: `/EFI/Microsoft/Boot/bootmgfw.efi`
> - CachyOS (Limine): `/EFI/limine/BOOTX64.EFI`
> - Arch/Manjaro (GRUB): `/EFI/grub/grubx64.efi`
> - Any distro (fallback): `/EFI/BOOT/BOOTX64.EFI`

If you have no other OS to add, just leave `extraEntries` empty:

```nix
{
  extraEntries = "";
}
```

> `boot.local.nix` is listed in `.gitignore` — it will never be overwritten by a `git pull`.

### 8. Update git config

`modules/home/dev/git.nix` is gitignored (like `local.nix`) — copy the tracked template and fill in your identity:

```bash
cp modules/home/dev/git.nix.example modules/home/dev/git.nix
```

```nix
{ ... }:
{
  programs.git = {
    enable = true;
    settings = {
      user.name = "yourname";
      user.email = "your@email.com";
      init.defaultBranch = "main";
      pull.rebase = false;
    };
  };
}
```

- `init.defaultBranch = "main"` — name used for the first branch when you `git init` a new repo (doesn't affect this repo's own branch, only ones you create yourself).
- `pull.rebase = false` — what `git pull` does when your local branch and the remote have diverged: `false` merges (creates a merge commit, the default/simplest behavior), `true` rebases your local commits on top of the remote instead (linear history, but rewrites your commits — avoid it if you're not comfortable with rebase conflicts). `false` is the safer choice for a personal config repo.

> If the file is missing, `common.nix` simply skips it — Home Manager won't configure git at all until you copy it, but nothing breaks.

### 9. Enable/disable optional modules

In `hosts/roudix/local.nix`:

```nix
roudix.gaming.enable         = true;
roudix.flatpak.enable        = true;   # Flatpak + daily auto-update
roudix.fstrim.enable         = true;   # recommended for SSD/NVMe
roudix.virtualization.enable = false;  # enable for QEMU/KVM
roudix.vmGuest.enable        = true;   # enable only inside a VM
roudix.hosts.gtaFix.enable   = true;   # block BattlEye telemetry (GTA fix)
roudix.autoupdate.enable     = true;   # auto pull + nixos-rebuild boot on changes
roudix.zen.enable            = false;  # install Zen Browser (disabled by default)
roudix.mesa.useGit           = false;  # true = mesa-git (experimental, bleeding edge — build may fail), false = nixpkgs stable
roudix.boot.bootloader       = "limine";  # "limine" or "systemd-boot"
roudix.boot.wallpaperAspect  = "16x9";    # Limine boot wallpaper: "16x9", "16x10", "21x9" or "4x3" — the closest to your main screen (./scripts/detect-boot-aspect.sh)
roudix.boot.menuResolution   = "auto";    # Limine menu resolution: "auto", or "<width>x<height>" — with several screens set your main screen's (Limine may pick the smaller one)
roudix.matrixClient          = "none"; # "element", "cinny" or "none"
```

> **Reminder:** If you set `roudix.autoupdate.enable = true`, you can also configure the interval (see [auto-update](autoupdate.md)):
> ```nix
> roudix.autoupdate.interval = "1h"; # 1h, 6h, 12h, 24h...
> ```

### 10. Customize fastfetch (optional)

By default Roudix shows its ASCII logo in fastfetch. You can override it in `modules/home/local.nix` without touching git:

```nix
# Use a custom image (requires kitty terminal)
programs.fastfetch.settings.logo = {
  type = "kitty-direct";
  source = "/home/youruser/Pictures/my-logo.png";
  padding = { top = 1; left = 3; };
  width = 38;
};

# Use a custom ASCII file
programs.fastfetch.settings.logo = {
  type = "file";
  source = "/home/youruser/.config/fastfetch/my-logo.txt";
  padding = { top = 1; left = 3; };
  width = 38;
};

# Override the entire fastfetch config (replaces everything)
programs.fastfetch.settings = lib.mkForce {
  "$schema" = "https://github.com/fastfetch-cli/fastfetch/raw/dev/doc/json_schema.json";
  logo = { ... };
  display = { separator = "  "; color = "33"; };
  modules = [ ... ];
};
```

> `lib.mkForce` overwrites the entire Roudix default config. Without it, your keys are merged with the defaults.
> See `modules/home/local.nix.example` for more examples.

### 11. Build

> **If flakes and nix-command are not enabled yet** (fresh NixOS install):

```bash
nix --extra-experimental-features 'nix-command flakes' shell nixpkgs#git -c sudo nixos-rebuild boot --flake path:$(pwd)#roudix --accept-flake-config
```

> **Otherwise:**

```bash
sudo nixos-rebuild boot --flake path:$(pwd)#roudix --accept-flake-config
```

Once built, use the fish aliases for all future operations.

> All three `local.nix` files and `boot.local.nix` are listed in `.gitignore` — they will never be overwritten by a `git pull`.

---

## Personal flakes and modules

`/etc/roudix-user/` (also `~/.config/roudix-user`) holds your own additions. `git pull` never touches it.

| Path | Content |
|---|---|
| `flake.nix` | your flake inputs |
| `modules/*.nix` | NixOS modules |
| `home/*.nix` | Home Manager modules |

Add an input in `flake.nix`:

```nix
inputs = {
  pengvin-nix.url = "github:potjesoep/pengvin-nix";
};
```

Then use it from `modules/pengvin.nix`, and run `rebuild`:

```nix
{ userInputs, ... }:
{ imports = [ userInputs.pengvin-nix.nixosModules.default ]; }
```

- `update` moves your inputs to their latest version, and restores the previous `flake.lock` if the build fails.
- Only `update`, `rebuild`, the Roudix apps and auto-update load this folder. A direct `nixos-rebuild` ignores it, unless you add `--override-input roudix-user path:/etc/roudix-user`.
- The folder is copied to `/nix/store`, readable by every user: do not put secrets in it.
- `roudix-transfer` saves and restores this folder (`flake.nix`, `flake.lock`, `modules/*.nix`, `home/*.nix`), and the installer brings it back from such a backup. Subfolders and other files are not saved.
