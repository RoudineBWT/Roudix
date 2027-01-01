# Personal flakes, outside the Roudix checkout so `git pull` never touches them.
# flake.nix has a `roudix-user` input pointing to the empty ./user-flake; `nh`
# and roudix-autoupdate override it with /etc/roudix-user when that exists.
#
# The loader lives here, not in the user's flake.nix: that file is copied once
# and never updated, so it only holds inputs.
{ inputs, lib, username, ... }:
let
  # every .nix file of /etc/roudix-user/<name> (through the flake input)
  load = name:
    let dir = inputs.roudix-user.outPath + "/${name}";
    in lib.optionals (builtins.pathExists dir)
      (map (file: dir + "/${file}")
        (builtins.filter (lib.hasSuffix ".nix") (builtins.attrNames (builtins.readDir dir))));
in
{
  imports = load "modules";                          # NixOS modules
  home-manager.users.${username}.imports = load "home"; # Home Manager modules

  # Both nh and the apps calling it (rebuild alias, Switcher, Store...) go
  # through this wrapper, so none of them drops the user's flakes.
  nixpkgs.overlays = [
    (final: prev: {
      nh = final.symlinkJoin {
        name = "nh-${prev.nh.version}";
        inherit (prev.nh) version meta;
        paths = [ prev.nh ];
        postBuild = ''
          rm $out/bin/nh
          cp ${final.writeShellScript "nh" ''
            if [ "''${1:-}" = os ] && [ -f /etc/roudix-user/flake.nix ]; then
              case "''${2:-}" in
                switch | boot | test | build)
                  # what follows `--` goes to nix build
                  sep=--
                  dry=
                  for arg in "$@"; do
                    case "$arg" in
                      --) sep= ;;
                      --dry | -n) dry=1 ;;
                    esac
                  done
                  # Pin new personal inputs, so later rebuilds (autoupdate
                  # included) use the same versions. Never as root.
                  if [ -z "$dry" ] && [ "$EUID" -ne 0 ] && [ -w /etc/roudix-user ]; then
                    nix flake lock path:/etc/roudix-user ||
                      echo "roudix: could not lock /etc/roudix-user/flake.lock" >&2
                  fi
                  set -- "$@" $sep --override-input roudix-user path:/etc/roudix-user
                  ;;
              esac
            fi
            exec ${prev.nh}/bin/nh "$@"
          ''} $out/bin/nh
        '';
      };
    })
  ];

  # "C" copies the template only when the file is missing.
  systemd.tmpfiles.rules = [
    "d /etc/roudix-user 0755 ${username} users -"
    "d /etc/roudix-user/modules 0755 ${username} users -"
    "d /etc/roudix-user/home 0755 ${username} users -"
    "C /etc/roudix-user/flake.nix 0644 ${username} users - ${../../../user-flake/flake.nix}"
  ];
}
