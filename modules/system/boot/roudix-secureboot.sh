# roudix-secureboot — guided Secure Boot setup for Roudix.
#
# Secure Boot in Roudix means the bootloader signed with your sbctl keys
# (roudix.boot.secureBoot): Limine signed by nixpkgs' Limine module, or
# systemd-boot signed by lanzaboote together with one signed unified kernel
# image per generation. Optionally (Limine only), the separate "NixOS EAC" boot entry (roudix.boot.eac;
# with vendor = "opensuse" or "cachyos" also the vendor's CA in the firmware db, enrolled next to your keys). The
# firmware part (Setup Mode, turning Secure Boot on) can't be done from the
# running system: this tool shows where you are, runs the steps that can be
# automated and tells you the next one. Docs: docs/secure-boot-eac.md.
#
# The paths below can be overridden to test the script against fake data:
#   ROUDIX_SB_EFIVARS ROUDIX_SB_EFI_DIR ROUDIX_SB_SBCTL_DIR ROUDIX_SB_TPM_DIR
#   ROUDIX_SB_MOK_DIR
# and ROUDIX_SB_NO_SUDO=1 skips the sudo re-exec.

shopt -s nullglob

efivars="${ROUDIX_SB_EFIVARS:-/sys/firmware/efi/efivars}"
efi_dir="${ROUDIX_SB_EFI_DIR:-/sys/firmware/efi}"
sbctl_dir="${ROUDIX_SB_SBCTL_DIR:-/var/lib/sbctl}"
tpm_dir="${ROUDIX_SB_TPM_DIR:-/sys/class/tpm}"
mok_dir="${ROUDIX_SB_MOK_DIR:-/sys/firmware/efi/mok-variables}"
global_guid="8be4df61-93ca-11d2-aa0d-00e098032b8c"
db_guid="d719b2cb-3d3a-4596-a3bc-dad00e67656f"

# What the configuration says (set by the NixOS module, empty when run standalone).
cfg_bootloader="${ROUDIX_BOOTLOADER:-}"
cfg_secureboot="${ROUDIX_SB_ENABLED:-}"
cfg_eac="${ROUDIX_EAC_ENABLED:-}"
cfg_eac_vendor="${ROUDIX_EAC_VENDOR:-}"
cfg_eac_extra_ca="${ROUDIX_EAC_EXTRA_CA:-}"
eac_bin="${ROUDIX_SB_EAC_BIN:-/usr/local/bin/easyanticheat_eos}"

assume_yes=0
MOK_FAILED=0
OPENSUSE_CA_MISSING=0
ca_label=""
ca_file=""

if [ -t 1 ]; then
  green=$'\e[32m'; red=$'\e[31m'; yellow=$'\e[33m'; bold=$'\e[1m'; reset=$'\e[0m'
else
  green=""; red=""; yellow=""; bold=""; reset=""
fi

