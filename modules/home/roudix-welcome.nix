{ config, lib, pkgs, osConfig, roudixWelcome, roudix-welcome-noctalia, ... }:

with lib;

let
  cfg = config.roudix.welcome;
  withToolkitUi = import ./theming/with-toolkit-ui.nix { inherit pkgs lib osConfig; };
  welcome = withToolkitUi "roudix-welcome" roudixWelcome roudix-welcome-noctalia;
in
{
  options.roudix.welcome.enable = mkOption {
    type = types.bool;
    default = true;
    description = ''
      Installe roudix-welcome et le lance automatiquement au démarrage de
      la session graphique. L'utilisateur peut désactiver l'autostart lui-
      même via l'interrupteur "Afficher au démarrage" dans l'app — ce
      switch écrit un simple fichier marqueur (~/.local/state/roudix-welcome/disabled)
      lu par le ConditionPathExists du service ci-dessous, sans jamais
      toucher à l'enable/disable systemd géré par Home Manager. Ainsi le
      choix de l'utilisateur survit aux rebuilds (nh os switch/boot).
    '';
  };

  config = mkIf cfg.enable {
    home.packages = [ welcome ];

    systemd.user.services.roudix-welcome = {
      Unit = {
        Description = "Roudix Welcome — écran de bienvenue au démarrage de session";
        After = [ "graphical-session.target" ];
        PartOf = [ "graphical-session.target" ];
        # Les deux conditions doivent être vraies (ET logique) :
        #  1. bascule utilisateur "Afficher au démarrage" (voir l'option ci-dessus),
        #     pas gérée par systemctl enable/disable ;
        #  2. pas déjà affiché pendant cette session/ce boot. %t = $XDG_RUNTIME_DIR
        #     (/run/user/UID), vidé à la fin de la session : le marqueur est donc
        #     remis à zéro à chaque démarrage, mais survit aux `nh os switch`.
        ConditionPathExists = [
          "!%h/.local/state/roudix-welcome/disabled"
          "!%t/roudix-welcome-shown"
        ];
        # Home Manager (sd-switch) redémarre une unité dont le fichier a changé
        # (ex. nouveau store path de roudixWelcome après un rebuild) : on lui
        # demande de ne pas toucher à celle-ci.
        X-SwitchMethod = "keep-old";
      };

      Service = {
        Type = "simple";
        ExecStartPre = "${pkgs.coreutils}/bin/touch %t/roudix-welcome-shown";
        ExecStart = "${welcome}/bin/roudix-welcome";
        KillMode = "process";
      };

      Install.WantedBy = [ "graphical-session.target" ];
    };
  };
}
