#!/usr/bin/env bash
# Generate the key pair that signs the Roudix live ISO for UEFI Secure Boot.
#
#   scripts/gen-iso-secureboot-keys.sh [output-dir]      (default: ./iso-secureboot-keys)
#
# Produces:
#   roudix-iso-sb.key   PRIVATE key, mode 0600. Never commit it, never put it in the
#                       Nix store, never push it to a binary cache. It only belongs in
#                       the GitHub Actions secret ISO_SB_KEY (and one offline backup).
#   roudix-iso-sb.crt   certificate, PEM  -> secret ISO_SB_CERT, and iso/secureboot/
#   roudix-iso-sb.cer   the same, DER     -> iso/secureboot/ (shipped on the ISO so a
#                       firmware key-enrolment menu can pick it from the ESP)
#
# This is a *db* certificate only (code signing). It is NOT a Platform Key or a KEK.
set -euo pipefail

out="${1:-iso-secureboot-keys}"
cn="${ROUDIX_ISO_SB_CN:-Roudix Live ISO Secure Boot}"
days="${ROUDIX_ISO_SB_DAYS:-3650}"

command -v openssl >/dev/null || { echo "openssl is required" >&2; exit 1; }
if [ -e "$out/roudix-iso-sb.key" ]; then
  echo "refusing to overwrite $out/roudix-iso-sb.key" >&2
  exit 1
fi

umask 077
mkdir -p "$out"
openssl req -x509 -newkey rsa:4096 -sha256 -nodes -days "$days" \
  -subj "/CN=${cn}/" \
  -addext "basicConstraints=critical,CA:FALSE" \
  -addext "keyUsage=critical,digitalSignature" \
  -addext "extendedKeyUsage=codeSigning" \
  -keyout "$out/roudix-iso-sb.key" -out "$out/roudix-iso-sb.crt"
openssl x509 -in "$out/roudix-iso-sb.crt" -outform DER -out "$out/roudix-iso-sb.cer"
chmod 600 "$out/roudix-iso-sb.key"
chmod 644 "$out/roudix-iso-sb.crt" "$out/roudix-iso-sb.cer"

echo
echo "Created in $out/:"
openssl x509 -in "$out/roudix-iso-sb.crt" -noout -subject -enddate -fingerprint -sha256
cat <<MSG

Next:
  1. cp $out/roudix-iso-sb.crt $out/roudix-iso-sb.cer iso/secureboot/   (public, commit them)
  2. GitHub -> Settings -> Secrets and variables -> Actions:
       ISO_SB_KEY  = contents of $out/roudix-iso-sb.key
       ISO_SB_CERT = contents of $out/roudix-iso-sb.crt
  3. Move $out/roudix-iso-sb.key to offline storage, then delete the local copy.
MSG
