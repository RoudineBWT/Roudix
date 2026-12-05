{ config, lib, ... }:

# Old GPUs and Wayland: Cinnamon (X11) is forced.
#
# Every desktop of Roudix except Cinnamon is a Wayland session (niri, Hyprland,
# MangoWC, Umbriel, COSMIC; GNOME and KDE default to it too), and those
# compositors want a GPU with a decent GL / GLES (and often Vulkan) stack. Some
# of the profiles cannot give them that:
#
#   amd-terascale   radeon + Mesa r600 / r300: OpenGL only, no Vulkan, and a
#                   GL / GLES level the compositors do not all reach
#   nouveau         GeForce 8 up to Fermi (also Kepler and newer when chosen
#                   on purpose): no Vulkan on Fermi and older, limited
#                   reclocking, frequent compositor crashes
#   nvidia + the legacy 470 (Kepler) and 390 (Fermi) branches: Wayland support
#                   is limited (470) or absent (390, X11 only)
#
# Maxwell / Pascal / Volta (legacy 580), amd-legacy (GCN 1.x / 2.x, amdgpu with
# Vulkan), Intel and everything newer keep the free choice of desktop.
#
# Cinnamon is the X11 session Roudix ships for older PCs. The override has
# priority over roudix.desktop.type in local.nix, so it also covers a host
# whose local.nix still says "niri" after a GPU change (roudix-hw-sync).
# Keep the list in sync with the installer (state.wayland_poor_gpu), the
# switcher and roudix-hw-sync.
let
  cfg = config.roudix.desktop;
  gpu = config.hardware.myGpu;
  oldNvidiaBranch = config.hardware.nvidiaLegacy && config.hardware.nvidiaLegacyBranch != "580";
  poorWayland = gpu == "amd-terascale" || gpu == "nouveau" || (gpu == "nvidia" && oldNvidiaBranch);
in
{
  options.roudix.desktop.forceCinnamonOnLegacyGpu = lib.mkOption {
    type = lib.types.bool;
    default = true;
    description = ''
      Force roudix.desktop.type = "cinnamon" (an X11 session) when
      hardware.myGpu is a GPU that runs Wayland compositors poorly or not at
      all: "amd-terascale", "nouveau", or "nvidia" with hardware.nvidiaLegacy
      on the 470 (Kepler) or 390 (Fermi) branch.

      Set it to false to pick any desktop on such a GPU anyway (a recent
      card on hardware.myGpu = "nouveau", say). Expect an unstable or
      unusable Wayland session on the genuinely old cards.
    '';
  };

  config = lib.mkIf (cfg.forceCinnamonOnLegacyGpu && poorWayland) {
    roudix.desktop.type = lib.mkForce "cinnamon";
  };
}
