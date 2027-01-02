[🇬🇧](desktop.md "English") · **🇫🇷** · [🇪🇸](desktop.es.md "Español") · [🇧🇷](desktop.pt_BR.md "Português (Brasil)") · [🇷🇺](desktop.ru.md "Русский") · [🇨🇳](desktop.zh_CN.md "简体中文") · [🇮🇳](desktop.hi.md "हिन्दी") · [🇸🇦](desktop.ar.md "العربية")

<img src="../assets/mascot/stickers/pandoudix-cozy.png" align="right" width="110" alt="Pandoudix"/>

# Environnements de bureau

> **Pressé ?** Choisissez un bureau avec `roudix-switch <de>`, un shell avec `roudix-shell-switch <shell>`, redémarrez. Le reste de cette page est du réglage fin facultatif.

Changez de bureau à tout moment avec `roudix-switch <de>` ou via l'interface **Roudix Customizer** (paquet `roudix-switcher`) — pas besoin d'un hôte séparé. L'interface a évolué au-delà du simple changement de bureau : elle couvre désormais Bureau, Gaming (bascules par application), Éditeur, Terminal, Navigateur, Shell de connexion, Gestionnaire de fichiers, Client de chat (Discord/Matrix) et Intégration (stack keyring/portal) dans une seule application.

| Valeur | Bureau | Notes |
|-------|---------|-------|
| `niri` | Niri + (Noctalia, DMS) | Par défaut — tiling scrollable Wayland |
| `hyprland` | Hyprland + (Noctalia, DMS, Caelestia) | Tiling dynamique Wayland — lancé via UWSM |
| `mangowc` | MangoWC + (Noctalia, DMS) | Compositeur Wayland |
| `umbriel` | Umbriel + (Noctalia, DMS) | Tiling scrollable — le compositeur natif de Noctalia. Noctalia par défaut (thème en direct), DMS en alternative (les effets qui suivent la palette Noctalia retombent sur les couleurs par défaut) |
| `gnome` | GNOME | |
| `kde` | KDE Plasma 6 | plasma-login-manager, KDE Connect |
| `cinnamon` | Cinnamon | Session X11 + LightDM — bureau classique, adapté aux vieux PC (GNOME 49 est Wayland uniquement) |
| `cosmic` | COSMIC | Bureau Wayland de System76 (cosmic-comp), cosmic-greeter |

Pour changer de façon permanente, modifiez `hosts/<hostname>/local.nix` (ex. `hosts/roudix/local.nix`) :

```nix
roudix.desktop.type = "niri"; # "niri", "hyprland", "mangowc", "umbriel", "gnome", "kde", "cinnamon" ou "cosmic"
```

Ou utilisez la fonction fish — elle modifie la config et rebuild en une seule étape :

```fish
roudix-switch kde
```

> **Note :** `roudix-switch` utilise `nh os boot` — les changements s'appliquent au prochain redémarrage.

---

## Shells graphiques (Niri, Hyprland, MangoWC & Umbriel)

Pour les compositeurs Wayland (Niri, Hyprland, MangoWC, Umbriel), vous pouvez changer la stack shell/barre indépendamment du compositeur. Pour Hyprland, **un seul arbre de configuration** (`dotfiles/hyprland/`) contient les binds communs et sélectionne le shell à partir de `roudix.desktop.shell`.

| Valeur | Shell | Hyprland |
|-------|-------|----------|
| `noctalia` | Noctalia | `dotfiles/hyprland/` |
| `dms` | Dux Shell | `dotfiles/hyprland/` |
| `caelestia` | Caelestia | `dotfiles/hyprland/` |

**Note :** Caelestia n'est disponible que sur Hyprland. Le shell est injecté dans la session via `ROUDIX_HYPR_SHELL`, donc il n'y a pas de copie séparée `hyprland-dms/` ou `hyprland-caelestia/` à maintenir.

### Templates de réglages Noctalia

Avec Noctalia comme shell, vous disposez aussi de dispositions barre / dock / widgets toutes prêtes (`roudix`, `lysec`, `minimal`, `none`), changeables à chaud avec `roudix-noctalia-switch` ou depuis le Customizer. Le thème et le fond d'écran restent les vôtres. Guide complet : [Templates Noctalia](noctalia.md).

### Démarrage automatique du shell

Le démarrage dépend du shell et du compositeur, avec une seule méthode active par shell :

