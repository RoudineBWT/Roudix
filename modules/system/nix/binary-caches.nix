# Third-party binary caches.
#
# Every cache is a channel through which arbitrary store paths can reach the
# machine if that cache (or its signing key) is ever compromised: each one is
# listed with what it serves and can be switched off with
# `roudix.nix.caches.<name>.enable = false;`.
#
# Substituters apply from the *activated* configuration, so after
# `roudix-switch` to another desktop the first rebuild still uses the old
# list (a missing cache only means a local build, see `fallback` in
# common.nix). The flake's nixConfig is the only other copy of this list: it
# has to be literal there.
{ config, lib, ... }:
let
  cfg = config.roudix.nix.caches;

  caches = {
    roudix = {
      description = "Roudix's own builds (icon theme, apps, Roudix-caches).";
      url = "https://roudix.cachix.org";
      key = "roudix.cachix.org-1:h5EnhsXw4Mr6pLUpZIalE8SlfH1kKXgvPFvl+yrTAaQ=";
    };
    nix-community = {
      description = "nix-community projects (home-manager, plasma-manager, lanzaboote, …).";
      url = "https://nix-community.cachix.org";
      key = "nix-community.cachix.org-1:mB9FSh9qf2dCimDSUo8Zy7bkq5CX+/rkCWyvRCYg3Fs=";
    };
    chaotic = {
      description = "Chaotic-Nyx: precompiled CachyOS/nvidia kernels and gaming packages.";
      url = "https://nyx-cache.chaotic.cx/";
      key = "nyx-cache.chaotic.cx:dJxTrgMC3V3cFfyIiBQDQorG6k1LsqurH/srpMSq7qk=";
    };
    lantian = {
      description = "xddxdd (Lan Tian): nix-cachyos-kernel builds.";
      url = "https://cache.lantian.pub/lantian";
      key = "lantian:WVGO7vsRMSEN+h7Lp7kv6SAmrkEXgUGbbXm7jMDjBuQ=";
    };
    tokidoki = {
      description = "tokidoki cache (third-party gaming/packages cache).";
      url = "https://nix-cache.tokidoki.dev/tokidoki";
      key = "tokidoki:MD4VWt3kK8Fmz3jkiGoNRJIW31/QAm7l1Dcgz2Xa4hk=";
    };
    noctalia = {
      description = "Noctalia shell, greeter and luciole (latest flake builds).";
      url = "https://noctalia.cachix.org";
      key = "noctalia.cachix.org-1:pCOR47nnMEo5thcxNDtzWpOxNFQsBRglJzxWPp3dkU4=";
    };
    umbriel = {
      description = "Umbriel compositor (latest flake builds).";
      url = "https://umbriel.cachix.org";
      key = "umbriel.cachix.org-1:JfNq/2yg2S6D6z4Z2dVSZrZlDPQTKtexB6GAVLD98nw=";
    };
    niri-epireyn = {
      description = "niri-flake (epireyn fork) builds.";
      url = "https://niri-epireyn.cachix.org";
      key = "niri-epireyn.cachix.org-1:tlVyFN7CtsDT+ZcLPS+ekFWeT1X6X4OqvWqbBMyIzFA=";
    };
    hyprland = {
      description = "Hyprland upstream flake builds.";
      url = "https://hyprland.cachix.org";
      key = "hyprland.cachix.org-1:a7pgxzMz7+chwVL3/pzj6jIBMioiJM7ypFP8PwtkuGc=";
    };
    sonora = {
      description = "Sonora (latest flake builds).";
      url = "https://sonora.cachix.org";
      key = "sonora.cachix.org-1:qbPeDsvZPbwUWHpQS5Oe0bjz5oHAVscHem+MCzwrc9Q=";
    };
    dux = {
      description = "Dux Labs: Dux Shell, greeter and files.";
      url = "https://nix-cache.duxlabs.dev";
      key = "dux-1:lrBykuzHKu9F6WsCbK83C9/uOrfqUY1kflRZtrUcMF0=";
    };
    prismlauncher = {
      description = "Prism Launcher builds.";
      url = "https://prismlauncher.cachix.org";
      key = "prismlauncher.cachix.org-1:9/n/FGyABA2jLUVfY+DEp4hKds/rwO+SCOtbOkDzd+c=";
    };
    cuda = {
      description = "CUDA / nvidia-related packages. Only useful with an NVIDIA GPU.";
      url = "https://cache.nixos-cuda.org";
      key = "cache.nixos-cuda.org:74DUi4Ye579gUqzH4ziL9IyiJBlDpMRn9MBN8oNan9M=";
      default = config.hardware.myGpu == "nvidia";
    };
  };

  enabled = lib.filterAttrs (n: _: cfg.${n}.enable) caches;
in
{
  options.roudix.nix.caches = lib.mapAttrs (_: c: {
    enable = lib.mkOption {
      type = lib.types.bool;
      default = c.default or true;
      description = c.description;
    };
  }) caches;

  config.nix.settings = {
    extra-substituters = lib.mapAttrsToList (_: c: c.url) enabled;
    extra-trusted-public-keys = lib.mapAttrsToList (_: c: c.key) enabled;
  };
}
