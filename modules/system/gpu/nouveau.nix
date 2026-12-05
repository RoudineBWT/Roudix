{ config, lib, pkgs, ... }:

# NVIDIA GPUs on the open-source nouveau kernel driver and Mesa (Gallium
# nouveau for OpenGL, NVK for Vulkan on the generations Mesa supports).
#
# This is the profile for the cards that have no proprietary driver left that
# builds against a recent kernel:
#   - Tesla architecture: GeForce 8xxx / 9xxx / GT 1xx-3xx (G80..GT218), the
#     nForce / ION integrated GPUs, Quadro FX
#     (nixpkgs' legacy_340 is marked broken from kernel 6.19)
#   - Curie and older: GeForce 6xxx / 7xxx, FX 5xxx (nothing at all upstream)
#   - Fermi: GeForce GT/GTX 4xx / 5xx (legacy_390, X11 only and broken from
#     kernel 7.2; see hardware.nvidiaLegacyBranch)
# It also works as an opt-in alternative on Kepler (GT/GTX 6xx / 7xx), where
# the proprietary legacy_470 branch exists but only really targets X11.
#
# Trade-off: nouveau reclocking is limited on these generations, so expect less
# performance than the proprietary driver (the card usually stays at its boot
# clocks, which is a performance limit, not a stability problem). Vulkan (NVK) depends on the Mesa release and on the
# generation: check `vulkaninfo --summary`. Fermi and older have none.
#
# Nothing to configure for Optimus laptops: Mesa offloads to the NVIDIA GPU
# with DRI_PRIME=1, no PRIME bus IDs are needed (they are only read by the
# proprietary profile). hardware.nvidiaLaptop still pulls the iGPU stack of
# the Intel / AMD profile (intel.nix, amd-igpu.nix), as for hardware.myGpu =
# "nvidia".
lib.mkIf (config.hardware.myGpu == "nouveau") {
  hardware.graphics.enable = true;
  hardware.graphics.enable32Bit = true;

  # nouveau loads part of its firmware (video decode, the newer generations)
  # from linux-firmware.
  hardware.enableRedistributableFirmware = lib.mkDefault true;

  # Early KMS, same reason as radeon in amd-terascale.nix.
  boot.initrd.kernelModules = [ "nouveau" ];

  warnings = lib.optional (config.roudix.gaming.enable)
    "hardware.myGpu = \"nouveau\": Vulkan (NVK) is only available on the NVIDIA generations and Mesa versions that support it (Fermi and older have none), so Proton / DXVK / VKD3D games and gamescope may not run. Check `vulkaninfo --summary`.";

  environment.systemPackages = with pkgs; [
    mesa-demos       # glxinfo / eglinfo: check that Mesa picked nouveau, not llvmpipe
    vulkan-tools     # vulkaninfo --summary (NVK)
    libva-utils      # vainfo
  ];
}
