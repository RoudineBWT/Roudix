#!/usr/bin/env bash
# Make a built Roudix live ISO bootable with UEFI Secure Boot ON (post-build step, run in CI).
#
#   scripts/sign-iso-secureboot.sh --key roudix-iso-sb.key --cert roudix-iso-sb.crt \
#       (--systemd-boot systemd-bootx64.efi | --limine-efi BOOTX64.EFI --limine-cli limine) \
#       [--der roudix-iso-sb.cer] <in.iso> <out.iso>
#
#   scripts/sign-iso-secureboot.sh --no-sign --limine-efi BOOTX64.EFI --limine-cli limine \
#       <in.iso> <out.iso>          # Limine instead of GRUB, nothing signed (Secure Boot off)
#
# Why not GRUB: under Secure Boot, GRUB 2.12+ only opens a kernel when a verifier approves
# it, and without shim the only one (shim_lock) is not there. `--disable-shim-lock` removes
# it and then NOTHING approves the kernel ("verification requested but nobody cares", with
# `linux` as well as with `chainloader`). So the GRUB EFI image of the ISO is replaced by:
#
#   --systemd-boot   systemd-boot, signed. It starts the kernel through the firmware
#                    (LoadImage), so the firmware checks the kernel signature (db): the
#                    kernels are signed too. The initrd is NOT checked. Text menu.
#   --limine-efi / --limine-cli   Limine, signed, with its configuration "enrolled"
#                    (`limine enroll-config`: the BLAKE2B of limine.conf is written into the
#                    signed EFI binary). Limine then panics if the config changed and loads
#                    the kernel AND the initrd only if their BLAKE2B hash, written in the
#                    config, matches: the initrd is checked too. Graphical menu with the
#                    ISO's wallpaper. The kernels are not re-signed (Limine checks hashes).
#                    Limine reads limine.conf, the kernels and the initrds from the ISO9660
#                    filesystem, so efi.img only holds Limine itself (the ISO does not grow).
#   --no-sign        (Limine only) the same swap with no key, no signature and no enrolled
#                    config: for the standard ISO, which boots with Secure Boot off.
#
# What this does, in both cases:
#   * reads the menu entries of /EFI/BOOT/grub.cfg (nixpkgs' own, so the languages, the
#     kernel parameters and the initrd stay what the Nix build decided);
#   * builds a NEW FAT /boot/efi.img with the (signed) loader and the public certificate; with
#     systemd-boot it also holds the signed kernels, the initrds and the entries (it can only
#     read its own FAT volume);
#   * puts the loader configuration on the ISO filesystem too (with systemd-boot, for firmware
#     that boots the ISO9660 view instead of the El Torito image);
#   * rewrites the ISO with `xorriso -boot_image any replay`, which keeps the BIOS (isolinux)
#     and UEFI (El Torito + GPT) boot records, and moves the GPT "EFI" partition to the new
#     /boot/efi.img extent. The result is checked at the end.
# BIOS boot (syslinux) is untouched and has no Secure Boot.
#
# Why after the build: the Nix store is world readable and the ISO closure may be pushed
# to a binary cache, so the private key must never be an input of a derivation.
#
# Never checked by the firmware nor by the loader: the squashfs (the live system itself).
set -euo pipefail

key="" cert="" der="" sdboot="" limine_efi="" limine_cli="" signing=1
while [ $# -gt 0 ]; do
  case "$1" in
    --key)          key="$2";        shift 2 ;;
    --cert)         cert="$2";       shift 2 ;;
    --der)          der="$2";        shift 2 ;;
    --systemd-boot) sdboot="$2";     shift 2 ;;
    --limine-efi)   limine_efi="$2"; shift 2 ;;
    --limine-cli)   limine_cli="$2"; shift 2 ;;
    --no-sign)      signing=0;       shift ;;
    -h|--help) sed -n '2,50p' "$0"; exit 0 ;;
    --) shift; break ;;
    -*) echo "unknown option: $1" >&2; exit 2 ;;
    *) break ;;
  esac
