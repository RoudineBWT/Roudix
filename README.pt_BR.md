[🇬🇧](README.md "English") · [🇫🇷](README.fr.md "Français") · [🇪🇸](README.es.md "Español") · **🇧🇷** · [🇷🇺](README.ru.md "Русский") · [🇨🇳](README.zh_CN.md "简体中文") · [🇮🇳](README.hi.md "हिन्दी") · [🇸🇦](README.ar.md "العربية")

<div align="center">
<img src="assets/logo/roudix-logo.png" width="250"/>

# Roudix
### NixOS, otimizado para jogar e criar — seu desktop, seu kernel, suas regras.

<sub>8 desktops · Kernel CachyOS · Gaming Mode · ferramentas gráficas de personalização</sub>

![NixOS](https://img.shields.io/badge/NixOS-unstable-5277C3?style=for-the-badge&logo=nixos&logoColor=white)
![Wayland](https://img.shields.io/badge/Wayland-Niri%20%2F%20Hyprland%20%2F%20MangoWC%20%2F%20Umbriel-FFB800?style=for-the-badge&logo=wayland&logoColor=black)
![Kernel](https://img.shields.io/badge/Kernel-CachyOS-FF4500?style=for-the-badge&logo=linux&logoColor=white)

<br/>

| Pré-visualização |
|:---:|
| <img src="assets/screenshot/preview-slideshow.webp" alt="Apresentação do Roudix: Umbriel (Pollen, Noctalia), GNOME, KDE Plasma, COSMIC, Cinnamon e Xfce" width="900"/> |

<sub>Personalização pessoal — a sua ficará diferente dependendo da sua configuração 👀</sub><br/>
<sub>Os compositores Wayland ficam por sua conta para personalizar: o Roudix só inclui a configuração padrão do Noctalia, do Dux Shell e (somente Hyprland) do Caelestia.</sub>

</div>

---

## Início rápido

| Eu tenho… | Faça isto |
|-----------|-----------|
| Um PC em branco | Grave a **ISO do Roudix** e siga o instalador gráfico → [Instalação › Opção A](docs/installation.pt_BR.md) |
| NixOS já instalado | `nix run "github:RoudineBWT/Roudix?dir=iso/roudix-installer"` → [Opção B](docs/installation.pt_BR.md) |
| Vontade de fazer tudo à mão | [Instalação manual](docs/installation.pt_BR.md) |

Depois de instalado: `update` atualiza e reconstrói, `roudix-switch <de>` troca de desktop e o **Roudix Customizer** altera quase todo o resto sem mexer no Nix.

---

## Hardware

| Componente | Modelo |
|-----------|-------|
| CPU | Intel Core i5-13600KF |
| GPU | AMD Radeon RX 7900 XT |

---

## Stack

| Camada | Escolha |
|-------|--------|
| SO | Roudix (NixOS unstable) |
| Kernel | CachyOS (escolha sua variante de kernel em [Funcionalidades](docs/features.pt_BR.md) ou em [Instalação](docs/installation.pt_BR.md)) |
| Bootloader | Limine (padrão) · systemd-boot |
| Compositor | Niri (tiling com rolagem) · Hyprland (tiling dinâmico) · MangoWC · Umbriel (tiling com rolagem, nativo do Noctalia) |
| Shell gráfico | Noctalia · Dux Shell · Caelestia |
| Ambiente de desktop | KDE Plasma · GNOME · Cinnamon · Xfce · COSMIC |
| Gerenciador de login | Noctalia Greeter (Noctalia) · DMS Greeter (DMS) · DMS Greeter (DMS / Caelestia) · plasma-login-manager (KDE) · GDM (GNOME) · LightDM (Cinnamon / Xfce) · cosmic-greeter (COSMIC) |
| Terminal | Configurável (Ghostty, Kitty, Alacritty, Foot, WezTerm, Konsole, Ptyxis, Velocitty) |
| Shell | Fish · Bash |
| Navegador | Configurável (Brave, Helium, Ardia, Vivaldi, Firefox, LibreWolf, Chromium, Ungoogled Chromium, Chrome, Edge — Zen via `roudix.zen`) |
| Gerenciador de arquivos | Configurável (Nautilus, Thunar, Dolphin, Nemo) |
| Editor | Configurável (Zed, VS Code, Neovim, nenhum) |
| Chat | Discord (Vencord · vanilla · nenhum) + Matrix (Element · Cinny · nenhum) |
| Música | Configurável (Spotify + Spicetify, YouTube Music Desktop, Sonora, nenhum) |

---

## Documentação

| | |
|-|-|
| 🖥️ [Desktop e shells](docs/desktop.pt_BR.md) | Troque de compositor e de shell gráfico, ajustes pessoais (Niri, Hyprland, GNOME, KDE) |
| ⚡ [Aliases e funções](docs/aliases.pt_BR.md) | Todos os aliases e funções de shell — `roudix-switch`, `roudix-shell-switch`, `rebuild`… |
| 🚀 [Instalação](docs/installation.pt_BR.md) | Guia de instalação automatizada e manual |
| ✨ [Funcionalidades](docs/features.pt_BR.md) | Lista completa de funcionalidades por ambiente de desktop |
| 🔄 [Atualização automática](docs/autoupdate.pt_BR.md) | Configuração do git pull + rebuild automáticos |
| 🎛️ [Templates do Noctalia](docs/noctalia.md) | Barra / dock / widgets do Noctalia prontos para usar, alternáveis em tempo real (em inglês) |
| 🛡️ [Secure Boot e EAC](docs/secure-boot-eac.md) | Secure Boot opcional e entrada de boot do Easy Anti-Cheat Linux v2 (em inglês) |

---

## Estrutura

```
roudix/
├── flake.nix / flake.lock           # Inputs e outputs (uma entrada nixosConfigurations por hosts/<name>/)
├── version.nix / branding.nix       # Branding do Roudix OS (os-release, distroName)
├── Justfile                         # Tarefas de desenvolvimento (`just ci`)
├── docs/                            # Documentação
│   └── desktop / aliases / installation / features / autoupdate (.md + .<lang>.md) · noctalia.md · secure-boot-eac.md
│
├── hosts/                           # Um diretório por máquina — cada um vira nixosConfigurations.<name>
│   ├── roudix/ · nixie/             # DE escolhido via roudix.desktop.type
│   │   ├── configuration.nix
│   │   ├── username.nix             # no gitignore — seu nome de usuário (veja a instalação)
│   │   ├── local.nix                # no gitignore — seus ajustes pessoais do sistema
│   │   ├── local.nix.example        # copie para local.nix para começar
│   │   ├── firewall.local.nix       # no gitignore — gerado pelo roudix-firewall
│   │   └── hardware-configuration.nix  # no gitignore
│
├── dotfiles/                        # Arquivos de configuração brutos gerenciados pelo Home Manager
│   ├── easyeffects/ · fastfetch/    # Presets do EasyEffects, logo do fastfetch (roudix-ascii.txt)
│   ├── hyprland/                    # Config do Hyprland (Lua) — uma única árvore para todos os shells gráficos
│   │   ├── hyprland.lua             # Ponto de entrada: carrega os módulos de config/
│   │   └── config/                  # shell.lua, shells/, binds/, rules/, ws.lua, monitors.lua… (nix-plugins.lua / nix-apps.lua são gerados pelo Nix)
│   └── perso/                       # Config pessoal (no gitignore)
│
├── iso/                             # ISO live + instalador gráfico
│   └── roudix-installer/            # Instalador GTK4/libadwaita (disko, modo «NixOS existente», traduções com gettext)
├── scripts/                         # CI / ferramentas (i18n.sh, release.sh, check-path-refs.py, ai-commit.py…)
│
├── pkgs/
│   ├── roudix-branding / roudix-config / roudix-welcome
│   ├── roudix-switcher/             # GUI do Roudix Customizer/Settings (desktop, gaming, editor, terminal, navegador, shell, gerenciador de arquivos, chat, sistema, integração)
│   ├── roudix-hardware
│   ├── roudix-firewall/             # GUI do firewall (portas, interfaces confiáveis → hosts/<host>/firewall.local.nix)
│   ├── roudix-samba/                # Compartilhamentos Samba
│   ├── roudix-disk/ · roudix-store/ # Ferramenta de disco · central de software (Nix + Flatpak)
│   └── nemo-terminal/
│
└── modules/
    ├── desktop-pkgs.nix             # seleção de pacotes niri/mango/umbriel/shell (nixpkgs ou flake)
    ├── system/                      # Módulos NixOS em nível de sistema
    │   ├── desktop/                 # Um módulo por DE + ajustes de desktop compartilhados
    │   │   ├── default.nix          # roudix.desktop.type / .shell / .latest
    │   │   ├── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic .nix
    │   │   └── keyboard.nix · icon-theme.nix · desktop-integration.nix
    │   ├── boot/                    # Bootloader, kernel e CPU
    │   │   └── boot.nix · secure-boot.nix · boot.local.nix (gitignored) · kernel.nix · cpu.nix · bootloader/
    │   ├── apps/                    # Módulos de seleção de apps (uma opção roudix.* cada)
    │   │   └── browser/ communication/ creation/ media/ utilities/ apps.nix
    │   ├── packaging/               # appimage.nix · flatpak.nix · store.nix
    │   ├── nix/                     # Configurações do Nix, caches, atualização automática, comando `update`
    │   │   └── autoupdate.nix · binary-caches.nix · common.nix · update.nix · roudix-update.{nix,sh} · completions/
    │   ├── core/                    # ambiente, fstrim, shell padrão, ajustes finos (ZRAM/sysctl)
    │   ├── audio/                   # pipewire.nix
    │   ├── gaming/                  # Steam, Gamescope, sessão Gaming Mode, SCX, correção de hosts do GTA
    │   ├── gpu/                     # AMD / NVIDIA / Intel / VM + mesa-git, undervolt
    │   ├── rgb/                     # roudix.rgb (openlinkhub / openrgb / nenhum)
    │   ├── power/                   # laptop.nix
    │   └── virtualization/          # QEMU/KVM, contêineres, convidado VM, Waydroid
    │
    └── home/                        # Módulos Home Manager em nível de usuário
        ├── common.nix               # Config home compartilhada
        ├── local.nix                # no gitignore
        ├── niri-custom.nix / umbriel-custom.nix / mango-custom.nix / hyprland-custom.nix  # no gitignore (ajustes pessoais do compositor)
        ├── shell/                   # bash/fish/fastfetch + roudix-switch / -kernel-switch / -shell-switch
        ├── dev/                     # git, ssh, gitwatch (git.nix / ssh.nix estão no gitignore — copie o .example)
        ├── apps/                    # Config de apps do lado home (browser/zen, media/spicetify, store…)
        ├── theming/                 # GTK, ícones (Papirus/Tela), paleta, MangoHud, tema do terminal
        ├── gaming/                  # gaming-home.nix
        └── desktop/                 # Uma pasta por DE, espelho de modules/system/desktop/
            ├── default.nix          # Importa os oito (cada um protegido por lib.mkIf)
            └── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic
```

---

## Inputs do flake

| Input | Origem |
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
| nixpkgs-master / nixpkgs-staging-next | [NixOS/nixpkgs](https://github.com/NixOS/nixpkgs) — somente para kernels do nixpkgs (`hardware.myKernelSource`) |
| mango | [mangowm/mango](https://github.com/mangowm/mango) |
| noctalia-greeter | [noctalia-dev/noctalia-greeter](https://github.com/noctalia-dev/noctalia-greeter) |
| dank-greeter | [duxlabs-dev/dux-greeter](https://github.com/duxlabs-dev/dux-greeter) |
| jovian | [Jovian-Experiments/Jovian-NixOS](https://github.com/Jovian-Experiments/Jovian-NixOS) — somente Decky Loader |
| nixos-appstream-data | [vlinkz/nixos-appstream-data](https://github.com/vlinkz/nixos-appstream-data) — catálogo da Roudix Store |
| sonora | [sonorahq/sonora](https://github.com/sonorahq/sonora) |
| roudix-icon-theme | [RoudineBWT/Roudix-icon-theme](https://github.com/RoudineBWT/Roudix-icon-theme) — temas de ícones nativos do Roudix |
| roudix-wallpapers | [RoudineBWT/roudix-wallpapers](https://github.com/RoudineBWT/roudix-wallpapers) — todos os papéis de parede |
| luciole | [noctalia-dev/luciole](https://github.com/noctalia-dev/luciole) — gerenciador de arquivos do Noctalia |
| dux-files | [duxlabs-dev/dux-files](https://github.com/duxlabs-dev/dux-files) — gerenciador de arquivos do Dux Shell |
| bedrock-on-linux | [Wyze3306/BedrockOnLinux](https://github.com/Wyze3306/BedrockOnLinux) — somente com `roudix.gaming.apps.bedrock.enable` |
| lanzaboote | [nix-community/lanzaboote](https://github.com/nix-community/lanzaboote) — Secure Boot com systemd-boot |
| roudix-eac | [RoudineBWT/roudix-eac](https://github.com/RoudineBWT/roudix-eac) — commit fixado, usado somente com `roudix.boot.eac.enable` |

---

## Veja também

| Projeto | Descrição |
|---------|-------------|
| [GLF OS](https://framagit.org/gaming-linux-fr/glf-os/glf-os) | Distro gamer baseada em NixOS da Gaming Linux FR |

---

## Dotfiles pessoais

Os arquivos de configuração pessoais ficam em `dotfiles/perso/` — estão no gitignore (exceto `dotfiles/perso/README.md`) e nunca são tocados pelo `git pull` nem pelo atualizador automático.

Veja [`dotfiles/perso/README.md`](dotfiles/perso/README.md) para a estrutura e o uso.

Para ajustes em nível de compositor (monitores, atalhos, espaçamentos…), use os arquivos de ajustes de usuário gerados — eles são gerenciados pelo home-manager e ficam a salvo do `git pull`. Veja [Desktop e shells](docs/desktop.md#personal-compositor-overrides) para mais detalhes.

## Desenvolvimento

```bash
nix develop     # dev shell: just, ruff, statix, deadnix, shellcheck, gettext
just            # lista as tarefas
just ci         # tudo que a CI verifica (avalia cada host, lint, Python, traduções)
```

O instalador é traduzido com gettext — veja [Instalador › Traduções](iso/roudix-installer/README.md#traductions).

## Licença
   MIT — veja [LICENSE](LICENSE). A Roudix Store é GPL-2.0-only e alguns
   arquivos de terceiros mantêm suas próprias licenças: veja [THIRD_PARTY.md](THIRD_PARTY.md).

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
