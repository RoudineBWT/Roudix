#!/usr/bin/env bash
# Sign a built Roudix live ISO for UEFI Secure Boot (post-build step, run in CI).
#
#   scripts/sign-iso-secureboot.sh --key roudix-iso-sb.key --cert roudix-iso-sb.crt \
#       [--der roudix-iso-sb.cer] <in.iso> <out.iso>
#
# What it signs (with sbsign, your key):
#   * /EFI/BOOT/BOOTX64.EFI   the GRUB EFI binary, on the ISO filesystem AND inside
#                             /boot/efi.img (the FAT image that USB sticks boot from)
#   * every kernel that /EFI/BOOT/grub.cfg loads with `linux /boot/...`
# It also copies the public certificate to the root of the ESP and of the ISO, so the
# firmware's "enrol key from file" menu can find it.
#
# Why after the build: the Nix store is world readable and the ISO closure may be pushed
# to a binary cache, so the private key must never be an input of a derivation.
#
# The ISO is rewritten with `xorriso -boot_image any replay`, which keeps the BIOS
# (isolinux) and UEFI (El Torito + GPT) boot records, and moves the GPT "EFI" partition
# to the new /boot/efi.img extent. The result is checked at the end.
set -euo pipefail

key="" cert="" der=""
while [ $# -gt 0 ]; do
  case "$1" in
    --key)  key="$2";  shift 2 ;;
    --cert) cert="$2"; shift 2 ;;
    --der)  der="$2";  shift 2 ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    --) shift; break ;;
    -*) echo "unknown option: $1" >&2; exit 2 ;;
    *) break ;;
  esac
