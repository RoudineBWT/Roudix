[🇬🇧](README.md "English") · [🇫🇷](README.fr.md "Français") · **🇪🇸** · [🇧🇷](README.pt_BR.md "Português (Brasil)") · [🇷🇺](README.ru.md "Русский") · [🇨🇳](README.zh_CN.md "简体中文") · [🇮🇳](README.hi.md "हिन्दी") · [🇸🇦](README.ar.md "العربية")

<div align="center">
<img src="assets/logo/roudix-logo.png" width="250"/>

# Roudix
### NixOS, optimizado para jugar y crear — tu escritorio, tu kernel, tus reglas.

<sub>8 escritorios · Kernel CachyOS · Gaming Mode · herramientas gráficas de personalización</sub>

![NixOS](https://img.shields.io/badge/NixOS-unstable-5277C3?style=for-the-badge&logo=nixos&logoColor=white)
![Wayland](https://img.shields.io/badge/Wayland-Niri%20%2F%20Hyprland%20%2F%20MangoWC%20%2F%20Umbriel-FFB800?style=for-the-badge&logo=wayland&logoColor=black)
![Kernel](https://img.shields.io/badge/Kernel-CachyOS-FF4500?style=for-the-badge&logo=linux&logoColor=white)

<br/>

| Vista previa |
|:---:|
| <img src="assets/screenshot/preview-slideshow.webp" alt="Presentación de Roudix: Umbriel (Pollen, Noctalia), GNOME, KDE Plasma, COSMIC, Cinnamon y Xfce" width="900"/> |

<sub>Personalización propia — la tuya se verá distinta según tu configuración 👀</sub><br/>
<sub>Los compositores Wayland quedan a tu criterio para personalizarlos: Roudix solo incluye la configuración por defecto de Noctalia, Dux Shell y (solo Hyprland) Caelestia.</sub>

</div>

---

## Inicio rápido

| Tengo… | Hago esto |
|--------|-----------|
| Un PC en blanco | Grabar la **ISO de Roudix** y seguir el instalador gráfico → [Instalación › Opción A](docs/installation.es.md) |
| NixOS ya instalado | `nix run "github:RoudineBWT/Roudix?dir=iso/roudix-installer"` → [Opción B](docs/installation.es.md) |
| Ganas de hacerlo todo a mano | [Instalación manual](docs/installation.es.md) |

Una vez instalado: `update` actualiza y reconstruye, `roudix-switch <de>` cambia de escritorio y **Roudix Customizer** cambia casi todo lo demás sin tocar Nix.

---

## Hardware

| Componente | Modelo |
|-----------|-------|
| CPU | Intel Core i5-13600KF |
| GPU | AMD Radeon RX 7900 XT |

---

## Stack

| Capa | Elección |
|-------|--------|
| SO | Roudix (NixOS unstable) |
| Kernel | CachyOS (elige tu variante de kernel en [Funcionalidades](docs/features.es.md) o en [Instalación](docs/installation.es.md)) |
| Bootloader | Limine (por defecto) · systemd-boot |
| Compositor | Niri (mosaico con desplazamiento) · Hyprland (mosaico dinámico) · MangoWC · Umbriel (mosaico con desplazamiento, nativo de Noctalia) |
| Shell gráfico | Noctalia · Dux Shell · Caelestia |
| Entorno de escritorio | KDE Plasma · GNOME · Cinnamon · Xfce · COSMIC |
| Gestor de inicio de sesión | Noctalia Greeter (Noctalia) · DMS Greeter (DMS) · DMS Greeter (DMS / Caelestia) · plasma-login-manager (KDE) · GDM (GNOME) · LightDM (Cinnamon / Xfce) · cosmic-greeter (COSMIC) |
| Terminal | Configurable (Ghostty, Kitty, Alacritty, Foot, WezTerm, Konsole, Ptyxis, Velocitty) |
| Shell | Fish · Bash |
| Navegador | Configurable (Brave, Helium, Ardia, Vivaldi, Firefox, LibreWolf, Chromium, Ungoogled Chromium, Chrome, Edge — Zen mediante `roudix.zen`) |
| Gestor de archivos | Configurable (Nautilus, Thunar, Dolphin, Nemo) |
| Editor | Configurable (Zed, VS Code, Neovim, ninguno) |
| Chat | Discord (Vencord · vanilla · ninguno) + Matrix (Element · Cinny · ninguno) |
| Música | Configurable (Spotify + Spicetify, YouTube Music Desktop, Sonora, ninguno) |

---

## Documentación

| | |
|-|-|
| 🖥️ [Escritorio y shells](docs/desktop.es.md) | Cambia de compositor y de shell gráfico, ajustes personales (Niri, Hyprland, GNOME, KDE) |
| ⚡ [Alias y funciones](docs/aliases.es.md) | Todos los alias y funciones de shell — `roudix-switch`, `roudix-shell-switch`, `rebuild`… |
| 🚀 [Instalación](docs/installation.es.md) | Guía de instalación automatizada y manual |
| ✨ [Funcionalidades](docs/features.es.md) | Lista completa de funcionalidades por entorno de escritorio |
| 🔄 [Actualización automática](docs/autoupdate.es.md) | Configuración del git pull + reconstrucción automáticos |
| 🎛️ [Plantillas de Noctalia](docs/noctalia.md) | Barra / dock / widgets de Noctalia listos para usar, intercambiables en caliente (en inglés) |
| 🛡️ [Secure Boot y EAC](docs/secure-boot-eac.md) | Secure Boot opcional y entrada de arranque de Easy Anti-Cheat Linux v2 (en inglés) |

---

## Estructura

```
roudix/
├── flake.nix / flake.lock           # Inputs y outputs (una entrada nixosConfigurations por hosts/<name>/)
├── version.nix / branding.nix       # Branding de Roudix OS (os-release, distroName)
├── Justfile                         # Tareas de desarrollo (`just ci`)
├── docs/                            # Documentación
│   └── desktop / aliases / installation / features / autoupdate (.md + .<lang>.md) · noctalia.md · secure-boot-eac.md
│
├── hosts/                           # Un directorio por máquina — cada uno se convierte en nixosConfigurations.<name>
│   ├── roudix/ · nixie/             # DE elegido con roudix.desktop.type
│   │   ├── configuration.nix
│   │   ├── username.nix             # en gitignore — tu nombre de usuario (ver instalación)
│   │   ├── local.nix                # en gitignore — tus ajustes personales del sistema
│   │   ├── local.nix.example        # cópialo a local.nix para empezar
│   │   ├── firewall.local.nix       # en gitignore — escrito por roudix-firewall
│   │   └── hardware-configuration.nix  # en gitignore
│
├── dotfiles/                        # Archivos de configuración en bruto gestionados por Home Manager
│   ├── easyeffects/ · fastfetch/    # Presets de EasyEffects, logo de fastfetch (roudix-ascii.txt)
│   ├── hyprland/                    # Config de Hyprland (Lua) — un solo árbol para todos los shells gráficos
│   │   ├── hyprland.lua             # Punto de entrada: carga los módulos de config/
│   │   └── config/                  # shell.lua, shells/, binds/, rules/, ws.lua, monitors.lua… (nix-plugins.lua / nix-apps.lua los genera Nix)
│   └── perso/                       # Config personal (en gitignore)
│
├── iso/                             # ISO live + instalador gráfico
│   └── roudix-installer/            # Instalador GTK4/libadwaita (disko, modo «NixOS existente», traducciones con gettext)
├── scripts/                         # CI / herramientas (i18n.sh, release.sh, check-path-refs.py, ai-commit.py…)
│
├── pkgs/
│   ├── roudix-branding / roudix-config / roudix-welcome
│   ├── roudix-switcher/             # GUI de Roudix Customizer/Settings (escritorio, gaming, editor, terminal, navegador, shell, gestor de archivos, chat, sistema, integración)
│   ├── roudix-hardware
│   ├── roudix-firewall/             # GUI del cortafuegos (puertos, interfaces de confianza → hosts/<host>/firewall.local.nix)
│   ├── roudix-samba/                # Recursos Samba (montar y compartir)
│   ├── roudix-disk/ · roudix-store/ # Herramienta de discos · centro de software (Nix + Flatpak)
│   └── nemo-terminal/
│
└── modules/
    ├── desktop-pkgs.nix             # selección de paquetes niri/mango/umbriel/shell (nixpkgs o flake)
    ├── system/                      # Módulos NixOS a nivel de sistema
    │   ├── desktop/                 # Un módulo por DE + ajustes de escritorio compartidos
    │   │   ├── default.nix          # roudix.desktop.type / .shell / .latest
    │   │   ├── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic .nix
    │   │   └── keyboard.nix · icon-theme.nix · desktop-integration.nix
    │   ├── boot/                    # Bootloader, kernel y CPU
    │   │   └── boot.nix · secure-boot.nix · boot.local.nix (gitignored) · kernel.nix · cpu.nix · bootloader/
    │   ├── apps/                    # Módulos de selección de apps (una opción roudix.* cada uno)
    │   │   └── browser/ communication/ creation/ media/ utilities/ apps.nix
    │   ├── packaging/               # appimage.nix · flatpak.nix · store.nix
    │   ├── nix/                     # Ajustes de Nix, cachés, actualización automática, comando `update`
    │   │   └── autoupdate.nix · binary-caches.nix · common.nix · update.nix · roudix-update.{nix,sh} · completions/
    │   ├── core/                    # entorno, fstrim, shell por defecto, ajustes finos (ZRAM/sysctl)
    │   ├── audio/                   # pipewire.nix
    │   ├── gaming/                  # Steam, Gamescope, sesión Gaming Mode, SCX, fix de hosts de GTA
    │   ├── gpu/                     # AMD / NVIDIA / Intel / VM + mesa-git, undervolt
    │   ├── rgb/                     # roudix.rgb (openlinkhub / openrgb / ninguno)
    │   ├── power/                   # laptop.nix
    │   └── virtualization/          # QEMU/KVM, contenedores, invitado VM, Waydroid
    │
    └── home/                        # Módulos Home Manager a nivel de usuario
        ├── common.nix               # Config home compartida
        ├── local.nix                # en gitignore
        ├── niri-custom.nix / umbriel-custom.nix / mango-custom.nix / hyprland-custom.nix  # en gitignore (ajustes personales del compositor)
        ├── shell/                   # bash/fish/fastfetch + roudix-switch / -kernel-switch / -shell-switch
        ├── dev/                     # git, ssh, gitwatch (git.nix / ssh.nix están en gitignore — copia el .example)
        ├── apps/                    # Config de apps del lado home (browser/zen, media/spicetify, store…)
        ├── theming/                 # GTK, iconos (Papirus/Tela), paleta, MangoHud, tema del terminal
        ├── gaming/                  # gaming-home.nix
        └── desktop/                 # Una carpeta por DE, espejo de modules/system/desktop/
            ├── default.nix          # Importa los ocho (cada uno protegido por lib.mkIf)
            └── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic
```

---

## Inputs del flake

| Input | Origen |
|-------|--------|
| nixpkgs | [nixos-unstable](https://github.com/NixOS/nixpkgs/tree/nixos-unstable) |
| nixpkgs-stable | [nixos-26.11](https://github.com/NixOS/nixpkgs/tree/nixos-26.11) |
| niri | [epireyn/niri-flake](https://github.com/epireyn/niri-flake) |
| home-manager | [nix-community/home-manager](https://github.com/nix-community/home-manager) |
| noctalia | [noctalia-dev/noctalia](https://github.com/noctalia-dev/noctalia) |
| umbriel | [noctalia-dev/umbriel](https://github.com/noctalia-dev/umbriel) |
| caelestia-shell | [caelestia-dots/shell](https://github.com/caelestia-dots/shell) |
| dms | [duxlabs-dev/dux-shell](https://github.com/duxlabs-dev/dux-shell) |
| nix-cachyos-kernel | [xddxdd/nix-cachyos-kernel](https://github.com/xddxdd/nix-cachyos-kernel) |
| chaotic | [chaotic-cx/nyx](https://github.com/chaotic-cx/nyx) |
| zen-browser | [0xc000022070/zen-browser-flake](https://github.com/0xc000022070/zen-browser-flake) |
| spicetify-nix | [Gerg-L/spicetify-nix](https://github.com/Gerg-L/spicetify-nix) |
| nix-flatpak | [gmodena/nix-flatpak](https://github.com/gmodena/nix-flatpak) |
| plasma-manager | [nix-community/plasma-manager](https://github.com/nix-community/plasma-manager) |
| roudix-browser | [RoudineBWT/Roudix-browser](https://github.com/RoudineBWT/Roudix-browser) |
| roudix-caches | [RoudineBWT/Roudix-caches](https://github.com/RoudineBWT/Roudix-caches) |
| nix-gaming-edge | [powerofthe69/nix-gaming-edge](https://github.com/powerofthe69/nix-gaming-edge) |
| betterbird-nix | [TheAnachronism/betterbird-nix](https://github.com/TheAnachronism/betterbird-nix) |
| cressida | [Ly-sec/Cressida](https://github.com/Ly-sec/Cressida) |
| nixpkgs-master / nixpkgs-staging-next | [NixOS/nixpkgs](https://github.com/NixOS/nixpkgs) — solo para kernels de nixpkgs (`hardware.myKernelSource`) |
| mango | [mangowm/mango](https://github.com/mangowm/mango) |
| noctalia-greeter | [noctalia-dev/noctalia-greeter](https://github.com/noctalia-dev/noctalia-greeter) |
| dank-greeter | [duxlabs-dev/dux-greeter](https://github.com/duxlabs-dev/dux-greeter) |
| jovian | [Jovian-Experiments/Jovian-NixOS](https://github.com/Jovian-Experiments/Jovian-NixOS) — solo Decky Loader |
| nixos-appstream-data | [vlinkz/nixos-appstream-data](https://github.com/vlinkz/nixos-appstream-data) — catálogo de Roudix Store |
| sonora | [sonorahq/sonora](https://github.com/sonorahq/sonora) |
| roudix-icon-theme | [RoudineBWT/Roudix-icon-theme](https://github.com/RoudineBWT/Roudix-icon-theme) — temas de iconos nativos de Roudix |
| roudix-wallpapers | [RoudineBWT/roudix-wallpapers](https://github.com/RoudineBWT/roudix-wallpapers) — todos los fondos de pantalla |
| luciole | [noctalia-dev/luciole](https://github.com/noctalia-dev/luciole) — gestor de archivos de Noctalia |
| dux-files | [duxlabs-dev/dux-files](https://github.com/duxlabs-dev/dux-files) — gestor de archivos de Dux Shell |
| bedrock-on-linux | [Wyze3306/BedrockOnLinux](https://github.com/Wyze3306/BedrockOnLinux) — solo con `roudix.gaming.apps.bedrock.enable` |
| lanzaboote | [nix-community/lanzaboote](https://github.com/nix-community/lanzaboote) — Secure Boot con systemd-boot |
| roudix-eac | [RoudineBWT/roudix-eac](https://github.com/RoudineBWT/roudix-eac) — commit fijado, solo se usa con `roudix.boot.eac.enable` |

---

## Ver también

| Proyecto | Descripción |
|---------|-------------|
| [GLF OS](https://framagit.org/gaming-linux-fr/glf-os/glf-os) | Distro gaming basada en NixOS de Gaming Linux FR |

---

## Dotfiles personales

Los archivos de configuración personales viven en `dotfiles/perso/` — están en el gitignore (salvo `dotfiles/perso/README.md`) y ni `git pull` ni la actualización automática los tocan nunca.

Consulta [`dotfiles/perso/README.md`](dotfiles/perso/README.md) para ver la estructura y el uso.

Para ajustes a nivel de compositor (monitores, atajos, espaciados…), usa en su lugar los archivos de ajustes de usuario generados: los gestiona home-manager y están a salvo de `git pull`. Consulta [Escritorio y shells](docs/desktop.md#personal-compositor-overrides) para más detalles.

## Desarrollo

```bash
nix develop     # shell de desarrollo: just, ruff, statix, deadnix, shellcheck, gettext
just            # lista las tareas
just ci         # todo lo que comprueba la CI (evalúa cada host, lint, Python, traducciones)
```

El instalador se traduce con gettext — consulta [Instalador › Traducciones](iso/roudix-installer/README.md#traductions).

## Licencia
   MIT — ver [LICENSE](LICENSE). La Roudix Store es GPL-2.0-only y algunos
   archivos de terceros conservan sus propias licencias: ver [THIRD_PARTY.md](THIRD_PARTY.md).

---

<div align="center">

<img src="assets/mascot/stickers/pandoudix-sleepy.png" alt="Pandoudix — Sleepy" width="190"/>
<img src="assets/mascot/stickers/pandoudix-bonjour.png" alt="Pandoudix — Hello" width="190"/>
<img src="assets/mascot/stickers/pandoudix-miam.png" alt="Pandoudix — Yum" width="190"/>
<img src="assets/mascot/stickers/pandoudix-gamer.png" alt="Pandoudix — Gamer" width="190"/>
<br/>
<img src="assets/mascot/stickers/pandoudix-confus.png" alt="Pandoudix — Confused" width="190"/>
<img src="assets/mascot/stickers/pandoudix-fete.png" alt="Pandoudix — Party" width="190"/>
<img src="assets/mascot/stickers/pandoudix-timide.png" alt="Pandoudix — Shy" width="190"/>
<img src="assets/mascot/stickers/pandoudix-cozy.png" alt="Pandoudix — Cozy" width="190"/>

</div>
