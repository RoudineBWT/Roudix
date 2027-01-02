{ lib, pkgs, config, inputs, ... }:
with lib;
let
  # Nemo + its default extensions + nemo-terminal (F4 embedded terminal, see
  # pkgs/nemo-terminal). nemo-terminal needs two things the nemo-with-extensions
  # wrapper doesn't give it: the Vte typelib, and its GSettings schema in
  # XDG_DATA_DIRS (it reads it at import time, a missing schema kills the
  # extension). nemo-with-extensions is a symlinkJoin whose postBuild isn't an
  # attribute (overrideAttrs can't extend it), so we wrap its result once more.
  nemoTerminal = pkgs.callPackage ../../../../pkgs/nemo-terminal { };
  nemoBase = pkgs.nemo-with-extensions.override { extensions = [ nemoTerminal ]; };
  nemoWithTerminal = pkgs.symlinkJoin {
    name = "nemo-with-terminal-${pkgs.nemo.version}";
    paths = [ nemoBase ];
    nativeBuildInputs = [ pkgs.makeWrapper ];
    postBuild = ''
      for f in $(find $out/bin/ $out/libexec/ -type l -not -path "*/.*"); do
        wrapProgram "$f" \
          --prefix XDG_DATA_DIRS : "${nemoTerminal}/share/nemo-terminal/schemas-root" \
          --prefix GI_TYPELIB_PATH : "${pkgs.vte}/lib/girepository-1.0"
      done

      # Point the D-Bus / polkit files to *this* wrapped nemo (same as nixpkgs does)
      for file in "share/dbus-1/services/nemo.FileManager1.service" \
        "share/dbus-1/services/nemo.service" \
        "share/polkit-1/actions/org.nemo.root.policy"
      do
        rm "$out/$file"
        substitute "${nemoBase}/$file" "$out/$file" --replace-fail "${nemoBase}" "$out"
      done
    '';
    meta = removeAttrs pkgs.nemo.meta [ "name" "outputsToInstall" "position" ];
  };

  # Dux Files follows the DMS shell: nixpkgs by default, flake when
  # roudix.desktop.latest.dms = true.
  duxFiles =
    if config.roudix.desktop.latest.dms
    then inputs.dux-files.packages.${pkgs.stdenv.hostPlatform.system}.default
    else pkgs.dux-files;
  # Its binary is `dfiles`, but the compositors launch roudix.fileManager
  # as-is: this gives them a `dux-files` command.
  duxFilesLauncher = pkgs.writeShellScriptBin "dux-files" ''
    if [ "$#" -eq 0 ]; then
      exec ${duxFiles}/bin/dfiles show
    fi
    exec ${duxFiles}/bin/dfiles open "$@"
  '';

  # `command` = the binary actually launched (used by the niri MOD+E bind).
  # The attribute names below already match the real binaries.
  luciole =
    if config.roudix.desktop.type == "umbriel" && config.roudix.desktop.shell == "pollen"
    then inputs.pollen.packages.${pkgs.stdenv.hostPlatform.system}.luciole
    else inputs.luciole.packages.${pkgs.stdenv.hostPlatform.system}.default;

  fileManagerDefs = {
    "nautilus"   = { package = pkgs.nautilus;             command = "nautilus";   extras = [ pkgs.gvfs ]; };
    "dolphin"    = { package = pkgs.kdePackages.dolphin;   command = "dolphin";    extras = [ pkgs.kdePackages.kio-extras pkgs.kdePackages.kio-admin pkgs.kdePackages.ark pkgs.kdePackages.kdegraphics-thumbnailers ]; };
    # nemoWithTerminal = Nemo + extensions (nemo-fileroller → "Compress…" / "Extract
    # here" in the context menu, nemo-emblems, nemo-python, nemo-terminal → F4).
    # Plain `pkgs.nemo` has none of them. file-roller + the CLI backends do the work.
    "nemo"       = { package = nemoWithTerminal;               command = "nemo";       extras = [ pkgs.gvfs pkgs.file-roller pkgs.p7zip pkgs.unrar pkgs.zip pkgs.unzip ]; };
    "thunar"     = { package = pkgs.thunar;           command = "thunar";     extras = [ pkgs.gvfs pkgs.thunar-volman ]; };
    "pcmanfm-qt" = { package = pkgs.lxqt.pcmanfm-qt; command = "pcmanfm-qt"; extras = []; };
    # Luciole (Noctalia family, native Wayland / OpenGL ES, no Qt or GTK).
    # Only valid with roudix.desktop.shell = "noctalia" or "pollen" (assertion
    # below). With Pollen, Pollen's own Luciole is used.
    # Package from its flake (no nixpkgs attribute yet). Its wrapper already
    # brings ffmpeg / poppler / 7zip / xdg-terminal-exec and the GIO modules;
    # gvfs is added (like nautilus) for the Trash and SFTP/SMB/WebDAV daemons.
    # It is also an Open/Save portal backend, but that stays opt-in
    # (portals.conf), so nothing else is switched here.
    "luciole"    = { package = luciole; command = "luciole"; extras = [ pkgs.gvfs ]; };
    # Dux Files (Dux Labs). Only valid with roudix.desktop.shell = "dms".
    "dux-files"  = { package = duxFiles;                  command = "dux-files";  extras = [ duxFilesLauncher pkgs.gvfs ]; };
  };

  # Managers that only make sense with a given shell. Everything not listed
  # here works with any shell.
  shellOnlyFileManagers = { luciole = [ "noctalia" "pollen" ]; "dux-files" = [ "dms" ]; };
  neededShells = shellOnlyFileManagers.${config.roudix.fileManager} or null;

  # ── File picker (xdg-desktop-portal FileChooser) per file manager ──────────
  # The Open/Save dialog of every app (Zen, Discord, Steam, ...) goes through
  # the FileChooser portal, so the picker you get is the one of the *backend*
  # selected for that interface, not of the file manager you installed.
  # `id` is the name used in portals.conf (= the backend's .portal file),
  # `portals` the package that ships it.
  #   nautilus   → xdg-desktop-portal-gnome   (the picker IS Nautilus)
  #   dolphin    → xdg-desktop-portal-kde     (KDE/KIO dialog, same as Dolphin's)
  #   luciole    → luciole's own backend      (Open/Save dialogs of Luciole)
  #   pcmanfm-qt → xdg-desktop-portal-lxqt    (libfm-qt dialog, pcmanfm-qt's lib)
  #   dux-files  → Dux Files' own backend     (D-Bus activated, id "dfiles")
  #   nemo/thunar have no portal backend of their own → GTK picker.
  filePickerDefs = {
    "nautilus"   = { id = "gnome";   portals = [ pkgs.xdg-desktop-portal-gnome ]; };
    "dolphin"    = { id = "kde";     portals = [ pkgs.kdePackages.xdg-desktop-portal-kde ]; };
    "nemo"       = { id = "gtk";     portals = []; };
    "thunar"     = { id = "gtk";     portals = []; };
    "pcmanfm-qt" = { id = "lxqt";    portals = [ pkgs.lxqt.xdg-desktop-portal-lxqt ]; };
    "luciole"    = { id = "luciole"; portals = [ fileManagerDefs.luciole.package ]; };
    "dux-files"  = { id = "dfiles";  portals = [ duxFiles ]; };
  };
  pickerDef = filePickerDefs.${config.roudix.fileManager};
