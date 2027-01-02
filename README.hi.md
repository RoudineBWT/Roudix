[🇬🇧](README.md "English") · [🇫🇷](README.fr.md "Français") · [🇪🇸](README.es.md "Español") · [🇧🇷](README.pt_BR.md "Português (Brasil)") · [🇷🇺](README.ru.md "Русский") · [🇨🇳](README.zh_CN.md "简体中文") · **🇮🇳** · [🇸🇦](README.ar.md "العربية")

<div align="center">
<img src="assets/logo/roudix-logo.png" width="250"/>

# Roudix
### NixOS, गेमिंग और क्रिएशन के लिए ट्यून किया हुआ — आपका डेस्कटॉप, आपका कर्नेल, आपके नियम।

<sub>8 डेस्कटॉप · CachyOS कर्नेल · Gaming Mode · ग्राफ़िकल कस्टमाइज़ेशन टूल</sub>

![NixOS](https://img.shields.io/badge/NixOS-unstable-5277C3?style=for-the-badge&logo=nixos&logoColor=white)
![Wayland](https://img.shields.io/badge/Wayland-Niri%20%2F%20Hyprland%20%2F%20MangoWC%20%2F%20Umbriel-FFB800?style=for-the-badge&logo=wayland&logoColor=black)
![Kernel](https://img.shields.io/badge/Kernel-CachyOS-FF4500?style=for-the-badge&logo=linux&logoColor=white)

<br/>

| पूर्वावलोकन |
|:---:|
| <img src="assets/screenshot/preview-slideshow.webp" alt="Roudix का पूर्वावलोकन स्लाइडशो: Umbriel (Pollen, Noctalia), GNOME, KDE Plasma, COSMIC, Cinnamon और Xfce" width="900"/> |

<sub>निजी कस्टमाइज़ेशन — आपके सेटअप के अनुसार आपका रूप अलग दिखेगा 👀</sub><br/>
<sub>Wayland कंपोज़िटर को कस्टमाइज़ करना आप पर छोड़ा गया है: Roudix केवल Noctalia, Dux Shell और (केवल Hyprland के लिए) Caelestia का डिफ़ॉल्ट कॉन्फ़िग देता है।</sub>

</div>

---

## त्वरित शुरुआत

| मेरे पास है… | यह करें |
|--------------|---------|
| खाली PC | **Roudix ISO** फ़्लैश करें और ग्राफ़िकल इंस्टॉलर का पालन करें → [इंस्टॉलेशन › विकल्प A](docs/installation.hi.md) |
| NixOS पहले से इंस्टॉल है | `nix run "github:RoudineBWT/Roudix?dir=iso/roudix-installer"` → [विकल्प B](docs/installation.hi.md) |
| सब कुछ हाथ से करने की इच्छा | [मैनुअल इंस्टॉलेशन](docs/installation.hi.md) |

इंस्टॉल होने के बाद: `update` पुल करके रीबिल्ड करता है, `roudix-switch <de>` डेस्कटॉप बदलता है, और **Roudix Customizer** Nix को छुए बिना लगभग बाकी सब कुछ बदल देता है।

---

## हार्डवेयर

| घटक | मॉडल |
|-----------|-------|
| CPU | Intel Core i5-13600KF |
| GPU | AMD Radeon RX 7900 XT |

---

## स्टैक

| परत | चुनाव |
|-------|--------|
| OS | Roudix (NixOS unstable) |
| Kernel | CachyOS (कर्नेल वैरिएंट [सुविधाएँ](docs/features.hi.md) या [इंस्टॉलेशन](docs/installation.hi.md) में देखें) |
| Bootloader | Limine (डिफ़ॉल्ट) · systemd-boot |
| Compositor | Niri (स्क्रोल होने वाली टाइलिंग) · Hyprland (डायनामिक टाइलिंग) · MangoWC · Umbriel (स्क्रोल होने वाली टाइलिंग, Noctalia-नेटिव) |
| ग्राफ़िकल शेल | Noctalia · Dux Shell · Caelestia |
| डेस्कटॉप एनवायरनमेंट | KDE Plasma · GNOME · Cinnamon · Xfce · COSMIC |
| डिस्प्ले मैनेजर | Noctalia Greeter (Noctalia) · DMS Greeter (DMS) · DMS Greeter (DMS / Caelestia) · plasma-login-manager (KDE) · GDM (GNOME) · LightDM (Cinnamon / Xfce) · cosmic-greeter (COSMIC) |
| टर्मिनल | कॉन्फ़िगर करने योग्य (Ghostty, Kitty, Alacritty, Foot, WezTerm, Konsole, Ptyxis, Velocitty) |
| शेल | Fish · Bash |
| ब्राउज़र | कॉन्फ़िगर करने योग्य (Brave, Helium, Ardia, Vivaldi, Firefox, LibreWolf, Chromium, Ungoogled Chromium, Chrome, Edge — Zen `roudix.zen` के ज़रिए) |
| फ़ाइल मैनेजर | कॉन्फ़िगर करने योग्य (Nautilus, Thunar, Dolphin, Nemo) |
| एडिटर | कॉन्फ़िगर करने योग्य (Zed, VS Code, Neovim, कोई नहीं) |
| Chat | Discord (Vencord · vanilla · कोई नहीं) + Matrix (Element · Cinny · कोई नहीं) |
| संगीत | कॉन्फ़िगर करने योग्य (Spotify + Spicetify, YouTube Music Desktop, Sonora, कोई नहीं) |

---

## दस्तावेज़

| | |
|-|-|
| 🖥️ [डेस्कटॉप और शेल](docs/desktop.hi.md) | कंपोज़िटर और ग्राफ़िकल शेल बदलें, निजी ओवरराइड (Niri, Hyprland, GNOME, KDE) |
| ⚡ [एलियास और फ़ंक्शन](docs/aliases.hi.md) | सभी शेल एलियास और फ़ंक्शन — `roudix-switch`, `roudix-shell-switch`, `rebuild`… |
| 🚀 [इंस्टॉलेशन](docs/installation.hi.md) | स्वचालित और मैनुअल इंस्टॉलेशन गाइड |
| ✨ [सुविधाएँ](docs/features.hi.md) | डेस्कटॉप एनवायरनमेंट के अनुसार सुविधाओं की पूरी सूची |
| 🔄 [ऑटो-अपडेट](docs/autoupdate.hi.md) | स्वचालित git pull + रीबिल्ड का कॉन्फ़िगरेशन |
| 🎛️ [Noctalia टेम्पलेट](docs/noctalia.md) | तैयार Noctalia बार / डॉक / विजेट, लाइव बदले जा सकते हैं (अंग्रेज़ी में) |
| 🛡️ [Secure Boot और EAC](docs/secure-boot-eac.md) | वैकल्पिक Secure Boot और Easy Anti-Cheat Linux v2 बूट एंट्री (अंग्रेज़ी में) |

---

## संरचना

```
roudix/
├── flake.nix / flake.lock           # इनपुट और आउटपुट (हर hosts/<name>/ के लिए एक nixosConfigurations एंट्री)
├── version.nix / branding.nix       # Roudix OS ब्रांडिंग (os-release, distroName)
├── Justfile                         # डेव टास्क (`just ci`)
├── docs/                            # दस्तावेज़
│   └── desktop / aliases / installation / features / autoupdate (.md + .<lang>.md) · noctalia.md · secure-boot-eac.md
│
├── hosts/                           # हर मशीन के लिए एक डायरेक्टरी — हर एक nixosConfigurations.<name> बन जाती है
│   ├── roudix/ · nixie/             # DE का चयन roudix.desktop.type से होता है
│   │   ├── configuration.nix
│   │   ├── username.nix             # gitignore में — आपका यूज़रनेम (इंस्टॉलेशन देखें)
│   │   ├── local.nix                # gitignore में — आपके निजी सिस्टम ओवरराइड
│   │   ├── local.nix.example        # शुरू करने के लिए इसे local.nix में कॉपी करें
│   │   ├── firewall.local.nix       # gitignore में — roudix-firewall द्वारा लिखा जाता है
│   │   └── hardware-configuration.nix  # gitignore में
│
├── dotfiles/                        # Home Manager द्वारा प्रबंधित कच्ची कॉन्फ़िग फ़ाइलें
│   ├── easyeffects/ · fastfetch/    # EasyEffects प्रीसेट, fastfetch लोगो (roudix-ascii.txt)
│   ├── hyprland/                    # Hyprland कॉन्फ़िग (Lua) — सभी ग्राफ़िकल शेल के लिए एक ही ट्री
│   │   ├── hyprland.lua             # एंट्री पॉइंट: config/ के मॉड्यूल लोड करता है
│   │   └── config/                  # shell.lua, shells/, binds/, rules/, ws.lua, monitors.lua… (nix-plugins.lua / nix-apps.lua Nix द्वारा जनरेट होते हैं)
│   └── perso/                       # निजी कॉन्फ़िग (gitignore में)
│
├── iso/                             # Live ISO + ग्राफ़िकल इंस्टॉलर
│   └── roudix-installer/            # GTK4/libadwaita इंस्टॉलर (disko, "मौजूदा NixOS" मोड, gettext अनुवाद)
├── scripts/                         # CI / टूलिंग (i18n.sh, release.sh, check-path-refs.py, ai-commit.py…)
│
├── pkgs/
│   ├── roudix-branding / roudix-config / roudix-welcome
│   ├── roudix-switcher/             # Roudix Customizer/Settings GUI (डेस्कटॉप, गेमिंग, एडिटर, टर्मिनल, ब्राउज़र, शेल, फ़ाइल मैनेजर, चैट, सिस्टम, इंटीग्रेशन)
│   ├── roudix-hardware
│   ├── roudix-firewall/             # फ़ायरवॉल GUI (पोर्ट, भरोसेमंद इंटरफ़ेस → hosts/<host>/firewall.local.nix)
│   ├── roudix-samba/                # Samba शेयर
│   ├── roudix-disk/ · roudix-store/ # डिस्क टूल · सॉफ़्टवेयर सेंटर (Nix + Flatpak)
│   └── nemo-terminal/
│
└── modules/
    ├── desktop-pkgs.nix             # niri/mango/umbriel/शेल पैकेज चयन (nixpkgs या flake)
    ├── system/                      # NixOS सिस्टम-स्तर के मॉड्यूल
    │   ├── desktop/                 # हर DE के लिए एक मॉड्यूल + साझा डेस्कटॉप सेटिंग्स
    │   │   ├── default.nix          # roudix.desktop.type / .shell / .latest
    │   │   ├── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic .nix
    │   │   └── keyboard.nix · icon-theme.nix · desktop-integration.nix
    │   ├── boot/                    # बूटलोडर, कर्नेल और CPU
    │   │   └── boot.nix · secure-boot.nix · boot.local.nix (gitignored) · kernel.nix · cpu.nix · bootloader/
    │   ├── apps/                    # ऐप-चयन मॉड्यूल (हर एक के लिए एक roudix.* ऑप्शन)
    │   │   └── browser/ communication/ creation/ media/ utilities/ apps.nix
    │   ├── packaging/               # appimage.nix · flatpak.nix · store.nix
    │   ├── nix/                     # Nix सेटिंग्स, कैश, ऑटो-अपडेट, `update` कमांड
    │   │   └── autoupdate.nix · binary-caches.nix · common.nix · update.nix · roudix-update.{nix,sh} · completions/
    │   ├── core/                    # एनवायरनमेंट, fstrim, डिफ़ॉल्ट शेल, ट्यूनिंग (ZRAM/sysctl)
    │   ├── audio/                   # pipewire.nix
    │   ├── gaming/                  # Steam, Gamescope, Gaming Mode सेशन, SCX, GTA hosts फ़िक्स
    │   ├── gpu/                     # AMD / NVIDIA / Intel / VM + mesa-git, undervolt
    │   ├── rgb/                     # roudix.rgb (openlinkhub / openrgb / कोई नहीं)
    │   ├── power/                   # laptop.nix
    │   └── virtualization/          # QEMU/KVM, कंटेनर, VM गेस्ट, Waydroid
    │
    └── home/                        # Home Manager यूज़र-स्तर के मॉड्यूल
        ├── common.nix               # साझा home कॉन्फ़िग
        ├── local.nix                # gitignore में
        ├── niri-custom.nix / umbriel-custom.nix / mango-custom.nix / hyprland-custom.nix  # gitignore में (निजी कंपोज़िटर ओवरराइड)
        ├── shell/                   # bash/fish/fastfetch + roudix-switch / -kernel-switch / -shell-switch
        ├── dev/                     # git, ssh, gitwatch (git.nix / ssh.nix gitignore में हैं — .example कॉपी करें)
        ├── apps/                    # Home-साइड ऐप कॉन्फ़िग (browser/zen, media/spicetify, store…)
        ├── theming/                 # GTK, आइकन (Papirus/Tela), पैलेट, MangoHud, टर्मिनल थीम
        ├── gaming/                  # gaming-home.nix
        └── desktop/                 # हर DE के लिए एक फ़ोल्डर, modules/system/desktop/ का प्रतिबिंब
            ├── default.nix          # सभी आठों को इम्पोर्ट करता है (हर एक lib.mkIf से सुरक्षित)
            └── niri / hyprland / mangowc / umbriel / gnome / kde / cinnamon / xfce / cosmic
```

---

## Flake इनपुट

| इनपुट | स्रोत |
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
| nixpkgs-master / nixpkgs-staging-next | [NixOS/nixpkgs](https://github.com/NixOS/nixpkgs) — केवल nixpkgs कर्नेल के लिए (`hardware.myKernelSource`) |
| mango | [mangowm/mango](https://github.com/mangowm/mango) |
| noctalia-greeter | [noctalia-dev/noctalia-greeter](https://github.com/noctalia-dev/noctalia-greeter) |
| dank-greeter | [duxlabs-dev/dux-greeter](https://github.com/duxlabs-dev/dux-greeter) |
| jovian | [Jovian-Experiments/Jovian-NixOS](https://github.com/Jovian-Experiments/Jovian-NixOS) — केवल Decky Loader |
| nixos-appstream-data | [vlinkz/nixos-appstream-data](https://github.com/vlinkz/nixos-appstream-data) — Roudix Store कैटलॉग |
| sonora | [sonorahq/sonora](https://github.com/sonorahq/sonora) |
| roudix-icon-theme | [RoudineBWT/Roudix-icon-theme](https://github.com/RoudineBWT/Roudix-icon-theme) — Roudix के नेटिव आइकन थीम |
| roudix-wallpapers | [RoudineBWT/roudix-wallpapers](https://github.com/RoudineBWT/roudix-wallpapers) — सभी वॉलपेपर |
| luciole | [noctalia-dev/luciole](https://github.com/noctalia-dev/luciole) — Noctalia का फ़ाइल मैनेजर |
| dux-files | [duxlabs-dev/dux-files](https://github.com/duxlabs-dev/dux-files) — Dux Shell का फ़ाइल मैनेजर |
| bedrock-on-linux | [Wyze3306/BedrockOnLinux](https://github.com/Wyze3306/BedrockOnLinux) — केवल `roudix.gaming.apps.bedrock.enable` के साथ |
| lanzaboote | [nix-community/lanzaboote](https://github.com/nix-community/lanzaboote) — systemd-boot के साथ Secure Boot |
| roudix-eac | [RoudineBWT/roudix-eac](https://github.com/RoudineBWT/roudix-eac) — पिन किया हुआ कमिट, केवल `roudix.boot.eac.enable` के साथ उपयोग होता है |

---

## यह भी देखें

| प्रोजेक्ट | विवरण |
|---------|-------------|
| [GLF OS](https://framagit.org/gaming-linux-fr/glf-os/glf-os) | Gaming Linux FR का NixOS-आधारित गेमिंग डिस्ट्रो |

---

## निजी dotfiles

निजी कॉन्फ़िग फ़ाइलें `dotfiles/perso/` में रहती हैं — वे gitignore में हैं (`dotfiles/perso/README.md` को छोड़कर) और `git pull` या ऑटो-अपडेटर उन्हें कभी नहीं छूते।

संरचना और उपयोग के लिए [`dotfiles/perso/README.md`](dotfiles/perso/README.md) देखें।

कंपोज़िटर-स्तर के ओवरराइड (मॉनिटर, कीबाइंड, गैप…) के लिए, इसके बजाय बनाई गई उपयोगकर्ता ओवरराइड फ़ाइलें इस्तेमाल करें — उन्हें home-manager संभालता है और वे `git pull` से सुरक्षित हैं। विवरण के लिए [डेस्कटॉप और शेल](docs/desktop.md#personal-compositor-overrides) देखें।

## डेवलपमेंट

```bash
nix develop     # dev shell: just, ruff, statix, deadnix, shellcheck, gettext
just            # कार्यों की सूची दिखाता है
just ci         # CI जो कुछ जाँचता है (हर होस्ट का मूल्यांकन, lint, Python, अनुवाद)
```

इंस्टॉलर का अनुवाद gettext से होता है — [इंस्टॉलर › अनुवाद](iso/roudix-installer/README.md#traductions) देखें।

## लाइसेंस
   MIT — देखें [LICENSE](LICENSE)। Roudix Store GPL-2.0-only है और कुछ
   थर्ड-पार्टी फ़ाइलें अपने-अपने लाइसेंस रखती हैं: देखें [THIRD_PARTY.md](THIRD_PARTY.md)।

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
