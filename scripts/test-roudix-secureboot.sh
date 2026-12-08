#!/usr/bin/env bash
# Offline test of modules/system/boot/roudix-secureboot.sh against fake EFI
# variables, sbctl state and commands. Run: bash scripts/test-roudix-secureboot.sh
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# What writeShellApplication wraps around the script.
{ printf '#!/usr/bin/env bash\nset -o errexit\nset -o nounset\nset -o pipefail\n'
  cat "$here/modules/system/boot/roudix-secureboot.sh"; } > "$work/roudix-secureboot"
chmod +x "$work/roudix-secureboot"

GLOBAL=8be4df61-93ca-11d2-aa0d-00e098032b8c
DBGUID=d719b2cb-3d3a-4596-a3bc-dad00e67656f
OWNER=47a6f4e9-a6f0-4645-aaf6-5cf10e030a51

mkdir -p "$work/bin"
cat > "$work/bin/sbctl" <<'FAKE'
#!/usr/bin/env bash
case "$1" in
  verify)
    case "${FAKE_LIMINE:-absent}" in
      signed)   echo "✓ /boot/EFI/limine/BOOTX64.EFI is signed" ;;
      unsigned) echo "✗ /boot/EFI/limine/BOOTX64.EFI is not signed" ;;
    esac
    case "${FAKE_SDBOOT:-absent}" in
      signed)   echo "✓ /boot/EFI/systemd/systemd-bootx64.efi is signed"
                echo "✓ /boot/EFI/BOOT/BOOTX64.EFI is signed"
                echo "✓ /boot/EFI/Linux/nixos-generation-3-abc.efi is signed"
                echo "✗ /boot/EFI/nixos/kernel-6.12-abc.efi is not signed" ;;
      nouki)    echo "✓ /boot/EFI/systemd/systemd-bootx64.efi is signed"
                echo "✗ /boot/EFI/nixos/kernel-6.12-abc.efi is not signed" ;;
      unsigned) echo "✗ /boot/EFI/systemd/systemd-bootx64.efi is not signed" ;;
    esac
    echo "✗ /boot/EFI/Microsoft/Boot/bootmgfw.efi is not signed"
    exit 1 ;;   # the real one exits non-zero when anything is unsigned
  create-keys)
    mkdir -p "$ROUDIX_SB_SBCTL_DIR/keys/PK" "$ROUDIX_SB_SBCTL_DIR/keys/db"
    touch "$ROUDIX_SB_SBCTL_DIR/keys/PK/PK.pem" "$ROUDIX_SB_SBCTL_DIR/keys/db/db.pem"
    echo "47a6f4e9-a6f0-4645-aaf6-5cf10e030a51" > "$ROUDIX_SB_SBCTL_DIR/GUID" ;;
  *) echo "$*" >> "$FAKE_LOG" ;;
esac
FAKE
cat > "$work/bin/efibootmgr" <<'FAKE'
#!/usr/bin/env bash
echo "BootCurrent: 0000"
echo "Boot0000* Limine"
[ "${FAKE_WINDOWS:-0}" = 1 ] && echo "Boot0001* Windows Boot Manager"
[ "${FAKE_EAC:-0}" = 1 ] && echo "Boot0002* NixOS EAC"
true
FAKE
cat > "$work/bin/systemctl" <<'FAKE'
#!/usr/bin/env bash
echo "systemctl $*" >> "$FAKE_LOG"
FAKE
chmod +x "$work/bin/"*

# A fake eacnix-check, only put on PATH when FAKE_CHECK is set (pass|fail|unknown).
mkdir -p "$work/bin2"
cat > "$work/bin2/eacnix-check" <<'FAKE'
#!/usr/bin/env bash
echo "v pass    TPM 2.0                                   TPM version 2"
case "$FAKE_CHECK" in
  pass) echo "v pass    Only well-known MOKs                      verified: fedoraca, ublue kernel" ;;
  fail) echo "x fail    Only well-known MOKs                      not well-known: Ventoy Secure Boot Root CA. Export them with 'mokutil --export'" ;;
  unknown) echo "? unknown Only well-known MOKs                      no MokListRT: shim isn't in this boot's chain" ;;