done
if [ $# -ne 2 ] || [ -z "$key" ] || [ -z "$cert" ]; then sed -n '2,6p' "$0" >&2; exit 2; fi
in="$1" out="$2"

for t in xorriso sbsign sbverify mcopy mdir sfdisk dd openssl; do
  command -v "$t" >/dev/null || { echo "missing tool: $t (apt: xorriso mtools sbsigntool fdisk openssl)" >&2; exit 1; }
done
[ -f "$in" ]   || { echo "no such ISO: $in" >&2; exit 1; }
[ -f "$key" ]  || { echo "no such key: $key" >&2; exit 1; }
[ -f "$cert" ] || { echo "no such cert: $cert" >&2; exit 1; }
[ ! -e "$out" ] || { echo "refusing to overwrite $out" >&2; exit 1; }
if [ -z "$der" ]; then
  der="$(mktemp)"; trap_der=1
  openssl x509 -in "$cert" -outform DER -out "$der"
fi

work="$(mktemp -d "${TMPDIR:-/tmp}/roudix-sign.XXXXXX")"
cleanup() { rm -rf "$work"; [ -z "${trap_der:-}" ] || rm -f "$der"; }
trap cleanup EXIT

log() { printf '==> %s\n' "$*"; }
# xe: extraction. A missing path only makes xorriso complain; callers check the file.
xe() { xorriso -report_about SORRY "$@" >"$work/xorriso.log" 2>&1 || true; }
# xw: rewrite. Any failure is fatal, with xorriso's own output.
xw() { xorriso -abort_on FAILURE "$@" >"$work/xorriso.log" 2>&1 || { cat "$work/xorriso.log" >&2; exit 1; }; }

# ── 1. what is on the ISO ────────────────────────────────────────────────────
log "reading $in"
xe -osirrox on -indev "$in" \
  -extract /EFI/BOOT/BOOTX64.EFI "$work/BOOTX64.EFI" \
  -extract /EFI/BOOT/grub.cfg "$work/grub.cfg" \
  -extract /boot/efi.img "$work/efi.img"
for f in BOOTX64.EFI grub.cfg efi.img; do
  [ -s "$work/$f" ] || { echo "$f not found in the ISO (is it a Roudix/nixpkgs UEFI ISO?)" >&2; exit 1; }
done
chmod u+w "$work"/*

mapfile -t kernels < <(sed -nE 's/^[[:space:]]*linux[[:space:]]+(\/boot\/[^[:space:]]+).*/\1/p' "$work/grub.cfg" | sort -u)
[ "${#kernels[@]}" -gt 0 ] || { echo "no 'linux /boot/...' line in grub.cfg" >&2; exit 1; }
log "kernels to sign: ${kernels[*]}"

# ── 2. sign ─────────────────────────────────────────────────────────────────
sign() { sbsign --key "$key" --cert "$cert" --output "$2" "$1" >/dev/null; }

sign "$work/BOOTX64.EFI" "$work/BOOTX64.signed"
args=(-map "$work/BOOTX64.signed" /EFI/BOOT/BOOTX64.EFI)

i=0
for k in "${kernels[@]}"; do
  xe -osirrox on -indev "$in" -extract "$k" "$work/k$i"
  [ -s "$work/k$i" ] || { echo "kernel $k not found in the ISO" >&2; exit 1; }
  chmod u+w "$work/k$i"
  sign "$work/k$i" "$work/k$i.signed"
  args+=(-map "$work/k$i.signed" "$k")
  i=$((i + 1))
done

# ── 3. FAT image: signed loader + public certificate ────────────────────────
mcopy -o -i "$work/efi.img" "$work/BOOTX64.signed" ::/EFI/BOOT/BOOTX64.EFI
mcopy -o -i "$work/efi.img" "$der" ::/ROUDIX-SECURE-BOOT.cer \
  || { echo "efi.img has no room for the certificate" >&2; exit 1; }
args+=(-map "$work/efi.img" /boot/efi.img -map "$der" /ROUDIX-SECURE-BOOT.cer)

# ── 4. rewrite the ISO ──────────────────────────────────────────────────────
log "writing $out"
xw -indev "$in" -outdev "$out" -boot_image any replay "${args[@]}" -commit
[ -s "$out" ] || { echo "xorriso produced nothing" >&2; exit 1; }

# ── 5. verify the result, from the three places firmware can read it ────────
log "verifying"
fail=0
check() { # <label> <file>
  if sbverify --cert "$cert" "$2" >/dev/null 2>&1; then echo "  ok   $1"; else echo "  FAIL $1" >&2; fail=1; fi
}
v="$work/verify"; mkdir -p "$v"
xe -osirrox on -indev "$out" -extract /EFI/BOOT/BOOTX64.EFI "$v/iso-grub"
check "iso9660  /EFI/BOOT/BOOTX64.EFI" "$v/iso-grub"
i=0
for k in "${kernels[@]}"; do
  xe -osirrox on -indev "$out" -extract "$k" "$v/kern$i"
  check "iso9660  $k" "$v/kern$i"
  i=$((i + 1))
done
# USB boot goes through the GPT ESP partition, which must point at the new efi.img.
read -r start size < <(sfdisk -d "$out" | sed -nE 's/.*start= *([0-9]+), *size= *([0-9]+), *type=(ef|C12A7328-F81F-11D2-BA4B-00A0C93EC93B).*/\1 \2/p' | head -1)
if [ -n "${start:-}" ]; then
  dd if="$out" of="$v/esp.img" bs=512 skip="$start" count="$size" status=none
  mcopy -i "$v/esp.img" ::/EFI/BOOT/BOOTX64.EFI "$v/esp-grub"
  check "GPT ESP  /EFI/BOOT/BOOTX64.EFI" "$v/esp-grub"
else
  echo "  FAIL no EFI system partition in the GPT/MBR of $out" >&2; fail=1
fi
[ "$fail" -eq 0 ] || { rm -f "$out"; echo "verification failed, $out removed" >&2; exit 1; }

log "signed ISO: $out"
echo "  signer: $(openssl x509 -in "$cert" -noout -subject)"
echo "  sha256: $(sha256sum "$out" | cut -d' ' -f1)"
