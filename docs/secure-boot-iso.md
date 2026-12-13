<img src="../assets/mascot/stickers/pandoudix-confus.png" align="right" width="110" alt="Pandoudix"/>

# Live ISO and Secure Boot

## Recommended: Setup Mode before installing

The **standard ISO is not signed** (it boots with Limine on UEFI, syslinux on BIOS), so it does not start with Secure Boot enforced. To install
Roudix on a machine where you want Secure Boot, do this, with nothing to enrol in advance:

1. In the firmware setup, clear the Secure Boot keys (*Secure Boot → Reset / Clear keys*, the
   firmware is then in **Setup Mode**) or switch Secure Boot off. The ISO boots.
2. Install, with *Secure Boot (sign the bootloader)* switched on in the installer. The
   installer creates this machine's own sbctl keys.
3. Boot the new system once (still in Setup Mode) and run `sudo roudix-secureboot enroll`.
   It enrols **your own keys**, created on this machine and next to Microsoft's, then the next
   boot runs with Secure Boot on. Details: [secure-boot-eac.md](secure-boot-eac.md).

Why each machine has its own keys: a key shared by everyone (like the ISO key below) means that
whoever holds its private part can sign boot code that every machine trusting it will run. Keys
created and kept on your machine trust nobody else.

Everything below is **optional** and only matters if you need the live session itself to run
with Secure Boot enforced (a machine whose Secure Boot cannot be turned off, a test of the
Secure Boot path). It describes the Roudix-signed ISO, which the maintainers can build
(a separate, manual workflow) and for which you have to enrol the Roudix certificate first.

## Optional: the Roudix-signed live ISO

The live ISO can be signed with a Roudix key so that it boots with **UEFI Secure
Boot ON**. This is about the ISO only; for the installed system see
[secure-boot-eac.md](secure-boot-eac.md) (every machine has its own sbctl keys there).

## What "signed" means here — read this first

The signature is made with a **Roudix project key**. A stock PC only trusts Microsoft
(and its OEM) keys, so **the firmware has to be told once to trust the Roudix
certificate** before it will start the ISO. Without that step Secure Boot shows a
"Security violation" / "Access denied" screen. There is no way around this with a
NixOS kernel: only a distribution with a Microsoft-signed shim *and* its own signed
kernel boots on a stock machine, and Roudix is neither.

Turning Secure Boot off in the firmware also works, as before.

## Boot chain

Two loaders are supported (the `loader` input of the workflow, default **Limine**, same one as the installed system):

```
Limine (default)                                  systemd-boot
firmware (db has the Roudix certificate)          firmware (db has the Roudix certificate)
  └─ BOOTX64.EFI  Limine, signed by Roudix          └─ BOOTX64.EFI  systemd-boot, signed by Roudix
       │  its limine.conf is "enrolled" (hash          └─ kernel, signed by Roudix, checked by
       │  inside the signed binary): a changed             the firmware (LoadImage)
       │  config = panic                                    └─ initrd: NOT checked
       ├─ kernel   checked by Limine (BLAKE2B in the config)
       └─ initrd   checked by Limine (BLAKE2B in the config)
            └─ squashfs   NOT checked (both loaders, see Limits)
```

The ISO as nixpkgs builds it boots with GRUB. **GRUB cannot be used here**: under Secure
Boot, GRUB 2.12+ only opens a kernel if a verifier approves it, and without shim the only
one (`shim_lock`) is missing. Building GRUB with `--disable-shim-lock` removes it and then
nothing approves the kernel (`error: verification requested but nobody cares: …/bzImage`,
with `linux` and with `chainloader` alike). Limine and systemd-boot do not need shim.

So `scripts/sign-iso-secureboot.sh` does more than signing, after the Nix build (the private
key therefore never enters the Nix store or a binary cache):

1. it reads the menu entries of the ISO's `grub.cfg` (languages, kernel parameters, initrd
   stay what the Nix build decided);
2. it builds a new `/boot/efi.img` with the signed loader. With Limine that is all: it reads
   `limine.conf`, the kernels and the initrds from the ISO filesystem. systemd-boot can only
   read its own FAT volume, so there `efi.img` also gets the signed kernels, the initrds and the
   entries (`loader/entries/roudix-NN.conf`);
3. with Limine it writes the BLAKE2B of every file into `limine.conf`, enrols the hash of
   `limine.conf` into the Limine binary (`limine enroll-config`) **then** signs the binary
   (the other order would break the signature);
