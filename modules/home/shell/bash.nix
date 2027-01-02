{ username, osConfig, lib, ... }:
let
  onNiri      = (osConfig.roudix.desktop.type or "") == "niri";
  onHyprland  = (osConfig.roudix.desktop.type or "") == "hyprland";
  onMangoWC   = (osConfig.roudix.desktop.type or "") == "mangowc";
  onUmbriel   = (osConfig.roudix.desktop.type or "") == "umbriel";
  onTilingDE  = onNiri || onHyprland || onMangoWC || onUmbriel;
  shellType           = osConfig.roudix.desktop.shell or "noctalia";
  availableShells     = if onHyprland then "noctalia|dms|caelestia" else if onUmbriel then "noctalia|dms|pollen" else "noctalia|dms";
  availableShellsList = if onHyprland then "noctalia, dms, caelestia" else if onUmbriel then "noctalia, dms, pollen" else "noctalia, dms";

  fnArgs = { inherit lib onHyprland onUmbriel availableShells availableShellsList; };
  switchFn       = import ./functions/roudix-switch.nix       fnArgs;
  kernelSwitchFn = import ./functions/roudix-kernel-switch.nix fnArgs;
  shellSwitchFn  = import ./functions/roudix-shell-switch.nix  (fnArgs // {
    shellList = availableShellsList;
  });
  noctaliaSwitchFn = import ./functions/roudix-noctalia-switch.nix fnArgs;
in
{
  programs.bash = {
    enable = true;
    sessionVariables = {
          GTK_IM_MODULE = "simple";
        };
    shellAliases = {
      rebuild  = "nh os switch --accept-flake-config path:$NH_FLAKE";
      update   = "roudix-update";
      cleanup  = "sudo nix-env --delete-generations +3 --profile /nix/var/nix/profiles/system && sudo nix-collect-garbage";
    } // lib.optionalAttrs (onTilingDE && shellType == "noctalia") {
      noctalia-reload  = "pkill -f quickshell; sleep 1; noctalia-shell --no-duplicate & disown";
    } // lib.optionalAttrs (onTilingDE && shellType == "dms") {
      dms-reload       = "dms restart";
    } // lib.optionalAttrs (onTilingDE && shellType == "caelestia") {
      caelestia-reload = "pkill -f caelestia-shell; sleep 1; caelestia-shell & disown";
    };

    initExtra = switchFn.bash + kernelSwitchFn.bash
      + lib.optionalString onTilingDE shellSwitchFn.bash
      + lib.optionalString (onTilingDE && shellType == "noctalia") noctaliaSwitchFn.bash;
  };
}