esac
FAKE
chmod +x "$work/bin2/eacnix-check"

fails=0
n=0

# world <uefi> <tpm> <keys> <setup|-> <enrolled> <sb|-> <limine> [windows] [eac]
world() {
  rm -rf "$work/w"; mkdir -p "$work/w/efivars" "$work/w/tpm0" "$work/w/sbctl" "$work/w/mok"
  if [ "${FAKE_MOK:-0}" = 1 ]; then : > "$work/w/mok/MokListRT"; fi
  [ "$1" = 1 ] && mkdir -p "$work/w/efi"
  [ "$2" = 2 ] && echo 2 > "$work/w/tpm0/tpm_version_major"
  if [ "$3" = 1 ]; then
    mkdir -p "$work/w/sbctl/keys/PK" "$work/w/sbctl/keys/db"
    touch "$work/w/sbctl/keys/PK/PK.pem" "$work/w/sbctl/keys/db/db.pem"
    echo "$OWNER" > "$work/w/sbctl/GUID"
  fi
  if [ "$4" != "-" ]; then { printf '\x07\x00\x00\x00'; printf '%b' "\\x0$4"; } > "$work/w/efivars/SetupMode-$GLOBAL"; fi
  if [ "$6" != "-" ]; then { printf '\x07\x00\x00\x00'; printf '%b' "\\x0$6"; } > "$work/w/efivars/SecureBoot-$GLOBAL"; fi
  if [ "$5" = 1 ]; then
    { printf '\x07\x00\x00\x00junkjunk'
      printf '\xe9\xf4\xa6\x47\xf0\xa6\x45\x46\xaa\xf6\x5c\xf1\x0e\x03\x0a\x51'
      printf 'morejunk'; } > "$work/w/efivars/db-$DBGUID"
  else
    { printf '\x07\x00\x00\x00'; printf 'someone else owns this certificate'; } > "$work/w/efivars/db-$DBGUID"
  fi
  export FAKE_LIMINE="$7" FAKE_WINDOWS="${8:-0}" FAKE_EAC="${9:-0}" FAKE_LOG="$work/log"
  : > "$work/log"
}

run() {
  local extra=""
  if [ -n "${FAKE_CHECK:-}" ]; then extra="$work/bin2:"; fi
  PATH="$extra$work/bin:$PATH" ROUDIX_SB_NO_SUDO=1 \
    ROUDIX_SB_EFIVARS="$work/w/efivars" ROUDIX_SB_EFI_DIR="$work/w/efi" \
    ROUDIX_SB_SBCTL_DIR="$work/w/sbctl" ROUDIX_SB_TPM_DIR="$work/w" \
    ROUDIX_SB_MOK_DIR="$work/w/mok" \
    "$work/roudix-secureboot" "$@" 2>&1
}

expect() {  # expect "<name>" "<substring>" <output>
  n=$((n + 1))
  if grep -qF -- "$2" <<<"$3"; then echo "ok $n - $1"
  else echo "not ok $n - $1 (missing: $2)"; printf '%s\n' "${3//$'\n'/$'\n    | '}" | sed '1s/^/    | /'; fails=$((fails + 1)); fi
}
refute() {
  n=$((n + 1))
  if grep -qF -- "$2" <<<"$3"; then echo "not ok $n - $1 (unexpected: $2)"; printf '%s\n' "${3//$'\n'/$'\n    | '}" | sed '1s/^/    | /'; fails=$((fails + 1))
  else echo "ok $n - $1"; fi
}

world 0 - 0 - 0 - absent;  out="$(run status)"
expect "legacy BIOS is reported" "legacy BIOS" "$out"

world 1 - 0 - 0 - absent;  out="$(run status)"
expect "no keys: create them" "roudix-secureboot create-keys" "$out"
expect "no TPM is only a warning" "TPM 2.0 not found" "$out"

