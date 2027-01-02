[🇬🇧](README.md "English") · [🇫🇷](README.fr.md "Français") · [🇪🇸](README.es.md "Español") · [🇧🇷](README.pt_BR.md "Português (Brasil)") · **🇷🇺** · [🇨🇳](README.zh_CN.md "简体中文") · [🇮🇳](README.hi.md "हिन्दी") · [🇸🇦](README.ar.md "العربية")

<div align="center">
<img src="assets/logo/roudix-logo.png" width="250"/>

# Roudix
### NixOS, заточенная под игры и творчество — твой рабочий стол, твоё ядро, твои правила.

<sub>8 рабочих столов · ядро CachyOS · Gaming Mode · графические инструменты настройки</sub>

![NixOS](https://img.shields.io/badge/NixOS-unstable-5277C3?style=for-the-badge&logo=nixos&logoColor=white)
![Wayland](https://img.shields.io/badge/Wayland-Niri%20%2F%20Hyprland%20%2F%20MangoWC%20%2F%20Umbriel-FFB800?style=for-the-badge&logo=wayland&logoColor=black)
![Kernel](https://img.shields.io/badge/Kernel-CachyOS-FF4500?style=for-the-badge&logo=linux&logoColor=white)

<br/>

| Превью |
|:---:|
| <img src="assets/screenshot/preview-slideshow.webp" alt="Слайд-шоу Roudix: Umbriel (Pollen, Noctalia), GNOME, KDE Plasma, COSMIC, Cinnamon и Xfce" width="900"/> |

<sub>Личная настройка — у вас всё будет выглядеть иначе, в зависимости от вашей конфигурации 👀</sub><br/>
<sub>Настройка Wayland-композиторов остаётся за вами: Roudix поставляет только конфигурацию по умолчанию для Noctalia, Dux Shell и (только Hyprland) Caelestia.</sub>

</div>

---

## Быстрый старт

| У меня… | Что делать |
|---------|------------|
| Чистый ПК | Запишите **ISO Roudix** и следуйте графическому установщику → [Установка › Вариант A](docs/installation.ru.md) |
| NixOS уже установлена | `nix run "github:RoudineBWT/Roudix?dir=iso/roudix-installer"` → [Вариант B](docs/installation.ru.md) |
| Хочется всё сделать вручную | [Ручная установка](docs/installation.ru.md) |

После установки: `update` обновляет и пересобирает систему, `roudix-switch <de>` меняет рабочий стол, а **Roudix Customizer** меняет почти всё остальное без правки Nix.

---

## Оборудование

| Компонент | Модель |
|-----------|-------|
| CPU | Intel Core i5-13600KF |
| GPU | AMD Radeon RX 7900 XT |

---

## Стек

| Слой | Выбор |
|-------|--------|
| ОС | Roudix (NixOS unstable) |
| Kernel | CachyOS (выберите вариант ядра в разделе [Возможности](docs/features.ru.md) или [Установка](docs/installation.ru.md)) |
| Bootloader | Limine (по умолчанию) · systemd-boot |
| Compositor | Niri (прокручиваемая мозаика) · Hyprland (динамическая мозаика) · MangoWC · Umbriel (прокручиваемая мозаика, нативный для Noctalia) |
| Графическая оболочка | Noctalia · Dux Shell · Caelestia |
| Окружение рабочего стола | KDE Plasma · GNOME · Cinnamon · Xfce · COSMIC |
| Менеджер входа | Noctalia Greeter (Noctalia) · DMS Greeter (DMS) · DMS Greeter (DMS / Caelestia) · plasma-login-manager (KDE) · GDM (GNOME) · LightDM (Cinnamon / Xfce) · cosmic-greeter (COSMIC) |
| Терминал | Настраивается (Ghostty, Kitty, Alacritty, Foot, WezTerm, Konsole, Ptyxis, Velocitty) |
| Оболочка | Fish · Bash |
| Браузер | Настраивается (Brave, Helium, Ardia, Vivaldi, Firefox, LibreWolf, Chromium, Ungoogled Chromium, Chrome, Edge — Zen через `roudix.zen`) |
| Файловый менеджер | Настраивается (Nautilus, Thunar, Dolphin, Nemo) |
| Редактор | Настраивается (Zed, VS Code, Neovim, нет) |
| Chat | Discord (Vencord · vanilla · нет) + Matrix (Element · Cinny · нет) |
| Музыка | Настраивается (Spotify + Spicetify, YouTube Music Desktop, Sonora, нет) |

---

## Документация

| | |
|-|-|
| 🖥️ [Рабочий стол и оболочки](docs/desktop.ru.md) | Смена композиторов и графических оболочек, личные настройки (Niri, Hyprland, GNOME, KDE) |
| ⚡ [Алиасы и функции](docs/aliases.ru.md) | Все алиасы и функции оболочки — `roudix-switch`, `roudix-shell-switch`, `rebuild`… |
| 🚀 [Установка](docs/installation.ru.md) | Руководство по автоматической и ручной установке |
| ✨ [Возможности](docs/features.ru.md) | Полный список возможностей по окружениям рабочего стола |
| 🔄 [Автообновление](docs/autoupdate.ru.md) | Настройка автоматического git pull + пересборки |
| 🎛️ [Шаблоны Noctalia](docs/noctalia.md) | Готовые панель / док / виджеты Noctalia с переключением на лету (на английском) |
| 🛡️ [Secure Boot и EAC](docs/secure-boot-eac.md) | Опциональный Secure Boot и загрузочная запись Easy Anti-Cheat Linux v2 (на английском) |

---

## Структура

```
roudix/
├── flake.nix / flake.lock           # Входы и выходы (одна запись nixosConfigurations на каждый hosts/<name>/)
├── version.nix / branding.nix       # Брендинг Roudix OS (os-release, distroName)
├── Justfile                         # Задачи разработки (`just ci`)
├── docs/                            # Документация
│   └── desktop / aliases / installation / features / autoupdate (.md + .<lang>.md) · noctalia.md · secure-boot-eac.md
│
├── hosts/                           # По одной папке на машину — каждая становится nixosConfigurations.<name>
│   ├── roudix/ · nixie/             # DE выбирается через roudix.desktop.type
│   │   ├── configuration.nix
│   │   ├── username.nix             # в gitignore — ваше имя пользователя (см. установку)
│   │   ├── local.nix                # в gitignore — ваши личные системные переопределения
│   │   ├── local.nix.example        # скопируйте в local.nix, чтобы начать
│   │   ├── firewall.local.nix       # в gitignore — создаётся roudix-firewall
│   │   └── hardware-configuration.nix  # в gitignore
│
├── dotfiles/                        # Исходные конфигурационные файлы, управляемые Home Manager
│   ├── easyeffects/ · fastfetch/    # Пресеты EasyEffects, логотип fastfetch (roudix-ascii.txt)
│   ├── hyprland/                    # Конфиг Hyprland (Lua) — одно дерево для всех графических оболочек
│   │   ├── hyprland.lua             # Точка входа: загружает модули из config/
│   │   └── config/                  # shell.lua, shells/, binds/, rules/, ws.lua, monitors.lua… (nix-plugins.lua / nix-apps.lua генерирует Nix)
│   └── perso/                       # Личный конфиг (в gitignore)
│
├── iso/                             # Live-ISO + графический установщик
│   └── roudix-installer/            # Установщик на GTK4/libadwaita (disko, режим «существующая NixOS», переводы через gettext)
├── scripts/                         # CI / инструменты (i18n.sh, release.sh, check-path-refs.py, ai-commit.py…)
│
├── pkgs/
│   ├── roudix-branding / roudix-config / roudix-welcome
│   ├── roudix-switcher/             # GUI Roudix Customizer/Settings (рабочий стол, игры, редактор, терминал, браузер, оболочка, файловый менеджер, чат, система, интеграция)
│   ├── roudix-hardware
│   ├── roudix-firewall/             # GUI межсетевого экрана (порты, доверенные интерфейсы → hosts/<host>/firewall.local.nix)
│   ├── roudix-samba/                # Общие ресурсы Samba
│   ├── roudix-disk/ · roudix-store/ # Дисковая утилита · центр приложений (Nix + Flatpak)
│   └── nemo-terminal/
│
└── modules/
    ├── desktop-pkgs.nix             # выбор пакетов niri/mango/umbriel/shell (nixpkgs или flake)
    ├── system/                      # Модули NixOS системного уровня
    │   ├── desktop/                 # По модулю на каждый DE + общие настройки рабочего стола
    │   │   ├── default.nix          # roudix.desktop.type / .shell / .latest
    │   │   ├── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic .nix
    │   │   └── keyboard.nix · icon-theme.nix · desktop-integration.nix
    │   ├── boot/                    # Загрузчик, ядро и CPU
    │   │   └── boot.nix · secure-boot.nix · boot.local.nix (gitignored) · kernel.nix · cpu.nix · bootloader/
    │   ├── apps/                    # Модули выбора приложений (по одной опции roudix.* на каждый)
    │   │   └── browser/ communication/ creation/ media/ utilities/ apps.nix
    │   ├── packaging/               # appimage.nix · flatpak.nix · store.nix
    │   ├── nix/                     # Настройки Nix, кэши, автообновление, команда `update`
    │   │   └── autoupdate.nix · binary-caches.nix · common.nix · update.nix · roudix-update.{nix,sh} · completions/
    │   ├── core/                    # окружение, fstrim, оболочка по умолчанию, тюнинг (ZRAM/sysctl)
    │   ├── audio/                   # pipewire.nix
    │   ├── gaming/                  # Steam, Gamescope, сессия Gaming Mode, SCX, фикс hosts для GTA
    │   ├── gpu/                     # AMD / NVIDIA / Intel / ВМ + mesa-git, андервольт
    │   ├── rgb/                     # roudix.rgb (openlinkhub / openrgb / нет)
    │   ├── power/                   # laptop.nix
    │   └── virtualization/          # QEMU/KVM, контейнеры, гость ВМ, Waydroid
    │
    └── home/                        # Модули Home Manager пользовательского уровня
        ├── common.nix               # Общий конфиг home
        ├── local.nix                # в gitignore
        ├── niri-custom.nix / umbriel-custom.nix / mango-custom.nix / hyprland-custom.nix  # в gitignore (личные переопределения композитора)
        ├── shell/                   # bash/fish/fastfetch + roudix-switch / -kernel-switch / -shell-switch
        ├── dev/                     # git, ssh, gitwatch (git.nix / ssh.nix в gitignore — скопируйте .example)
        ├── apps/                    # Конфиг приложений на стороне home (browser/zen, media/spicetify, store…)
        ├── theming/                 # GTK, иконки (Papirus/Tela), палитра, MangoHud, тема терминала
        ├── gaming/                  # gaming-home.nix
        └── desktop/                 # По одной папке на каждый DE, зеркало modules/system/desktop/
            ├── default.nix          # Импортирует все восемь (каждый защищён через lib.mkIf)
            └── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic
```

---

## Входы flake

| Вход | Источник |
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
| nixpkgs-master / nixpkgs-staging-next | [NixOS/nixpkgs](https://github.com/NixOS/nixpkgs) — только для ядер из nixpkgs (`hardware.myKernelSource`) |
| mango | [mangowm/mango](https://github.com/mangowm/mango) |
| noctalia-greeter | [noctalia-dev/noctalia-greeter](https://github.com/noctalia-dev/noctalia-greeter) |
| dank-greeter | [duxlabs-dev/dux-greeter](https://github.com/duxlabs-dev/dux-greeter) |
| jovian | [Jovian-Experiments/Jovian-NixOS](https://github.com/Jovian-Experiments/Jovian-NixOS) — только Decky Loader |
| nixos-appstream-data | [vlinkz/nixos-appstream-data](https://github.com/vlinkz/nixos-appstream-data) — каталог Roudix Store |
| sonora | [sonorahq/sonora](https://github.com/sonorahq/sonora) |
| roudix-icon-theme | [RoudineBWT/Roudix-icon-theme](https://github.com/RoudineBWT/Roudix-icon-theme) — нативные темы иконок Roudix |
| roudix-wallpapers | [RoudineBWT/roudix-wallpapers](https://github.com/RoudineBWT/roudix-wallpapers) — все обои |
| luciole | [noctalia-dev/luciole](https://github.com/noctalia-dev/luciole) — файловый менеджер Noctalia |
| dux-files | [duxlabs-dev/dux-files](https://github.com/duxlabs-dev/dux-files) — файловый менеджер Dux Shell |
| bedrock-on-linux | [Wyze3306/BedrockOnLinux](https://github.com/Wyze3306/BedrockOnLinux) — только с `roudix.gaming.apps.bedrock.enable` |
| lanzaboote | [nix-community/lanzaboote](https://github.com/nix-community/lanzaboote) — Secure Boot с systemd-boot |
| roudix-eac | [RoudineBWT/roudix-eac](https://github.com/RoudineBWT/roudix-eac) — закреплённый коммит, используется только с `roudix.boot.eac.enable` |

---

## См. также

| Проект | Описание |
|---------|-------------|
| [GLF OS](https://framagit.org/gaming-linux-fr/glf-os/glf-os) | Игровой дистрибутив на базе NixOS от Gaming Linux FR |

---

## Личные dotfiles

Личные конфигурационные файлы лежат в `dotfiles/perso/` — они внесены в gitignore (кроме `dotfiles/perso/README.md`), и `git pull` и автообновление их никогда не затрагивают.

Структуру и использование см. в [`dotfiles/perso/README.md`](dotfiles/perso/README.md).

Для настроек на уровне композитора (мониторы, сочетания клавиш, отступы…) используйте вместо этого сгенерированные пользовательские файлы переопределений — ими управляет home-manager, и они защищены от `git pull`. Подробности см. в [Рабочий стол и оболочки](docs/desktop.md#personal-compositor-overrides).

## Разработка

```bash
nix develop     # dev shell: just, ruff, statix, deadnix, shellcheck, gettext
just            # список задач
just ci         # всё, что проверяет CI (оценка каждого хоста, lint, Python, переводы)
```

Установщик переведён через gettext — см. [Установщик › Переводы](iso/roudix-installer/README.md#traductions).

## Лицензия
   MIT — см. [LICENSE](LICENSE). Roudix Store распространяется под GPL-2.0-only, а некоторые
   сторонние файлы сохраняют собственные лицензии: см. [THIRD_PARTY.md](THIRD_PARTY.md).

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
