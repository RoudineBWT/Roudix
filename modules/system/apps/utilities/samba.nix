# Services used by roudix-samba, off by default: switched from the app
# (hosts/<host>/samba.local.nix). Mounting a share needs neither of them.
{ config, lib, ... }:
{
  options.roudix.samba.server.enable = lib.mkEnableOption "the Samba server (shared folders), visible from Windows through wsdd";
  options.roudix.samba.discovery.enable = lib.mkEnableOption "network discovery (Avahi/mDNS)";

  config = lib.mkMerge [
    (lib.mkIf config.roudix.samba.server.enable {
      services.samba = {
        enable = true;
        openFirewall = true;
        settings.global."map to guest" = "Bad User";
      };
      services.samba-wsdd = {
        enable = true;
        openFirewall = true;
      };
    })

    (lib.mkIf config.roudix.samba.discovery.enable {
      services.avahi = {
        enable = true;
        nssmdns4 = true;
        openFirewall = true; # UDP 5353
        wideArea = false;    # CVE-2024-52615
      };
    })
  ];
}