world 1 2 1 0 0 0 absent;  out="$(run status)"
expect "TPM 2.0 detected" "TPM: 2.0" "$out"
expect "user mode, keys not enrolled: Setup Mode instructions" "Put the firmware in Setup Mode" "$out"

world 1 2 1 0 0 0 absent 1;  out="$(run status)"
expect "Windows present: BitLocker warning" "BitLocker" "$out"

world 1 2 1 1 0 0 absent;  out="$(run status)"
expect "Setup Mode: enroll" "roudix-secureboot enroll" "$out"

world 1 2 1 0 1 0 unsigned;  out="$(run status)"
expect "own keys detected in db" "Your keys: enrolled" "$out"
expect "enrolled but Limine unsigned: enable the option" "roudix.boot.secureBoot.enable = true" "$out"

world 1 2 1 0 0 0 absent;  out="$(run status)"
expect "foreign db: keys not enrolled" "Your keys: not enrolled" "$out"

world 1 2 1 0 1 0 signed;  out="$(run status)"
expect "signed, Secure Boot off: turn it on" "turn Secure Boot on" "$out"

world 1 2 1 0 1 1 signed;  out="$(run status)"
expect "all done" "Secure Boot is on and Limine is signed" "$out"
expect "EAC optional hint" "roudix.boot.eac.enable" "$out"

world 1 2 1 0 1 1 signed 0 1;  out="$(run status)"
expect "EAC entry present: how to use it" "sudo eac-reboot" "$out"

# systemd-boot (lanzaboote)
world 1 2 1 0 1 1 absent;  out="$(FAKE_SDBOOT=signed ROUDIX_BOOTLOADER=systemd-boot run status)"
expect "systemd-boot: bootloader and kernel images signed" "systemd-boot and kernel images: signed" "$out"
expect "systemd-boot: all done" "Secure Boot is on and systemd-boot is signed" "$out"
refute "systemd-boot: no EAC hint" "roudix.boot.eac.enable" "$out"
refute "systemd-boot: not reported as Limine" "Limine" "$out"

world 1 2 1 0 1 0 absent;  out="$(FAKE_SDBOOT=unsigned ROUDIX_BOOTLOADER=systemd-boot run status)"
expect "systemd-boot unsigned: reported" "systemd-boot: not signed" "$out"
expect "systemd-boot unsigned: enable the option" "roudix.boot.secureBoot.enable = true" "$out"

world 1 2 1 0 1 0 absent;  out="$(FAKE_SDBOOT=nouki ROUDIX_BOOTLOADER=systemd-boot run status)"
expect "systemd-boot without signed kernel image: reported" "no signed kernel image" "$out"

world 1 2 1 0 1 1 absent;  out="$(FAKE_SDBOOT=signed run status)"
expect "systemd-boot detected from sbctl when run standalone" "systemd-boot and kernel images: signed" "$out"

# MOKs (Limine only: the EAC entry is the one booted through shim)
world 1 2 1 0 1 1 signed;  out="$(run status)"
expect "no shim in this boot: MOKs unreadable" "readable only when booted through shim" "$out"

FAKE_MOK=1 world 1 2 1 0 1 1 signed;  out="$(run status)"
expect "shim boot without eacnix-check: says so" "eacnix-check isn't installed" "$out"

FAKE_MOK=1 world 1 2 1 0 1 1 signed;  out="$(FAKE_CHECK=pass run status)"
expect "all MOKs well-known" "MOKs: all well-known" "$out"
refute "no MOK warning when fine" "aren't well-known" "$out"

FAKE_MOK=1 world 1 2 1 0 1 1 signed;  out="$(FAKE_CHECK=fail run status)"
expect "unknown MOK is named" "Ventoy Secure Boot Root CA" "$out"
expect "unknown MOK explains the consequence" "EAC would refuse this boot" "$out"
expect "unknown MOK points at the doc" "Third-party keys" "$out"

FAKE_MOK=1 world 1 2 1 0 1 1 signed;  out="$(FAKE_CHECK=unknown run status)"
expect "unclear MOK result is a warning" "could not be checked" "$out"

