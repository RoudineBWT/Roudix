{ lib, config, ... }:
{
  imports = [
    ./amd.nix
    ./amd-legacy.nix
    ./amd-igpu.nix
    ./amd-terascale.nix
    ./nvidia.nix
    ./nouveau.nix
    ./intel.nix
    ./vm.nix
    ./mesa-git.nix
  ];

  options = {
    hardware.myGpu = lib.mkOption {
      type = lib.types.enum [ "amd" "amd-igpu" "nvidia" "amd-legacy" "amd-terascale" "nouveau" "intel" "vm" ];
      default = "amd";
      description = "GPU type to configure. 'amd' = discrete RDNA/GCN 3+, 'amd-igpu' = AMD APU (integrated), 'amd-legacy' = GCN 1.x/2.x via amdgpu (HD 7xxx, R7/R9 2xx, and Kaveri/Godavari APUs like the A10-7800 — needed for Vulkan; NOT for TeraScale HD 5xxx/6xxx), 'amd-terascale' = TeraScale and older via the radeon driver (Radeon HD 2xxx-6xxx, X1xxx and the pre-Kaveri APUs such as Llano / Trinity / Richland; OpenGL only, no Vulkan), 'nvidia' = NVIDIA proprietary driver (hardware.nvidiaLegacy for Maxwell and older), 'nouveau' = NVIDIA open-source driver (GeForce 8 up to Fermi, where no current proprietary driver builds on a recent kernel; also an opt-in alternative on Kepler and newer), 'intel' = Intel iGPU/Arc (all generations, i915 or xe), 'vm' = virtual machines (virtio-gpu, QXL, VMware SVGA).";
    };

    hardware.nvidiaOpen = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = "Use the open NVIDIA kernel modules. Supported on Turing and newer (RTX 20xx, GTX 16xx and up). Not supported on Pascal (GTX 10xx) and older: see hardware.nvidiaLegacy. Ignored (forced off) when hardware.nvidiaLegacy is set.";
    };

    hardware.nvidiaLegacy = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = ''
        Old NVIDIA GPUs that the current driver no longer drives: selects a
        closed-source legacy branch, chosen by hardware.nvidiaLegacyBranch
        (default "580": Maxwell / Pascal / Volta — GTX 750 Ti, GTX 9xx,
        GTX 10xx, Titan V...). NVIDIA dropped those from the 590 driver
        branch. The legacy branches are always built locally (the open
        modules need Turing or newer), so hardware.nvidiaOpen,
        hardware.nvidiaBeta and the precompiled nvidia_cachyos are ignored.
        Only used when hardware.myGpu = "nvidia".
      '';
    };

    hardware.nvidiaLegacyBranch = lib.mkOption {
      type = lib.types.enum [ "580" "470" "390" ];
      default = "580";
      description = ''
        Which legacy driver hardware.nvidiaLegacy selects (ignored while
        hardware.nvidiaLegacy is false). Only used when hardware.myGpu =
        "nvidia".

        "580": Maxwell / Pascal / Volta (nvidiaPackages.legacy_580, GTX 750
               Ti, 9xx, 10xx, Titan V). Supported by NVIDIA until Aug 2028.
        "470": Kepler (nvidiaPackages.legacy_470, GeForce GT 6xx / 7xx,
               GTX 6xx / 7xx, Quadro K, Tesla K). Last branch with Kepler;
               patched by nixpkgs for recent kernels. Wayland support is
               limited, an X11 session is the safe choice. No nvidia-settings
               GUI (its GTK2 build is broken in nixpkgs).
        "390": Fermi (nvidiaPackages.legacy_390, GeForce GT 4xx / 5xx, GTX
               4xx / 5xx). X11 only, no PRIME render offload (hybrid laptops
               use PRIME sync), no nvidia-settings GUI, and nixpkgs marks it
               broken on kernel >= 7.2.
               hardware.myGpu = "nouveau" is usually the better choice here.

        Older cards (GeForce 8 / 9 / GT 1xx-3xx, "Tesla" architecture and
        before) have no usable proprietary branch on a recent kernel: use
        hardware.myGpu = "nouveau".
      '';
    };

    hardware.nvidiaKernelSource = lib.mkOption {
      type = lib.types.enum [ "chaotic" "xddxdd" ];
      default = "chaotic";
      description = ''
        Where the kernel comes from on nvidia hosts (hardware.myGpu = "nvidia").

        "chaotic" (default): Chaotic-Nyx kernels (hardware.myKernelChaotic),
                  with the precompiled nvidia_cachyos module matched to the
                  kernel — no local Nvidia module build on kernel bumps.
        "xddxdd": xddxdd/nix-cachyos-kernel and the nixpkgs kernels, i.e. the
                  same list as AMD/Intel (hardware.myKernel). The Nvidia
                  module is not precompiled for these kernels and is built
                  locally on every kernel / driver bump.

        Ignored on non-nvidia hosts.
      '';
    };

    hardware.nvidiaDriverSource = lib.mkOption {
      type = lib.types.enum [ "chaotic" "nixpkgs" ];
      default = "chaotic";
      description = ''
        Where the NVIDIA kernel module comes from (hardware.myGpu = "nvidia").

        "chaotic": the precompiled nvidia_cachyos of Chaotic-Nyx. It only
                   exists for a Chaotic-Nyx cachyos* kernel on the stable
                   branch; on any other kernel (or with hardware.nvidiaBeta)
                   nixpkgs builds the module locally whatever this says.
        "nixpkgs": always the nixpkgs driver, built locally against the
                   running kernel.
      '';
    };

    hardware.nvidiaBeta = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = ''
        Use the beta NVIDIA driver (nvidiaPackages.beta) instead of the stable
        one, for people who want to test it. The module is always built
        locally (no precompiled nvidia_cachyos for the beta branch), so
        expect a longer build on every driver bump. Only used when
        hardware.myGpu = "nvidia".
      '';
    };

    hardware.nvidiaLaptop = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = "Enable NVIDIA laptop mode (PRIME support)";
    };
  };
}
