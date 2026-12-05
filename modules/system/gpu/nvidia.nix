{ config, lib, pkgs, ... }:
with lib;
let
  cfg = config.roudix.nvidia_config;

  # nvidia_cachyos is provided by Chaotic-Nyx, precompiled and matched to
  # the Chaotic kernel selected via hardware.myKernelChaotic (see
  # modules/system/boot/kernel.nix) => no local module rebuild on every kernel
  # bump. Variants outside the Chaotic-Nyx cache: no precompiled
  # nvidia_cachyos module for the nixpkgs kernels (zen, nixpkgs-*, xanmod-*).
  # Every myKernelChaotic value that is not a "cachyos*" one is a nixpkgs
  # kernel — no list to keep in sync with kernel.nix.
  useChaotic = config.hardware.nvidiaKernelSource == "chaotic";
  chaoticCachyos = useChaotic && hasPrefix "cachyos" config.hardware.myKernelChaotic;

  # The precompiled nvidia_cachyos only exists for a Chaotic-Nyx cachyos*
  # kernel AND the stable branch. Everything else (xddxdd kernels, nixpkgs
  # kernels, beta driver) builds the module locally, which is the same as the
  # old "nixpkgsKernel" case.
  localModule =
    !chaoticCachyos
    || config.hardware.nvidiaBeta
    || config.hardware.nvidiaLegacy
    || config.hardware.nvidiaDriverSource == "nixpkgs";

  # Open kernel modules only exist for Turing (RTX 20xx / GTX 16xx) and newer,
  # so the legacy branch (Maxwell / Pascal / Volta) is always closed.
  effectiveOpen = config.hardware.nvidiaOpen && !config.hardware.nvidiaLegacy;

  # Legacy branch behind hardware.nvidiaLegacy, picked by
  # hardware.nvidiaLegacyBranch: 580 = Maxwell / Pascal / Volta, 470 = Kepler,
  # 390 = Fermi. All of them are closed-source and built locally. The attrset
  # is lazy: only the selected nvidiaPackages entry is evaluated.
  legacy = config.hardware.nvidiaLegacy;
  legacyBranch = config.hardware.nvidiaLegacyBranch;
  legacyGenerations = {
    "580" = "Maxwell/Pascal/Volta";
    "470" = "Kepler";
    "390" = "Fermi";
  };
  legacyDrivers = config.boot.kernelPackages.nvidiaPackages;
  legacyDriver = {
    "580" = legacyDrivers.legacy_580;
    "470" = legacyDrivers.legacy_470;
    "390" = legacyDrivers.legacy_390;
  }.${legacyBranch};
  # nixpkgs marks legacy_390 broken from this kernel on (nvidia-x11/default.nix)
  kernelTooNewFor390 =
    lib.versionAtLeast config.boot.kernelPackages.kernel.version "7.2";
  # legacy_390 (2018) has no PRIME render offload (needs >= 435.21) nor
  # driver-based power management (>= 430.09): hybrid laptops use PRIME sync
  # and the nvidia-suspend services are left out.
  is390 = legacy && legacyBranch == "390";

  # Name of the kernel actually in use, for warnings.
  activeKernel =
    if useChaotic then config.hardware.myKernelChaotic else config.hardware.myKernel;

  nvidiaDriverPackage =
    # xddxdd / zen / nixpkgs-* / xanmod-* kernels, or the beta branch: nixpkgs
    # builds the nvidia module locally against the chosen kernel
    # (config.boot.kernelPackages, which follows hardware.myKernelSource, see
    # kernel.nix). Only a Chaotic-Nyx cachyos* kernel on the stable branch
    # keeps the precompiled nvidia_cachyos module.
    if localModule then
      (if legacy
       then legacyDriver
       else if config.hardware.nvidiaBeta
       then config.boot.kernelPackages.nvidiaPackages.beta
       else config.boot.kernelPackages.nvidiaPackages.stable)
    else
      let
        drivers = {
          "cachyos"          = pkgs.nvidia_cachyos;
          "cachyos-lts"      = pkgs.nvidia_cachyos-lts;
          "cachyos-server"   = pkgs.nvidia_cachyos-server;
          "cachyos-hardened" = pkgs.nvidia_cachyos-hardened;
        };
      in
        drivers.${config.hardware.myKernelChaotic};
  # PRIME needs the NVIDIA bus ID plus the iGPU one. Without them NixOS
  # rejects the offload/sync options, so the laptop tuning below is only
  # switched on when they are filled in (the installer detects them).
  hybrid = cfg.laptop
    && cfg.nvidiaBusId != null
    && (cfg.intelBusId != null || cfg.amdgpuBusId != null);
  primeMode = if is390 then "sync" else cfg.primeMode;