FAKE_MOK=1 world 1 2 1 0 1 1 absent;  out="$(FAKE_SDBOOT=signed FAKE_CHECK=fail ROUDIX_BOOTLOADER=systemd-boot run status)"
refute "systemd-boot: MOKs are not part of its flow" "MOKs:" "$out"

# enroll
world 1 2 1 0 0 0 absent
if out="$(run -y enroll)"; then n=$((n+1)); echo "not ok $n - enroll must refuse outside Setup Mode"; fails=$((fails+1))
else expect "enroll refuses outside Setup Mode" "not in Setup Mode" "$out"; fi

world 1 2 0 1 0 0 absent
if out="$(run -y enroll)"; then n=$((n+1)); echo "not ok $n - enroll needs keys"; fails=$((fails+1))
else expect "enroll needs keys first" "create-keys" "$out"; fi

world 1 2 1 1 0 0 absent
out="$(run -y enroll)"
expect "enroll in Setup Mode succeeds" "Keys enrolled" "$out"
expect "enroll runs sbctl enroll-keys -m -f" "enroll-keys -m -f" "$(cat "$work/log")"

world 1 2 1 1 0 0 absent 1
out="$(run -y enroll)"
expect "enroll warns about BitLocker" "BitLocker" "$out"

# openSUSE EAC vendor: its CA goes into the firmware db next to your keys
# (sbctl keys/custom/db, enroll --custom). `world` leaves db as someone else's.
ca_cert() { mkdir -p "$work/w/sbctl/keys/custom/db"; printf 'FAKE-OPENSUSE-CA-DER' > "$work/w/sbctl/keys/custom/db/opensuse-secureboot-ca.der"; }
ca_in_db() { printf 'FAKE-OPENSUSE-CA-DER' >> "$work/w/efivars/db-$DBGUID"; }

world 1 2 1 1 0 0 absent
ca_cert
out="$(run -y enroll)"
expect "enroll lists the extra db certificate" "opensuse-secureboot-ca.der" "$out"
expect "enroll adds --custom when certificates are there" "enroll-keys -m -f --custom" "$(cat "$work/log")"

world 1 2 1 1 0 0 absent
if out="$(ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=opensuse run -y enroll)"; then n=$((n+1)); echo "not ok $n - opensuse enroll needs the CA in place"; fails=$((fails+1))
else expect "opensuse enroll without the CA: rebuild first" "Rebuild first" "$out"; fi
refute "…and enrolled nothing" "enroll-keys" "$(cat "$work/log")"

world 1 2 1 1 0 0 absent
out="$(ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=fedora run -y enroll)"
refute "other vendors: plain enroll, no --custom" "--custom" "$(cat "$work/log")"

# status with the openSUSE vendor (Limine, Secure Boot on, Limine signed)
world 1 2 1 0 1 1 signed 0 1
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=opensuse run status)"
expect "opensuse status: CA not placed yet" "not in $work/w/sbctl/keys/custom/db yet" "$out"
refute "opensuse status: no MOK check without a shim" "MOKs:" "$out"

world 1 2 1 0 1 1 signed 0 1; ca_cert
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=opensuse run status)"
expect "opensuse status: CA missing from the firmware db" "not in the firmware db" "$out"
expect "opensuse status: tells how to add it" "roudix-secureboot enroll" "$out"

world 1 2 1 0 1 1 signed 0 1; ca_cert; ca_in_db
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=opensuse run status)"
expect "opensuse status: CA enrolled" "openSUSE CA: enrolled in the firmware db" "$out"
refute "opensuse status: nothing to fix" "can't start until" "$out"

# CachyOS EAC vendor: same flow with its own CA file (cachyos-eac-ca.der)
cachyos_cert() { mkdir -p "$work/w/sbctl/keys/custom/db"; printf 'FAKE-CACHYOS-CA-DER' > "$work/w/sbctl/keys/custom/db/cachyos-eac-ca.der"; }
cachyos_in_db() { printf 'FAKE-CACHYOS-CA-DER' >> "$work/w/efivars/db-$DBGUID"; }

