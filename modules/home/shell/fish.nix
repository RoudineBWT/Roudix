{ pkgs, username, osConfig, lib, ... }:
let
  onNiri     = (osConfig.roudix.desktop.type or "") == "niri";
  onHyprland = (osConfig.roudix.desktop.type or "") == "hyprland";
  onMangoWC  = (osConfig.roudix.desktop.type or "") == "mangowc";
  onUmbriel   = (osConfig.roudix.desktop.type or "") == "umbriel";
  onTilingDE = onNiri || onHyprland || onMangoWC || onUmbriel;
  shellType  = osConfig.roudix.desktop.shell or "noctalia";
  shellList  = if onHyprland then "noctalia dms caelestia" else if onUmbriel then "noctalia dms pollen" else "noctalia dms";

  fnArgs = { inherit lib onHyprland onUmbriel shellList; };
  switchFn      = import ./functions/roudix-switch.nix      fnArgs;
  kernelSwitchFn = import ./functions/roudix-kernel-switch.nix fnArgs;
  shellSwitchFn  = import ./functions/roudix-shell-switch.nix  (fnArgs // {
    availableShells     = shellList;
    availableShellsList = shellList;
  });
  noctaliaSwitchFn = import ./functions/roudix-noctalia-switch.nix fnArgs;
in
{
  # ── Fish ─────────────────────────────────────────────────────────────────
  programs.fish = {
    enable = true;
    shellInit = ''
    set -gx GTK_IM_MODULE simple
    '';
    # Alt+X: run the typed (or pasted) line with bash, without leaving fish.
    interactiveShellInit = ''
      bind \ex __roudix_run_in_bash
    '';
    shellAliases = {
      update   = "roudix-update";
      rebuild  = "nh os switch --accept-flake-config path:$NH_FLAKE";
      cleanup  = "sudo nix-env --delete-generations +3 --profile /nix/var/nix/profiles/system && sudo nix-collect-garbage";
    } // lib.optionalAttrs (onTilingDE && shellType == "noctalia") {
      noctalia-reload  = "pkill -f noctalia; sleep 1; noctalia & disown";
    } // lib.optionalAttrs (onTilingDE && shellType == "dms") {
      dms-reload       = "dms restart";
    } // lib.optionalAttrs (onTilingDE && shellType == "caelestia") {
      caelestia-reload = "pkill -f caelestia-shell; sleep 1; caelestia-shell & disown";
    };

    functions = {
      __roudix_run_in_bash.body = ''
        set -l cmd (commandline | string collect)
        test -n "$cmd"; or return
        commandline -r -- "bash -c "(string escape -- $cmd)
        commandline -f execute
      '';
      roudix-switch.body        = switchFn.fish;
      roudix-kernel-switch.body = kernelSwitchFn.fish;
    } // lib.optionalAttrs onTilingDE {
      roudix-shell-switch.body  = shellSwitchFn.fish;
    } // lib.optionalAttrs (onTilingDE && shellType == "noctalia") {
      roudix-noctalia-switch.body = noctaliaSwitchFn.fish;
    };
  };

  # ── Starship ─────────────────────────────────────────────────────────────
  programs.starship = {
    enable = true;
    enableFishIntegration = true;
  };
}
