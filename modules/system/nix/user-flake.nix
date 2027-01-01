# Personal flakes, outside the Roudix checkout so `git pull` never touches them.
# flake.nix has a `roudix-user` input pointing to the empty ./user-flake; `nh`
# and roudix-autoupdate override it with /etc/roudix-user when that exists.
{ username, ... }:
{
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
                  for arg in "$@"; do
                    if [ "$arg" = -- ]; then sep=; fi
                  done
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
    "C /etc/roudix-user/flake.nix 0644 ${username} users - ${../../../user-flake/flake.nix}"
  ];
}
