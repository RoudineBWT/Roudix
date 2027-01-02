[🇬🇧](README.md "English") · [🇫🇷](README.fr.md "Français") · [🇪🇸](README.es.md "Español") · [🇧🇷](README.pt_BR.md "Português (Brasil)") · [🇷🇺](README.ru.md "Русский") · [🇨🇳](README.zh_CN.md "简体中文") · [🇮🇳](README.hi.md "हिन्दी") · **🇸🇦**

<div align="center">
<img src="assets/logo/roudix-logo.png" width="250"/>

# Roudix
### NixOS مضبوط للألعاب والإبداع — سطح مكتبك، نواتك، قواعدك.

<sub>8 أسطح مكتب · نواة CachyOS · Gaming Mode · أدوات تخصيص رسومية</sub>

![NixOS](https://img.shields.io/badge/NixOS-unstable-5277C3?style=for-the-badge&logo=nixos&logoColor=white)
![Wayland](https://img.shields.io/badge/Wayland-Niri%20%2F%20Hyprland%20%2F%20MangoWC%20%2F%20Umbriel-FFB800?style=for-the-badge&logo=wayland&logoColor=black)
![Kernel](https://img.shields.io/badge/Kernel-CachyOS-FF4500?style=for-the-badge&logo=linux&logoColor=white)

<br/>

| معاينة |
|:---:|
| <img src="assets/screenshot/preview-slideshow.webp" alt="عرض شرائح لمعاينة Roudix: Umbriel (Pollen, Noctalia) وGNOME وKDE Plasma وCOSMIC وCinnamon وXfce" width="900"/> |

<sub>تخصيص شخصي — سيبدو إعدادك مختلفًا بحسب تهيئتك 👀</sub><br/>
<sub>مُركِّبات Wayland متروكة لك لتخصيصها: يوفّر Roudix فقط الإعدادات الافتراضية لـ Noctalia وDux Shell و(لـ Hyprland فقط) Caelestia.</sub>

</div>

---

## بداية سريعة

| لدي… | افعل هذا |
|------|----------|
| حاسوب فارغ | اكتب **Roudix ISO** على وسيط الإقلاع واتبع المُثبِّت الرسومي → [التثبيت › الخيار A](docs/installation.ar.md) |
| NixOS مثبّت مسبقًا | `nix run "github:RoudineBWT/Roudix?dir=iso/roudix-installer"` → [الخيار B](docs/installation.ar.md) |
| رغبة في فعل كل شيء يدويًا | [التثبيت اليدوي](docs/installation.ar.md) |

بعد التثبيت: يقوم `update` بالسحب وإعادة البناء، ويغيّر `roudix-switch <de>` سطح المكتب، ويغيّر **Roudix Customizer** تقريبًا كل شيء آخر دون لمس Nix.

---

## العتاد

| المكوّن | الطراز |
|-----------|-------|
| CPU | Intel Core i5-13600KF |
| GPU | AMD Radeon RX 7900 XT |

---

## المكدّس

| الطبقة | الاختيار |
|-------|--------|
| نظام التشغيل | Roudix (NixOS unstable) |
| Kernel | CachyOS (اختر نسخة النواة من [الميزات](docs/features.ar.md) أو [التثبيت](docs/installation.ar.md)) |
| Bootloader | Limine (افتراضي) · systemd-boot |
| Compositor | Niri (تبليط قابل للتمرير) · Hyprland (تبليط ديناميكي) · MangoWC · Umbriel (تبليط قابل للتمرير, أصلي في Noctalia) |
| الواجهة الرسومية (shell) | Noctalia · Dux Shell · Caelestia |
| بيئة سطح المكتب | KDE Plasma · GNOME · Cinnamon · Xfce · COSMIC |
| مدير تسجيل الدخول | Noctalia Greeter (Noctalia) · DMS Greeter (DMS) · DMS Greeter (DMS / Caelestia) · plasma-login-manager (KDE) · GDM (GNOME) · LightDM (Cinnamon / Xfce) · cosmic-greeter (COSMIC) |
| الطرفية | قابل للضبط (Ghostty, Kitty, Alacritty, Foot, WezTerm, Konsole, Ptyxis, Velocitty) |
| الصدفة (Shell) | Fish · Bash |
| المتصفح | قابل للضبط (Brave, Helium, Ardia, Vivaldi, Firefox, LibreWolf, Chromium, Ungoogled Chromium, Chrome, Edge — Zen عبر `roudix.zen`) |
| مدير الملفات | قابل للضبط (Nautilus, Thunar, Dolphin, Nemo) |
| المحرر | قابل للضبط (Zed, VS Code, Neovim، بدون) |
| الدردشة | Discord (Vencord · vanilla · بدون) + Matrix (Element · Cinny · بدون) |
| الموسيقى | قابل للضبط (Spotify + Spicetify, YouTube Music Desktop, Sonora، بدون) |

---

## التوثيق

| | |
|-|-|
| 🖥️ [سطح المكتب والواجهات](docs/desktop.ar.md) | تبديل المُركِّبات والواجهات الرسومية، والتخصيصات الشخصية (Niri, Hyprland, GNOME, KDE) |
| ⚡ [الأسماء المستعارة والدوال](docs/aliases.ar.md) | جميع الأسماء المستعارة والدوال في الصدفة — `roudix-switch`, `roudix-shell-switch`, `rebuild`… |
| 🚀 [التثبيت](docs/installation.ar.md) | دليل التثبيت التلقائي واليدوي |
| ✨ [الميزات](docs/features.ar.md) | قائمة الميزات الكاملة حسب بيئة سطح المكتب |
| 🔄 [التحديث التلقائي](docs/autoupdate.ar.md) | إعداد git pull + إعادة البناء التلقائيين |
| 🎛️ [قوالب Noctalia](docs/noctalia.md) | شريط / رصيف / ودجات Noctalia جاهزة، قابلة للتبديل مباشرة (بالإنجليزية) |
| 🛡️ [Secure Boot وEAC](docs/secure-boot-eac.md) | Secure Boot اختياري ومدخل إقلاع Easy Anti-Cheat Linux v2 (بالإنجليزية) |

---

## البنية

```
roudix/
├── flake.nix / flake.lock           # المدخلات والمخرجات (إدخال nixosConfigurations واحد لكل hosts/<name>/)
├── version.nix / branding.nix       # هوية Roudix OS (os-release, distroName)
├── Justfile                         # مهام التطوير (`just ci`)
├── docs/                            # التوثيق
│   └── desktop / aliases / installation / features / autoupdate (.md + .<lang>.md) · noctalia.md · secure-boot-eac.md
│
├── hosts/                           # مجلد واحد لكل جهاز — كل واحد يصبح nixosConfigurations.<name>
│   ├── roudix/ · nixie/             # بيئة سطح المكتب تُحدَّد عبر roudix.desktop.type
│   │   ├── configuration.nix
│   │   ├── username.nix             # في gitignore — اسم المستخدم الخاص بك (انظر التثبيت)
│   │   ├── local.nix                # في gitignore — تجاوزاتك الشخصية للنظام
│   │   ├── local.nix.example        # انسخه إلى local.nix للبدء
│   │   ├── firewall.local.nix       # في gitignore — يكتبه roudix-firewall
│   │   └── hardware-configuration.nix  # في gitignore
│
├── dotfiles/                        # ملفات الإعداد الخام التي يديرها Home Manager
│   ├── easyeffects/ · fastfetch/    # إعدادات EasyEffects المسبقة، شعار fastfetch (roudix-ascii.txt)
│   ├── hyprland/                    # إعداد Hyprland (Lua) — شجرة واحدة لكل الواجهات الرسومية
│   │   ├── hyprland.lua             # نقطة الدخول: تحمّل وحدات config/
│   │   └── config/                  # shell.lua, shells/, binds/, rules/, ws.lua, monitors.lua… (nix-plugins.lua / nix-apps.lua يولّدهما Nix)
│   └── perso/                       # الإعداد الشخصي (في gitignore)
│
├── iso/                             # ISO حي + مُثبِّت رسومي
│   └── roudix-installer/            # مُثبِّت GTK4/libadwaita (disko، وضع «NixOS موجود»، ترجمات gettext)
├── scripts/                         # CI / الأدوات (i18n.sh, release.sh, check-path-refs.py, ai-commit.py…)
│
├── pkgs/
│   ├── roudix-branding / roudix-config / roudix-welcome
│   ├── roudix-switcher/             # واجهة Roudix Customizer/Settings (سطح المكتب، الألعاب، المحرر، الطرفية، المتصفح، الصدفة، مدير الملفات، الدردشة، النظام، التكامل)
│   ├── roudix-hardware
│   ├── roudix-firewall/             # واجهة الجدار الناري (المنافذ، الواجهات الموثوقة → hosts/<host>/firewall.local.nix)
│   ├── roudix-samba/                # مشاركات Samba
│   ├── roudix-disk/ · roudix-store/ # أداة الأقراص · مركز البرامج (Nix + Flatpak)
│   └── nemo-terminal/
│
└── modules/
    ├── desktop-pkgs.nix             # اختيار حزم niri/mango/umbriel/shell (nixpkgs أو flake)
    ├── system/                      # وحدات NixOS على مستوى النظام
    │   ├── desktop/                 # وحدة لكل بيئة سطح مكتب + إعدادات سطح المكتب المشتركة
    │   │   ├── default.nix          # roudix.desktop.type / .shell / .latest
    │   │   ├── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic .nix
    │   │   └── keyboard.nix · icon-theme.nix · desktop-integration.nix
    │   ├── boot/                    # مُحمِّل الإقلاع والنواة والمعالج
    │   │   └── boot.nix · secure-boot.nix · boot.local.nix (gitignored) · kernel.nix · cpu.nix · bootloader/
    │   ├── apps/                    # وحدات اختيار التطبيقات (خيار roudix.* واحد لكل وحدة)
    │   │   └── browser/ communication/ creation/ media/ utilities/ apps.nix
    │   ├── packaging/               # appimage.nix · flatpak.nix · store.nix
    │   ├── nix/                     # إعدادات Nix، الذاكرات المؤقتة، التحديث التلقائي، أمر `update`
    │   │   └── autoupdate.nix · binary-caches.nix · common.nix · update.nix · roudix-update.{nix,sh} · completions/
    │   ├── core/                    # البيئة، fstrim، الصدفة الافتراضية، الضبط (ZRAM/sysctl)
    │   ├── audio/                   # pipewire.nix
    │   ├── gaming/                  # Steam، Gamescope، جلسة Gaming Mode، SCX، إصلاح hosts للعبة GTA
    │   ├── gpu/                     # AMD / NVIDIA / Intel / آلة افتراضية + mesa-git، خفض الجهد
    │   ├── rgb/                     # roudix.rgb (openlinkhub / openrgb / بدون)
    │   ├── power/                   # laptop.nix
    │   └── virtualization/          # QEMU/KVM، الحاويات، ضيف آلة افتراضية، Waydroid
    │
    └── home/                        # وحدات Home Manager على مستوى المستخدم
        ├── common.nix               # إعداد home المشترك
        ├── local.nix                # في gitignore
        ├── niri-custom.nix / umbriel-custom.nix / mango-custom.nix / hyprland-custom.nix  # في gitignore (تجاوزات المُركِّب الشخصية)
        ├── shell/                   # bash/fish/fastfetch + roudix-switch / -kernel-switch / -shell-switch
        ├── dev/                     # git, ssh, gitwatch (ملفا git.nix / ssh.nix في gitignore — انسخ ملف .example)
        ├── apps/                    # إعداد التطبيقات من جهة home (browser/zen, media/spicetify, store…)
        ├── theming/                 # GTK، الأيقونات (Papirus/Tela)، لوحة الألوان، MangoHud، سمة الطرفية
        ├── gaming/                  # gaming-home.nix
        └── desktop/                 # مجلد لكل بيئة سطح مكتب، مرآة لـ modules/system/desktop/
            ├── default.nix          # يستورد الثمانية جميعها (كل واحد محمي بـ lib.mkIf)
            └── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic
```

---

## مدخلات flake

| المدخل | المصدر |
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
| nixpkgs-master / nixpkgs-staging-next | [NixOS/nixpkgs](https://github.com/NixOS/nixpkgs) — لنوى nixpkgs فقط (`hardware.myKernelSource`) |
| mango | [mangowm/mango](https://github.com/mangowm/mango) |
| noctalia-greeter | [noctalia-dev/noctalia-greeter](https://github.com/noctalia-dev/noctalia-greeter) |
| dank-greeter | [duxlabs-dev/dux-greeter](https://github.com/duxlabs-dev/dux-greeter) |
| jovian | [Jovian-Experiments/Jovian-NixOS](https://github.com/Jovian-Experiments/Jovian-NixOS) — Decky Loader فقط |
| nixos-appstream-data | [vlinkz/nixos-appstream-data](https://github.com/vlinkz/nixos-appstream-data) — فهرس Roudix Store |
| sonora | [sonorahq/sonora](https://github.com/sonorahq/sonora) |
| roudix-icon-theme | [RoudineBWT/Roudix-icon-theme](https://github.com/RoudineBWT/Roudix-icon-theme) — سمات أيقونات Roudix الأصلية |
| roudix-wallpapers | [RoudineBWT/roudix-wallpapers](https://github.com/RoudineBWT/roudix-wallpapers) — جميع الخلفيات |
| luciole | [noctalia-dev/luciole](https://github.com/noctalia-dev/luciole) — مدير ملفات Noctalia |
| dux-files | [duxlabs-dev/dux-files](https://github.com/duxlabs-dev/dux-files) — مدير ملفات Dux Shell |
| bedrock-on-linux | [Wyze3306/BedrockOnLinux](https://github.com/Wyze3306/BedrockOnLinux) — فقط مع `roudix.gaming.apps.bedrock.enable` |
| lanzaboote | [nix-community/lanzaboote](https://github.com/nix-community/lanzaboote) — Secure Boot مع systemd-boot |
| roudix-eac | [RoudineBWT/roudix-eac](https://github.com/RoudineBWT/roudix-eac) — commit مثبّت، يُستخدم فقط مع `roudix.boot.eac.enable` |

---

## انظر أيضًا

| المشروع | الوصف |
|---------|-------------|
| [GLF OS](https://framagit.org/gaming-linux-fr/glf-os/glf-os) | توزيعة ألعاب مبنية على NixOS من Gaming Linux FR |

---

## ملفات dotfiles الشخصية

توجد ملفات الإعدادات الشخصية في `dotfiles/perso/` — وهي مُدرجة في gitignore (باستثناء `dotfiles/perso/README.md`) ولا يمسّها `git pull` ولا المحدِّث التلقائي أبدًا.

راجع [`dotfiles/perso/README.md`](dotfiles/perso/README.md) للبنية وطريقة الاستخدام.

للتخصيصات على مستوى المُركِّب (الشاشات، الاختصارات، المسافات…)، استخدم بدلًا من ذلك ملفات التخصيص المولَّدة للمستخدم — يديرها home-manager وهي بمنأى عن `git pull`. راجع [سطح المكتب والواجهات](docs/desktop.md#personal-compositor-overrides) لمزيد من التفاصيل.

## التطوير

```bash
nix develop     # بيئة التطوير: just وruff وstatix وdeadnix وshellcheck وgettext
just            # يعرض المهام
just ci         # كل ما تفحصه CI (تقييم كل مضيف، lint، Python، الترجمات)
```

تُترجم الواجهة المثبّتة عبر gettext — راجع [المثبّت › الترجمات](iso/roudix-installer/README.md#traductions).

## الترخيص
   MIT — راجع [LICENSE](LICENSE). متجر Roudix Store مرخّص بـ GPL-2.0-only وتحتفظ بعض
   ملفات الجهات الخارجية بتراخيصها الخاصة: راجع [THIRD_PARTY.md](THIRD_PARTY.md).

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
