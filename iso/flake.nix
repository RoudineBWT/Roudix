{
  description = "Roudix ISO — Live installer with roudix-installer (GTK4 + disko)";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    disko.url = "github:nix-community/disko";
    disko.inputs.nixpkgs.follows = "nixpkgs";
    roudix-installer.url = "path:./roudix-installer";
    # Same input as the main flake (built by its CI, cached on roudix.cachix.org).
    roudix-icon-theme.url = "github:RoudineBWT/roudix-icon-theme";
    roudix-wallpapers = {
      url = "github:RoudineBWT/roudix-wallpapers";
      flake = false;
    };
  };

  outputs = { self, nixpkgs, disko, roudix-installer, roudix-wallpapers, roudix-icon-theme }:
    let
      system = "x86_64-linux";
    in
    {
      nixosConfigurations.roudix-iso = nixpkgs.lib.nixosSystem {
        inherit system;
        specialArgs = {
          # ./roudix-cfg is the main repo, embedded here by the workflow's
          # rsync — pkgs/roudix-branding lives at the repo root, not under
          # iso/, hence the path through roudix-cfg.
          roudixBranding = nixpkgs.legacyPackages.${system}.callPackage ./roudix-cfg/pkgs/roudix-branding { wallpapers = "${roudix-wallpapers}/wallpapers"; };
          # gnome.nix also needs the Roudix cursor theme (pkgs/roudix-cursor).
          roudix-cursor = nixpkgs.legacyPackages.${system}.callPackage ./roudix-cfg/pkgs/roudix-cursor {};
          # icon-theme.nix (imported through branding.nix) lists the Roudix icon
          # theme among the curated choices (github:RoudineBWT/roudix-icon-theme).
          roudix-icon-theme = roudix-icon-theme.packages.${system}.default;
          # gnome.nix (imported below) expects an "inputs" arg; empty dummy
          # since we don't need the main flake's inputs here.
          inputs = {};
          inherit roudix-installer disko;
        };
        modules = [
          "${nixpkgs}/nixos/modules/installer/cd-dvd/installation-cd-graphical-gnome.nix"
          "${nixpkgs}/nixos/modules/installer/cd-dvd/channel.nix"
          ./iso-configuration.nix
        ];
      };

      packages.x86_64-linux.iso =
        self.nixosConfigurations.roudix-iso.config.system.build.isoImage;
    };
}