in
{
  options.roudix.nvidia_config = {
    enable = mkOption {
      type = types.bool;
      default = false;
      description = "Enable nvidia support";
    };
    laptop = mkOption {
      type = types.bool;
      default = false;
      description = "Enable nvidia laptop management";
    };
    intelBusId = mkOption {
      type = types.nullOr types.str;
      default = null;
    };
    nvidiaBusId = mkOption {
      type = types.nullOr types.str;
      default = null;
    };
    amdgpuBusId = mkOption {
      type = types.nullOr types.str;
      default = null;
    };
    dynamicBoost = mkOption {
      type = types.bool;
      default = true;
      description = ''
        NVIDIA Dynamic Boost (nvidia-powerd): shifts power budget between the
        CPU and the GPU. Only applied on hybrid laptops (PRIME configured) and
        only useful on Ampere or newer laptops that support it; turn it off if
        nvidia-powerd fails on your machine.
      '';
    };
    primeMode = mkOption {
      type = types.enum [ "offload" "sync" ];
      default = "offload";
      description = ''
        Hybrid laptop mode (only used when hardware.nvidiaLaptop = true and
        the bus IDs are set). "offload": the iGPU drives the screen and the
        NVIDIA GPU sleeps until an app is launched with `nvidia-offload`
        (best battery, works on Wayland). "sync": the NVIDIA GPU renders
        everything (X11 only in practice, more power draw).
      '';
    };
  };

  config = mkMerge [
    {
      warnings = lib.optional
        (config.hardware.myGpu == "nvidia" && cfg.laptop && !hybrid)
        "hardware.nvidiaLaptop = true but roudix.nvidia_config.nvidiaBusId and intelBusId/amdgpuBusId are not set: PRIME is NOT configured (the NVIDIA GPU stays powered and nothing is offloaded). Fill them in local.nix, format \"PCI:1:0:0\" in decimal (see `lspci`)."
      ++ lib.optional
        (config.hardware.myGpu == "nvidia"
          && localModule
          && !config.hardware.nvidiaLegacy
          && !config.hardware.nvidiaOpen)
        "Kernel \"${activeKernel}\" / driver \"${if config.hardware.nvidiaBeta then "beta" else "stable"}\" with a closed-source NVIDIA driver (hardware.nvidiaOpen = false): the kernel module is not available from any binary cache and will be compiled locally on every kernel or driver bump."
      ++ lib.optional
        (config.hardware.myGpu == "nvidia" && legacy
          && activeKernel != "nixpkgs-lts")
        "hardware.nvidiaLegacy = true (nvidia ${legacyBranch} branch, ${legacyGenerations.${legacyBranch}}): this branch is no longer developed and may not build against very recent kernels. If the NVIDIA module fails to build, use a nixpkgs-lts kernel (hardware.myKernelChaotic = \"nixpkgs-lts\", or hardware.myKernel with hardware.nvidiaKernelSource = \"xddxdd\"). hardware.myGpu = \"nouveau\" is the open-source alternative."
      ++ lib.optional
        (config.hardware.myGpu == "nvidia" && legacy && legacyBranch != "580")
        "hardware.nvidiaLegacyBranch = \"${legacyBranch}\" (${legacyGenerations.${legacyBranch}}): Wayland support is limited or missing on this driver branch, an X11 session is the safe choice. The nvidia-settings GUI is not installed on this branch (its GTK2 build is broken in nixpkgs); use nvidia-smi and the X11 / NVIDIA config files instead."
      ++ lib.optional
        (config.hardware.myGpu == "nvidia" && is390 && hybrid)
        "hardware.nvidiaLegacyBranch = \"390\": PRIME render offload needs a driver >= 435, so this hybrid laptop uses PRIME sync (the NVIDIA GPU renders everything, X11 only) whatever roudix.nvidia_config.primeMode says."
      ++ lib.optional
        (config.hardware.myGpu == "nvidia" && chaoticCachyos
          && (config.hardware.nvidiaBeta || config.hardware.nvidiaDriverSource == "nixpkgs"))
        "hardware.nvidiaBeta = true or hardware.nvidiaDriverSource = \"nixpkgs\" on the Chaotic-Nyx kernel \"${config.hardware.myKernelChaotic}\" (LTO): the module is built locally against that kernel instead of using the precompiled nvidia_cachyos. If that build fails, pick a nixpkgs kernel or hardware.nvidiaKernelSource = \"xddxdd\" with a non-LTO variant.";
    }
    # Active nvidia_config quand myGpu == "nvidia"
    (mkIf (config.hardware.myGpu == "nvidia") {
      roudix.nvidia_config = {
        enable = true;
        laptop = config.hardware.nvidiaLaptop;
      };
      hardware.nvidia.open = mkForce effectiveOpen;

      assertions = [{
        assertion = !(is390 && kernelTooNewFor390);
        message = "hardware.nvidiaLegacyBranch = \"390\" (Fermi): nixpkgs marks nvidiaPackages.legacy_390 as broken on kernel >= 7.2 and kernel \"${config.boot.kernelPackages.kernel.version}\" is selected. Use a nixpkgs-lts kernel (hardware.myKernelChaotic = \"nixpkgs-lts\"), or hardware.myGpu = \"nouveau\" (open-source driver, supports Fermi on any kernel).";
      }];
    })

    # legacy_470 / legacy_390 are released under NVIDIA's legacy licence, which
    # nixpkgs only accepts explicitly (the current driver and legacy_580 do not
    # need it). kernel.nix reuses nixpkgs.config for its second nixpkgs
    # instances, so the extra kernel sources get it too. (nixpkgs.config is
    # freeform: the mkIf has to wrap the whole definition, not the leaf.)
    (mkIf (config.hardware.myGpu == "nvidia" && legacy && legacyBranch != "580") {
      nixpkgs.config.nvidia.acceptLicense = true;
    })

    # Effective configuration when nvidia_config.enable = true
    (mkIf cfg.enable {
      # Replaces roudix.graphics.enable = true (absent outside roudix-OS)
      hardware.graphics = {
        enable = true;
        enable32Bit = true;
      };

      environment.systemPackages = with pkgs; [
        libva-utils
        vulkan-tools
        nvtopPackages.nvidia
      ];

      environment.variables = {
        __GL_SHADER_DISK_CACHE_SIZE = "12000000000";
        MESA_SHADER_CACHE_MAX_SIZE = "12G";
      };

      services.xserver.videoDrivers = [ "nvidia" ];

      hardware.nvidia = {
        package = nvidiaDriverPackage;
        # `open` is set once, with mkForce, in the block above.
        # nvidia-settings does not build against the clang/LTO xddxdd kernels.
        # The nvidia-settings of legacy_470 / legacy_390 (older than 525.53) is
        # built against GTK2, which nixpkgs marks broken: no GUI on those branches.
        nvidiaSettings = config.hardware.nvidiaKernelSource != "xddxdd"
          && !(legacy && legacyBranch != "580");
        modesetting.enable = true;

        prime = {
          intelBusId = optionalString (cfg.intelBusId != null) cfg.intelBusId;
          nvidiaBusId = optionalString (cfg.nvidiaBusId != null) cfg.nvidiaBusId;
          amdgpuBusId = optionalString (cfg.amdgpuBusId != null) cfg.amdgpuBusId;

          offload.enable = hybrid && primeMode == "offload";
          offload.enableOffloadCmd = hybrid && primeMode == "offload";
          sync.enable = hybrid && primeMode == "sync";
        };

        # Dynamic Boost needs driver >= 510.39: not on the 470 / 390 branches
        # (NixOS asserts on it).
        dynamicBoost.enable =
          hybrid && cfg.dynamicBoost && (!legacy || legacyBranch == "580");
        # Driver-based power management needs >= 430.09: not on legacy_390.
        powerManagement.enable = !is390;
        # Runtime D3 (dGPU fully off when idle): needs offload mode and
        # Turing or newer. The open modules (hardware.nvidiaOpen) are
        # Turing+ only, so they double as the generation check.
        powerManagement.finegrained =
          hybrid && primeMode == "offload" && effectiveOpen;
      };

      # Fix Nvidia 3000 Dec 2025
      boot.blacklistedKernelModules = [ "nouveau" "nova_core" ];

      # Suspend / hibernate: hardware.nvidia.powerManagement.enable (above) is
      # enough. nixpkgs itself sets NVreg_PreserveVideoMemoryAllocations=1 and
      # either generates the nvidia-suspend/hibernate/resume units or, on open
      # modules with driver >= 595, uses the kernel suspend notifier instead
      # (powerManagement.kernelSuspendNotifier, default on in that case).
      # Declaring those units here too would run both mechanisms at once, or
      # clash with nixpkgs' own definition, so nothing is redefined.
      #
      # By default the driver dumps VRAM into /tmp, which is usually a tmpfs:
      # with a lot of VRAM in use the machine does not resume. Keep it on disk.
      boot.extraModprobeConfig = ''
        options nvidia NVreg_TemporaryFilePath=/var/tmp
      '';
    })
  ];
}