world 1 2 1 1 0 0 absent
if out="$(ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=cachyos run -y enroll)"; then n=$((n+1)); echo "not ok $n - cachyos enroll needs the CA in place"; fails=$((fails+1))
else expect "cachyos enroll without the CA: rebuild first" "Rebuild first" "$out"; expect "cachyos enroll names its CA" "CachyOS EAC's CA" "$out"; fi

world 1 2 1 0 1 1 signed 0 1
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=cachyos run status)"
expect "cachyos status: CA not placed yet" "CachyOS EAC CA: not in $work/w/sbctl/keys/custom/db yet" "$out"
refute "cachyos status: no MOK check without a shim" "MOKs:" "$out"

world 1 2 1 0 1 1 signed 0 1; cachyos_cert; cachyos_in_db
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=cachyos run status)"
expect "cachyos status: CA enrolled" "CachyOS EAC CA: enrolled in the firmware db" "$out"

# EAC service (Epic's binary in /usr/local/bin, installed by their setup)
world 1 2 1 0 1 1 signed 0 1
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_EAC_ENABLED=true ROUDIX_SB_EAC_BIN="$work/none" run status)"
expect "EAC service: not installed yet is explained" "EAC service: not installed yet" "$out"
: > "$work/eac_bin"; chmod +x "$work/eac_bin"
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_EAC_ENABLED=true ROUDIX_SB_EAC_BIN="$work/eac_bin" run status)"
expect "EAC service: installed is reported" "EAC service: installed" "$out"
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_SB_EAC_BIN="$work/eac_bin" run status)"
refute "EAC off: no service line" "EAC service" "$out"

# create-keys
world 1 2 0 - 0 - absent
out="$(run create-keys)"
expect "create-keys runs" "Keys created" "$out"
out="$(run create-keys)"
expect "create-keys is idempotent" "already exist" "$out"

# verify
world 1 2 1 0 1 0 signed
out="$(run verify)"
expect "verify: signed" "Limine is signed" "$out"
if world 1 2 1 0 1 0 unsigned && out="$(run verify)"; then n=$((n+1)); echo "not ok $n - verify must fail on unsigned Limine"; fails=$((fails+1))
else expect "verify: unsigned fails" "Limine is not signed" "$out"; fi

# verify, systemd-boot
world 1 2 1 0 1 0 absent
out="$(FAKE_SDBOOT=signed ROUDIX_BOOTLOADER=systemd-boot run verify)"
expect "verify systemd-boot: bootloader signed" "systemd-boot is signed" "$out"
expect "verify systemd-boot: kernel images signed" "Kernel images (EFI/Linux) are signed" "$out"
if out="$(FAKE_SDBOOT=unsigned ROUDIX_BOOTLOADER=systemd-boot run verify)"; then n=$((n+1)); echo "not ok $n - verify must fail on unsigned systemd-boot"; fails=$((fails+1))
else expect "verify systemd-boot: unsigned fails" "systemd-boot is not signed" "$out"; fi
if out="$(FAKE_SDBOOT=nouki ROUDIX_BOOTLOADER=systemd-boot run verify)"; then n=$((n+1)); echo "not ok $n - verify must fail without signed kernel images"; fails=$((fails+1))
else expect "verify systemd-boot: no kernel image fails" "No signed kernel image" "$out"; fi

# firmware (confirmed with -y)
world 1 2 1 0 1 0 signed
run -y firmware >/dev/null
expect "firmware reboots into setup" "systemctl reboot --firmware-setup" "$(cat "$work/log")"

# steps: the machine-readable view roudix-welcome's EAC page reads
state_of() { awk -F'\t' -v id="$1" '$1 == id { print $2 }' <<<"$2"; }
expect_state() {  # expect_state <step> <state> <output>
  n=$((n + 1))
  local got; got="$(state_of "$1" "$3")"
  if [ "$got" = "$2" ]; then echo "ok $n - steps: $1 is $2"
  else echo "not ok $n - steps: $1 is '$got', expected $2"; printf '%s\n' "${3//$'\n'/$'\n    | '}" | sed '1s/^/    | /'; fails=$((fails + 1)); fi
}

