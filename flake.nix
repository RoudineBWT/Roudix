{
  description = "Roudix — NixOS configuration tuned for gaming & creating";

  # ── Binary caches ───────────────────────────────────────
  nixConfig = {
    extra-substituters = [
      "https://cache.lantian.pub/lantian"
      "https://noctalia.cachix.org"
      "https://prismlauncher.cachix.org"
      "https://nix-community.cachix.org"
      "https://roudix.cachix.org"
      "https://nix-cache.tokidoki.dev/tokidoki"
      "https://nyx-cache.chaotic.cx/"
      "https://niri-epireyn.cachix.org"
      "https://hyprland.cachix.org"
      "https://umbriel.cachix.org"
      "https://sonora.cachix.org"
      "https://cache.nixos-cuda.org"
      "https://nix-cache.duxlabs.dev"
    ];
    extra-trusted-public-keys = [
      "niri-epireyn.cachix.org-1:tlVyFN7CtsDT+ZcLPS+ekFWeT1X6X4OqvWqbBMyIzFA="
      "lantian:WVGO7vsRMSEN+h7Lp7kv6SAmrkEXgUGbbXm7jMDjBuQ="
      "noctalia.cachix.org-1:pCOR47nnMEo5thcxNDtzWpOxNFQsBRglJzxWPp3dkU4="
      "prismlauncher.cachix.org-1:9/n/FGyABA2jLUVfY+DEp4hKds/rwO+SCOtbOkDzd+c="
      "nix-community.cachix.org-1:mB9FSh9qf2dCimDSUo8Zy7bkq5CX+/rkCWyvRCYg3Fs="
      "roudix.cachix.org-1:h5EnhsXw4Mr6pLUpZIalE8SlfH1kKXgvPFvl+yrTAaQ="
      "tokidoki:MD4VWt3kK8Fmz3jkiGoNRJIW31/QAm7l1Dcgz2Xa4hk="
      "nyx-cache.chaotic.cx:dJxTrgMC3V3cFfyIiBQDQorG6k1LsqurH/srpMSq7qk="
      "hyprland.cachix.org-1:a7pgxzMz7+chwVL3/pzj6jIBMioiJM7ypFP8PwtkuGc="
      "umbriel.cachix.org-1:JfNq/2yg2S6D6z4Z2dVSZrZlDPQTKtexB6GAVLD98nw="
      "sonora.cachix.org-1:qbPeDsvZPbwUWHpQS5Oe0bjz5oHAVscHem+MCzwrc9Q="
      "cache.nixos-cuda.org:74DUi4Ye579gUqzH4ziL9IyiJBlDpMRn9MBN8oNan9M="
      "dux-1:lrBykuzHKu9F6WsCbK83C9/uOrfqUY1kflRZtrUcMF0="
    ];
  };


  inputs = {
    # AppStream catalog (icons, categories, screenshots) for nixpkgs — used by roudix-store
    nixos-appstream-data = {
      url = "github:vlinkz/nixos-appstream-data";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    # Roudix icon theme (Roudix / Roudix-Light): built by that repo's CI and
    # pushed to roudix.cachix.org. No `inputs.nixpkgs.follows` on purpose: the
    # store path then matches what CI built, so it is substituted from the
    # cache instead of being rebuilt here.
    roudix-icon-theme.url = "github:RoudineBWT/roudix-icon-theme";

    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

    # Fresher nixpkgs, used ONLY for the nixpkgs-sourced kernels (zen,
    # nixpkgs-*, xanmod-*) when hardware.myKernelSource is set to "master"
    # or "staging-next" (see modules/system/boot/kernel.nix). The rest of the
    # system keeps following `nixpkgs` above — no `follows` here on purpose.
    nixpkgs-master.url = "github:NixOS/nixpkgs/master";
    nixpkgs-staging-next.url = "github:NixOS/nixpkgs/staging-next";

    nixpkgs-stable.url = "github:NixOS/nixpkgs/nixos-26.11";

    chaotic.url = "github:chaotic-cx/nyx/nyxpkgs-unstable";

    niri = {
      url = "github:epireyn/niri-flake";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    home-manager = {
      url = "github:nix-community/home-manager";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    noctalia = {
      url = "github:noctalia-dev/noctalia/cachix";
      #inputs.nixpkgs.follows = "nixpkgs";
    };

    noctalia-greeter = {
      url = "github:noctalia-dev/noctalia-greeter";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    # Luciole — native Wayland file manager from the Noctalia family. One of
    # the roudix.fileManager choices, offered ONLY with roudix.desktop.shell =
    # "noctalia" (assertion in modules/system/apps/utilities/filemanager.nix).
    # No `nixpkgs.follows` on purpose: its package overrides gdk-pixbuf /
    # librsvg against the glycin version of the nixpkgs it pins, so it must
    # build with that revision.
    luciole = {
      url = "github:noctalia-dev/luciole/cachix";
    };

    caelestia-shell = {
         url = "github:caelestia-dots/shell";
         inputs.nixpkgs.follows = "nixpkgs";
       };

    dms ={
        url = "github:duxlabs-dev/dux-shell";
        inputs.nixpkgs.follows = "nixpkgs";
  };

  dank-greeter = {
    url = "github:duxlabs-dev/dux-greeter";
    inputs.nixpkgs.follows = "nixpkgs";
  };

  # Dux Files (roudix.fileManager = "dux-files", DMS shell only). Only used
  # with roudix.desktop.latest.dms = true, otherwise nixpkgs' package.
  dux-files = {
    url = "github:duxlabs-dev/dux-files";
    inputs.nixpkgs.follows = "nixpkgs";
  };

    # xddxdd CachyOS kernels (AMD/Intel/VM hosts). `release` = last build
    # present in the binary cache. No `nixpkgs.follows` on purpose: the
    # `pinned` overlay must use the nixpkgs revision the kernels were built
    # with, otherwise cache misses / patch-vs-kernel version mismatches.
    nix-cachyos-kernel = {
      url = "github:xddxdd/nix-cachyos-kernel/release";
    };

    zen-browser = {
      url = "github:0xc000022070/zen-browser-flake";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    spicetify-nix = {
      url = "github:Gerg-L/spicetify-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    # Only pkgs/decky-loader is used from this (see gamescope-session.nix),
    # never its overlay/modules, which redefine gamescope/steam/mesa. Safe to
    # follow our nixpkgs: Jovian's own flake pins nixos-unstable too, same
    # channel as ours. `nix flake update jovian` bumps it, no sha to
    # hand-maintain like GLF-OS' fetchTarball does.
    jovian = {
      url = "github:Jovian-Experiments/Jovian-NixOS";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    nix-flatpak = {
      url = "github:gmodena/nix-flatpak";
    };

    plasma-manager = {
      url = "github:nix-community/plasma-manager";
      inputs.nixpkgs.follows = "nixpkgs";
      inputs.home-manager.follows = "home-manager";
    };

    # Brave channels (incl. Origin), Ardia, Helium and Vivaldi
    roudix-browser = {
      url = "github:RoudineBWT/Roudix-browser";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    # Personal flakes. Empty by default; /etc/roudix-user replaces it
    # (modules/system/nix/user-flake.nix).
    roudix-user.url = "path:./user-flake";

    roudix-caches = {
      url = "github:RoudineBWT/Roudix-caches";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    nix-gaming-edge = {
       url = "github:powerofthe69/nix-gaming-edge/nightly";
       inputs.nixpkgs.follows = "nixpkgs";
    };
    betterbird-nix = {
      url = "github:TheAnachronism/betterbird-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    # Cressida — native C++ / Wayland chat client (unofficial Discord client).
    # Only used by roudix.apps.cressida.enable. No `nixpkgs.follows` on
    # purpose: its docs ask to keep the nixpkgs it pins for its build
    # dependencies (C++23 toolchain, libzstd, ...).
    cressida = {
      url = "github:Ly-sec/Cressida";
    };
    mango = {
        url = "github:mangowm/mango";
        inputs.nixpkgs.follows = "nixpkgs";
      };

      umbriel = {
        url = "github:noctalia-dev/umbriel/cachix";
      };

    # Pollen (github:noctalia-dev/pollen): desktop built around its own copy
    # of Umbriel (compositor, shell, lock screen, settings). Only used with
    # roudix.desktop.shell = "pollen", which requires the umbriel desktop.
    # No binary cache: it is built locally.
    pollen = {
      url = "github:noctalia-dev/pollen";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    # Sonora — native (Rust/GPUI) music client: Spotify, YouTube Music, Apple
    # Music, Deezer, Subsonic... One of the roudix.musicPlayer choices. No
    # `nixpkgs.follows` on purpose: its default package is a prebuilt release
    # binary, and its source build pins its own Rust toolchain.
    sonora ={
      url = "github:sonorahq/sonora/stable";
    };

    # BedrockOnLinux — launcher for Minecraft Bedrock (Windows build, via
    # WineGDK) with real Xbox sign-in, Friends and Realms. Only used by
    # roudix.gaming.apps.bedrock.enable. Follows our nixpkgs as its README
    # recommends: the package is only the launcher wrapper, the Wine engine
    # and the game are downloaded at first launch.
    bedrock-on-linux = {
      url = "github:Wyze3306/BedrockOnLinux";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    # EAC Linux v2 boot path: a separate "NixOS EAC" boot entry running a
    # Fedora/Bazzite-signed kernel (modules/system/boot/secure-boot.nix,
    # docs/secure-boot-eac.md). Pinned to a commit on purpose — it writes to
    # the ESP and the firmware boot entries, so it only moves when we bump it
    # after reading the diff. It stays inert unless roudix.boot.eac.enable.
    roudix-eac = {
      url = "github:RoudineBWT/roudix-eac";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    # Secure Boot for roudix.boot.bootloader = "systemd-boot" (signed UKIs +
    # signed systemd-boot, keys managed with sbctl). Inert unless
    # roudix.boot.secureBoot.enable with systemd-boot
    # (modules/system/boot/secure-boot.nix).
    lanzaboote = {
      url = "github:nix-community/lanzaboote";
      inputs.nixpkgs.follows = "nixpkgs";
    };

    roudix-wallpapers = {
      url = "github:RoudineBWT/roudix-wallpapers";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  outputs = inputs @ { self, nixpkgs, ... }:
  let
    system = "x86_64-linux";
    pkgs = nixpkgs.legacyPackages.${system};

    # Roudix's own apps. Passed to every module through specialArgs (same
    # names as before) and also exposed as `packages.${system}.*` below, so
    # e.g. `nix build .#roudix-disk` works.
    roudixIconTheme = inputs.roudix-icon-theme.packages.${system}.default;
    # Window host shared by the Noctalia versions of the Roudix apps.
    roudix-ui-host = pkgs.callPackage ./pkgs/roudix-ui {
      pollen-toolkit = inputs.pollen.packages.${system}.pollen-toolkit;
      pollenSrc = inputs.pollen;
    };
    roudixPkgs = {
      roudixSwitcher = pkgs.callPackage ./pkgs/roudix-switcher {
        roudix-icon-theme = roudixIconTheme;   # live folder preview on its "Icon Theme" page
      };
      roudix-switcher-noctalia = pkgs.callPackage ./pkgs/roudix-switcher/noctalia.nix {
        roudix-icon-theme = roudixIconTheme;
        inherit roudix-ui-host;
      };
      roudixBranding = pkgs.callPackage ./pkgs/roudix-branding {
        wallpapers = "${inputs.roudix-wallpapers}/wallpapers";
      };
      roudix-hardware = pkgs.callPackage ./pkgs/roudix-hardware {
        scxctl = inputs.roudix-caches.packages.${system}.scxctl;
      };
      roudix-hardware-noctalia = pkgs.callPackage ./pkgs/roudix-hardware/noctalia.nix {
        scxctl = inputs.roudix-caches.packages.${system}.scxctl;
        inherit roudix-ui-host;
      };
      roudix-firewall = pkgs.callPackage ./pkgs/roudix-firewall {};
      roudix-samba = pkgs.callPackage ./pkgs/roudix-samba {};
      # Same app drawn with the Noctalia team's toolkit (pkgs/roudix-ui). Picked by modules/home/common.nix.
      roudix-samba-noctalia = pkgs.callPackage ./pkgs/roudix-samba/noctalia.nix {
        inherit roudix-ui-host;
      };
      roudix-firewall-noctalia = pkgs.callPackage ./pkgs/roudix-firewall/noctalia.nix {
        inherit roudix-ui-host;
      };
      roudix-transfer = pkgs.callPackage ./pkgs/roudix-transfer {};
      roudix-transfer-noctalia = pkgs.callPackage ./pkgs/roudix-transfer/noctalia.nix {
        inherit roudix-ui-host;
      };
      roudix-disk = pkgs.callPackage ./pkgs/roudix-disk {};
      roudix-disk-noctalia = pkgs.callPackage ./pkgs/roudix-disk/noctalia.nix {
        inherit roudix-ui-host;
      };
      roudixWelcome = pkgs.callPackage ./pkgs/roudix-welcome {};
      roudix-welcome-noctalia = pkgs.callPackage ./pkgs/roudix-welcome/noctalia.nix {
        inherit roudix-ui-host;
      };
      roudixConfig = pkgs.callPackage ./pkgs/roudix-config {};
      roudix-store-noctalia = pkgs.callPackage ./pkgs/roudix-store/noctalia.nix {
        inherit roudix-ui-host;
        nixos-appstream-data = inputs.nixos-appstream-data.packages.${system}.appstream-data;
      };
      roudix-cursor = pkgs.callPackage ./pkgs/roudix-cursor {};
      roudix-icon-theme = roudixIconTheme;
      roudixStore = pkgs.callPackage ./pkgs/roudix-store {
        nixos-appstream-data = inputs.nixos-appstream-data.packages.${system}.appstream-data;
      };
    };

    # username is NOT here anymore: it's per-host, read from
    # hosts/<hostName>/username.nix (gitignored). Base args shared by
    # every host — each mkHost call adds its own `username`.
    baseSpecialArgs = {
      inherit inputs;
      # inputs declared in /etc/roudix-user/flake.nix
      userInputs = inputs.roudix-user.inputs or { };
      dotfiles = self + /dotfiles;
    } // roudixPkgs;

    # ── Host builder ──────────────────────────────────────────────────────
    # One host = one directory under ./hosts/<hostName>/ containing:
    #   configuration.nix          (tracked — networking.hostName + option
    #                                overrides for this machine)
    #   local.nix                  (gitignored — personal tweaks, optional)
    #   username.nix                (gitignored — create with:
    #                                echo '"yourusername"' > hosts/<hostName>/username.nix)
    #   hardware-configuration.nix  (gitignored — from nixos-generate-config)
    # `nixosConfigurations.<hostName>` is what roudix.autoupdate.flakeAttr
    # must match on that machine (see modules/system/nix/autoupdate.nix).
    mkHost = hostName:
      let
        usernameFile = ./hosts + "/${hostName}/username.nix";
        # username.nix is gitignored and machine-local: a clear message beats
        # the raw "path does not exist" evaluation error on a fresh install.
        username =
          if builtins.pathExists usernameFile then import usernameFile
          else throw ''
            Roudix: hosts/${hostName}/username.nix is missing.
            Create it with:  echo '"yourusername"' > hosts/${hostName}/username.nix
            (use `nixos-rebuild --flake path:.#${hostName}` so Nix also sees gitignored files)
          '';
        specialArgs = baseSpecialArgs // { inherit username; };
      in
      nixpkgs.lib.nixosSystem {
        inherit system specialArgs;
        modules = [
          inputs.niri.nixosModules.niri
          inputs.dms.nixosModules.dank-material-shell
          inputs.noctalia-greeter.nixosModules.default
          inputs.dank-greeter.nixosModules.default
          inputs.nix-flatpak.nixosModules.nix-flatpak
          inputs.mango.nixosModules.mango
          inputs.chaotic.nixosModules.default
          inputs.roudix-eac.nixosModules.default
          inputs.lanzaboote.nixosModules.lanzaboote
          (./hosts + "/${hostName}/configuration.nix")
          ./version.nix
          ./branding.nix
          inputs.home-manager.nixosModules.home-manager
          {
            home-manager.useGlobalPkgs = true;
            home-manager.useUserPackages = true;
            home-manager.backupFileExtension = "bak";
            home-manager.overwriteBackup = true;
            home-manager.extraSpecialArgs = specialArgs;
            # per-user Flatpaks (roudix.store.flatpaksUser / flatpaksUserBeta)
            home-manager.sharedModules = [ inputs.nix-flatpak.homeManagerModules.nix-flatpak ];
            home-manager.users.${username} = { lib, ... }: {
              imports = [
                ./modules/home/common.nix
                ./modules/home/desktop
              ] ++ lib.optional (builtins.pathExists ./modules/home/local.nix) ./modules/home/local.nix;
            };
          }
        ];
      };
  in
  {
    # ── Every directory under ./hosts/ becomes a nixosConfigurations
    # attribute automatically — add a host by creating hosts/<name>/, no
    # edit to this file needed. (Use 'roudix-switch <de>' to change desktop
    # environment on the machine you're on.)
    nixosConfigurations =
      let
        hostDirs = builtins.readDir ./hosts;
        hostNames = builtins.attrNames (nixpkgs.lib.filterAttrs (_: type: type == "directory") hostDirs);
      in
      nixpkgs.lib.genAttrs hostNames mkHost;

    # Roudix apps as buildable outputs: `nix build .#roudix-disk`
    packages.${system} = roudixPkgs;

    # `nix flake check`: every Roudix app must build. (Host configurations are
    # deliberately not checked here: their username.nix / hardware-configuration.nix
    # are machine-local — CI evaluates them through scripts/ci-stubs.sh.)
    checks.${system} = roudixPkgs;

    # `nix develop` — the tools behind `just ci` (and the installer's gettext
    # workflow), pinned by this flake, so contributors install nothing by hand.
    devShells.${system}.default =
      pkgs.mkShell {
        packages = with pkgs; [
          just          # task runner: `just` lists the tasks
          git
          python3
          ruff          # `just py`
          statix        # `just lint`
          deadnix       # `just lint`
          shellcheck    # installer + scripts
          gettext       # xgettext / msgmerge / msgfmt: `just i18n-*`
        ];
        shellHook = ''
          echo "Roudix dev shell — type 'just' to list the tasks"
        '';
      };
  };
}