usage() {
  cat <<'EOF'
Usage: roudix-secureboot [-y] [command]

Commands:
  status       Show where you are and the next step (default)
  create-keys  Create the sbctl signing keys (in /var/lib/sbctl)
  enroll       Enroll your keys, next to Microsoft's, plus any certificate in
               /var/lib/sbctl/keys/custom/db (the vendor's CA for the EAC entry)
               (needs the firmware in Setup Mode)
  firmware     Reboot into the firmware setup (to clear keys / turn Secure Boot on)
  verify       Check that the bootloader is signed (Limine, or systemd-boot and its
               kernel images) and point at the EAC check
  steps        The EAC setup as machine-readable lines (used by roudix-welcome):
               "<step>TAB<state>TAB<text>", then "nextTAB<step>" (or "ready")
  help         This text

  -y, --yes    Don't ask for confirmation

The order is: create-keys, put the firmware in Setup Mode, enroll, set
roudix.boot.secureBoot.enable = true and rebuild, then turn Secure Boot on in
the firmware. See docs/secure-boot-eac.md.
EOF
}

ok()   { printf '  %s✓%s %s\n' "$green" "$reset" "$*"; }
bad()  { printf '  %s✗%s %s\n' "$red" "$reset" "$*"; }
warn() { printf '  %s!%s %s\n' "$yellow" "$reset" "$*"; }
info() { printf '  %s\n' "$*"; }
die()  { printf '%s%s%s\n' "$red" "$*" "$reset" >&2; exit 1; }

confirm() {
  [ "$assume_yes" -eq 1 ] && return 0
  local answer
  read -r -p "$1 [y/N] " answer || return 1
  [[ "$answer" =~ ^[yY]$ ]]
}

# ── reading the machine ─────────────────────────────────────────────────────

# Value byte of an EFI variable (the first four bytes are attributes), or empty.
efi_byte() {
  [ -r "$1" ] || return 0
  od -An -t u1 -j4 -N1 "$1" 2>/dev/null | tr -d ' \n' || true
}

is_uefi() { [ -d "$efi_dir" ]; }

tpm_version() {
  local d
  for d in "$tpm_dir"/tpm*; do
    if [ -r "$d/tpm_version_major" ]; then
      tr -d '[:space:]' < "$d/tpm_version_major"
      return 0
    fi
  done
  return 0
}

keys_exist() {
  [ -f "$sbctl_dir/keys/PK/PK.pem" ] && [ -f "$sbctl_dir/keys/db/db.pem" ]
}

# True when the firmware's db holds a certificate owned by our sbctl GUID.
# EFI stores GUIDs mixed-endian: the first three fields little-endian.
own_keys_enrolled() {
  local g gb hex
  [ -r "$sbctl_dir/GUID" ] || return 1
  g="$(tr -d '[:space:]-' < "$sbctl_dir/GUID")"
  [ "${#g}" -eq 32 ] || return 1
  gb="${g:6:2}${g:4:2}${g:2:2}${g:0:2}${g:10:2}${g:8:2}${g:14:2}${g:12:2}${g:16:16}"
  [ -r "$efivars/db-$db_guid" ] || return 1
  hex="$(od -An -v -t x1 "$efivars/db-$db_guid" | tr -d ' \n')"
  [[ "$hex" == *"${gb,,}"* ]]
}

# Certificates sbctl enrolls into the firmware db next to your own key
# (`sbctl enroll-keys --custom`). roudix.boot.eac with vendor = "opensuse" or
# "cachyos" puts the vendor's Secure Boot CA there when you rebuild.
custom_db_dir="$sbctl_dir/keys/custom/db"
custom_db_certs() { local f; for f in "$custom_db_dir"/*.der; do printf '%s\n' "$f"; done; }

# Is this certificate (DER) in the firmware's db? EFI signature lists hold it verbatim.
cert_in_db() {
  local want have
  [ -r "$1" ] && [ -r "$efivars/db-$db_guid" ] || return 1
  want="$(od -An -v -t x1 "$1" | tr -d ' \n')"
  have="$(od -An -v -t x1 "$efivars/db-$db_guid" | tr -d ' \n')"
  [[ "$have" == *"$want"* ]]
}

verify_output() { sbctl verify 2>/dev/null || true; }

limine_signed() {
  local out
  out="$(verify_output)"
  grep -qi 'limine/BOOTX64\.EFI is signed' <<<"$out"
}

sdboot_signed() {
  local out
  out="$(verify_output)"
  grep -Eqi 'systemd-boot[a-z0-9]*\.efi is signed' <<<"$out"
}

# lanzaboote puts one signed unified kernel image per generation in EFI/Linux.
uki_signed() {
  local out
  out="$(verify_output)"
  grep -Eqi '/EFI/Linux/[^ ]+\.efi is signed' <<<"$out"
}

# The bootloader to check: what the configuration says, else what sbctl sees.
current_loader() {
  local out
  if [ -n "$cfg_bootloader" ]; then
    printf '%s' "$cfg_bootloader"
    return 0
  fi
  out="$(verify_output)"
  if grep -qi 'systemd-boot[a-z0-9]*\.efi is' <<<"$out" && ! grep -qi 'limine/BOOTX64\.EFI is' <<<"$out"; then
    printf 'systemd-boot'
  else
    printf 'limine'
  fi
}

efi_entries() { efibootmgr 2>/dev/null || true; }

has_entry() {
  local out
  out="$(efi_entries)"
  grep -qi "$1" <<<"$out"
}

# Machine Owner Keys (shim's own trust list). EAC wants every one of them to be
# on Epic's well-known list, even those not used to boot. They are only readable
# when shim ran in this boot (the EAC entry), and eacnix-check knows the list.
mok_status() {
  local line detail
  if [ ! -r "$mok_dir/MokListRT" ]; then
    info "MOKs: readable only when booted through shim (the EAC entry): sudo eac-reboot, then run this again"
    return 0
  fi
  if ! command -v eacnix-check >/dev/null 2>&1; then
    warn "MOKs: readable, but eacnix-check isn't installed to judge them (roudix.boot.eac.enable)"
    return 0
  fi
  line="$(eacnix-check 2>&1 | grep -F 'Only well-known MOKs' || true)"
  detail="${line#*Only well-known MOKs}"
  detail="${detail#"${detail%%[![:space:]]*}"}"  # trim leading whitespace
  case "$line" in
    *pass*) ok "MOKs: all well-known" ;;
    *fail*)
      bad "MOKs: not all well-known: ${detail#not well-known: }"
      MOK_FAILED=1 ;;
    *) warn "MOKs: could not be checked (${detail:-no result from eacnix-check})" ;;
  esac
  return 0
}

# The vendors with a CA of their own (no shim, so no MOK is involved): what the
# EAC entry needs is the vendor's CA in the firmware db, or the firmware refuses
# to start it. Sets ca_label and ca_file for the configured vendor.
vendor_ca() {
  case "${1:-$cfg_eac_vendor}" in
    opensuse) ca_label="openSUSE"; ca_file="opensuse-secureboot-ca.der" ;;
    cachyos) ca_label="CachyOS EAC"; ca_file="cachyos-eac-ca.der" ;;
    *) return 1 ;;
  esac
}

opensuse_status() {
  local cert v
  vendor_ca || return 0
  cert="$custom_db_dir/$ca_file"
  if [ ! -r "$cert" ]; then
    warn "$ca_label CA: not in $custom_db_dir yet (rebuild with roudix.boot.eac.vendor = \"$cfg_eac_vendor\")"
  elif cert_in_db "$cert"; then
    ok "$ca_label CA: enrolled in the firmware db"
    OPENSUSE_CA_MISSING=0
  else
    bad "$ca_label CA: not in the firmware db, so the EAC entry won't start"
    OPENSUSE_CA_MISSING=1
  fi
  # CAs of other vendors (roudix.boot.eac.extraCaVendors): informational only,
  # the EAC entry does not depend on them.
  for v in $cfg_eac_extra_ca; do
    vendor_ca "$v" || continue
    cert="$custom_db_dir/$ca_file"
    if [ ! -r "$cert" ]; then
      info "$ca_label CA (extra): not in $custom_db_dir yet, rebuild to add it"
    elif cert_in_db "$cert"; then
      ok "$ca_label CA (extra): enrolled in the firmware db"
    else
      warn "$ca_label CA (extra): not in the firmware db yet (Setup Mode + roudix-secureboot enroll)"
    fi
  done
}

# EAC's service binary is not part of Roudix: Epic's installer drops it in
# /usr/local/bin the first time a protected game asks for it.
eac_service_status() {
  if [ -x "$eac_bin" ]; then
    ok "EAC service: installed ($eac_bin)"
  else
    info "EAC service: not installed yet. Epic's installer adds it the first time a protected game starts"
    info "(from a graphical session: it asks for your password through a polkit agent)."
  fi
}

# ── commands ────────────────────────────────────────────────────────────────

cmd_status() {
  local sb setup tpm loader name
  sb="$(efi_byte "$efivars/SecureBoot-$global_guid")"
  setup="$(efi_byte "$efivars/SetupMode-$global_guid")"
  tpm="$(tpm_version)"

  printf '%sRoudix Secure Boot%s\n' "$bold" "$reset"

  if ! is_uefi; then
    bad "This machine booted in legacy BIOS/CSM mode: Secure Boot needs UEFI."
    return 0
  fi
  ok "Firmware: UEFI"

  if [ "$tpm" = "2" ]; then ok "TPM: 2.0"; else warn "TPM 2.0 not found (only needed for the EAC entry)"; fi

  local keys=0 enrolled=0 signed=0
  if keys_exist; then keys=1; ok "sbctl keys: created ($sbctl_dir)"; else bad "sbctl keys: not created"; fi

  case "$setup" in
    1) info "Firmware mode: Setup Mode (ready to enroll keys)" ;;
    0) info "Firmware mode: User Mode (keys are installed)" ;;
    *) warn "Firmware mode: unknown (EFI variables not readable)" ;;
  esac

  if own_keys_enrolled; then enrolled=1; ok "Your keys: enrolled in the firmware"; else bad "Your keys: not enrolled in the firmware"; fi

  if [ "$sb" = "1" ]; then ok "Secure Boot: on"; else bad "Secure Boot: off"; fi

  loader="$(current_loader)"
  if [ "$loader" = "systemd-boot" ]; then
    name="systemd-boot"
    if sdboot_signed && uki_signed; then
      signed=1; ok "systemd-boot and kernel images: signed (lanzaboote)"
    elif sdboot_signed; then
      bad "systemd-boot: signed, but no signed kernel image found in EFI/Linux (rebuild)"
    else
      bad "systemd-boot: not signed"
    fi
  else
    name="Limine"
    if limine_signed; then signed=1; ok "Limine: signed"; else bad "Limine: not signed"; fi
  fi

  if [ "$loader" = "limine" ]; then
    if has_entry 'NixOS EAC'; then ok "EAC boot entry: present"; else info "EAC boot entry: not set up"; fi
    # Vendor CA and MOKs only matter to the EAC entry: skipped when it is off.
    if [ "$cfg_eac" != "false" ]; then
      if vendor_ca; then
        opensuse_status
      else
        mok_status
      fi
    fi
    if [ "$cfg_eac" = "true" ]; then eac_service_status; fi
  fi

  if [ -n "$cfg_secureboot$cfg_eac" ]; then
    info "Config: roudix.boot.secureBoot.enable = ${cfg_secureboot:-?}, roudix.boot.eac.enable = ${cfg_eac:-?}"
  fi

  printf '\n%sNext step%s\n' "$bold" "$reset"
  if [ "$keys" -eq 0 ]; then
    info "Create your signing keys:  roudix-secureboot create-keys"
  elif [ "$enrolled" -eq 0 ] && [ "$setup" = "1" ]; then
    info "The firmware is in Setup Mode. Enroll your keys:  roudix-secureboot enroll"
  elif [ "$enrolled" -eq 0 ]; then
    info "Put the firmware in Setup Mode: in its setup, clear (don't restore) the Secure Boot keys,"
    info "leave Secure Boot off, then boot Roudix again. Open the setup with:  roudix-secureboot firmware"
    if has_entry 'Windows Boot Manager'; then
      warn "Windows is installed: if it uses BitLocker, have its recovery key ready (aka.ms/myrecoverykey)."
    fi
  elif [ "$signed" -eq 0 ]; then
    info "Set roudix.boot.secureBoot.enable = true; in your local.nix and rebuild, then run:  roudix-secureboot verify"
  elif [ "$sb" != "1" ]; then
    info "Reboot once with Secure Boot still off to check Roudix starts, then turn Secure Boot on:  roudix-secureboot firmware"
  else
    ok "Secure Boot is on and $name is signed."
    if [ "$loader" = "limine" ]; then
      if [ "$MOK_FAILED" -eq 1 ]; then
        warn "Some enrolled MOKs aren't well-known, so EAC would refuse this boot."
        info "Remove one:  mokutil --export, then  mokutil --delete MOK-000N.der, reboot and confirm in MokManager."
        info "Third-party tools like Ventoy: see \"Third-party keys\" in docs/secure-boot-eac.md."
      fi
      if [ "$OPENSUSE_CA_MISSING" -eq 1 ]; then
        vendor_ca || true
        warn "The ${ca_label:-vendor} EAC entry can't start until its CA is in the firmware db."
        info "Put the firmware back in Setup Mode (clear the keys, see:  roudix-secureboot firmware),"
        info "boot Roudix, then run:  roudix-secureboot enroll   (it adds the CA next to your keys)."
      fi
      if has_entry 'NixOS EAC'; then
        info "To use the EAC entry:  sudo eac-reboot   then, inside it:  sudo eacnix-check"
      else
        info "Optional: roudix.boot.eac.enable = true; adds the EAC entry (docs/secure-boot-eac.md)."
      fi
    fi
  fi
  return 0
}

cmd_create_keys() {
  if keys_exist; then
    ok "Keys already exist in $sbctl_dir (nothing to do). Back them up."
    return 0
  fi
  sbctl create-keys
  ok "Keys created in $sbctl_dir. Back that folder up: without it you can't re-sign the bootloader."
  info "Next:  roudix-secureboot status"
}

cmd_enroll() {
  is_uefi || die "This machine booted in legacy BIOS mode: no Secure Boot."
  keys_exist || die "No sbctl keys yet. Run:  roudix-secureboot create-keys"
  if [ "$(efi_byte "$efivars/SetupMode-$global_guid")" != "1" ]; then
    die "The firmware is not in Setup Mode, so it won't accept new keys. Clear the Secure Boot keys in its setup (roudix-secureboot firmware), keep Secure Boot off, boot Roudix and try again."
  fi
  if has_entry 'Windows Boot Manager'; then
    warn "Windows is installed: changing the Secure Boot keys can make BitLocker ask for its recovery key."
  fi
  local custom=() certs
  mapfile -t certs < <(custom_db_certs)
  if [ "${#certs[@]}" -gt 0 ]; then
    custom=(--custom)
    info "Extra certificates for the firmware db (sbctl keys/custom/db), enrolled too:"
    printf '    %s\n' "${certs[@]##*/}"
  elif [ "$cfg_eac" = "true" ] && vendor_ca; then
    die "roudix.boot.eac.vendor = \"$cfg_eac_vendor\" needs $ca_label's CA next to your keys, and it isn't in $custom_db_dir yet. Rebuild first (sudo nixos-rebuild switch) so the CA is put there, then run this again."
  fi
  info "This enrolls your keys together with Microsoft's and the firmware's own (sbctl enroll-keys -m -f${custom[*]:+ ${custom[*]}})."
  confirm "Enroll now?" || die "Cancelled."
  sbctl enroll-keys -m -f "${custom[@]}"
  ok "Keys enrolled."
  info "Next: set roudix.boot.secureBoot.enable = true; in your local.nix, rebuild, then:  roudix-secureboot verify"
}

