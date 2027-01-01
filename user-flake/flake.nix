# Your own flakes, on top of Roudix. Roudix never overwrites this file.
# Tes propres flakes, en plus de Roudix. Roudix n'écrase jamais ce fichier.
#
# Location: /etc/roudix-user/flake.nix (also ~/.config/roudix-user).
# Then run `update` (latest versions) or `rebuild`.
#
# Only add repositories you trust: their code can run as root on your machine.
# N'ajoute que des dépôts de confiance : leur code peut tourner en root.
#
# No secrets here: this whole folder is copied to /nix/store, readable by all.
# Pas de secrets ici : tout le dossier est copié dans /nix/store, lisible par tous.
{
  inputs = {
    # pengvin-nix.url = "github:potjesoep/pengvin-nix";
  };

  # Roudix loads every .nix file in ./modules (NixOS) and ./home (Home Manager).
  # Your inputs above are available as `userInputs`:
  # Roudix charge chaque fichier .nix de ./modules (NixOS) et ./home (Home
  # Manager). Les inputs ci-dessus sont disponibles dans `userInputs` :
  #
  #   { userInputs, pkgs, ... }:
  #   { imports = [ userInputs.pengvin-nix.nixosModules.default ]; }
  outputs = _: { };
}