4. it puts the same loader files on the ISO filesystem, and rewrites the ISO.

Limine looks the part (the ISO's wallpaper, graphical menu); systemd-boot gives a plain text
menu. Under Secure Boot Limine disables its config editor and the UEFI shell key by design.

An ISO that is **not** signed keeps its GRUB menu and boots exactly as before (Secure Boot
off). BIOS (syslinux) boot is unchanged in both cases.

## Maintainer: one-time setup

```bash
scripts/gen-iso-secureboot-keys.sh            # creates ./iso-secureboot-keys/
cp iso-secureboot-keys/roudix-iso-sb.{crt,cer} iso/secureboot/    # public: commit
```

1. GitHub → *Settings → Secrets and variables → Actions*: secrets `ISO_SB_KEY` (the `.key`
   file) and `ISO_SB_CERT` (the `.crt` file). Nothing else: the regular *Build Roudix ISO*
   workflow never signs anything.
2. Keep the private key offline (password manager / hardware token), delete the local copy.
3. Run the **manual** workflow *Build Roudix ISO (Secure Boot, manual)* and pick the loader
   (`limine` or `systemd-boot`). It builds the ISO, runs the *Sign ISO for Secure Boot* step
   (the loader comes from the same nixpkgs as the ISO; the script re-writes the ISO and
   verifies the loader, the configuration and the kernels from the places firmware reads
   them: the ISO filesystem and the GPT EFI partition, `boot/efi.img`, used by optical and
   USB boot) and uploads the result to R2 as `roudix-secureboot-<sha>.iso` (and
   `roudix-secureboot-latest.iso`). It is not attached to the GitHub release and does not
   touch `roudix-latest.iso`.

The certificate is valid 10 years by default (`ROUDIX_ISO_SB_DAYS`). Changing the key
means every user has to enrol the new certificate again, so treat it as long-lived.
If the private key leaks, anyone can make media that machines trusting it will boot:
say so publicly and rotate.

Local signing (same script):

```bash
# Limine (nixpkgs has bin/limine and share/limine/BOOTX64.EFI)
L=$(nix build nixpkgs#limine --no-link --print-out-paths | grep -v -- '-man$' | head -1)
scripts/sign-iso-secureboot.sh --key K --cert C \
  --limine-efi "$L/share/limine/BOOTX64.EFI" --limine-cli "$L/bin/limine" in.iso out.iso

# or systemd-boot
SD=$(nix build nixpkgs#systemd --no-link --print-out-paths | grep -v -- '-man$' | head -1)
scripts/sign-iso-secureboot.sh --key K --cert C \
  --systemd-boot "$SD/lib/systemd/boot/efi/systemd-bootx64.efi" in.iso out.iso
```

(needs `xorriso mtools dosfstools sbsigntool fdisk openssl`; `nix shell` them if you are on
NixOS. `nix build` may print several outputs: use the one that has the file.)

## Test it in a VM before shipping

The certificate must be in the firmware **db** (not only the PK), or the firmware refuses the
loader with *Access Denied*. `virt-fw-vars --enroll-cert` alone puts it in PK/KEK only, so add
it to the db too:

```bash
pip install virt-firmware        # provides virt-fw-vars
cp /usr/share/OVMF/OVMF_VARS_4M.fd vars.fd    # on NixOS: $(nix eval --raw nixpkgs#OVMFFull.fd)/FV/OVMF_VARS.fd
virt-fw-vars -i vars.fd -o vars.fd \
  --enroll-cert iso/secureboot/roudix-iso-sb.crt \
  --add-db "$(uuidgen)" iso/secureboot/roudix-iso-sb.crt --secure-boot
virt-fw-vars -i vars.fd --print -v | sed -n '/^name=db /,/^name=dbx/p' | grep subject   # must list Roudix

qemu-system-x86_64 -enable-kvm -m 4G -machine q35,smm=on \
  -global driver=cfi.pflash01,property=secure,value=on \
  -drive if=pflash,format=raw,unit=0,file=/usr/share/OVMF/OVMF_CODE_4M.secboot.fd,readonly=on \
  -drive if=pflash,format=raw,unit=1,file=vars.fd \
  -cdrom roudix-signed.iso
```

(On NixOS the code file is `$(nix eval --raw nixpkgs#OVMFFull.fd)/FV/OVMF_CODE.fd`.)

Expected: the Limine (or systemd-boot) menu, then the live desktop; the unsigned ISO from the same build
must be rejected by the same VM. Also try a VM *without* the certificate: it must refuse
the ISO. In the live session, `mokutil --sb-state` should say `SecureBoot enabled`, and
`dmesg | grep -i lockdown` tells whether the kernel locked itself down.

Do not "reset the keys" or switch to *Custom mode* to make the ISO boot: removing the Platform
Key puts the firmware in Setup Mode, where Secure Boot is simply not enforced
(`mokutil --sb-state` then says `SecureBoot disabled` / `Setup Mode`), which tests nothing.

## User: trusting the certificate once

The certificate is on the ISO (`ROUDIX-SECURE-BOOT.cer`, also at the root of the EFI
partition) and in the repository (`iso/secureboot/`). Verify the fingerprint against the
one published on the project page before enrolling it. Then, either:

- **Firmware menu** (most boards): *Security → Secure Boot → Key Management → db →
  Append / Enroll from file*, pick `ROUDIX-SECURE-BOOT.cer` from the USB stick (some
  firmware only lists FAT partitions: the EFI partition of the stick is one). Wording
  and the need for *Custom* mode differ per vendor.
- **From a running Linux**, firmware in Setup Mode: `sudo sbctl enroll-keys -m -f` for
  your own keys, or `sudo sbctl enroll-keys --custom` with the certificate placed under
  `/var/lib/sbctl/keys/custom/db/` — see [secure-boot-eac.md](secure-boot-eac.md).
  Keep Microsoft's keys (`-m`): GPU and some device firmware need them.

If Windows uses BitLocker, changing Secure Boot keys can trigger its recovery-key prompt.

The certificate is a `db` entry only; never enrol it as Platform Key or KEK. Remove it
(`Key Management → db → delete`) once you no longer boot Roudix media.

## After the install: the installed system

The installed system does not reuse the ISO certificate: it signs its own bootloader with
**its own sbctl keys** (`roudix.boot.secureBoot`, created during the install). Those keys
have to reach the firmware too, and for that the firmware must be in **Setup Mode**. Two ways:

- **Whole install in Setup Mode** (firmware menu: *Secure Boot → Reset / clear keys*): the ISO
  boots without any certificate (Secure Boot is not enforced in Setup Mode), you install with
  the Secure Boot switch on, boot the new system once and run `roudix-secureboot enroll`
  (`sbctl enroll-keys -m -f`); the next boot is with Secure Boot on.
- **ISO booted with its certificate in the db**: install the same way, then put the firmware
  in Setup Mode afterwards (depending on the firmware this also clears the ISO certificate, which is
  fine: the installed system is signed with its own keys) and run `roudix-secureboot enroll`.

Details and safeguards (BitLocker, Microsoft keys, EAC): [secure-boot-eac.md](secure-boot-eac.md).

## Limits

- **Tested in VMs only** (OVMF with Secure Boot, certificate in the db): systemd-boot on a
  real Roudix ISO, Limine on a mock ISO with the nixpkgs layout and a real kernel (also: unsigned
  loader refused, changed config and changed kernel refused). Try the Limine ISO in a VM, then
  at least one physical machine, before shipping.
- **No GRUB theme.** The GRUB menu and theme only exist on the unsigned ISO; the signed one
  shows Limine's menu (the same wallpaper) or systemd-boot's plain text menu.
- **Limine under Secure Boot is strict by design**: a changed `limine.conf`, kernel or initrd
  is a panic, there is no config editor and no way to type kernel parameters at boot.
- **systemd-boot only: bigger ISO.** It can only read its own FAT volume, so the kernels and
  initrds are stored a second time in `efi.img` (the initrds differ per language entry: a few
  hundred MB). Limine reads them from the ISO filesystem, so the ISO does not grow.
- **The squashfs is not checked** (and, with systemd-boot, neither is the initrd; Limine
  checks it): a tampered USB stick can still run its own userspace. That is the usual limit
  of live media; install from an ISO whose SHA-256 you checked.
- **Out-of-tree kernel modules** (ZFS, NVIDIA…) are not signed, and a kernel in lockdown
  refuses unsigned modules: they may be missing in the live session under Secure Boot.
  The installed system is unaffected.
- **Booting the ISO through GRUB `loopback` / `iso_path` / Ventoy** is not covered:
  Ventoy has its own Secure Boot (MOK) flow.
- **UEFI only.** BIOS (syslinux) boot is unchanged and has no Secure Boot.
- **Hardware that trusts only the 2023 Microsoft keys** is unaffected: we do not use
  Microsoft's chain at all.