cmd_firmware() {
  info "Secure Boot has to be changed in the firmware setup."
  confirm "Reboot into the firmware setup now?" || die "Cancelled."
  systemctl reboot --firmware-setup
}

cmd_verify() {
  local out loader
  out="$(verify_output)"
  loader="$(current_loader)"
  if [ "$loader" = "systemd-boot" ]; then
    if grep -Eqi 'systemd-boot[a-z0-9]*\.efi is signed' <<<"$out"; then
      ok "systemd-boot is signed."
    elif grep -Eqi 'systemd-boot[a-z0-9]*\.efi is not signed' <<<"$out"; then
      bad "systemd-boot is not signed. Set roudix.boot.secureBoot.enable = true; and rebuild."
      return 1
    else
      warn "No systemd-boot EFI file found by sbctl (is the bootloader systemd-boot, and /boot mounted?)."
      return 1
    fi
    if grep -Eqi '/EFI/Linux/[^ ]+\.efi is signed' <<<"$out"; then
      ok "Kernel images (EFI/Linux) are signed."
    else
      bad "No signed kernel image in EFI/Linux. Set roudix.boot.secureBoot.enable = true; and rebuild."
      return 1
    fi
    info "The kernels and initrds under EFI/nixos, and the other files sbctl lists as \"not signed\", are"
    info "expected: lanzaboote's signed stub checks them through hashes; other systems' loaders are signed by their vendors."
    return 0
  fi
  if grep -qi 'limine/BOOTX64\.EFI is signed' <<<"$out"; then
    ok "Limine is signed."
  elif grep -qi 'limine/BOOTX64\.EFI is not signed' <<<"$out"; then
    bad "Limine is not signed. Set roudix.boot.secureBoot.enable = true; and rebuild."
    return 1
  else
    warn "No Limine EFI file found by sbctl (is the bootloader Limine, and /boot mounted?)."
    return 1
  fi
  info "The other files sbctl lists as \"not signed\" (Windows, Fedora, EAC entry, kernels) are expected:"
  info "they are signed by their vendors, or checked by Limine through hashes."
  if command -v eacnix-check >/dev/null 2>&1; then
    info "EAC: boot the EAC entry (sudo eac-reboot) and run  sudo eacnix-check  there."
  fi
}

