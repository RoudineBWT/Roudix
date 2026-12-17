## _cursor-fx-gaming.nix — Umbriel: pause the cursor effect while a game is open.
##
## Umbriel has no per-window override for the cursor effect (docs: "Effects" ->
## "Turn a default off": "The cursor effect has no per-window or per-output
## override"), and a cursor effect also disables direct scanout on its output.
## So a small user service watches `umbriel subscribe windows` and drives the
## cursor slot over IPC:
##   a game appears   -> umbriel msg effect-cursor-set off
##   the last one goes -> umbriel msg effect-cursor-reset   (back to the config)
## A game is a window with content_type "game" or one of these app_ids (the
## real ones, see `umbriel windows`): steam_app_* (Steam/Proton),
## com.heroicgameslauncher.hgl (Heroic) and com.mojang.minecraft (Minecraft).
## The Prism launcher itself is NOT a game: only the Minecraft window it starts is.
##
## Only runs when a cursor effect is actually selected (a setup that has one,
## or roudix.umbriel.cursorEffect) and roudix.umbriel.cursorEffectOffInGames
## is true (the default).
{ lib, pkgs, config, osConfig, ... }:
let
  selected = (config.programs.umbriel.settings.effects or { }).cursor or "";
  active = osConfig.roudix.umbriel.cursorEffectOffInGames && selected != "";

  watcher = pkgs.writeShellApplication {
    name = "roudix-cursor-fx-gaming";
    runtimeInputs = [ config.programs.umbriel.package pkgs.jq ];
    text = ''
      # Whatever happens, leave the cursor effect as configured.
      trap 'umbriel msg effect-cursor-reset >/dev/null 2>&1 || true' EXIT
      trap 'exit 0' TERM INT

      state=on
      umbriel subscribe windows \
        | jq --unbuffered -r '
            any(.data[]?;
                ((.app_id // "") | test("^(steam_app_.*|com\\.heroicgameslauncher\\.hgl|com\\.mojang\\.minecraft|heroic|Minecraft)$"))
                or (.content_type == "game"))' \
        | while read -r game; do
            if [ "$game" = true ] && [ "$state" = on ]; then
              umbriel msg effect-cursor-set off && state=off
            elif [ "$game" = false ] && [ "$state" = off ]; then
              umbriel msg effect-cursor-reset && state=on
            fi
          done
    '';
  };
in
{
  config = lib.mkIf active {
    systemd.user.services.roudix-cursor-fx-gaming = {
      Unit = {
        Description = "Turn the Umbriel cursor effect off while a game is open";
        PartOf = [ "graphical-session.target" ];
        After = [ "graphical-session.target" ];
      };
      Service = {
        ExecStart = lib.getExe watcher;
        Restart = "on-failure";
        RestartSec = 2;
      };
      Install.WantedBy = [ "graphical-session.target" ];
    };
  };
}
