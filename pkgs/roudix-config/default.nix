{ lib, pkgs }:
let
  # One interpreter for both front-ends: PyGObject (GUI) + Textual (TUI).
  py = pkgs.python3.withPackages (ps: with ps; [
    pygobject3
    pycairo   # LayoutArea (screen arrangement canvas) draws with cairo
    textual
  ]);
in
pkgs.stdenv.mkDerivation {
  pname = "roudix-config";
  version = "0.2.0";
  src = ./.;

  nativeBuildInputs = with pkgs; [
    wrapGAppsHook4
    gobject-introspection
    gettext
  ];

  buildInputs = with pkgs; [
    gtk4
    libadwaita
    adwaita-icon-theme
    py
  ];

  dontBuild = true;

  installPhase = ''
    runHook preInstall

    mkdir -p $out/bin $out/lib/roudix-config $out/share/applications \
             $out/share/icons/hicolor/scalable/apps
    cp roudix_config_core.py roudix_config_backends.py $out/lib/roudix-config/

    # The sources start with a 2-line `nix-shell` shebang so they also run
    # straight from a checkout. Packaged copies use the env python instead
    # (wrapGAppsHook4 then adds the GTK/libadwaita typelibs and schemas).
    #   roudix-config      → GUI (what the launcher starts)
    #   roudix-config-tui  → terminal version (SSH / TTY)
    for pair in "roudix-config-gui.py:roudix-config" "roudix-config.py:roudix-config-tui"; do
      from=''${pair%%:*}
      to=''${pair##*:}
      { echo '#!${py}/bin/python3'; tail -n +3 "$from"; } > "$out/bin/$to"
      chmod +x "$out/bin/$to"
    done

    # Own icon, same convention as roudix-store / roudix-switcher: dark badge
    # by default + a -light variant, in hicolor so any icon theme falls back to it.
    cp io.roudix.config.svg io.roudix.config-light.svg $out/share/icons/hicolor/scalable/apps/

    cat > $out/share/applications/io.roudix.config.desktop << EOF2
    [Desktop Entry]
    Name=Roudix Config
    Comment=Configure Umbriel, Niri or MangoWC — window rules, screens, shortcuts
    Comment[fr]=Configure Umbriel, Niri ou MangoWC — règles de fenêtres, écrans, raccourcis
    Comment[es]=Configura Umbriel, Niri o MangoWC — reglas de ventanas, pantallas, atajos
    Comment[pt_BR]=Configure o Umbriel, o Niri ou o MangoWC — regras de janelas, telas, atalhos
    Comment[ru]=Настройка Umbriel, Niri или MangoWC — правила окон, экраны, сочетания клавиш
    Comment[zh_CN]=配置 Umbriel、Niri 或 MangoWC — 窗口规则、屏幕、快捷键
    Comment[hi]=Umbriel, Niri या MangoWC कॉन्फ़िगर करें — विंडो नियम, स्क्रीन, शॉर्टकट
    Comment[ar]=اضبط Umbriel أو Niri أو MangoWC — قواعد النوافذ والشاشات والاختصارات
    Exec=roudix-config
    Icon=io.roudix.config
    Terminal=false
    Type=Application
    StartupNotify=true
    Categories=System;Settings;X-Roudix;
    Keywords=umbriel;niri;mango;mangowc;config;raccourcis;shortcuts;écrans;screens;workspaces;règles;rules;fenêtres;windows;
    EOF2

    # Translations: po/<lang>.po → share/locale/<lang>/LC_MESSAGES/roudix-config.mo
    # (the app looks them up relative to its own install prefix: see tr() in the sources)
    for po in po/*.po; do
      [ -e "$po" ] || continue
      lang=$(basename "$po" .po)
      mkdir -p "$out/share/locale/$lang/LC_MESSAGES"
      msgfmt --check -o "$out/share/locale/$lang/LC_MESSAGES/roudix-config.mo" "$po"
    done

    runHook postInstall
  '';

  meta = {
    description = "Roudix Config : configure Umbriel, Niri ou MangoWC (règles de fenêtres, écrans, raccourcis) sans écrire de Nix";
    license = lib.licenses.mit;
    platforms = lib.platforms.linux;
    mainProgram = "roudix-config";
  };
}