in
{
  options.roudix.fileManager = mkOption {
    type = types.enum (attrNames fileManagerDefs);
    # Follows roudix.desktopIntegration: Dolphin when the KDE stack is
    # selected, Nautilus otherwise. An explicit value in local.nix (or from
    # roudix-switcher / the installer) always wins.
    default = if config.roudix.desktopIntegration == "kde" then "dolphin" else "nautilus";
    description = ''
      Default file manager: installed, and wired to the niri MOD+E bind
      as well as the "open a terminal here" integration (nautilus via
      nautilus-open-any-terminal, nemo via a Cinnamon dconf default).

      "luciole" (Noctalia's native Wayland file manager) is only available
      with roudix.desktop.shell = "noctalia" or "pollen".
      "dux-files" (Dux Files) is only available with
      roudix.desktop.shell = "dms".

      The Open/Save dialog of other apps (xdg-desktop-portal FileChooser)
      follows this choice on niri / hyprland / mangowc / umbriel:
        nautilus → GNOME portal (Nautilus), dolphin → KDE portal,
        luciole → Luciole's own picker, pcmanfm-qt → LXQt portal,
        dux-files → Dux Files' own picker,
        nemo / thunar → GTK portal (no backend of their own).
      GTK is always kept as a fallback.
    '';
  };

  # Computed from roudix.fileManager, read by the compositor modules
  # (niri / hyprland / mangowc / umbriel) to fill xdg.portal. Not meant to be
  # set by hand.
  options.roudix.filePicker = {
    backend = mkOption {
      type = types.str;
      readOnly = true;
      internal = true;
      description = "xdg-desktop-portal backend providing the FileChooser for roudix.fileManager.";
    };
    chain = mkOption {
      type = types.listOf types.str;
      readOnly = true;
      internal = true;
      description = "Ordered FileChooser backends for portals.conf (picker of the file manager, then GTK as a safety net).";
    };
    portals = mkOption {
      type = types.listOf types.package;
      readOnly = true;
      internal = true;
      description = "Packages to add to xdg.portal.extraPortals so the chosen backend exists.";
    };
  };

  config = mkMerge [
  {
    roudix.filePicker = {
      backend = pickerDef.id;
      chain   = [ pickerDef.id ] ++ optional (pickerDef.id != "gtk") "gtk";
      portals = pickerDef.portals;
    };
  }
  (mkIf (elem config.roudix.desktop.type [ "niri" "hyprland" "mangowc" "umbriel" ]) {
    # Same idea as the caelestia assertion (modules/system/desktop/default.nix):
    # fail with a readable message instead of installing a file manager that
    # doesn't belong to the selected shell.
    assertions = [{
      assertion = neededShells == null || elem config.roudix.desktop.shell neededShells;
      message = "roudix: roudix.fileManager = \"${config.roudix.fileManager}\" needs roudix.desktop.shell = \"${concatStringsSep "\" or \"" neededShells}\" (currently \"${config.roudix.desktop.shell}\"). Pick another file manager (nautilus, dolphin, thunar, nemo, pcmanfm-qt) or switch the shell back.";
    }];

    environment.systemPackages =
      [ fileManagerDefs.${config.roudix.fileManager}.package ]
      ++ fileManagerDefs.${config.roudix.fileManager}.extras;

    # Dux Files' polkit action (copy/move as administrator).
    environment.pathsToLink =
      mkIf (config.roudix.fileManager == "dux-files") [ "/share/polkit-1" ];

    # Nautilus needs its extension to respect roudix.terminal. Other
    # file managers have their own native mechanism (or no packaged
    # equivalent currently).
    programs.nautilus-open-any-terminal =
      mkIf (config.roudix.fileManager == "nautilus") {
        enable   = true;
        terminal = config.roudix.terminal;
      };

    # Nemo reads its "Open in Terminal" command from Cinnamon's gsettings key.
    # System-level dconf default (same approach as gnome.nix): the user's own
    # choice in the user db still wins.
    programs.dconf.enable = mkIf (config.roudix.fileManager == "nemo") true;
    programs.dconf.profiles.user.databases =
      mkIf (config.roudix.fileManager == "nemo") [
        { settings = {
            "org/cinnamon/desktop/default-applications/terminal".exec = config.roudix.terminal;
            # nemo-terminal pane at the bottom (upstream default is "top")
            "org/nemo/extensions/nemo-terminal" = {
              terminal-position = "bottom";
              # lines (upstream default: 5). Must be typed: the GSettings key is "i".
              default-terminal-height = lib.gvariant.mkInt32 32;
            };
            # Sort by name, A→Z (not reversed), folders first.
            "org/nemo/preferences" = {
              default-sort-order = "name";
              default-sort-in-reverse-order = false;
              sort-directories-first = true;
            };
          };
        }
      ];
  })
  ];
}
