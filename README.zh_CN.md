[🇬🇧](README.md "English") · [🇫🇷](README.fr.md "Français") · [🇪🇸](README.es.md "Español") · [🇧🇷](README.pt_BR.md "Português (Brasil)") · [🇷🇺](README.ru.md "Русский") · **🇨🇳** · [🇮🇳](README.hi.md "हिन्दी") · [🇸🇦](README.ar.md "العربية")

<div align="center">
<img src="assets/logo/roudix-logo.png" width="250"/>

# Roudix
### NixOS，为游戏与创作而调校 — 你的桌面，你的内核，你的规则。

<sub>8 种桌面 · CachyOS 内核 · Gaming Mode · 图形化定制工具</sub>

![NixOS](https://img.shields.io/badge/NixOS-unstable-5277C3?style=for-the-badge&logo=nixos&logoColor=white)
![Wayland](https://img.shields.io/badge/Wayland-Niri%20%2F%20Hyprland%20%2F%20MangoWC%20%2F%20Umbriel-FFB800?style=for-the-badge&logo=wayland&logoColor=black)
![Kernel](https://img.shields.io/badge/Kernel-CachyOS-FF4500?style=for-the-badge&logo=linux&logoColor=white)

<br/>

| 预览 |
|:---:|
| <img src="assets/screenshot/preview-slideshow.webp" alt="Roudix 预览幻灯片：Umbriel (Pollen, Noctalia)、GNOME、KDE Plasma、COSMIC、Cinnamon 和 Xfce" width="900"/> |

<sub>个人定制 — 你的外观会因配置而异 👀</sub><br/>
<sub>Wayland 合成器留给你自行定制：Roudix 只提供 Noctalia、Dux Shell 以及（仅 Hyprland）Caelestia 的默认配置。</sub>

</div>

---

## 快速开始

| 我有… | 怎么做 |
|-----|-----|
| 一台全新的电脑 | 烧录 **Roudix ISO** 并按照图形安装器操作 → [安装 › 方案 A](docs/installation.zh_CN.md) |
| 已安装 NixOS | `nix run "github:RoudineBWT/Roudix?dir=iso/roudix-installer"` → [方案 B](docs/installation.zh_CN.md) |
| 想全部手动完成 | [手动安装](docs/installation.zh_CN.md) |

安装完成后：`update` 拉取并重新构建，`roudix-switch <de>` 切换桌面，**Roudix Customizer** 无需接触 Nix 即可更改几乎所有其他设置。

---

## 硬件

| 组件 | 型号 |
|-----------|-------|
| CPU | Intel Core i5-13600KF |
| GPU | AMD Radeon RX 7900 XT |

---

## 技术栈

| 层 | 选择 |
|-------|--------|
| 操作系统 | Roudix (NixOS unstable) |
| Kernel | CachyOS（内核变体请参见[功能](docs/features.zh_CN.md)或[安装](docs/installation.zh_CN.md)） |
| Bootloader | Limine (默认) · systemd-boot |
| Compositor | Niri (可滚动平铺) · Hyprland (动态平铺) · MangoWC · Umbriel (可滚动平铺, Noctalia 原生) |
| 图形 shell | Noctalia · Dux Shell · Caelestia |
| 桌面环境 | KDE Plasma · GNOME · Cinnamon · Xfce · COSMIC |
| 显示管理器 | Noctalia Greeter (Noctalia) · DMS Greeter (DMS) · DMS Greeter (DMS / Caelestia) · plasma-login-manager (KDE) · GDM (GNOME) · LightDM (Cinnamon / Xfce) · cosmic-greeter (COSMIC) |
| 终端 | 可配置 (Ghostty, Kitty, Alacritty, Foot, WezTerm, Konsole, Ptyxis, Velocitty) |
| Shell | Fish · Bash |
| 浏览器 | 可配置 (Brave, Helium, Ardia, Vivaldi, Firefox, LibreWolf, Chromium, Ungoogled Chromium, Chrome, Edge — Zen 通过 `roudix.zen`) |
| 文件管理器 | 可配置 (Nautilus, Thunar, Dolphin, Nemo) |
| 编辑器 | 可配置 (Zed, VS Code, Neovim, 无) |
| 聊天 | Discord (Vencord · vanilla · 无) + Matrix (Element · Cinny · 无) |
| 音乐 | 可配置 (Spotify + Spicetify, YouTube Music Desktop, Sonora, 无) |

---

## 文档

| | |
|-|-|
| 🖥️ [桌面与 shell](docs/desktop.zh_CN.md) | 切换合成器和图形 shell，个人覆盖配置 (Niri, Hyprland, GNOME, KDE) |
| ⚡ [别名与函数](docs/aliases.zh_CN.md) | 所有 shell 别名和函数 — `roudix-switch`, `roudix-shell-switch`, `rebuild`… |
| 🚀 [安装](docs/installation.zh_CN.md) | 自动与手动安装指南 |
| ✨ [功能](docs/features.zh_CN.md) | 按桌面环境划分的完整功能列表 |
| 🔄 [自动更新](docs/autoupdate.zh_CN.md) | 自动 git pull + 重新构建的配置 |
| 🎛️ [Noctalia 模板](docs/noctalia.md) | 开箱即用的 Noctalia 状态栏 / 程序坞 / 小组件，可实时切换（英文） |
| 🛡️ [Secure Boot 与 EAC](docs/secure-boot-eac.md) | 可选的 Secure Boot 与 Easy Anti-Cheat Linux v2 启动项（英文） |

---

## 目录结构

```
roudix/
├── flake.nix / flake.lock           # 输入与输出（每个 hosts/<name>/ 对应一个 nixosConfigurations 条目）
├── version.nix / branding.nix       # Roudix OS 品牌信息（os-release、distroName）
├── Justfile                         # 开发任务（`just ci`）
├── docs/                            # 文档
│   └── desktop / aliases / installation / features / autoupdate (.md + .<lang>.md) · noctalia.md · secure-boot-eac.md
│
├── hosts/                           # 每台机器一个目录 — 每个都会成为 nixosConfigurations.<name>
│   ├── roudix/ · nixie/             # 通过 roudix.desktop.type 选择桌面环境
│   │   ├── configuration.nix
│   │   ├── username.nix             # 已 gitignore — 你的用户名（见安装说明）
│   │   ├── local.nix                # 已 gitignore — 你的个人系统覆盖配置
│   │   ├── local.nix.example        # 复制为 local.nix 即可开始
│   │   ├── firewall.local.nix       # 已 gitignore — 由 roudix-firewall 生成
│   │   └── hardware-configuration.nix  # 已 gitignore
│
├── dotfiles/                        # 由 Home Manager 管理的原始配置文件
│   ├── easyeffects/ · fastfetch/    # EasyEffects 预设、fastfetch 徽标（roudix-ascii.txt）
│   ├── hyprland/                    # Hyprland 配置（Lua）— 所有图形 shell 共用一棵配置树
│   │   ├── hyprland.lua             # 入口：加载 config/ 中的模块
│   │   └── config/                  # shell.lua、shells/、binds/、rules/、ws.lua、monitors.lua…（nix-plugins.lua / nix-apps.lua 由 Nix 生成）
│   └── perso/                       # 个人配置（已 gitignore）
│
├── iso/                             # Live ISO + 图形安装器
│   └── roudix-installer/            # GTK4/libadwaita 安装器（disko、“已有 NixOS”模式、gettext 翻译）
├── scripts/                         # CI / 工具（i18n.sh、release.sh、check-path-refs.py、ai-commit.py…）
│
├── pkgs/
│   ├── roudix-branding / roudix-config / roudix-welcome
│   ├── roudix-switcher/             # Roudix Customizer/Settings 图形界面（桌面、游戏、编辑器、终端、浏览器、shell、文件管理器、聊天、系统、集成）
│   ├── roudix-hardware
│   ├── roudix-firewall/             # 防火墙图形界面（端口、受信任接口 → hosts/<host>/firewall.local.nix）
│   ├── roudix-samba/                # Samba 共享（挂载与分享）
│   ├── roudix-disk/ · roudix-store/ # 磁盘工具 · 软件中心（Nix + Flatpak）
│   └── nemo-terminal/
│
└── modules/
    ├── desktop-pkgs.nix             # niri/mango/umbriel/shell 软件包选择（nixpkgs 或 flake）
    ├── system/                      # NixOS 系统级模块
    │   ├── desktop/                 # 每个桌面环境一个模块 + 共享桌面设置
    │   │   ├── default.nix          # roudix.desktop.type / .shell / .latest
    │   │   ├── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic .nix
    │   │   └── keyboard.nix · icon-theme.nix · desktop-integration.nix
    │   ├── boot/                    # 引导程序、内核与 CPU
    │   │   └── boot.nix · secure-boot.nix · boot.local.nix (gitignored) · kernel.nix · cpu.nix · bootloader/
    │   ├── apps/                    # 应用选择模块（每个对应一个 roudix.* 选项）
    │   │   └── browser/ communication/ creation/ media/ utilities/ apps.nix
    │   ├── packaging/               # appimage.nix · flatpak.nix · store.nix
    │   ├── nix/                     # Nix 设置、缓存、自动更新、`update` 命令
    │   │   └── autoupdate.nix · binary-caches.nix · common.nix · update.nix · roudix-update.{nix,sh} · completions/
    │   ├── core/                    # 环境、fstrim、默认 shell、调优（ZRAM/sysctl）
    │   ├── audio/                   # pipewire.nix
    │   ├── gaming/                  # Steam、Gamescope、Gaming Mode 会话、SCX、GTA hosts 修复
    │   ├── gpu/                     # AMD / NVIDIA / Intel / 虚拟机 + mesa-git、降压
    │   ├── rgb/                     # roudix.rgb（openlinkhub / openrgb / 无）
    │   ├── power/                   # laptop.nix
    │   └── virtualization/          # QEMU/KVM、容器、虚拟机客户端、Waydroid
    │
    └── home/                        # Home Manager 用户级模块
        ├── common.nix               # 共享 home 配置
        ├── local.nix                # 已 gitignore
        ├── niri-custom.nix / umbriel-custom.nix / mango-custom.nix / hyprland-custom.nix  # 已 gitignore（个人合成器覆盖配置）
        ├── shell/                   # bash/fish/fastfetch + roudix-switch / -kernel-switch / -shell-switch
        ├── dev/                     # git、ssh、gitwatch（git.nix / ssh.nix 已 gitignore — 复制 .example）
        ├── apps/                    # home 侧应用配置（browser/zen、media/spicetify、store…）
        ├── theming/                 # GTK、图标（Papirus/Tela）、配色、MangoHud、终端主题
        ├── gaming/                  # gaming-home.nix
        └── desktop/                 # 每个桌面环境一个文件夹，镜像 modules/system/desktop/
            ├── default.nix          # 导入全部八个（每个都由 lib.mkIf 保护）
            └── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic
```

---

## Flake 输入

| 输入 | 来源 |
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
| nixpkgs-master / nixpkgs-staging-next | [NixOS/nixpkgs](https://github.com/NixOS/nixpkgs) — 仅用于 nixpkgs 内核（`hardware.myKernelSource`） |
| mango | [mangowm/mango](https://github.com/mangowm/mango) |
| noctalia-greeter | [noctalia-dev/noctalia-greeter](https://github.com/noctalia-dev/noctalia-greeter) |
| dank-greeter | [duxlabs-dev/dux-greeter](https://github.com/duxlabs-dev/dux-greeter) |
| jovian | [Jovian-Experiments/Jovian-NixOS](https://github.com/Jovian-Experiments/Jovian-NixOS) — 仅 Decky Loader |
| nixos-appstream-data | [vlinkz/nixos-appstream-data](https://github.com/vlinkz/nixos-appstream-data) — Roudix Store 目录 |
| sonora | [sonorahq/sonora](https://github.com/sonorahq/sonora) |
| roudix-icon-theme | [RoudineBWT/Roudix-icon-theme](https://github.com/RoudineBWT/Roudix-icon-theme) — Roudix 原生图标主题 |
| roudix-wallpapers | [RoudineBWT/roudix-wallpapers](https://github.com/RoudineBWT/roudix-wallpapers) — 所有壁纸 |
| luciole | [noctalia-dev/luciole](https://github.com/noctalia-dev/luciole) — Noctalia 的文件管理器 |
| dux-files | [duxlabs-dev/dux-files](https://github.com/duxlabs-dev/dux-files) — Dux Shell 的文件管理器 |
| bedrock-on-linux | [Wyze3306/BedrockOnLinux](https://github.com/Wyze3306/BedrockOnLinux) — 仅在 `roudix.gaming.apps.bedrock.enable` 时使用 |
| lanzaboote | [nix-community/lanzaboote](https://github.com/nix-community/lanzaboote) — 搭配 systemd-boot 的 Secure Boot |
| roudix-eac | [RoudineBWT/roudix-eac](https://github.com/RoudineBWT/roudix-eac) — 固定提交，仅在 `roudix.boot.eac.enable` 时使用 |

---

## 另见

| 项目 | 描述 |
|---------|-------------|
| [GLF OS](https://framagit.org/gaming-linux-fr/glf-os/glf-os) | 由 Gaming Linux FR 制作的基于 NixOS 的游戏发行版 |

---

## 个人 dotfiles

个人配置文件位于 `dotfiles/perso/` — 它们已加入 gitignore（`dotfiles/perso/README.md` 除外），`git pull` 和自动更新程序绝不会触碰它们。

结构与用法请参见 [`dotfiles/perso/README.md`](dotfiles/perso/README.md)。

对于合成器级别的覆盖配置（显示器、快捷键、间距…），请改用生成的用户覆盖文件 — 它们由 home-manager 管理，不受 `git pull` 影响。详见[桌面与 shell](docs/desktop.md#personal-compositor-overrides)。

## 开发

```bash
nix develop     # 开发 shell：just、ruff、statix、deadnix、shellcheck、gettext
just            # 列出所有任务
just ci         # CI 检查的全部内容（评估每个主机、lint、Python、翻译）
```

安装程序使用 gettext 进行翻译 — 参见 [安装程序 › 翻译](iso/roudix-installer/README.md#traductions)。

## 许可证
   MIT — 参见 [LICENSE](LICENSE)。Roudix Store 采用 GPL-2.0-only，部分
   第三方文件保留其各自的许可证：参见 [THIRD_PARTY.md](THIRD_PARTY.md)。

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