- **Hyprland + Noctalia :** `noctalia` depuis le hook Lua `hyprland.start`.
- **Hyprland + Caelestia :** `caelestia-shell` depuis le hook Lua `hyprland.start`.
- **Hyprland + DMS :** service systemd utilisateur DMS ; Hyprland exporte l’environnement vers systemd au démarrage.
- **MangoWC + Noctalia :** `noctalia` depuis `autostart_sh`.
- **MangoWC + DMS :** service systemd utilisateur DMS, démarré via `mango-session.target` ; MangoWC n’exécute donc pas `dms run`.

DMS ne doit pas être lancé à la fois par systemd et par le compositor : sa documentation officielle recommande de supprimer `dms run` lorsqu’on utilise le service systemd.


Pour changer, modifiez `hosts/roudix/local.nix` :

```nix
roudix.desktop.shell = "noctalia"; # "noctalia", "dms", "caelestia" ou "pollen"
```

`"pollen"` ([Pollen](https://github.com/noctalia-dev/pollen)) ne fonctionne qu'avec Umbriel. Il apporte son propre Umbriel, n'a pas encore de release ni de cache binaire : le premier rebuild le compile.

Puis rebuild :

```fish
rebuild
```

Ou utilisez la fonction fish (disponible sur Niri, Hyprland, MangoWC & Umbriel) — elle modifie la config et rebuild en une seule étape :

```fish
roudix-shell-switch dms
```

> **Note :** `roudix-shell-switch` utilise `nh os boot` — les changements s'appliquent au prochain redémarrage.

---

## Version nixpkgs ou dernière version (flake)

Niri, MangoWC et Umbriel viennent toujours de leur propre flake. Pour le shell (et le greeter qui va avec), Roudix utilise par défaut la version **nixpkgs**. Pour avoir la toute dernière version, construite depuis le flake du projet, activez-la composant par composant dans `local.nix` — ou depuis `roudix-switcher` / l'installateur, où l'interrupteur n'apparaît que pour le shell sélectionné :

```nix
roudix.desktop.latest.noctalia  = true;  # Noctalia (+ noctalia-greeter)
roudix.desktop.latest.dms       = true;  # Dux Shell (+ dms-greeter)
roudix.desktop.latest.caelestia = true;  # Caelestia (le greeter DMS le suit)
```

Hyprland n'a pas de version flake dans Roudix : il vient toujours de nixpkgs.

> **À savoir :** les configurations Roudix sont écrites en priorité pour les **versions flake (les plus récentes)**. Sur les versions nixpkgs, une erreur de configuration disant qu'une option, un réglage ou une clé de config *n'existe pas* est **normale** : elle a été ajoutée après la version fournie par nixpkgs. Patientez que nixpkgs la rattrape, ou passez le composant à `true`.

> Si un module flake n'expose pas d'option `package` (possible pour DMS, MangoWC et le greeter DMS), la version nixpkgs ne peut pas être appliquée : Roudix reste sur la version flake et affiche un avertissement à la compilation.

---

## Surcharges personnelles du compositeur

Niri et Umbriel sont configurés nativement en Nix (`programs.niri.settings` / `programs.umbriel.settings`) — de vrais attrsets typés, pas un fichier texte généré. Cela veut dire que les surcharges sont juste du Nix : ajouter une clé qui n'existe pas encore se fusionne automatiquement ; toucher une clé déjà définie par le dépôt (même sortie, même raccourci) nécessite `lib.mkForce`, sinon Nix refusera de build avec une erreur de « définitions conflictuelles ».

MangoWC et Hyprland restent basés sur du texte (voir ci-dessous) ; tous deux ont un fichier personnel dédié (`mango-custom.nix`, `hyprland-custom.nix`).

Vous pouvez mettre les surcharges directement dans `modules/home/local.nix`, mais si vous personnalisez beaucoup un compositeur, un fichier dédié garde les choses plus propres — `modules/home/local.nix` importe automatiquement `modules/home/niri-custom.nix`, `modules/home/umbriel-custom.nix`, `modules/home/mango-custom.nix` et `modules/home/hyprland-custom.nix` s'ils existent (copiez le fichier `*.example` correspondant pour démarrer ; ils sont ignorés par git comme `local.nix`).

**Niri**

```nix
# Changer un écran déjà défini par niri-flake (nécessite lib.mkForce)
# — lancez `niri msg outputs` en session pour le vrai nom du connecteur
programs.niri.settings.outputs."Lenovo Group Limited Legion 27Q-10 UNA07260".mode =
  lib.mkForce { width = 3840; height = 2160; refresh = 144.0; };

# Remapper un raccourci déjà défini par le dépôt (nécessite lib.mkForce)
programs.niri.settings.binds."Mod+T" = lib.mkForce {
  action.spawn = [ "alacritty" ];
};

# Ajouter un raccourci qui n'existe pas encore (pas besoin de mkForce)
programs.niri.settings.binds."Mod+Shift+V".action.spawn = [ "pavucontrol" ];

# Ajouter une règle de fenêtre — les listes se CONCATÈNENT entre fichiers, donc ceci
# s'ajoute simplement aux règles du dépôt, pas besoin de mkForce
programs.niri.settings.window-rules = [
  { matches = [ { app-id = "mpv"; } ]; open-floating = true; }
];
```

**Umbriel**

```nix
# Changer une sortie (nécessite lib.mkForce — lancez `umbriel outputs` pour le vrai nom)
programs.umbriel.settings.output."DP-1".mode = lib.mkForce "3840x2160@144";

# Remapper un raccourci déjà défini par le dépôt
programs.umbriel.settings.keybinds."Mod+C" = lib.mkForce "spawn some-command";

# Ajouter un raccourci qui n'existe pas encore
programs.umbriel.settings.keybinds."Mod+Shift+V" = "spawn pavucontrol";

# Ajouter une règle de fenêtre
programs.umbriel.settings.window_rule = [
  { match.app_id = "^mpv$"; default_floating = true; }
];
```

**MangoWC** utilise toujours un fichier de surcharge personnel généré par home-manager, tout à la fin de sa config — **jamais touché par `git pull`** — car il n'a pas de schéma Nix typé en pratique :

- MangoWC → `~/.config/mango/user.conf`

```nix
xdg.configFile."mango/user.conf".text = lib.mkForce ''
  monitorrule=name:DP-1,width:2560,height:1440,refresh:144,x:0,y:0,scale:1,vrr:1,rr:0,tearing:1
'';
```

Comme c'est un gros bloc de texte plutôt que quelques lignes Nix, ça a plus sa place dans son propre fichier — voir `modules/home/mango-custom.nix.example`.

**Hyprland utilise maintenant une configuration Lua modulaire fournie dans `dotfiles/hyprland/`.** Le fichier d'entrée est `dotfiles/hyprland/hyprland.lua`, qui charge les modules `config/` pour les écrans, layouts, animations, binds, règles de fenêtres et intégrations shell. Nix copie cet arbre tel quel dans `~/.config/hypr/` (ce sont des liens en lecture seule vers le store : les changements personnels passent par `hyprland-custom.nix`, voir plus bas).

La configuration actuelle cible Hyprland 0.55+ et utilise les layouts natifs `dwindle`, `master` et `scrolling`. Le module Nix génère un petit chargeur `config/nix-plugins.lua` avant le point d'entrée ; `borders-plus-plus` est inclus dans la configuration Roudix. Le bloc `dynamic_cursors` reste optionnel et ne s'applique que si le plugin est présent.

### Personnaliser Hyprland

Les valeurs propres à la machine (sorties `DP-1`/`DP-3`, écran principal, applications par défaut, clavier, etc.) se trouvent dans `dotfiles/hyprland/config/`. Modifiez-les directement si vous versionnez votre configuration avec Roudix.

Pour une surcharge personnelle sans modifier les fichiers suivis par git, copiez `modules/home/hyprland-custom.nix.example` en `modules/home/hyprland-custom.nix` (ignoré par git, importé automatiquement par `local.nix`, comme ceux de niri / Umbriel / MangoWC). Son bloc Lua est écrit dans `~/.config/hypr/config/custom.lua` et chargé **en dernier** par `hyprland.lua` : `hl.config()` / `hl.monitor()` y remplacent les valeurs du dépôt, `hl.bind()` / `hl.window_rule()` s'ajoutent aux leurs. Une erreur de syntaxe dans ce fichier affiche une notification rouge au démarrage.

Le terminal, le gestionnaire de fichiers, les navigateurs et le lecteur vidéo suivent `roudix.terminal`, `roudix.fileManager`, `roudix.browser.*` et `roudix.videoPlayer` (fichier généré `config/nix-apps.lua`) : modifiez ces options plutôt que les binds.

> Après une modification de la configuration Lua, utilisez `rebuild`. Un redémarrage de session peut être nécessaire pour les changements de shell ou d'environnement.

> Voir `modules/home/niri-custom.nix.example`, `modules/home/umbriel-custom.nix.example`, `modules/home/mango-custom.nix.example`, `modules/home/hyprland-custom.nix.example` et `modules/home/local.nix.example` pour la liste complète des exemples.

---

## Surcharges GNOME

Avec `roudix.desktop.type = "gnome"`, la gestion des extensions se fait dans `hosts/roudix/local.nix` et les surcharges d'apparence dans `modules/home/local.nix`.

**Ajouter des extensions en plus des extensions par défaut** (`hosts/roudix/local.nix`)
```nix
roudix.gnome.extraExtensions = with pkgs.gnomeExtensions; [
  pop-shell
];
```

**Désactiver une extension par défaut par UUID** (`hosts/roudix/local.nix`)
```nix
roudix.gnome.disabledExtensions = [
  "dash-to-dock@micxgx.gmail.com"
];
```

**Combiner les deux — par ex. ajouter une extension et en désactiver une autre** (`hosts/roudix/local.nix`)
```nix
roudix.gnome.extraExtensions = with pkgs.gnomeExtensions; [ pop-shell ];
roudix.gnome.disabledExtensions = [ "Vitals@CoreCoding.com" ];
```

**Changer l'apparence à la main (recommandé)**

Roudix fournit l'apparence de GNOME (fond d'écran, thème sombre, icônes, curseur, réglages des extensions) sous forme de *valeurs par défaut*. Modifiez ce que vous voulez dans les Paramètres, Ajustements ou les préférences d'une extension : c'est à vous, un rebuild ne le remettra jamais en arrière. Les mises à jour de Roudix ne changent que les défauts des réglages que vous n'avez pas touchés.

**Imposer une valeur depuis votre config** (`modules/home/local.nix`)

Pour figer une valeur de façon déclarative, passez par home-manager. Contrairement à la méthode manuelle ci-dessus, elle est réappliquée à **chaque** rebuild et écrase ce que vous changez dans l'interface :
```nix
dconf.settings."org/gnome/desktop/background".picture-uri =
  "file:///home/youruser/Pictures/my-wallpaper.png";
dconf.settings."org/gnome/desktop/background".picture-uri-dark =
  "file:///home/youruser/Pictures/my-wallpaper-dark.png";
dconf.settings."org/gnome/desktop/interface".color-scheme = "prefer-light"; # ou "prefer-dark"
dconf.settings."org/gnome/desktop/interface".icon-theme = "Papirus";
dconf.settings."org/gnome/desktop/interface".cursor-theme = "capitaine-cursors";
dconf.settings."org/gnome/desktop/interface".cursor-size = 32;
```
Pas besoin de `lib.mkForce` : home-manager ne définit plus ces clés.

**Retrouver les défauts Roudix** pour un réglage (ou toute une section)
```sh
dconf reset /org/gnome/desktop/interface/icon-theme
dconf reset -f /org/gnome/shell/extensions/dash-to-panel/
```

> Voir `hosts/roudix/local.nix.example` et `modules/home/local.nix.example` pour toutes les options de surcharge GNOME disponibles.

---

## Surcharges KDE Plasma

Avec `roudix.desktop.type = "kde"` :

Roudix applique son apparence KDE **une seule fois**, jamais à chaque rebuild : tout ce que vous changez dans les Paramètres système reste.

- **Thème sombre, icônes, curseur** : appliqués au premier login uniquement, protégés par `~/.local/state/roudix/kde-theme-seeded`. Pour retrouver volontairement l'apparence Roudix : `rm ~/.local/state/roudix/kde-theme-seeded` puis fermez/rouvrez la session.
- **Verr. num. au démarrage, fond d'écran de verrouillage** : simples valeurs par défaut KConfig dans `/etc/xdg`, situées sous votre `~/.config` et qui ne l'écrasent jamais.
- **Fond d'écran et panneau** : appliqués par plasma-manager au premier login, puis rejoués uniquement si Roudix change leur définition dans une mise à jour.

**Figer des valeurs depuis votre config** (`modules/home/local.nix`)

Tout ce que vous réglez via plasma-manager est réappliqué à **chaque** rebuild : à réserver à ce que vous voulez déclaratif.

**Fond d'écran**
```nix
programs.plasma.workspace.wallpaper = lib.mkForce "/home/youruser/Pictures/wallpaper.jpg";
```

**Schéma de couleurs / icônes / curseur**
```nix
programs.plasma.workspace.colorScheme = "BreezeDark";
programs.plasma.workspace.iconTheme = "Papirus-Dark";
programs.plasma.workspace.cursor.theme = "capitaine-cursors-white";
```

**Barre des tâches / Panneaux**
```nix
programs.plasma.panels = lib.mkForce [
  {
    location = "bottom";
    widgets = [
      { kickoff.icon = "/path/to/your/icon.svg"; }
      "org.kde.plasma.icontasks"
      "org.kde.plasma.marginsseparator"
      "org.kde.plasma.systemtray"
      "org.kde.plasma.digitalclock"
      "org.kde.plasma.showdesktop"
    ];
  }
];
```

> `lib.mkForce` n'est nécessaire que pour `wallpaper` et `panels`, encore définis dans `modules/home/desktop/kde/default.nix`.

## Défauts Cinnamon

Cinnamon utilise le wallpaper Roudix Kaede Shrine par défaut, sur le bureau et sur l'écran de connexion LightDM, utilise le logo Roudix comme icône du menu, et épingle le navigateur par défaut (le premier de `roudix.browsers`), Roudix Store et les Paramètres dans le panneau. Les apps GTK4 / libadwaita suivent le thème sombre. Ce sont des valeurs par défaut : elles ne s'appliquent qu'à ce que l'utilisateur n'a pas modifié. Les épingles du panneau (navigateur, Nemo, Roudix Store, Paramètres) et l'icône du menu sont des défauts d'applets, livrés par des copies patchées de deux applets : rien de Cinnamon n'est recompilé.

L'écran de connexion (slick-greeter) n'a pas d'application de réglages. Changez son wallpaper avec :

```bash
roudix-lightdm-wallpaper ~/Images/wallpaper.jpg   # sans rebuild
roudix-lightdm-wallpaper --reset                  # retour à Kaede Shrine
```

Surcharger les applications épinglées dans `hosts/roudix/local.nix` :

```nix
roudix.desktop.cinnamon.pinnedApps = [ "firefox.desktop" "io.roudix.store.desktop" "cinnamon-settings.desktop" ];
```

## Défauts COSMIC

COSMIC utilise le wallpaper Roudix Kaede Shrine par défaut et la disposition clavier de `roudix.keyboardLayout` / `roudix.keyboardVariant` / `roudix.keyboardOptions`. Le dock épingle le(s) navigateur(s) choisi(s) dans Roudix (et Zen s'il est activé), COSMIC Files, ton terminal, Roudix Store et les Paramètres COSMIC — même idée que le dash de GNOME et le gestionnaire de tâches de Plasma. Dans la bibliothèque d'applications, toutes les apps Roudix (Store, Customizer, Kernel Switcher, Scheduler, Hardware Sync, Config, Welcome) sont regroupées dans un dossier **Roudix** et ne sont plus listées dans Système / Utilitaires. COSMIC Store n'est pas installé : Roudix Store le remplace.

Ce sont des valeurs par défaut, livrées sous forme de fichiers cosmic-config système : elles ne s'appliquent qu'à ce que l'utilisateur n'a pas modifié, et une reconstruction ne revient jamais sur un choix fait dans les Paramètres COSMIC.

Les apps et le panneau propres à COSMIC utilisent par défaut le schéma de couleurs Roudix (`assets/cosmic/`, généré depuis `assets/palette/Roudix.json`, installé comme défauts système par `modules/system/desktop/cosmic.nix`, sans Home Manager). Choisir un autre thème ou accent dans Paramètres > Apparence le remplace, et un rebuild ne touche jamais à ton choix. « Appliquer le thème actuel aux applications GNOME » (Paramètres > Bureau > Apparence > Icônes et thème des toolkits) est activé par défaut : c'est COSMIC lui-même qui exporte son thème, donc les apps GTK (navigateurs, apps Roudix...) reçoivent les couleurs Roudix par-dessus adw-gtk3, sans CSS écrit par Roudix. Les icônes sont Papirus-Roudix (voir `roudix.iconTheme`), et ton terminal reçoit son schéma de couleurs Roudix comme sur les autres bureaux.

`system76-scheduler`, activé par le module COSMIC de nixpkgs, est désactivé par défaut car Roudix a son propre ordonnanceur (SCX). Pour le garder :

```nix
services.system76-scheduler.enable = true;
```
