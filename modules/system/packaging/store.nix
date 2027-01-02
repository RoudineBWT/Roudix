# Written by roudix-store into a managed block of hosts/<host>/local.nix
# (already gitignored); you can also edit these lists by hand.
#
#   roudix.store.systemPackages : nixpkgs attribute names installed system-wide
#                                 (e.g. "htop", "kdePackages.kate")
#   roudix.store.flatpaks       : Flathub app ids handed to nix-flatpak, system-wide
#                                 (e.g. "org.mozilla.firefox"); needs roudix.flatpak.enable
#   roudix.store.flatpaksBeta   : same, from the flathub-beta remote
#   roudix.store.flatpakRemotes : extra Flatpak remotes (name -> { url; label; }) the store should offer
#   roudix.store.systemFlakePackages : "<flake>#<attr>" references installed system-wide, taken
#                                 from the flake inputs' `packages.<system>.<attr>`
#                                 (e.g. "roudix-caches#faugus", "roudix-browser#brave-nightly")
#   roudix.store.flakeSources   : which flake inputs the store offers, and how (see below). The
#                                 resulting catalog is written to /etc/roudix-store/flake-catalog.json,
#                                 which roudix-store reads: it never has to evaluate a flake itself.
#
# The per-user Flatpak lists (roudix.store.flatpaksUser / flatpaksUserBeta) live in
# modules/home/apps/store.nix (nix-flatpak's Home Manager module).
#
# A nixpkgs name that no longer exists in the locked nixpkgs is skipped with a
# warning instead of breaking the whole rebuild.
{ config, lib, pkgs, inputs, ... }:
let
  cfg = config.roudix.store;
  system = pkgs.stdenv.hostPlatform.system;
  resolve = name:
    let r = builtins.tryEval (lib.attrByPath (lib.splitString "." name) null pkgs);
    in if r.success && r.value != null
       then r.value
       else lib.warn "roudix-store: '${name}' not found in nixpkgs, skipped" null;

  # "<flake>#<attr>" -> inputs.<flake>.packages.<system>.<attr>
  # inputs that were merged into another one: refs already written in local.nix keep working
  renamedInputs = { brave = "roudix-browser"; helium = "roudix-browser"; };

  resolveFlake = ref:
    let
      raw = lib.splitString "#" ref;
      parts = [ (renamedInputs.${lib.head raw} or (lib.head raw)) ] ++ lib.tail raw;
      r = builtins.tryEval (lib.attrByPath [ (lib.elemAt parts 0) "packages" system (lib.elemAt parts 1) ] null inputs);
    in if lib.length parts == 2 && r.success && r.value != null
       then r.value
       else lib.warn "roudix-store: '${ref}' not found in the flake inputs, skipped" null;

  # ── catalog of the flake packages offered by the store ────────────────
  flakeSet = flake: lib.attrByPath [ flake "packages" system ] { } inputs;
  isPkg = p: let r = builtins.tryEval (lib.isDerivation p); in r.success && r.value;
  offeredAttrs = flake: spec:
    lib.filter
      (attr:
        isPkg (flakeSet flake).${attr}
        && !(lib.elem attr spec.exclude)
        && (spec.only == [ ] || lib.elem attr spec.only)
        && (attr != "default" || spec.names ? default))
      (lib.attrNames (flakeSet flake));
  entryFor = flake: spec: attr:
    let
      p = (flakeSet flake).${attr};
      value = {
        inherit attr;
        pname = lib.getName p;
        version = p.version or "";
        description = p.meta.description or "";
        homepage = let h = p.meta.homepage or ""; in if builtins.isList h then (if h == [ ] then "" else builtins.head h) else h;
        mainProgram = p.meta.mainProgram or "";
        # store path, to tell "installed" from "same name in nixpkgs"; context dropped so the
        # catalog never makes the system build depend on these packages
        out = builtins.unsafeDiscardStringContext p.outPath;
        alias = spec.aliases.${attr} or "";
        name = spec.names.${attr} or "";
      };
      r = builtins.tryEval (builtins.deepSeq value value);  # a broken package never breaks the rebuild
    in if r.success then r.value else null;
  # ── extra Flatpak remotes: roudix.store.flatpakRemotes, plus the `roudixStore.flatpakRemotes`
  # attribute (name -> { url; label? }) any offered flake input may export, so a flake can bring
  # its own repositories along with its packages
  flakeRemotes = lib.foldl' (acc: flake:
    let
      r = builtins.tryEval (lib.attrByPath [ flake "roudixStore" "flatpakRemotes" ] { } inputs);
      ok = r.success && builtins.isAttrs r.value;
    in acc // (if ok then lib.mapAttrs (_: v: { url = v.url or ""; label = v.label or ""; }) r.value else { }))
    { } (lib.attrNames allSources);
  allRemotes = flakeRemotes // cfg.flatpakRemotes;
  # ── flake inputs found by themselves: any input with `packages.<system>` that is not listed in
  # flakeSources nor in ignoreInputs is offered too (label = input name, every derivation), so a
  # repo added to flake.nix shows up in the store without touching this module
  autoSources = lib.optionalAttrs cfg.autoDiscoverInputs (lib.listToAttrs (map
    (n: lib.nameValuePair n { label = ""; only = [ ]; exclude = [ ]; aliases = { }; names = { }; })
    (lib.filter
      (n: n != "self" && !(cfg.flakeSources ? ${n}) && !(lib.elem n cfg.ignoreInputs)
          && (let r = builtins.tryEval (lib.attrNames (flakeSet n) != [ ]); in r.success && r.value))
      (lib.attrNames inputs))));
  allSources = autoSources // cfg.flakeSources;
  flakeCatalog = {
    version = 1;
    inherit system;
    flakes = lib.mapAttrs
      (flake: spec: {
        label = if spec.label != "" then spec.label else flake;
        packages = lib.filter (e: e != null) (map (entryFor flake spec) (offeredAttrs flake spec));
      })
      allSources;
  };
