{ config, lib, ... }:

# Makes the live ISO bootable with UEFI Secure Boot ON, once the firmware trusts the
# Roudix ISO signing certificate (see docs/secure-boot-iso.md). The signing itself is
# NOT done here: the private key must never enter the Nix store. It is a post-build
# step, scripts/sign-iso-secureboot.sh, run by .github/workflows/build-iso.yml.
#
# What has to be different at build time: the GRUB EFI image that iso-image.nix builds
# with grub-mkimage. Since GRUB 2.12, a GRUB started under Secure Boot WITHOUT shim
# registers a "shim_lock" verifier that refuses every kernel ("shim protocols not
# found") unless the image was built with --disable-shim-lock. With that flag, GRUB
# hands the kernel to the firmware (EFI stub, LoadImage), which checks its signature
# against the firmware db: exactly what we want when the db holds our certificate.
# If GRUB is started through shim, the verifier is still registered (the flag only
# applies when no shim protocol is present), so booting through shim stays strict.
#
# Secure Boot off: nothing changes, the flag has no effect.
let
  cfg = config.roudix.iso.secureBoot;
in
{
  options.roudix.iso.secureBoot.enable = lib.mkOption {
    description = ''
      Build the ISO's GRUB EFI image with --disable-shim-lock, so that it can boot a
      kernel signed with a key from the firmware db, without shim. Required for the
      signed ISO produced by scripts/sign-iso-secureboot.sh; harmless otherwise.
    '';
    type = lib.types.bool;
    default = true;
  };

  config = lib.mkIf cfg.enable {
    nixpkgs.overlays = [
      (final: prev:
        let
          orig = prev.grub2_efi;
        in
        {
          # iso-image.nix only calls `grub-mkimage` (and reads lib/grub, share/grub,
          # grubTarget) from grub2_efi: wrap that one command, keep the cached package.
          grub2_efi =
            (prev.symlinkJoin {
              name = "${orig.name}-no-shim-lock";
              paths = [ orig ];
              postBuild = ''
                rm "$out/bin/grub-mkimage"
                printf '#!%s\nexec %s --disable-shim-lock "$@"\n' \
                  ${prev.runtimeShell} ${orig}/bin/grub-mkimage > "$out/bin/grub-mkimage"
                chmod +x "$out/bin/grub-mkimage"
              '';
            })
            // { inherit (orig) grubTarget; };
        })
    ];
  };
}
