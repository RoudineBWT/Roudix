# Your own flakes, on top of Roudix. Roudix never overwrites this file.
# Tes propres flakes, en plus de Roudix. Roudix n'écrase jamais ce fichier.
#
# Location: /etc/roudix-user/flake.nix (also ~/.config/roudix-user).
# Then run `update` (latest versions) or `rebuild`.
#
# Only add repositories you trust: their code can run as root on your machine.
{
  inputs = {
    # pengvin-nix.url = "github:potjesoep/pengvin-nix";
  };

  # Nothing to change below: every .nix file in ./modules is loaded.
  # Rien à changer en dessous : chaque fichier .nix de ./modules est chargé.
  #
  #   normal module / module normal :   { pkgs, ... }: { ... }
  #   module using your flakes above / qui utilise tes flakes ci-dessus :
  #     inputs: { imports = [ inputs.pengvin-nix.nixosModules.default ]; ... }
  outputs = inputs: {
    nixosModules.default = {
      imports =
        let
          dir = ./modules;
          names = if builtins.pathExists dir then builtins.attrNames (builtins.readDir dir) else [ ];
          load = name:
            let
              file = dir + "/${name}";
              module = import file;
            in
            # `inputs: ...` has no named arguments, `{ pkgs, ... }: ...` does
            if builtins.isFunction module && builtins.functionArgs module == { }
            then { _file = toString file; imports = [ (module inputs) ]; }
            else file;
        in
        map load (builtins.filter (name: builtins.match ".*\\.nix" name != null) names);
    };
  };
}
