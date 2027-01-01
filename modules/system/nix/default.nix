{ ... }:
{
  imports = [
    ./common.nix
    ./binary-caches.nix
    ./trust.nix
    ./autoupdate.nix
    ./update.nix
    ./roudix-update.nix
    ./user-flake.nix
  ];
}
