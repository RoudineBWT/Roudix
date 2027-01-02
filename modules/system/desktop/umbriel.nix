{ config, lib, pkgs, inputs, username, ... }:
let
  isUmbriel  = config.roudix.desktop.type == "umbriel";
  shellType  = config.roudix.desktop.shell or "noctalia";
  isDms      = shellType == "dms";
  isNoctalia = shellType == "noctalia";
  isPollen   = shellType == "pollen";
  pollen = (import ../../desktop-pkgs.nix { inherit pkgs inputs; }).pollen;
  isKdeIntegration = config.roudix.desktopIntegration == "kde";
  fp = config.roudix.filePicker;   # file picker follows roudix.fileManager
  # portals.conf of the Umbriel session (also the base of the Pollen one).
  portalConfig = {
    default = [ "umbriel" (if isKdeIntegration then "kde" else "gtk") ];
    "org.freedesktop.impl.portal.FileChooser" = fp.chain;
  } // lib.optionalAttrs isKdeIntegration {
    # gtk portal only for Settings: dark/light follows dconf
    # (color-scheme) instead of the KDE portal's kdeglobals (= light).
    "org.freedesktop.impl.portal.Settings" = [ "gtk" ];
  };
in
{
  imports = [ inputs.umbriel.nixosModules.default ];

  # ── User-facing options ────────────────────────────────────────────────
  options.roudix.umbriel = {
    scratchpadApps = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = ''
        Umbriel only. When true, chat apps (Discord/Telegram) and Spotify
        live in named scratchpads (hidden by default, shown/hidden with a
        shortcut, can be sent back in) instead of being pinned to a fixed
        output/workspace/position. When false (default), they stay tiled
        exactly as before — set this in local.nix if you want the
        scratchpad workflow instead.
      '';
    };

    effects = lib.mkOption {
      type = lib.types.enum [ "none" "roudix" "roudix-plus" "roudix-aurora" "roudix-wobbly" "roudix-logo" "roudix-logo-wobbly" "roudix-orbit" "roudix-full" "roudix-full-noctalia" "roudix-supernova" "roudix-supernova-noctalia" "sakura-overdrive" ];
      default = "roudix";
      description = ''
        Umbriel only. Shader/animation setup:
          "none"             : clean — no shaders and no animated effects at all.
                               Umbriel's built-in animations are used as they are.
          "roudix"           : subtle window in/out + scratchpad shaders (default).
          "roudix-plus"      : "roudix" + accent border, cursor halo and subtle
                               workspace/layer/focus transitions (original
                               shaders, light on the GPU). Follows the
                               Noctalia palette.
          "roudix-aurora"    : "roudix-plus" + flowing Peach/Maroon light around the
                               border through one thin Sakura-like stem (no comet),
                               tiny glints, faint inner glow and a zip of light
                               on focus. Follows Noctalia.
          "roudix-wobbly"    : "roudix-plus" + light jelly wobble on window
                               move/re-tile + spring physics while dragging.
          "roudix-logo"      : "roudix-plus" + windows open/close through the
                               Roudix logo shape (Mocha Peach/Maroon, fixed).
          "roudix-logo-wobbly": same + jelly wobble on move + drag physics.
          "roudix-orbit"     : "roudix-plus" with a "snowflake braid" border (two
                               interlaced strands, glints, comet + flare, inner
                               glow, light spill) + focus sweep.
          "roudix-full"      : everything — logo open/close, jelly wobble, aurora
                               border + focus zip, glide workspace switch and
                               light-sweep scratchpad (Mocha Peach/Maroon, fixed).
          "roudix-full-noctalia": same as "roudix-full" but the colors follow the
                               Noctalia palette (logo outline, aurora border,
                               cursor halo). Use it with the Noctalia shell.
          "roudix-supernova" : windows ignite from a star and implode into
                               embers, shockwave workspace switch, solar
                               corona border, stardust pointer wake (Roudix
                               oranges, fixed).
          "roudix-supernova-noctalia": same, with the Noctalia palette.
          "sakura-overdrive" : Ly-sec's full sakura/magical-girl suite — animated
                               border, screen and cursor effects and shader
                               animations on every event. Colors come from the
                               Noctalia palette, so use it with the Noctalia shell.
      '';
    };

    liquidGlass = lib.mkOption {
      type = lib.types.bool;
      default = false;
      description = ''
        Umbriel only. "Liquid glass" refraction behind Noctalia's bar, panels,
        dock, notifications and OSD. Needs translucent surfaces in Noctalia to
        be visible, and costs some GPU.
      '';
    };

    cursorEffect = lib.mkOption {
      type = lib.types.enum [ "default" "trail" "shake" "trail-shake" ];
      default = "default";
      example = "trail-shake";
      description = ''
        Umbriel only. Picks the cursor effect whatever the `effects` setup is
        (it replaces the setup's own cursor slot; "default" keeps it):
          "default"     : the cursor effect of the selected setup, if any.
          "trail"       : a comet trail that follows the pointer.
          "shake"       : Shake Grow (by Barrulus, MIT): shaking the mouse
                          reveals an arrow that grows with each back-and-forth
                          and shrinks away when you stop. It is drawn under the
                          real pointer, which Umbriel cannot scale.
          "trail-shake" : both.
        The trail follows Noctalia's palette (Roudix orange without it); Shake
        Grow has its own ice/cyan colours (kFill / kAccent in its shader).
        `disabledEffects = [ "cursor" ]` still switches it off.
      '';
    };

    cursorEffectOffInGames = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        Umbriel only. While a game is open (Steam/Proton, Heroic, Minecraft, or
        any window that declares content_type "game") the cursor effect is
        switched off, and restored when the last game closes. Umbriel has no
        per-window override for the cursor effect, so a small user service
        (roudix-cursor-fx-gaming) drives it over IPC. Does nothing when no
        cursor effect is selected.
      '';
    };

    disabledEffects = lib.mkOption {
      type = lib.types.listOf (lib.types.enum [
        "border" "window" "screen" "cursor"
        "transitions" "window-motion" "scratchpad"
      ]);
      default = [ ];
      example = [ "cursor" ];
      description = ''
        Umbriel only. Switch off parts of the selected `effects` setup without
        changing the setup itself (applied on top of it, whatever it is):
          "border"        : the animated border effect ([effects] border).
          "window"        : the per-window overlay effect ([effects] window).
          "screen"        : the full-screen effect ([effects] screen).
          "cursor"        : the cursor effect, e.g. the roudix-halo around the
                            pointer ([effects] cursor).
          "transitions"   : the workspace, layer and focus-border animation
                            effects (back to Umbriel's built-in animation).
          "window-motion" : window open/close/move shaders (logo, wobble) and
                            drag physics (back to the built-in fade).
          "scratchpad"    : the scratchpad show/hide shader.
        Note: Umbriel disables direct scanout on an output while a screen or
        cursor effect is shown on it, so "cursor" and "screen" are the ones to
        turn off if a game switches between composition and direct scanout.
      '';
    };
  };

  config = lib.mkIf isUmbriel (lib.mkMerge [ {
    warnings = lib.optional
      ((isDms || isPollen) && builtins.elem config.roudix.umbriel.effects [
        "roudix-plus" "roudix-aurora" "roudix-wobbly" "roudix-orbit"
        "roudix-full-noctalia" "roudix-supernova-noctalia" "sakura-overdrive"
      ])
      "roudix: roudix.umbriel.effects = \"${config.roudix.umbriel.effects}\" takes its colors from Noctalia's palette; with roudix.desktop.shell = \"${shellType}\" Noctalia's palette is not available. Prefer \"none\", \"roudix\", \"roudix-logo\" or \"roudix-full\".";

    # ── Compositor ────────────────────────────────────────────────────
    # inputs.umbriel = { url = "github:noctalia-dev/umbriel"; inputs.nixpkgs.follows = "nixpkgs"; };
    # The flake overlay + the module's own default package (flake build).
    nixpkgs.overlays = [ inputs.umbriel.overlays.default ];

    programs.umbriel.enable = true;
    #
    # The portal (xdg-desktop-portal-umbriel) now ships with Umbriel's own
    # NixOS module: programs.umbriel.portalPackage defaults to the portal
    # flake pinned by the umbriel input, and the module configures xdg.portal
    # and the ScreenCast/Screenshot config by itself. Nothing to set here (and
    # no separate flake input) — it always matches the umbriel revision in
    # flake.lock. Override programs.umbriel.portalPackage only to pin another.

    # ── DMS (shell) ─────────────────────────────────────────────────────
    programs.dank-material-shell = lib.mkIf isDms {
      enable = true;
      systemd.enable = true;
    };

    # ── Greeter ──────────────────────────────────────────────────────────
    # The greeter follows the shell, like on niri / MangoWC / Hyprland:
    # noctalia -> noctalia-greeter, dms -> dms-greeter.
    #
    # dms-greeter's compositor.name (niri, hyprland, sway, labwc, mango, ...)
    # is the compositor the *greeter itself* runs in, not the session you log
    # into: Umbriel does not have to be in that list. The session picker reads
    # wayland-sessions/*.desktop from XDG_DATA_DIRS, so Umbriel shows up like
    # any other session. Unlike programs.niri.enable, setting
    # compositor.package only puts niri on the greeter's PATH: it adds no
    # extra "niri" session to the login screen. nixpkgs' niri on purpose:
    # cached, no flake rebuild just for the login screen.
    programs.dms-greeter = lib.mkIf (!isNoctalia && !isPollen) {
      enable = true;
      compositor.name = "niri";
      compositor.package = pkgs.niri;
      configHome = "/home/${username}";
    };

    # noctalia-greeter is a generic greetd greeter. It only understands
    # `--session NAME` (.desktop Name= or filename); check the exact name with
    # `noctalia-greeter sessions`.
    # Pollen has no NixOS module for its login manager: keep noctalia-greeter
    # and preselect the "Pollen" session.
    services.displayManager.noctalia-greeter = lib.mkIf (isNoctalia || isPollen) {
      enable = true;
      greeter-args = "--session ${if isPollen then "Pollen" else "Umbriel"}";
      settings = {
        keyboard = {
          layout  = config.roudix.keyboardLayout;
          variant = config.roudix.keyboardVariant;
        };
      };
    };

    # ── Portals ──────────────────────────────────────────────────────────
    # The umbriel backend + its config (ScreenCast/Screenshot) are wired by
    # Umbriel's own module (see above). This only keeps the fallback portals
    # for GTK/GNOME file pickers.
    # ⚠ Not thoroughly tested — verify in a real session that the module's
    # portal is sufficient and doesn't conflict with gtk/gnome for the
    # default portal. Docs: https://github.com/noctalia-dev/xdg-desktop-portal-umbriel
    xdg.portal = {
      enable = true;
      extraPortals = (with pkgs;
        if isKdeIntegration
        then [ kdePackages.xdg-desktop-portal-kde xdg-desktop-portal-gtk ]
        else [ xdg-desktop-portal-gtk xdg-desktop-portal-gnome ])
        ++ fp.portals;
      # xdg-desktop-portal reads ONE portals.conf (this /etc file wins over the
      # one shipped by the umbriel module, no merging between files), so it
      # must be complete: default backend (umbriel, which does ScreenCast and
      # Screenshot) + FileChooser following roudix.fileManager.
      config.umbriel = portalConfig;
    };

    # ── Polkit ────────────────────────────────────────────────────────────
    # Pollen's session starts its own agent (pollen-polkit.service).
    systemd.user.services.polkit-agent = lib.mkIf (!isPollen) {
      description =
        if isKdeIntegration
        then "KDE Polkit authentication agent"
        else "GNOME Polkit authentication agent";
      wantedBy = [ "graphical-session.target" ];
      after    = [ "graphical-session.target" ];
      partOf   = [ "graphical-session.target" ];
      serviceConfig = {
        Type       = "simple";
        ExecStart  =
          if isKdeIntegration
          then "${pkgs.kdePackages.polkit-kde-agent-1}/libexec/polkit-kde-authentication-agent-1"
          else "${pkgs.polkit_gnome}/libexec/polkit-gnome-authentication-agent-1";
        Restart    = "on-failure";
        RestartSec = "1s";
      };
    };

    # ── Keyring ───────────────────────────────────────────────────────────
    # ⚠ kde branch not tested in a real session. Known caveat: the
    # "greetd" PAM service doesn't substack "login" (nixpkgs#357201),
    # which has already broken kwallet auto-unlock for other greetd users
    # — see discourse.nixos.org "Auto-Unlock kwallet with greetd
    # login-manager". If the wallet stays locked after login, greetd's PAM
    # text will likely need "login" substacked by hand (as gdm.nix/
    # lightdm.nix already do for this case).
    services.gnome.gnome-keyring.enable = !isKdeIntegration;
    security.pam.services.greetd.enableGnomeKeyring = !isKdeIntegration;
    security.pam.services.greetd.kwallet.enable = isKdeIntegration;

    environment.systemPackages = with pkgs;
      lib.optional (!isKdeIntegration) polkit_gnome
      ++ lib.optional isKdeIntegration kdePackages.polkit-kde-agent-1;
  }

  # ── Pollen (roudix.desktop.shell = "pollen") ───────────────────────────
  # Same wiring as Pollen's NixOS guide (docs/install-nixos.md). Pollen ships
  # its own Umbriel, which replaces the one from the umbriel flake: the
  # compositor, the portal and the desktop must come from the same revision.
  (lib.mkIf isPollen {
    programs.umbriel.package = pollen.umbriel;
    programs.umbriel.portalPackage = pollen.xdg-desktop-portal-umbriel;

    environment.systemPackages = [
      pollen.pollen-session
      pollen.pollen-desktop
      pollen.pollen-settings
      pollen.pollen-greeter # lock screen (umbriel msg session-lock)
      pollen.pollen-calc
    ];
    services.displayManager.sessionPackages = [ pollen.pollen-session ];
    systemd.packages = [ pollen.pollen-session ];

    xdg.portal.configPackages = [ pollen.pollen-session ];
    xdg.portal.extraPortals = [ pollen.pollen-desktop ];
    # The Pollen session is XDG_CURRENT_DESKTOP=pollen:umbriel, so its file is
    # read before umbriel-portals.conf. Same content, plus Pollen's Settings.
    xdg.portal.config.pollen = portalConfig // {
      "org.freedesktop.impl.portal.Settings" = [ "gtk" "pollen" ];
    };

    # Network folders, phones and USB drives (used by Luciole).
    services.gvfs.enable = lib.mkDefault true;
    services.udisks2.enable = lib.mkDefault true;
  })
  ]);
}