in
{
  options.roudix.store = {
    systemPackages = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      example = [ "htop" "kdePackages.kate" ];
      description = "nixpkgs attribute names installed system-wide (managed by roudix-store).";
    };
    systemFlakePackages = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      example = [ "roudix-caches#faugus" ];
      description = "\"<flake>#<attr>\" references from the flake inputs installed system-wide (managed by roudix-store).";
    };
    flakeSources = lib.mkOption {
      description = ''
        Flake inputs whose `packages.<system>` the store offers next to nixpkgs. An app that also
        exists in nixpkgs (same attribute, or listed in `aliases`) is not duplicated: it gets one
        more entry in its Source chooser.
      '';
      default = { };
      type = lib.types.attrsOf (lib.types.submodule {
        options = {
          label = lib.mkOption { type = lib.types.str; default = ""; description = "Name shown in the Source chooser (defaults to the input name)."; };
          only = lib.mkOption { type = lib.types.listOf lib.types.str; default = [ ]; description = "Offer only these attributes (empty = every derivation)."; };
          exclude = lib.mkOption { type = lib.types.listOf lib.types.str; default = [ ]; description = "Attributes never offered (libraries, tools, internals)."; };
          aliases = lib.mkOption { type = lib.types.attrsOf lib.types.str; default = { }; description = "flake attribute -> nixpkgs attribute it is a variant of."; };
          names = lib.mkOption { type = lib.types.attrsOf lib.types.str; default = { }; description = "flake attribute -> display name (needed to offer `default`)."; };
        };
      });
    };
    autoDiscoverInputs = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        Offer every flake input that exports `packages.<system>` in the store, even when it is not in
        `flakeSources` (label = input name). Add an input to flake.nix and its apps appear after the
        next switch. List the inputs that are not apps (shells, kernels, libraries) in `ignoreInputs`,
        or tune one with `flakeSources.<input>`.
      '';
    };
    ignoreInputs = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      description = "Flake inputs never offered by the automatic discovery.";
    };
    featuredUrl = lib.mkOption {
      type = lib.types.str;
      default = "";
      example = "https://raw.githubusercontent.com/<user>/<repo>/main/featured.json";
      description = ''
        https URL of a featured.json (see pkgs/roudix-store/featured.example.json) that decides which apps
        the store's welcome page puts forward. The store fetches it at most once a day, keeps a copy in
        ~/.cache/roudix-store and falls back to its built-in list when offline. Empty: built-in list only.
      '';
    };
    flatpakRemotes = lib.mkOption {
      description = ''
        Extra Flatpak remotes (besides Flathub and Flathub Beta). They are added through nix-flatpak
        (needs roudix.flatpak.enable) and listed in /etc/roudix-store/flatpak-remotes.json, so the store
        offers their apps. Remotes you add by hand with `flatpak remote-add` are picked up without this.
        A flake input offered in `flakeSources` can also export `roudixStore.flatpakRemotes` with the same shape.
      '';
      default = { };
      example = { flathub-nightly = { url = "https://example.org/nightly.flatpakrepo"; label = "Nightly"; }; };
      type = lib.types.attrsOf (lib.types.submodule {
        options = {
          url = lib.mkOption { type = lib.types.str; description = "URL of the .flatpakrepo file (or of the repository)."; };
          label = lib.mkOption { type = lib.types.str; default = ""; description = "Name shown in the Source chooser (defaults to the remote name)."; };
        };
      });
    };
    flatpaks = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      example = [ "org.mozilla.firefox" ];
      description = "Flathub application ids installed system-wide through nix-flatpak (managed by roudix-store).";
    };
    flatpaksBeta = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ ];
      example = [ "org.mozilla.firefox" ];
      description = "flathub-beta application ids installed system-wide through nix-flatpak (managed by roudix-store).";
    };
  };

  config = lib.mkMerge [
    {
      environment.systemPackages =
        lib.filter (p: p != null) (map resolve cfg.systemPackages)
        ++ lib.filter (p: p != null) (map resolveFlake cfg.systemFlakePackages);

      # Quick installs run `nix profile add <flake>#<attr>`: pin each offered flake input in the registry
      # so that resolves to the revision this system uses (nixpkgs is already pinned by NixOS itself)
      nix.registry = lib.mapAttrs (n: _: { flake = lib.mkDefault inputs.${n}; })
        (lib.filterAttrs (n: _: inputs ? ${n}) allSources);

      # inputs that are infrastructure, not apps (a user's list is added to these)
      roudix.store.ignoreInputs = [
        "nixpkgs" "nixpkgs-master" "nixpkgs-staging-next" "nixpkgs-stable" "nixos-appstream-data"
        "chaotic" "niri" "home-manager" "noctalia" "noctalia-greeter" "luciole" "caelestia-shell"
        "dms" "dank-greeter" "dux-files" "nix-cachyos-kernel" "spicetify-nix" "nix-flatpak" "plasma-manager"
        "jovian" "lanzaboote" "pollen"
      ];

      environment.etc."roudix-store/featured-url" = lib.mkIf (cfg.featuredUrl != "") { text = cfg.featuredUrl + "\n"; };

      # the flakes Roudix proposes in the store (add yours with roudix.store.flakeSources.<input>)
      # field by field at default priority: overriding `exclude` of one flake keeps its label and aliases
      roudix.store.flakeSources = lib.mapAttrs (_: spec: lib.mapAttrs (_: lib.mkDefault) spec) {
        roudix-caches = {
          label = "Roudix-caches";
          exclude = [ "scxctl" ];  # scxctl backs roudix-scheduler
          aliases = { faugus = "faugus-launcher"; };
        };
        roudix-browser = {
          label = "Roudix Browser";
          exclude = [ "helium" ];  # same build as helium-tarball
          aliases = { brave-stable = "brave"; };
          names = { helium-tarball = "Helium"; helium-appimage = "Helium (AppImage)"; ardia = "Ardia"; ardia-nightly = "Ardia Nightly"; };
        };
        zen-browser = {
          label = "Zen Browser";
          only = [ "beta" "twilight" "twilight-official" ];
          names = { beta = "Zen Browser (beta)"; twilight = "Zen Browser (twilight)"; twilight-official = "Zen Browser (twilight official)"; };
        };
        betterbird-nix = { label = "Betterbird"; };
        nix-gaming-edge = {
          label = "nix-gaming-edge";
          # toolchain pieces, not apps (and the heaviest to evaluate); `hytale` is hytale-launcher again
          exclude = [ "mesa-git" "mesa32-git" "libdrm-git" "libdrm32-git" "wayland-protocols-git" "proton-cachyos" "protonv3" "hytale" ];
        };
        sonora = { label = "Sonora"; names = { default = "Sonora"; }; };
      };

      environment.etc."roudix-store/flake-catalog.json".text = builtins.toJSON flakeCatalog;
      environment.etc."roudix-store/flatpak-remotes.json" = lib.mkIf (allRemotes != { }) {
        text = builtins.toJSON { version = 1; remotes = allRemotes; };
      };
    }

    (lib.mkIf config.roudix.flatpak.enable {
      services.flatpak.remotes = lib.mapAttrsToList
        (name: spec: { inherit name; location = spec.url; })
        (lib.filterAttrs (n: s: s.url != "" && n != "flathub" && n != "flathub-beta") allRemotes);
      services.flatpak.packages =
        map (id: { appId = id; origin = "flathub"; }) cfg.flatpaks
        ++ map (id: { appId = id; origin = "flathub-beta"; }) cfg.flatpaksBeta;
    })

    (lib.mkIf ((cfg.flatpaks != [ ] || cfg.flatpaksBeta != [ ]) && !config.roudix.flatpak.enable) {
      warnings = [ "roudix-store: roudix.store.flatpaks / flatpaksBeta is set but roudix.flatpak.enable is false, so no Flatpak will be installed." ];
    })
  ];
}
