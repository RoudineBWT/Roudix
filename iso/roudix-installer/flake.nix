{
  description = "Roudix Installer — GTK4/libadwaita or terminal wizard + disko backend";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    disko.url = "github:nix-community/disko";
    disko.inputs.nixpkgs.follows = "nixpkgs";
  };

  outputs = { self, nixpkgs, disko }:
    let
      system = "x86_64-linux";
      pkgs = import nixpkgs { inherit system; };
    in
    {
      packages.${system}.default = pkgs.python3Packages.buildPythonApplication {
        pname = "roudix-installer";
        version = "0.1.0";
        src = ./.;
        format = "pyproject";

        # hicolor-icon-theme's setup hook is what actually runs
        # gtk-update-icon-cache over $out/share/icons/hicolor at build time —
        # without it the icon we copy in postInstall below is on disk but
        # never picked up by icon-name lookups.
        nativeBuildInputs = [
          pkgs.wrapGAppsHook4
          pkgs.gobject-introspection
          pkgs.hicolor-icon-theme
          pkgs.gettext          # msgfmt: po/*.po -> .mo (see preBuild)
        ];
        buildInputs = [ pkgs.gtk4 pkgs.libadwaita ];
        propagatedBuildInputs = [
          pkgs.python3Packages.pygobject3
        ];

        # Compile the translations (po/*.po) to .mo files *before* the wheel is
        # built, so setuptools packages them (pyproject.toml: package-data).
        # Wiping locale/ first drops any stale catalog from a local build.
        preBuild = ''
          rm -rf src/roudix_installer/locale
          for po in po/*.po; do
            lang=$(basename "$po" .po)
            mkdir -p "src/roudix_installer/locale/$lang/LC_MESSAGES"
            msgfmt --check -o "src/roudix_installer/locale/$lang/LC_MESSAGES/roudix-installer.mo" "$po"
          done
        '';

        # PEP 517 backend declared in pyproject.toml — required explicitly,
        # pypaBuildPhase otherwise can't import setuptools.build_meta.
        build-system = [ pkgs.python3Packages.setuptools ];

        # Runtime tools the wizard shells out to.
        # Each token must be its own list element: newer nixpkgs' makeCWrapper
        # rejects a single "--prefix PATH : ..." string ("Unknown argument").
        makeWrapperArgs = [
          "--prefix" "PATH" ":" "${pkgs.lib.makeBinPath [
            disko.packages.${system}.disko
            pkgs.parted
            pkgs.util-linux   # lsblk, and fallocate/mkswap/swapon for the temporary install swap
            pkgs.btrfs-progs  # `btrfs filesystem mkswapfile`: the same swap file on a btrfs target
            pkgs.xfsprogs     # mkfs.xfs: the XFS root layout (disko_gen.py)
            pkgs.nixos-install-tools
            pkgs.git          # "existing NixOS" mode clones the config (a minimal install may not ship git)
            pkgs.efibootmgr   # terminal wizard: other systems in the firmware boot menu -> Limine entries
            pkgs.i2c-tools    # RAM RGB: i2cdetect finds the SMBus
            pkgs.dmidecode    # RAM RGB: the memory part number (needs root)
          ]}"
        ];

        # Ship the app's own hicolor icon (data/icons/hicolor/...) alongside
        # the Python package — buildPythonApplication only installs the
        # importable package by default, so the icon theme tree needs an
        # explicit copy into $out/share for icon lookups (Icon=roudix-installer
        # in the .desktop entries) to resolve.
        postInstall = ''
          mkdir -p $out/share/icons
          cp -r data/icons/hicolor $out/share/icons/
        '';

        meta.mainProgram = "roudix-installer";
      };

      # Convenience app for `nix run .#` while iterating in a VM.
      apps.${system}.default = {
        type = "app";
        program = "${self.packages.${system}.default}/bin/roudix-installer";
      };
    };
}
