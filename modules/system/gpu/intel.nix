{ config, lib, pkgs, ... }:

# Intel graphics, from old iGPUs to the latest generations:
#   - Gen8..Gen12 iGPUs (Broadwell .. Alder/Raptor Lake)     -> i915
#   - Arc Alchemist (DG2), Meteor/Arrow Lake (Xe-LPG)         -> i915 by default, xe optional
#   - Lunar Lake, Battlemage (Arc B-series)                   -> xe by default (kernel >= 6.12)
#   - Panther Lake (Xe3)                                      -> xe by default (kernel >= 6.17)
#
# Vulkan comes from Mesa (ANV, or HasVK for Gen7..Gen8) and needs nothing
# here: hardware.graphics.enable is enough. Sandy Bridge (Gen6) and older
# have no Vulkan at all, only OpenGL. Check with `vulkaninfo --summary`.
#
# The kernel decides which driver binds, so nothing is hard-coded here:
# both modules are shipped in the initrd and udev loads the right one.
# GPUs that are too new for the running kernel (or that you want to move
# from i915 to xe) are handed to xe with hardware.intelXeForceProbe.
let
  cfg = config.hardware;
  ids = cfg.intelXeForceProbe;
  # Optimus laptop with an Intel iGPU: hardware.myGpu is "nvidia" (or
  # "nouveau"), but the iGPU still drives the screen and needs its own media /
  # compute stack.
  hybridIgpu = (cfg.myGpu == "nvidia" || cfg.myGpu == "nouveau") && cfg.nvidiaLaptop
    && config.roudix.nvidia_config.intelBusId != null;
  # Laptop with an Intel CPU and an AMD GPU (myGpu = amd*): the Intel iGPU is
  # still there and drives the screen, so it needs its media / compute stack
  # (VA-API decode, QuickSync). Inferred, not detected: no Intel desktop
  # reaches this, roudix.laptop.enable is false there.
  hybridAmdDgpu = cfg.myCpu == "intel" && lib.hasPrefix "amd" cfg.myGpu
    && config.roudix.laptop.enable;
  # i915 module parameters only: they are not xe parameters, so nothing is
  # passed to xe (no risk of handing it a parameter it doesn't know).
  quirkParams = {
    # Panel Self Refresh off: fixes freezes, stutter and flicker on some
    # eDP laptop panels. Slightly higher idle power draw.
    psr = "i915.enable_psr=0";
    # Frame Buffer Compression off: fixes flicker / screen corruption seen
    # on some iGPUs. Slightly higher idle power draw.
    fbc = "i915.enable_fbc=0";
    # Display C-states off: works around random freezes / black screens
    # on some laptops. Higher idle power draw.
    dc-off = "i915.enable_dc=0";
  };
in
{
  options.hardware.intelXeForceProbe = lib.mkOption {
    type = lib.types.listOf (lib.types.strMatching "[0-9a-fA-F]{4}");
    default = [ ];
    example = [ "e20b" ];
    description = ''
      PCI device IDs (4 hex digits, see `lspci -nn`) to hand to the xe
      driver instead of i915. Needed when your GPU is not enabled by
      default in the running kernel yet, or to try xe on Tiger Lake and
      newer iGPUs. Leave empty on Lunar Lake, Battlemage and Panther
      Lake with a recent kernel: they work out of the box.
    '';
  };

  options.hardware.intelIgpuQuirks = lib.mkOption {
    type = lib.types.listOf (lib.types.enum (builtins.attrNames quirkParams));
    default = [ ];
    example = [ "psr" ];
    description = ''
      Opt-in workarounds for Intel iGPUs running on the i915 driver. Enable
      one only if you hit the matching symptom: "psr" (laptop panel
      freezes or flicker), "fbc" (flicker / screen corruption), "dc-off"
      (random freezes or black screens). Applied wherever the Intel iGPU
      module is active, including Optimus laptops. No effect on GPUs that
      use the xe driver.
    '';
  };

  config = lib.mkIf (cfg.myGpu == "intel" || hybridIgpu || hybridAmdDgpu) {
    hardware.graphics = {
      enable = true;
      enable32Bit = true;
      extraPackages = with pkgs; [
        intel-media-driver      # VA-API (iHD): Gen8 up to Arc / Xe2 / Xe3
        vpl-gpu-rt              # oneVPL / QuickSync runtime (Gen12+, Arc)
        intel-compute-runtime   # OpenCL + Level Zero (Gen12+, Arc, Xe)
        intel-vaapi-driver      # i965 fallback for pre-Gen8 iGPUs
      ];
      extraPackages32 = with pkgs.driversi686Linux; [
        intel-media-driver
      ];
    };

    # GuC / HuC / GSC firmware is mandatory for xe and for Arc on i915.
    hardware.enableRedistributableFirmware = lib.mkDefault true;

    # availableKernelModules (not kernelModules): the initrd carries both
    # drivers and udev loads whichever one matches the PCI device, so early
    # KMS works whatever the generation. The one that doesn't match is
    # never bound.
    boot.initrd.availableKernelModules = [ "i915" "xe" ];

    boot.kernelParams =
      map (q: quirkParams.${q}) cfg.intelIgpuQuirks
      ++ lib.optionals (ids != [ ]) [
        "i915.force_probe=${lib.concatMapStringsSep "," (i: "!" + i) ids}"
        "xe.force_probe=${lib.concatStringsSep "," ids}"
      ];

    assertions = [{
      assertion = ids == [ ]
        || lib.versionAtLeast config.boot.kernelPackages.kernel.version "6.8";
      message = "hardware.intelXeForceProbe needs a kernel >= 6.8 (xe driver). Pick a newer hardware.myKernel.";
    }];

    environment.systemPackages = with pkgs; [
      vulkan-tools             # vulkaninfo --summary, vkcube
      intel-gpu-tools          # intel_gpu_top
      nvtopPackages.intel      # nvtop, supports i915 and xe
    ];
  };
}
