# Secure Boot, TPM 2.0 and EAC Linux v2

Everything on this page is **opt-in and off by default**. A machine without
Secure Boot or a TPM keeps working exactly as before.

## Why

Epic's Easy Anti-Cheat Linux v2 (announced 2026-10-14) has no kernel driver.
It checks, when a protected game starts, that the machine booted a kernel it
can trust: Secure Boot on, TPM 2.0 with measured boot, a kernel and modules
signed with a **well-known key**, kernel lockdown, no kexec, IOMMU on, BPF LSM.
Epic's list of well-known keys has Fedora, Universal Blue (Bazzite), Canonical,
Debian, openSUSE, … and Microsoft (which signs shim). It does not have a
Roudix key, nor CachyOS' or xddxdd's: a kernel built by Nix and signed with
your own key does not qualify, whatever its config.

## What Roudix does about it

Two independent options:

| Option | What it does |
|---|---|
| `roudix.boot.secureBoot.enable` | Signs the bootloader with your own sbctl keys, so the normal Roudix entry boots with Secure Boot ON: **Limine** (signed with sbctl; your kernel, the Limine wallpaper and your other OS entries stay) or **systemd-boot** (through lanzaboote: signed systemd-boot plus one signed unified kernel image per generation). Same keys and same steps for both, enrolled next to Microsoft's. |
| `roudix.boot.eac.enable` | Adds a separate **"NixOS EAC"** entry ([eacnix](https://github.com/samos667/eacnix)): NixOS userspace on Fedora's (or Bazzite's OGC) signed kernel, through Fedora's Microsoft-signed shim and grub, or on openSUSE's signed kernel through openSUSE's own signed systemd-boot (no shim, no MOK). Your normal entry is not changed. |

`roudix.boot.eac.vendor` = `"fedora"` (default, nothing to enroll),
`"bazzite"` (needs Universal Blue's key enrolled once as a MOK:
`sudo eacnix-enroll-mok`, then `sudo eac-reboot` and "Enroll MOK" in the blue
screen) or `"opensuse"` (no MOK, but openSUSE's CA goes into the firmware `db`:
[see below](#the-opensuse-vendor-no-shim-no-mok)). `addToBootOrder` lists the entry in the firmware boot menu;
`generations` is how many EAC generations stay on the ESP.

Epic's FAQ explicitly allows a separate compliant boot entry for protected
games, and your own keys in the Secure Boot `db` for the other entries.

### Limine or systemd-boot

Both bootloaders get the same Secure Boot support; pick with
`roudix.boot.bootloader`.

- **Limine** (default): themed (Roudix wallpaper), multi-OS entries, and the
  only one that can carry the EAC entry with Secure Boot on. nixpkgs' Limine
  module signs Limine itself; the kernels are checked by Limine through the
  hashes in its enrolled config.
- **systemd-boot** (minimal, no wallpaper or theming): signed by lanzaboote, the
  NixOS Secure Boot tool built on systemd-boot. lanzaboote replaces
  systemd-boot's own installer and writes one signed unified kernel image per
  generation to `EFI/Linux`; the kernels and initrds it keeps under `EFI/nixos`
  are checked by that signed stub through hashes. The number of generations
  kept follows `boot.loader.systemd-boot.configurationLimit`. Because lanzaboote
  takes over the installer eacnix hooks into, the EAC entry is not available
  with systemd-boot and Secure Boot (a build assertion says so).

## Limits — read before relying on it

- **Not confirmed by Epic.** No game uses EAC Linux v2 yet (Fortnite is the
  pilot). eacnix follows Epic's *published* requirements; whether EAC accepts
  NixOS userspace on another distribution's signed kernel is an open question.
- **eacnix is young** (a handful of commits, one maintainer, no license file at
  the pinned commit, hardware-tested on one machine). Roudix pins it to an
  audited commit in `flake.nix`; bump it only after reading the diff.
- **UEFI only.** On a legacy BIOS machine (`roudix.boot.biosDevice`, or an ISO
  booted without `/sys/firmware/efi`) there is no Secure Boot: the options are
  hidden in the installers and `roudix-switcher`, and the module refuses them.
- **systemd-boot + Secure Boot is not hardware-tested by Roudix yet.** Keep the
  ESP backup and the live USB of the steps below at hand, and run
  `roudix-secureboot verify` before turning Secure Boot on in the firmware.
- **The EAC entry is a different kernel.** Your Roudix kernel choice
  (kernel switcher, AMD/NVIDIA split) does not apply there; no custom kernel
  patches; locally built kernel modules (v4l2loopback virtual camera, xone,
  ZFS…) are left out of that entry, with a warning at build time; hibernation
  is blocked by lockdown.
- **NVIDIA** needs the Bazzite or the openSUSE vendor: Fedora ships no signed
  NVIDIA modules, Universal Blue and openSUSE do. With `hardware.myGpu = "nvidia"` Roudix turns on
  `eacnix.nvidia` for you (open modules when `hardware.nvidiaOpen` is on,
  i.e. Turing and newer; the proprietary ones, pre-Turing only, run on Bazzite's
  LTS kernel; openSUSE has the open modules only), and refuses
  `vendor = "fedora"` with an NVIDIA GPU. The installers and `roudix-switcher`
  pick Bazzite by themselves on NVIDIA.
  Tested upstream only in VMs without a GPU; hybrid laptops (PRIME) are not
  covered and raise a warning.
- **Vendor pins age.** Kernel, grub and shim are pinned together and must be
  bumped together; Bazzite images are pruned from ghcr.io after a few months.
- **Other OS entries** chainloaded by Limine (`boot.local.nix`) must be signed
  to boot with Secure Boot on. Windows' boot manager and shim-based distros
  (Fedora, openSUSE, …) are; a custom or unsigned loader is not (sign it with
  `sbctl sign`, or leave Secure Boot off for that OS).

## Installer and roudix-switcher

The same options are exposed outside `local.nix`, all off by default:

- **The GTK and terminal installers** ask for them on the options page:
  "Secure Boot (sign the bootloader)" with Limine or systemd-boot, and, only with
  Limine, "EAC Linux v2 boot entry (experimental)" and, once that one is on, the
  EAC kernel (Fedora or Bazzite OGC). With Secure Boot on, the sbctl keys are created on the new
  system during the install (`autoGenerateKeys`). **Enrolling them in the
  firmware stays manual**, as described below. For a Bazzite kernel the MOK
  enrollment (`sudo eacnix-enroll-mok`) is also done after the install.
- **`roudix-switcher`** has a "Secure Boot and EAC (experimental)" group on the
  System page with the same two switches and the EAC kernel choice (the EAC
  ones only with Limine; the Secure Boot switch works with both bootloaders). Turning Secure Boot on there rebuilds with signing enabled, so create
  the sbctl keys first (`roudix-secureboot create-keys`).

## Turning it on safely (existing install, Limine or systemd-boot)

`roudix-secureboot` is installed on every system and walks you through
this: run it without arguments to see where you are (keys, firmware mode,
Secure Boot, the bootloader's signature, and the EAC entry with Limine) and what to do next. Nothing here
changes your bootloader. Do the steps in this order, and stop at any step that
does not behave as described.

1. **Prepare a way back.** Back up the ESP (`sudo tar -C /boot -cf ~/esp-backup.tar .`),
   have a live USB at hand, and know how to open the firmware setup.
2. **Create the keys** (Secure Boot still OFF in the firmware):
   `roudix-secureboot create-keys` (stored in `/var/lib/sbctl`; back them up).
3. **Put the firmware in Setup Mode.** In the firmware setup, clear the Secure
   Boot keys (the entry differs per board; don't choose "restore factory keys").
   Secure Boot stays disabled. `roudix-secureboot firmware` reboots into the setup.
4. **Enroll your keys with Microsoft's:** `roudix-secureboot enroll`
   (it runs `sbctl enroll-keys -m -f`: `-m` keeps Microsoft's certificates, needed
   by Fedora's shim and most GPU firmware; `-f` keeps the firmware's built-in
   ones, and it refuses to run outside Setup Mode). `roudix-secureboot` should
   now report your keys as enrolled.
5. **Sign the bootloader:** in `hosts/<host>/local.nix` set
   `roudix.boot.secureBoot.enable = true;`, then rebuild. Check with
   `roudix-secureboot verify`. With Limine, Limine's EFI file must be signed
   (kernels are verified by Limine through the hashes in its enrolled config,
   not by signature). With systemd-boot, systemd-boot and the kernel images in
   `EFI/Linux` must be signed (the kernels and initrds under `EFI/nixos` are
   checked by the signed stub through hashes). The other files `sbctl verify`
   lists as "not signed" are expected.
6. **Reboot with Secure Boot still OFF** and check it boots normally.
7. **Turn Secure Boot ON in the firmware** (`roudix-secureboot firmware`) and
   reboot. If the machine does not boot, disable Secure Boot in the firmware:
   Roudix boots as before. The ESP backup and the live USB cover the rest.
8. **Optional — EAC entry (Limine only):** set `roudix.boot.eac.enable = true;`
   (`vendor = "bazzite"` if you want the OGC kernel, `"opensuse"` for the
   no-MOK path: do its extra steps below first), rebuild, then
   `sudo eac-reboot` to boot it once. In it, `sudo eacnix-check` checks every
   requirement against the TPM event log. The next reboot returns to the
   normal entry.

Some boards report Secure Boot as enabled but still run unsigned images
(MSI's "Image Execution Policy: Always Execute", for example): `eacnix-check`
warns about it.

If Windows is installed with BitLocker, changing the Secure Boot keys can make
it ask for its recovery key: `roudix-secureboot` reminds you before it enrolls.
The tool also runs without arguments from a normal user (it asks for sudo) and
`-y` skips its confirmations.

## The EAC service (Epic's installer)

Booting the EAC entry is only half of it: the game also needs Epic's
`easyanticheat_eos` service. Roudix doesn't ship that binary (Epic updates it
themselves); `services.easyanticheat-eos` (on by default with
`roudix.boot.eac.enable`) prepares what Epic's installer expects on NixOS: the
socket and service units, `/usr/local/bin`, `/usr/lib/systemd/system/sockets.target.d`
and nix-ld for the binary. The first time a protected game starts, Epic's
installer puts the binary in `/usr/local/bin` and asks for your password
through a polkit agent, so do that from a graphical session.
`roudix-secureboot status` shows whether the binary is there.

## The openSUSE vendor (no shim, no MOK)

`roudix.boot.eac.vendor = "opensuse"` boots NixOS userspace on openSUSE
Tumbleweed's signed kernel, behind openSUSE's own signed systemd-boot, which the
firmware starts directly. Compared to Fedora/Bazzite:

- **No shim, no MOK.** Nothing is enrolled in shim, so there is no MokManager
  step and nothing for Ventoy and similar tools to clash with. What it needs
  instead is openSUSE's Secure Boot CA in the firmware `db`, next to your keys
  and Microsoft's (Epic's FAQ allows your own keys in `db`; whether EAC accepts
  openSUSE's CA there is not confirmed by Epic, like the rest of this).
- **Signed out-of-tree modules.** openSUSE signs its kernel module packages with
  the kernel's own keys, so they load in the EAC entry: `roudix.boot.eac.kmps =
  [ "v4l2loopback" "bcachefs" ];` (your locally built v4l2loopback can't).
- **NVIDIA (Turing and newer) without a MOK.** With `hardware.myGpu = "nvidia"`
  and `hardware.nvidiaOpen`, Roudix turns on `eacnix.nvidia`: openSUSE's signed
  open modules plus NVIDIA's userspace at the same version. **New and untested
  on real hardware** (nobody on the project has run it on an NVIDIA GPU yet):
  if the EAC entry comes up without the driver, use `vendor = "bazzite"`. Pre-Turing
  GPUs need Bazzite's LTS kernel.
- **Order matters.** The CA has to be on the machine before you enroll, so:
  1. set `roudix.boot.eac.enable = true;` and `roudix.boot.eac.vendor =
     "opensuse";`, rebuild (this puts the CA in `/var/lib/sbctl/keys/custom/db`);
  2. firmware in Setup Mode, then `roudix-secureboot enroll`: it adds
     `--custom` by itself when certificates are in that folder;
  3. continue with the normal steps (Secure Boot on, `roudix-secureboot status`
     shows "openSUSE CA: enrolled in the firmware db").

  If your keys are already enrolled (no CA in `db`), `roudix-secureboot status`
  says so; the fix is to put the firmware back in Setup Mode and enroll again
  (`roudix-secureboot firmware`, then `enroll`). Without the CA the firmware
  refuses to start the EAC entry; the normal entry is not affected.
- **Menu.** systemd-boot reads its entries from the ESP root, so the EAC
  generations (`eacnix-generation-N`) can also show up in another
  systemd-boot's menu. Roudix uses Limine, which doesn't list them. Reach the
  entry with `sudo eac-reboot` (it sets a one-shot entry, so the default of the
  ESP's `loader.conf` doesn't matter) or the "NixOS EAC" firmware entry.
- **Checking.** `sudo eacnix-check` inside the entry checks the same
  requirements through the running system (no shim means no MOK list or PCR 4
  shim chain to parse); it fails if any MOK is enrolled.
- **Pins.** Kernel, KMPs, systemd-boot and NVIDIA come from one dated
  Tumbleweed snapshot (`pkgs/opensuse/update.py` in eacnix), and each EAC
  generation takes about 100 MiB on the ESP; consider `eac.generations = 1`.

## Third-party keys (Ventoy and similar)

EAC wants **every** Machine Owner Key (MOK) enrolled in shim to be on Epic's
well-known list, even the ones the boot doesn't use: Linux trusts all MOKs for
module signatures. A tool that asks you to enroll its own key as a MOK (Ventoy's
"Enroll key from disk" in the blue MokManager screen) makes `eacnix-check` fail
on "Only well-known MOKs".

MOKs are only readable when shim ran in the current boot, so look from the EAC
entry: `sudo eac-reboot`, then `roudix-secureboot` (or `sudo eacnix-check`) names
the keys that aren't well-known.

Your options:

1. **Remove the key before playing protected games**, enroll it again when you
   need the tool: `sudo mokutil --export` (creates `MOK-000N.der` files),
   `sudo mokutil --delete MOK-000N.der`, reboot, confirm in MokManager. Safe,
   but you repeat it each time.
2. **Put the certificate in the firmware's `db` instead of the MOK list.**
   This is what Epic's FAQ recommends for custom keys: they stay allowed for
   your other boot options. For Ventoy the certificate is
   `ENROLL_THIS_KEY_IN_MOKMANAGER.cer` on its `VTOYEFI` partition. Many
   firmware setups can append a certificate to the `db` from a file (look for
   *Key Management* / *Authorized Signatures* in Custom mode). Think about it
   first: the firmware will then accept anything signed by that key at boot,
   for as long as it's there, and some researchers argue that trusting Ventoy's
   key weakens Secure Boot a lot. Ventoy's own documentation only describes
   the MOK route, so check that Ventoy still boots with the certificate in the
   `db`. Roudix has no command for this on purpose: writing the `db` from the
   running system is the one step that can leave a machine unbootable, and it
   can't be tested without the real firmware.
3. **Avoid the key altogether**: write the installer ISO with the distribution's
   own tool or `dd`. Fedora, Ubuntu and other mainstream ISOs boot under Secure
   Boot with their own signed shim, so nothing has to be enrolled.

## Undoing it

Set both options back to `false` and rebuild. To go back to a firmware without
Secure Boot, disable it in the firmware setup; `sbctl` keys stay in
`/var/lib/sbctl` and can be removed from the firmware (clear the keys) if you
no longer want them.
