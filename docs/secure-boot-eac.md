<img src="../assets/mascot/stickers/pandoudix-confus.png" align="right" width="110" alt="Pandoudix"/>

# Secure Boot, TPM 2.0 and EAC Linux v2

Everything on this page is **opt-in and off by default**. A machine without
Secure Boot or a TPM keeps working exactly as before.

> Looking for the **live ISO** (booting the installer with Secure Boot on)? See [secure-boot-iso.md](secure-boot-iso.md).

## Why

Epic's Easy Anti-Cheat Linux v2 (announced 2026-10-14) has no kernel driver.
It checks, when a protected game starts, that the machine booted a kernel it
can trust: Secure Boot on, TPM 2.0 with measured boot, a kernel and modules
signed with a **well-known key**, kernel lockdown, no kexec, IOMMU on, BPF LSM.
Epic's list of well-known keys has Fedora, Universal Blue (Bazzite), Canonical,
Debian, openSUSE, … and Microsoft (which signs shim). It does not have a
Roudix key, nor xddxdd's: a kernel built by Nix and signed with your own key
does not qualify, whatever its config. CachyOS says that Epic accepts the key
of its `linux-cachyos-eac` kernel (November 2026 release); that comes from
CachyOS, not from Epic's list, which this repository cannot read: check it
yourself before relying on the `cachyos` vendor. (This page used to say that
CachyOS was not on the list; that predates CachyOS's EAC kernel.)

## What Roudix does about it

Two independent options:

| Option | What it does |
|---|---|
| `roudix.boot.secureBoot.enable` | Signs the bootloader with your own sbctl keys, so the normal Roudix entry boots with Secure Boot ON: **Limine** (signed with sbctl; your kernel, the Limine wallpaper and your other OS entries stay) or **systemd-boot** (through lanzaboote: signed systemd-boot plus one signed unified kernel image per generation). Same keys and same steps for both, enrolled next to Microsoft's. |
| `roudix.boot.eac.enable` | Adds a separate **"NixOS EAC"** entry ([eacnix](https://github.com/samos667/eacnix)): NixOS userspace on openSUSE's or CachyOS's signed kernel, through the vendor's own signed systemd-boot (no shim, no MOK). Your normal entry is not changed. |

`roudix.boot.eac.vendor` = `"opensuse"` (default) or `"cachyos"`. Neither needs
a MOK, but the vendor's CA goes into the firmware `db`:
[see below](#the-opensuse-and-cachyos-vendors-no-shim-no-mok). The `fedora` and
`bazzite` vendors were removed: a `local.nix` that still names one fails to
evaluate, and a Universal Blue MOK enrolled earlier stays in the firmware until
you delete it (`mokutil --delete`; `eacnix-check` fails on it).
`addToBootOrder` lists the entry in the firmware boot menu;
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
- **NVIDIA:** both vendors ship signed NVIDIA modules. With
  `hardware.myGpu = "nvidia"` Roudix turns on `eacnix.nvidia` for you (open
  modules when `hardware.nvidiaOpen` is on, i.e. Turing and newer; the
  proprietary 580 branch, pre-Turing only, comes from CachyOS; openSUSE has the
  open modules only and the build refuses it for an older GPU).
  Tested upstream only in VMs without a GPU; hybrid laptops (PRIME) are not
  covered and raise a warning. CachyOS's NVIDIA driver versions are read from
  its package database by eacnix's `scripts/bump_cachyos.py`; until that has run
  once, `vendor = "cachyos"` with NVIDIA refuses to evaluate.
- **Vendor pins age.** openSUSE's kernel, KMPs and systemd-boot come from one
  Tumbleweed snapshot, CachyOS's kernel, modules and systemd-boot from one
  version of its rolling repo, and both mirrors drop old files: the pins must
  be bumped together and often (eacnix's weekly workflows do it).
- **Other OS entries** chainloaded by Limine (`boot.local.nix`) must be signed
  to boot with Secure Boot on. Windows' boot manager and shim-based distros
  (Fedora, openSUSE, …) are; a custom or unsigned loader is not (sign it with
  `sbctl sign`, or leave Secure Boot off for that OS).

## Installer and roudix-switcher

The same options are exposed outside `local.nix`, all off by default:

- **The GTK and terminal installers** ask for them on the options page:
  "Secure Boot (sign the bootloader)" with Limine or systemd-boot, and, only with
  Limine, "EAC Linux v2 boot entry (experimental)" and, once that one is on, the
  EAC kernel (openSUSE or CachyOS). With Secure Boot on, the sbctl keys are created on the new
  system during the install (`autoGenerateKeys`). **Enrolling them in the
  firmware stays manual**, as described below, and so does adding the vendor's
  CA to the firmware `db` (`roudix-secureboot enroll` does it).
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
   (`vendor = "opensuse"` or `"cachyos"`: do the extra steps below first),
   rebuild, then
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

## Shortcut and guided setup (roudix-welcome)

With `roudix.boot.eac.enable` on, two ways to reach the EAC entry without a terminal:

- **"Reboot into EAC"** in the application menu (`roudix-eac-reboot`): asks for your
  password through polkit, then restarts **once** into the "NixOS EAC" firmware
  entry (the same as `sudo eac-reboot`; the next restart is back on the normal entry).
- The **restart button** on the **EAC** page of `roudix-welcome` (UEFI machines only).

The **EAC** page also walks through the whole setup above, one step at a time. It reads the
state with `roudix-secureboot steps` (it needs root to read the sbctl keys, so it asks for your
password when you press "Check my setup") and only offers the step that is next:

| Step | What the page does |
|---|---|
| Signing keys | `roudix-secureboot create-keys` |
| EAC boot entry | writes `roudix.boot.eac.enable = true;` and the chosen `vendor` to `hosts/<host>/local.nix`, then rebuilds (this puts the vendor's CA next to the keys, so it is enrolled with them) |
| Keys in the firmware | firmware in Setup Mode → `roudix-secureboot enroll`; otherwise explains how to get there and offers to restart into the firmware setup |
| Signed bootloader | writes `roudix.boot.secureBoot.enable = true;`, then rebuilds |
| Secure Boot | explains the check-once-with-Secure-Boot-off step and offers the firmware setup |
| "NixOS EAC" boot entry | rebuilds if the firmware entry is missing |

When every step is done it offers the restart into EAC and `eacnix-check` (run that one from the
EAC entry). If the machine can't do EAC (legacy BIOS, no TPM 2.0, not Limine), the page says why
and stops. Nothing is changed without a confirmation, and the firmware part (Setup Mode, turning
Secure Boot on) always stays manual. `roudix-secureboot steps` prints `<step>`, `<state>` and a
text per line, then `next` and the first step that isn't done (or `ready`): that is the contract
the page relies on.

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

## The openSUSE and CachyOS vendors (no shim, no MOK)

`roudix.boot.eac.vendor = "opensuse"` boots NixOS userspace on openSUSE
Tumbleweed's signed kernel, `"cachyos"` on CachyOS's `linux-cachyos-eac`. Both
sit behind the vendor's own signed systemd-boot, which the firmware starts
directly:

- **No shim, no MOK.** Nothing is enrolled in shim, so there is no MokManager
  step and nothing for Ventoy and similar tools to clash with. What it needs
  instead is the vendor's Secure Boot CA in the firmware `db`, next to your keys
  and Microsoft's (Epic's FAQ allows your own keys in `db`). openSUSE's CA is
  on Epic's list; for CachyOS see the note at the top of this page.
  Never re-sign the vendor's systemd-boot or kernel: that would replace the
  vendor's signature.
- **Signed out-of-tree modules.** Both vendors sign their module packages with
  the kernel's own keys, so they load in the EAC entry:
  `roudix.boot.eac.kmps = [ "v4l2loopback" "bcachefs" ];` for openSUSE,
  `[ "r8125" "zfs" ];` for CachyOS (`zfs` is only the kernel module). Your
  locally built v4l2loopback can't load there.
- **NVIDIA without a MOK.** With `hardware.myGpu = "nvidia"`, Roudix turns on
  `eacnix.nvidia`: the vendor's signed modules plus NVIDIA's userspace at the
  same version. **New and untested on real hardware** (nobody on the project
  has run it on an NVIDIA GPU yet): if the EAC entry comes up without the
  driver, try the other vendor.
- **Order matters.** The CA has to be on the machine before you enroll, so:
  1. set `roudix.boot.eac.enable = true;` and `roudix.boot.eac.vendor =
     "opensuse";` (or `"cachyos"`), rebuild (this puts the CA in
     `/var/lib/sbctl/keys/custom/db`);
  2. firmware in Setup Mode, then `roudix-secureboot enroll`: it adds
     `--custom` by itself when certificates are in that folder;
  3. continue with the normal steps (Secure Boot on, `roudix-secureboot status`
     shows "openSUSE CA: enrolled in the firmware db", or "CachyOS EAC CA: ...").

  If your keys are already enrolled (no CA in `db`), `roudix-secureboot status`
  says so; the fix is to put the firmware back in Setup Mode and enroll again
  (`roudix-secureboot firmware`, then `enroll`). Without the CA the firmware
  refuses to start the EAC entry; the normal entry is not affected.
- **Both CAs at once (to try the other vendor).** The firmware `db` can hold
  both CAs. `roudix.boot.eac.extraCaVendors = [ "cachyos" ];` (with
  `vendor = "opensuse"`, or the reverse) puts the second CA in
  `/var/lib/sbctl/keys/custom/db` too, so `roudix-secureboot enroll` enrolls
  both and switching `vendor` later needs only a rebuild. It installs no second
  kernel, and the EAC entry still boots the one `vendor` names. Set it before
  enrolling: added afterwards, it only reaches the firmware with another Setup
  Mode + `enroll`. `roudix-secureboot status` lists the extra CAs. Each extra CA
  makes the firmware trust that vendor's signed binaries, so only add one you
  mean to boot.
- **Menu.** systemd-boot reads its entries from the ESP root, so the EAC
  generations (`eacnix-generation-N`) can also show up in another
  systemd-boot's menu. Roudix uses Limine, which doesn't list them. Reach the
  entry with `sudo eac-reboot` (it sets a one-shot entry, so the default of the
  ESP's `loader.conf` doesn't matter) or the "NixOS EAC" firmware entry.
- **Checking.** `sudo eacnix-check` inside the entry checks the requirements
  through the running system (no shim means no MOK list or PCR 4 shim chain to
  parse); it fails if any MOK is enrolled.
- **Pins.** openSUSE's kernel, KMPs, systemd-boot and NVIDIA come from one dated
  Tumbleweed snapshot (`pkgs/opensuse/update.py` in eacnix); CachyOS's from one
  version of its repo (`scripts/bump_cachyos.py`). Each EAC generation takes
  about 100 MiB on the ESP; consider `eac.generations = 1`.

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
