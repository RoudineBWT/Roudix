{
  config,
  lib,
  pkgs,
  ...
}:

let
  cfg = config.services.easyanticheat-eos;
  libs = with pkgs; [
    systemd
    stdenv.cc.cc.lib
  ];
in
{
  options.services.easyanticheat-eos.enable = lib.mkOption {
    description = ''
      Prepare NixOS for Epic's Easy Anti-Cheat (Epic Online Services) service:
      the socket and service units, the directories Epic's installer writes to
      and nix-ld for its binary. The binary itself is NOT shipped here: Epic's
      installer puts it in /usr/local/bin the first time a protected game asks
      for it (it needs a polkit agent, so start the game from a graphical
      session) and keeps it updated. Follows roudix.boot.eac.enable by default,
      since the games that need the EAC boot entry are the ones that use it.
    '';
    type = lib.types.bool;
    default = config.roudix.boot.eac.enable;
    defaultText = lib.literalExpression "config.roudix.boot.eac.enable";
  };

  config = lib.mkIf cfg.enable {
    security.polkit.enable = true;

    # Le binaire d'Epic est dynamique (interpréteur /lib64/ld-linux-x86-64.so.2,
    # libsystemd.so.0, libgcc_s.so.1).
    programs.nix-ld = {
      enable = true;
      libraries = libs;
    };

    systemd.tmpfiles.rules = [
      "d /usr/local/bin 0755 root root -"
      # Le setup écrit ses unités et un drop-in sockets.target.d ici et échoue
      # si le dossier manque. NixOS ne lit pas ce dossier : les unités ci-dessous
      # sont celles qui comptent.
      "d /usr/lib/systemd/system/sockets.target.d 0755 root root -"
    ];

    # Texte des unités embarqué dans easyanticheat_eos_setup.
    systemd.sockets.easyanticheat_eos = {
      description = "Easy Anti-Cheat (Epic Online Services) - starts the anti-cheat service when a protected game launches";
      documentation = [ "https://easy.ac" ];
      wantedBy = [ "sockets.target" ];
      socketConfig.ListenSequentialPacket = "@easyanticheat_eos";
    };

    systemd.services.easyanticheat_eos = {
      description = "Easy Anti-Cheat (Epic Online Services)";
      documentation = [ "https://easy.ac" ];
      requires = [ "easyanticheat_eos.socket" ];
      startLimitIntervalSec = 10;
      startLimitBurst = 20;
      # Le binaire n'existe qu'après le premier lancement du setup.
      unitConfig.ConditionPathExists = "/usr/local/bin/easyanticheat_eos";
      environment = {
        EAC_MODE_SERVICE = "1";
        NIX_LD = "/run/current-system/sw/share/nix-ld/lib/ld.so";
        NIX_LD_LIBRARY_PATH = lib.makeLibraryPath libs;
      };
      serviceConfig = {
        ExecStart = "/usr/local/bin/easyanticheat_eos";
        Type = "notify";
        NotifyAccess = "main";
        NonBlocking = true;
        TimeoutStartSec = 10;
      };
    };
  };
}
