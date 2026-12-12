<img src="../assets/mascot/stickers/pandoudix-confus.png" align="right" width="110" alt="Pandoudix"/>

# Live ISO and Secure Boot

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

```
firmware (db has the Roudix certificate)
  └─ /EFI/BOOT/BOOTX64.EFI   GRUB, signed by Roudix
       └─ linux /boot/…/bzImage   kernel (EFI stub), signed by Roudix, checked by the firmware
            └─ initrd → squashfs   NOT signed, NOT checked (see Limits)
```

GRUB must be built with `--disable-shim-lock` for this (done in `iso/secure-boot.nix`):
without shim, a Secure-Boot GRUB otherwise refuses every kernel. Signing is done after
the Nix build (`scripts/sign-iso-secureboot.sh`), so the private key never enters the
Nix store or a binary cache.

## Maintainer: one-time setup

```bash
scripts/gen-iso-secureboot-keys.sh            # creates ./iso-secureboot-keys/
cp iso-secureboot-keys/roudix-iso-sb.{crt,cer} iso/secureboot/    # public: commit
```

1. GitHub → *Settings → Secrets and variables → Actions*:
   secrets `ISO_SB_KEY` (the `.key` file) and `ISO_SB_CERT` (the `.crt` file);
   variable `ISO_SB_SIGN` = `true`.
2. Keep the private key offline (password manager / hardware token), delete the local copy.
3. Run *Build Roudix ISO*. The *Sign ISO for Secure Boot* step re-writes the ISO and
   verifies the GRUB binary and the kernels from the three places firmware reads them:
   the ISO filesystem, `boot/efi.img`, and the GPT EFI partition (USB boot).

The certificate is valid 10 years by default (`ROUDIX_ISO_SB_DAYS`). Changing the key
means every user has to enrol the new certificate again, so treat it as long-lived.
If the private key leaks, anyone can make media that machines trusting it will boot:
say so publicly and rotate.

Local signing (same script): `scripts/sign-iso-secureboot.sh --key K --cert C in.iso out.iso`
(needs `xorriso mtools sbsigntool fdisk openssl`).

## Test it in a VM before shipping

```bash
pip install virt-firmware        # provides virt-fw-vars
cp /usr/share/OVMF/OVMF_VARS_4M.fd vars.fd
virt-fw-vars -i vars.fd -o vars.fd --enroll-cert iso/secureboot/roudix-iso-sb.crt --sb

qemu-system-x86_64 -enable-kvm -m 4G -machine q35,smm=on \
  -global driver=cfi.pflash01,property=secure,value=on \
  -drive if=pflash,format=raw,unit=0,file=/usr/share/OVMF/OVMF_CODE_4M.secboot.fd,readonly=on \
  -drive if=pflash,format=raw,unit=1,file=vars.fd \
  -cdrom roudix-signed.iso
```

Expected: the GRUB menu, then the live desktop; the unsigned ISO from the same build
must be rejected by the same VM. Also try a VM *without* the certificate: it must refuse
the ISO. In the live session, `mokutil --sb-state` (or `bootctl status`) should say
Secure Boot is enabled, and `dmesg | grep -i lockdown` tells whether the kernel locked
itself down.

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

## Limits

- **Not tested on real firmware or even built here.** The config and scripts were
  checked for syntax; the signing script was tested on a mock ISO with the nixpkgs layout.
  The first real run must go through the VM test above, then at least one physical machine.
- **The initrd and the squashfs are not signed.** Secure Boot only covers GRUB and the
  kernel here, so a tampered USB stick can still run its own userspace. That is the
  usual limit of live media; install from an ISO whose SHA-256 you checked.
- **Out-of-tree kernel modules** (ZFS, NVIDIA…) are not signed, and a kernel in lockdown
  refuses unsigned modules: they may be missing in the live session under Secure Boot.
  The installed system is unaffected.
- **Booting the ISO through GRUB `loopback` / `iso_path` / Ventoy** is not covered:
  GRUB's Secure Boot lockdown and Ventoy's own MOK flow apply instead.
- **UEFI only.** BIOS (syslinux) boot is unchanged and has no Secure Boot.
- **Hardware that trusts only the 2023 Microsoft keys** is unaffected: we do not use
  Microsoft's chain at all.