world 0 - 0 - 0 - absent; out="$(run steps)"
expect_state uefi blocked "$out"
expect "steps: legacy BIOS stops at the first step" $'next\tuefi' "$out"

world 1 - 0 - 0 - absent; out="$(run steps)"
expect_state tpm blocked "$out"
expect "steps: no TPM stops there" $'next\ttpm' "$out"

world 1 2 0 - 0 - absent; out="$(ROUDIX_BOOTLOADER=systemd-boot run steps)"
expect_state bootloader blocked "$out"

world 1 2 0 - 0 - absent; out="$(ROUDIX_BOOTLOADER=limine run steps)"
expect_state keys todo "$out"
expect "steps: keys come first" $'next\tkeys' "$out"

world 1 2 1 0 0 0 absent; out="$(ROUDIX_BOOTLOADER=limine ROUDIX_EAC_ENABLED=false run steps)"
expect_state keys ok "$out"
expect_state eac_config todo "$out"
expect "steps: then the EAC option" $'next\teac_config' "$out"

world 1 2 1 0 0 0 absent; out="$(ROUDIX_BOOTLOADER=limine ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=opensuse run steps)"
expect_state eac_config todo "$out"
expect "steps: option on but CA not staged: rebuild" "isn't next to the keys" "$out"

world 1 2 1 0 0 0 absent 1; ca_cert
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=opensuse run steps)"
expect_state eac_config ok "$out"
expect_state windows info "$out"
expect_state enroll manual "$out"
expect "steps: user mode: firmware Setup Mode is next" $'next\tenroll' "$out"

world 1 2 1 1 0 0 absent 0; ca_cert
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=opensuse run steps)"
expect_state enroll todo "$out"
refute "steps: no Windows, no BitLocker line" $'windows\t' "$out"

world 1 2 1 0 1 0 unsigned; ca_cert; ca_in_db
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_SB_ENABLED=false ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=opensuse run steps)"
expect_state enroll ok "$out"
expect_state sign todo "$out"
expect "steps: signing comes after enrolling" $'next\tsign' "$out"

world 1 2 1 0 1 0 signed; ca_cert; ca_in_db
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_SB_ENABLED=true ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=opensuse run steps)"
expect_state sign ok "$out"
expect_state secureboot manual "$out"
expect "steps: Secure Boot in the firmware is next" $'next\tsecureboot' "$out"

world 1 2 1 0 1 1 signed 0 0; ca_cert; ca_in_db
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_SB_ENABLED=true ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=opensuse run steps)"
expect_state entry todo "$out"
expect "steps: no firmware entry yet: rebuild" $'next\tentry' "$out"

world 1 2 1 0 1 1 signed 0 1; ca_cert; ca_in_db
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_SB_ENABLED=true ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=opensuse ROUDIX_SB_EAC_BIN="$work/none" run steps)"
expect_state entry ok "$out"
expect_state service info "$out"
expect "steps: everything done, the service is only informational" $'next\tready' "$out"

# a CA of the configured vendor that is missing from the db while the own keys are in
world 1 2 1 0 1 1 signed 0 1; ca_cert
out="$(ROUDIX_BOOTLOADER=limine ROUDIX_SB_ENABLED=true ROUDIX_EAC_ENABLED=true ROUDIX_EAC_VENDOR=opensuse run steps)"
expect_state enroll manual "$out"
expect "steps: own keys in, CA missing: Setup Mode again" "CA isn't" "$out"

# help and unknown command
out="$("$work/roudix-secureboot" help)"
expect "help works without root" "Usage: roudix-secureboot" "$out"
if out="$(run bogus)"; then n=$((n+1)); echo "not ok $n - unknown command must fail"; fails=$((fails+1))
else expect "unknown command prints usage" "Usage:" "$out"; fi

echo
if [ "$fails" -eq 0 ]; then echo "all $n checks passed"; else echo "$fails of $n checks FAILED"; exit 1; fi
