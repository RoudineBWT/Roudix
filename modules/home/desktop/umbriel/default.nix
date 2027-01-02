{ lib, pkgs, inputs, osConfig, ... }:
let
  shellType = osConfig.roudix.desktop.shell or "noctalia";
  isNoctalia = shellType == "noctalia";
  isDms      = shellType == "dms";
  isPollen   = shellType == "pollen";

  dp = import ../../../desktop-pkgs.nix {
    inherit pkgs inputs;
    latest = osConfig.roudix.desktop.latest;
  };

  terminalCmd = osConfig.roudix.terminal or "ghostty";
  fileManagerCmd = osConfig.roudix.fileManager or "nautilus";

  browserDefault = osConfig.roudix.browser.default or null;
  browserCmd     = osConfig.roudix.browser.command or null;
  browserList    = osConfig.roudix.browser.commands or [ ];
  extraBrowsers  = lib.filter (b: b.name != browserDefault) browserList;
  integrationApps = import ../_integration-apps.nix { inherit pkgs osConfig; };
in
{
  imports = [
    inputs.umbriel.homeModules.default
    ../../theming/mangohud.nix
    ../../theming/papirus-icon.nix
    ../../theming/tela-icon.nix
  ]
  # The _foo.nix files set programs.umbriel.settings.* directly (no
  # lib.mkIf), so they're only imported when umbriel is the active
  # compositor, to avoid touching umbriel settings on a host using a
  # different desktop. LISTS (window_rule/layer_rule) and the include
  # merge automatically across these files via the module system — no
  # manual merging needed here.
  ++ lib.optionals (osConfig.roudix.desktop.type == "umbriel") [
    ./_general.nix
    ./_appearance.nix
    ./_animation.nix
    ./_input.nix
    ./_layout.nix
    ./_output.nix
    ./_binds.nix
    ./_rules.nix
    ./_cursor-fx-gaming.nix
    ./_liquid-glass.nix
  ]
  ++ lib.optionals (osConfig.roudix.desktop.type == "umbriel" && isNoctalia) [
    ./_binds-noctalia.nix
    ./_include-noctalia.nix
    # Opt-in live cursor reload — read the header of that file first:
    # ./_include-cursor.nix
  ]
  # Dux Shell (DMS): systemd user service (enabled in
  # modules/system/desktop/umbriel.nix), also started from the autostart in
  # _general.nix. It has no live Umbriel include (no noctalia.toml equivalent).
  ++ lib.optionals (osConfig.roudix.desktop.type == "umbriel" && isDms) [
    ./_binds-dms.nix
    ./_rules-dms.nix
  ]
  # Pollen: its desktop is started by the Pollen session (systemd), so there is
  # no autostart entry in _general.nix.
  ++ lib.optionals (osConfig.roudix.desktop.type == "umbriel" && isPollen) [
    ./_binds-pollen.nix
  ];

  config = lib.mkIf (osConfig.roudix.desktop.type == "umbriel") {

    # ── Noctalia (shell) ─────────────────────────────────────────────────
    programs.noctalia = lib.mkIf isNoctalia {
      enable = true;
      package = null;
    };

    programs.umbriel = {
      enable = true;
      package = lib.mkIf isPollen osConfig.programs.umbriel.package;
    };
    # The HM module's own default (the flake package) applies, except with
    # Pollen: that default would shadow Pollen's Umbriel in the user profile.

    # ── Terminal / browser / files resolved from roudix.* ──────────
    # Same key ("Mod+Return" etc.) as in _binds.nix: attrsOf merges per
    # bind, so lib.mkForce makes this value win (same principle as a
    # local.nix override).
    programs.umbriel.settings.keybinds = {
      "Mod+Return" = lib.mkForce "spawn ${terminalCmd}";
      "Mod+E" = lib.mkForce "spawn ${fileManagerCmd}";
    }
    // lib.optionalAttrs (browserCmd != null) {
      "Mod+B" = lib.mkForce "spawn ${browserCmd}";
    }
    // (lib.listToAttrs (lib.imap1 (i: b: {
      name = "Mod+Ctrl+Alt+${toString i}";
      value = "spawn ${b.command}";
    }) extraBrowsers));

    # ── Packages ─────────────────────────────────────────────────────────
    home.packages = integrationApps.desktopApps ++ (with pkgs; [
      awww
      # Umbriel now uses wlroots' native Xwayland (needs `Xwayland` on PATH).
      # xwayland-satellite is only kept for a nixpkgs umbriel that predates
      # that switch.
      xwayland
      playerctl
      wl-clipboard
      pwvucontrol
      kdePackages.qtmultimedia
      mpvpaper

      grim
      slurp

      # mission-center
      gpu-screen-recorder

      nwg-look
      adw-gtk3
      papirus-folders

      qt6Packages.qt6ct
      libsForQt5.qt5ct

      gvfs
      cava
    ])
    ++ lib.optionals isNoctalia [
      dp.noctalia
    ];
  };
}