done
if [ -n "$sdboot" ] && [ -z "$limine_efi$limine_cli" ]; then mode=systemd-boot
elif [ -z "$sdboot" ] && [ -n "$limine_efi" ] && [ -n "$limine_cli" ]; then mode=limine
else echo "give either --systemd-boot FILE, or --limine-efi FILE together with --limine-cli FILE" >&2; exit 2; fi
if [ "$signing" -eq 0 ]; then
  [ "$mode" = limine ] || { echo "--no-sign only makes sense with Limine" >&2; exit 2; }
  [ -z "$key$cert$der" ] || { echo "--no-sign takes no --key/--cert/--der" >&2; exit 2; }
elif [ -z "$key" ] || [ -z "$cert" ]; then sed -n '2,6p' "$0" >&2; exit 2; fi
if [ $# -ne 2 ]; then sed -n '2,6p' "$0" >&2; exit 2; fi
in="$1" out="$2"

for t in xorriso mcopy mmd mdir mkfs.vfat sfdisk dd openssl awk b2sum cmp; do
  command -v "$t" >/dev/null || { echo "missing tool: $t (apt: xorriso mtools dosfstools sbsigntool fdisk openssl coreutils diffutils)" >&2; exit 1; }
done
[ -f "$in" ]   || { echo "no such ISO: $in" >&2; exit 1; }
if [ "$signing" -eq 1 ]; then
  command -v sbsign >/dev/null && command -v sbverify >/dev/null || { echo "missing tool: sbsign/sbverify (apt: sbsigntool)" >&2; exit 1; }
  [ -f "$key" ]  || { echo "no such key: $key" >&2; exit 1; }
  [ -f "$cert" ] || { echo "no such cert: $cert" >&2; exit 1; }
fi
for f in "$sdboot" "$limine_efi" "$limine_cli"; do
  [ -z "$f" ] || [ -f "$f" ] || { echo "no such file: $f" >&2; exit 1; }
done
[ ! -e "$out" ] || { echo "refusing to overwrite $out" >&2; exit 1; }
if [ "$signing" -eq 1 ] && [ -z "$der" ]; then
  der="$(mktemp)"; trap_der=1
  openssl x509 -in "$cert" -outform DER -out "$der"
fi

export MTOOLS_SKIP_CHECK=1
work="$(mktemp -d "${TMPDIR:-/tmp}/roudix-sign.XXXXXX")"
cleanup() { rm -rf "$work"; [ -z "${trap_der:-}" ] || rm -f "$der"; }
trap cleanup EXIT

log() { printf '==> %s\n' "$*"; }
# xe: extraction. A missing path only makes xorriso complain; callers check the file.
xe() { xorriso -report_about SORRY "$@" >"$work/xorriso.log" 2>&1 || true; }
# xw: rewrite. Any failure is fatal, with xorriso's own output.
xw() { xorriso -abort_on FAILURE "$@" >"$work/xorriso.log" 2>&1 || { cat "$work/xorriso.log" >&2; exit 1; }; }
sign() { if [ "$signing" -eq 1 ]; then sbsign --key "$key" --cert "$cert" --output "$2" "$1" >/dev/null; else cp "$1" "$2"; fi; }
b2() { b2sum "$1" | cut -d' ' -f1; }

# ── 1. the menu of the ISO ───────────────────────────────────────────────────
log "reading $in (loader: $mode)"
xe -osirrox on -indev "$in" -extract /EFI/BOOT/grub.cfg "$work/grub.cfg" \
  -extract /EFI/BOOT/grub-theme/background.png "$work/wallpaper.png"
[ -s "$work/grub.cfg" ] || { echo "/EFI/BOOT/grub.cfg not found in the ISO (is it a Roudix/nixpkgs UEFI ISO?)" >&2; exit 1; }
chmod u+w "$work/grub.cfg"

# One line per bootable top-level entry: title <TAB> kernel <TAB> initrd <TAB> parameters.
# The "Options" submenu (same entries with debug parameters) is left out.
awk '
function trim(s) { sub(/^[ \t]+/, "", s); sub(/[ \t]+$/, "", s); return s }
/^[ \t]*submenu[ \t]/ { exit }
/^[ \t]*menuentry[ \t]/ {
  in_e = 1; k = ""; i = ""; p = ""; t = ""
  if (match($0, /\047[^\047]*\047/)) t = substr($0, RSTART + 1, RLENGTH - 2)
  else if (match($0, /"[^"]*"/))    t = substr($0, RSTART + 1, RLENGTH - 2)
  next
}
in_e && /^[ \t]*linux[ \t]/ {
  line = trim($0); sub(/^linux[ \t]+/, "", line)
  k = line; sub(/[ \t].*$/, "", k)
  p = line; sub(/^[^ \t]+[ \t]*/, "", p)
  gsub(/[$][{]isoboot[}]/, "", p); gsub(/[ \t]+/, " ", p); p = trim(p)
  next
}
in_e && /^[ \t]*initrd[ \t]/ { line = trim($0); sub(/^initrd[ \t]+/, "", line); i = line; sub(/[ \t].*$/, "", i); next }
in_e && /^[ \t]*}/ { if (k != "" && i != "" && t != "") printf "%s\t%s\t%s\t%s\n", t, k, i, p; in_e = 0 }
' "$work/grub.cfg" > "$work/entries.tsv"
[ -s "$work/entries.tsv" ] || { echo "no 'linux' + 'initrd' menu entry found in grub.cfg" >&2; exit 1; }
log "boot entries: $(wc -l < "$work/entries.tsv")"

# ── 2. kernels, initrds ──────────────────────────────────────────────────────
declare -A kfile ifile          # ISO path -> local file
kernels=() initrds=()
n=0
fetch() { # <iso path> <local file>
  xe -osirrox on -indev "$in" -extract "$1" "$2"
  [ -s "$2" ] || { echo "$1 not found in the ISO" >&2; exit 1; }
  chmod u+w "$2"
}
while IFS=$'\t' read -r _ k i _; do
  k="${k//\/\//\/}"; i="${i//\/\//\/}"
  if [ -z "${kfile[$k]:-}" ]; then
    fetch "$k" "$work/k$n"
    if [ "$mode" = systemd-boot ]; then   # the firmware checks the kernel signature
      sign "$work/k$n" "$work/k$n.signed"; kfile[$k]="$work/k$n.signed"
    else                                   # Limine checks the kernel hash
      kfile[$k]="$work/k$n"
    fi
    kernels+=("$k")
  fi
  if [ -z "${ifile[$i]:-}" ]; then
    fetch "$i" "$work/i$n"
    ifile[$i]="$work/i$n"; initrds+=("$i")
  fi
  n=$((n + 1))
done < "$work/entries.tsv"
log "kernels: ${kernels[*]}"

# ── 3. the loader and its configuration ──────────────────────────────────────
mkdir -p "$work/loader/entries"
lf_src=() lf_dst=()             # loader files, copied to efi.img AND to the ISO filesystem
if [ "$mode" = systemd-boot ]; then
  # BLS "type 1" entries
  cat > "$work/loader/loader.conf" <<'CONF'
timeout 10
default roudix-00*
editor no
CONF
  lf_src+=("$work/loader/loader.conf"); lf_dst+=(/loader/loader.conf)
  n=0
  while IFS=$'\t' read -r title k i p; do
    k="${k//\/\//\/}"; i="${i//\/\//\/}"
    f="$work/loader/entries/roudix-$(printf '%02d' "$n").conf"
    printf 'title %s\nsort-key roudix-%02d\nlinux %s\ninitrd %s\noptions %s\n' "$title" "$n" "$k" "$i" "$p" > "$f"
    lf_src+=("$f"); lf_dst+=("/loader/entries/$(basename "$f")")
    n=$((n + 1))
  done < "$work/entries.tsv"
  sign "$sdboot" "$work/BOOTX64.signed"
else
  # Under Secure Boot Limine panics on a file without a hash, so every path carries one.
  conf="$work/limine.conf"
  { printf 'timeout: 10\ninterface_branding: Roudix\n'
    if [ -s "$work/wallpaper.png" ]; then
      printf 'wallpaper: boot():/wallpaper.png#%s\nwallpaper_style: stretched\n' "$(b2 "$work/wallpaper.png")"
      lf_src+=("$work/wallpaper.png"); lf_dst+=(/wallpaper.png)
    fi
    while IFS=$'\t' read -r title k i p; do
      k="${k//\/\//\/}"; i="${i//\/\//\/}"
      printf '\n/%s\n    protocol: linux\n    kernel_path: boot():%s#%s\n    module_path: boot():%s#%s\n    cmdline: %s\n' \
        "$title" "$k" "$(b2 "${kfile[$k]}")" "$i" "$(b2 "${ifile[$i]}")" "$p"
    done < "$work/entries.tsv"
  } > "$conf.tmp"
  # no trailing newline: what is enrolled is the BLAKE2B of the file exactly as stored
  printf '%s' "$(cat "$conf.tmp")" > "$conf"; rm -f "$conf.tmp"
  lf_src+=("$conf"); lf_dst+=(/limine.conf)
  cp "$limine_efi" "$work/limine.EFI"; chmod u+w "$work/limine.EFI"
  if [ "$signing" -eq 1 ]; then
    "$limine_cli" enroll-config --quiet "$work/limine.EFI" "$(b2 "$conf")"   # BEFORE signing
  fi
  sign "$work/limine.EFI" "$work/BOOTX64.signed"
fi

# ── 4. FAT image: the loader (and, for systemd-boot, everything it reads) ───
# efi_files: what goes into efi.img (local file, then path in the image)
efi_src=("$work/BOOTX64.signed"); efi_dst=(/EFI/BOOT/BOOTX64.EFI)
if [ "$signing" -eq 1 ]; then efi_src+=("$der"); efi_dst+=(/ROUDIX-SECURE-BOOT.cer); fi
if [ "$mode" = systemd-boot ]; then
  # systemd-boot only reads its own FAT volume: kernels, initrds and entries go in too
  for k in "${kernels[@]}"; do efi_src+=("${kfile[$k]}"); efi_dst+=("$k"); done
  for i in "${initrds[@]}"; do efi_src+=("${ifile[$i]}");  efi_dst+=("$i"); done
  for j in "${!lf_src[@]}"; do efi_src+=("${lf_src[$j]}"); efi_dst+=("${lf_dst[$j]}"); done
fi
total=0
for f in "${efi_src[@]}"; do total=$(( total + $(stat -c%s "$f") )); done
size_mb=$(( (total * 115 / 100) / 1048576 + 4 ))
[ "$mode" = limine ] && [ "$size_mb" -lt 8 ] && size_mb=8
log "building efi.img (${size_mb} MB)"
truncate -s "${size_mb}M" "$work/efi.img"
mkfs.vfat -n EFIBOOT "$work/efi.img" >/dev/null

declare -A made=()              # directories already created in efi.img
fat_put() { # <local file> <absolute path in the image>
  local d="" part parts
  IFS=/ read -ra parts <<<"${2%/*}"
  for part in "${parts[@]}"; do
    [ -n "$part" ] || continue
    d="$d/$part"
    [ -z "${made[$d]:-}" ] || continue
    # stdin from /dev/null: some mtools versions ask what to do about a name clash
    # (on stderr, and then wait forever for an answer) instead of just failing.
    mmd -i "$work/efi.img" "::$d" </dev/null >/dev/null 2>&1 || true
    made[$d]=1
  done
  mcopy -o -i "$work/efi.img" "$1" "::$2" </dev/null || { echo "efi.img has no room for $2" >&2; exit 1; }
}
for j in "${!efi_src[@]}"; do fat_put "${efi_src[$j]}" "${efi_dst[$j]}"; done

# ── 5. rewrite the ISO ──────────────────────────────────────────────────────
args=(-map "$work/BOOTX64.signed" /EFI/BOOT/BOOTX64.EFI
      -map "$work/efi.img" /boot/efi.img)
[ "$signing" -eq 0 ] || args+=(-map "$der" /ROUDIX-SECURE-BOOT.cer)
# the loader configuration is always on the ISO filesystem: Limine reads it (and the
# kernels, which stay where they are) there; systemd-boot uses it for the ISO9660 view
for j in "${!lf_src[@]}"; do args+=(-map "${lf_src[$j]}" "${lf_dst[$j]}"); done
if [ "$mode" = systemd-boot ]; then
  for k in "${kernels[@]}"; do args+=(-map "${kfile[$k]}" "$k"); done   # the signed copies
fi

log "writing $out"
xw -indev "$in" -outdev "$out" -boot_image any replay "${args[@]}" -commit
[ -s "$out" ] || { echo "xorriso produced nothing" >&2; exit 1; }

# ── 6. verify the result, from the places firmware can read it ──────────────
log "verifying"
fail=0
ok()   { echo "  ok   $1"; }
bad()  { echo "  FAIL $1" >&2; fail=1; }
check_same() { if cmp -s "$2" "$3"; then ok "$1"; else bad "$1"; fi; }   # <label> <got> <expected>
# the loader: its signature, or (--no-sign) its content
check_loader() { # <label> <file>
  if [ "$signing" -eq 1 ]; then
    if sbverify --cert "$cert" "$2" >/dev/null 2>&1; then ok "$1"; else bad "$1"; fi
  else check_same "$1" "$2" "$work/BOOTX64.signed"; fi
}
v="$work/verify"; mkdir -p "$v"
xe -osirrox on -indev "$out" -extract /EFI/BOOT/BOOTX64.EFI "$v/iso-loader"
check_loader "iso9660  /EFI/BOOT/BOOTX64.EFI" "$v/iso-loader"
for j in "${!lf_src[@]}"; do
  xe -osirrox on -indev "$out" -extract "${lf_dst[$j]}" "$v/iso-lf$j"
  check_same "iso9660  ${lf_dst[$j]}" "$v/iso-lf$j" "${lf_src[$j]}"
done
# every kernel and initrd Limine will read must still match the hash written in limine.conf
i=0
for k in "${kernels[@]}"; do
  xe -osirrox on -indev "$out" -extract "$k" "$v/kern$i"
  check_same "iso9660  $k" "$v/kern$i" "${kfile[$k]}"
  i=$((i + 1))
done
if [ "$mode" = limine ]; then
  i=0
  for k in "${initrds[@]}"; do
    xe -osirrox on -indev "$out" -extract "$k" "$v/initrd$i"
    check_same "iso9660  $k" "$v/initrd$i" "${ifile[$k]}"
    i=$((i + 1))
  done
fi
# El Torito / USB boot go through the GPT ESP partition, which must point at the new efi.img.
read -r start size < <(sfdisk -d "$out" | sed -nE 's/.*start= *([0-9]+), *size= *([0-9]+), *type=(ef|C12A7328-F81F-11D2-BA4B-00A0C93EC93B).*/\1 \2/p' | head -1) || true
if [ -n "${start:-}" ]; then
  dd if="$out" of="$v/esp.img" bs=512 skip="$start" count="$size" status=none
  for j in "${!efi_src[@]}"; do
    mcopy -i "$v/esp.img" "::${efi_dst[$j]}" "$v/esp-f$j" </dev/null 2>/dev/null || true
    if [ "${efi_dst[$j]}" = /EFI/BOOT/BOOTX64.EFI ]; then check_loader "GPT ESP  ${efi_dst[$j]}" "$v/esp-f$j"
    else check_same "GPT ESP  ${efi_dst[$j]}" "$v/esp-f$j" "${efi_src[$j]}"; fi
  done
else
  bad "no EFI system partition in the GPT/MBR of $out"
fi
[ "$fail" -eq 0 ] || { rm -f "$out"; echo "verification failed, $out removed" >&2; exit 1; }

log "ISO written: $out ($([ "$signing" -eq 1 ] && echo "signed for Secure Boot" || echo "unsigned, loader $mode"))"
if [ "$signing" -eq 1 ]; then echo "  signer: $(openssl x509 -in "$cert" -noout -subject)"; fi
echo "  sha256: $(sha256sum "$out" | cut -d' ' -f1)"
