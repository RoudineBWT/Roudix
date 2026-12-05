{ config, lib, pkgs, ... }:

# AMD TeraScale and older, on the radeon kernel driver:
#   - Radeon HD 2xxx / 3xxx / 4xxx (R600, RV7xx)       OpenGL 3.3
#   - Radeon HD 5xxx (Evergreen), HD 6xxx (Northern Islands)   OpenGL 4.5
#   - Radeon X1xxx and the R300..R500 cards            OpenGL 2.1 (r300)
#   - the APUs built on those cores, before Kaveri: Llano (A-series 3xxx),
#     Brazos (E-/C-series), Trinity / Richland (A10-5800K, A8-5600K,
#     A10-6800K...)
#
# amdgpu does not drive any of them, so they stay on radeon with Mesa's
# Gallium r600 / r300 drivers: OpenGL only, NO Vulkan at all (no DXVK / VKD3D,
# no gamescope). GCN 1.x/2.x cards (HD 7xxx, R7/R9 2xx, Kaveri) are the other
# way round: they NEED amdgpu for Vulkan, use hardware.myGpu = "amd-legacy"
# for them (amd-legacy.nix blacklists radeon, so the two profiles never mix).
#
# Nothing GCN-specific is applied here on purpose: no amdgpu.* parameters (the
# module does not bind to these chips), no runpm / sg_display workaround, and
# no S3 forcing (these machines predate S0ix: they already suspend to S3).
lib.mkIf (config.hardware.myGpu == "amd-terascale") {
  hardware.graphics.enable = true;
  hardware.graphics.enable32Bit = true;

  # radeon needs its firmware blobs (R600_rlc.bin, CYPRESS_me.bin, ...) from
  # linux-firmware to bring the GPU up (microcode, UVD). Without them the card
  # falls back to unaccelerated modesetting at best. Same default as the other
  # AMD profiles.
  hardware.enableRedistributableFirmware = lib.mkDefault true;

  # Early KMS: the initrd loads radeon (and the firmware that goes with it) so
  # the console and the LUKS prompt come up at native resolution.
  boot.initrd.kernelModules = [ "radeon" ];

  warnings = lib.optional (config.roudix.gaming.enable)
    "hardware.myGpu = \"amd-terascale\" has no Vulkan driver (TeraScale is OpenGL-only on the radeon driver): Proton / DXVK / VKD3D games and gamescope will not run on this GPU. Native OpenGL games, Wine with the OpenGL renderer and emulators are the realistic options.";

  # radeontop: GPU load (works on R600 and newer), glxinfo / eglinfo: check that
  # Mesa picked the r600 / r300 driver (not llvmpipe), vainfo: UVD video decode.
  environment.systemPackages = with pkgs; [
    radeontop
    mesa-demos
    libva-utils
  ];
}