# Machine-readable view of the EAC setup, for roudix-welcome's "EAC" page: one
# "<id>\t<state>\t<text>" line per step, in the order they have to be done, then
# "next\t<id>", the first step that isn't done ("ready" when all of them are).
# States: ok, todo (can be done from the app), manual (needs the firmware setup),
# blocked (this machine can't do EAC), info (nothing to do, never "next").
# The ids are what the app translates and acts on; the text is English, for logs.
steps_next=""

step() {
  printf '%s\t%s\t%s\n' "$1" "$2" "$3"
  if [ -z "$steps_next" ] && [ "$2" != "ok" ] && [ "$2" != "info" ]; then
    steps_next="$1"
  fi
}

cmd_steps() {
  local sb setup tpm own=0 ca_ok=1 cert=""
  steps_next=""
  sb="$(efi_byte "$efivars/SecureBoot-$global_guid")"
  setup="$(efi_byte "$efivars/SetupMode-$global_guid")"
  tpm="$(tpm_version)"

  if ! is_uefi; then
    step uefi blocked "Legacy BIOS/CSM boot: Secure Boot and EAC need UEFI."
    printf 'next\t%s\n' "$steps_next"
    return 0
  fi
  step uefi ok "UEFI firmware"

  if [ "$tpm" != "2" ]; then
    step tpm blocked "No TPM 2.0 found: EAC Linux v2 needs one (look for fTPM / PTT in the firmware setup)."
    printf 'next\t%s\n' "$steps_next"
    return 0
  fi
  step tpm ok "TPM 2.0"

  if [ "$(current_loader)" != "limine" ]; then
    step bootloader blocked "The EAC entry needs the Limine bootloader (roudix.boot.bootloader = \"limine\")."
    printf 'next\t%s\n' "$steps_next"
    return 0
  fi
  step bootloader ok "Limine bootloader"

  if keys_exist; then
    step keys ok "sbctl keys created"
  else
    step keys todo "Create the sbctl signing keys"
  fi

  # The vendor's CA has to be next to the keys BEFORE they are enrolled
  # (roudix.boot.eac does that on rebuild), or enrolling again is needed.
  if vendor_ca; then cert="$custom_db_dir/$ca_file"; fi
  if [ "$cfg_eac" != "true" ]; then
    step eac_config todo "Enable roudix.boot.eac and rebuild"
  elif [ -n "$cert" ] && [ ! -r "$cert" ]; then
    step eac_config todo "Rebuild: the $ca_label CA isn't next to the keys yet"
  else
    step eac_config ok "roudix.boot.eac is on${cfg_eac_vendor:+ ($cfg_eac_vendor)}"
  fi

  if has_entry 'Windows Boot Manager'; then
    step windows info "Windows is installed: have its BitLocker recovery key ready."
  fi

  if own_keys_enrolled; then own=1; fi
  if [ -n "$cert" ] && ! cert_in_db "$cert"; then ca_ok=0; fi
  if [ "$own" -eq 1 ] && [ "$ca_ok" -eq 1 ]; then
    step enroll ok "Your keys${cert:+ and the $ca_label CA} are in the firmware"
  elif [ "$setup" = "1" ]; then
    step enroll todo "The firmware is in Setup Mode: enroll the keys"
  elif [ "$own" -eq 1 ]; then
    step enroll manual "Your keys are enrolled but the $ca_label CA isn't: Setup Mode again, then enroll"
  else
    step enroll manual "Put the firmware in Setup Mode (clear the Secure Boot keys, leave Secure Boot off)"
  fi

  if [ "$cfg_secureboot" != "true" ]; then
    step sign todo "Enable roudix.boot.secureBoot and rebuild"
  elif limine_signed; then
    step sign ok "Limine is signed"
  else
    step sign todo "Limine isn't signed yet: rebuild"
  fi

  if [ "$sb" = "1" ]; then
    step secureboot ok "Secure Boot is on"
  else
    step secureboot manual "Reboot once with Secure Boot off to check Roudix starts, then turn it on in the firmware"
  fi

  if has_entry 'NixOS EAC'; then
    step entry ok "\"NixOS EAC\" boot entry present"
  else
    step entry todo "No \"NixOS EAC\" firmware entry: rebuild and read the eacnix warnings"
  fi

  if [ -x "$eac_bin" ]; then
    step service ok "EAC service installed"
  else
    step service info "Epic's installer adds the EAC service the first time a protected game starts"
  fi

  printf 'next\t%s\n' "${steps_next:-ready}"
}

# ── main ────────────────────────────────────────────────────────────────────

args=()
for a in "$@"; do
  case "$a" in
    -y|--yes) assume_yes=1 ;;
    -h|--help) args+=("help") ;;
    *) args+=("$a") ;;
  esac
done

command_name="${args[0]:-status}"

if [ "$command_name" = "help" ]; then usage; exit 0; fi

if [ "$(id -u)" -ne 0 ] && [ "${ROUDIX_SB_NO_SUDO:-}" != "1" ]; then
  exec sudo -- "$0" "$@"
fi

case "$command_name" in
  status)      cmd_status ;;
  create-keys) cmd_create_keys ;;
  enroll)      cmd_enroll ;;
  firmware)    cmd_firmware ;;
  verify)      cmd_verify ;;
  steps)       cmd_steps ;;
  *)           usage >&2; exit 2 ;;
esac
