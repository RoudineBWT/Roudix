[🇬🇧](aliases.md "English") · **🇫🇷** · [🇪🇸](aliases.es.md "Español") · [🇧🇷](aliases.pt_BR.md "Português (Brasil)") · [🇷🇺](aliases.ru.md "Русский") · [🇨🇳](aliases.zh_CN.md "简体中文") · [🇮🇳](aliases.hi.md "हिन्दी") · [🇸🇦](aliases.ar.md "العربية")

<img src="../assets/mascot/stickers/pandoudix-miam.png" align="right" width="110" alt="Pandoudix"/>

# Alias & fonctions

## Disponibles partout

> Les alias `*-reload` n'existent que pour le shell choisi (`roudix.desktop.shell`).

| Alias | Action |
|-------|--------|
| `rebuild` | Applique la configuration immédiatement |
| `update` | Pull la config, rebuild + switch, met à jour les Flatpaks (voir [ci-dessous](#update)) |
| `cleanup` | Supprime les anciennes générations + garbage collect |
| `noctalia-reload` | Redémarre Noctalia sans se déconnecter |
| `dms-reload` | Redémarre Quickshell sans se déconnecter |
| `caelestia-reload` | Redémarre Quickshell sans se déconnecter |
| `roudix-switch <de>` | Change d'environnement de bureau (s'applique au prochain redémarrage) |
| `roudix-kernel-switch <kernel>` | Change de variante de kernel (s'applique au prochain redémarrage) |

### `update`

Équivalent manuel de l'[auto-update](autoupdate.fr.md) : même dépôt, même branche suivie, même règle fast-forward uniquement (tes commits locaux ne sont jamais touchés). Il tourne avec ton utilisateur normal et n'utilise `sudo` que là où c'est nécessaire.

1. `git pull --ff-only` de la branche suivie (ignoré si tu es sur une autre branche, par ex. une branche de feature)
2. `nh os switch` (ou `nh os boot` avec `--boot`)
3. Mise à jour des Flatpaks, utilisateur et système, puis suppression des runtimes inutilisés (jamais bloquant)

Le `flake.lock` récupéré via git est celui que la CI a déjà buildé et validé : un simple `update` ne met donc **pas** à jour les entrées de la flake.

| Option | Effet |
|--------|-------|
| `-i`, `--inputs [nom…]` | Met aussi à jour les entrées de la flake en local (toutes, ou seulement celles nommées). Si le build échoue, `flake.lock` est restauré |
| `-b`, `--boot` | Applique au prochain démarrage au lieu de switcher maintenant |
| `-c`, `--check` | Indique seulement si de nouveaux commits sont disponibles |
| `-n`, `--dry` | Simulation (`nh --dry`) : rien n'est pull, bumpé, activé ni mis à jour |
| `--changes` | Montre ce que le système du prochain démarrage change par rapport à celui qui tourne (pratique après une auto-update) |
| `--log` | Affiche le log du dernier lancement (gardé dans `~/.local/state/roudix/update.log`) |
| `--no-inputs` | Saute le bump des entrées (utile avec `roudix.update.bumpInputs = true`) |
| `--no-pull` / `--no-flatpak` | Saute le pull / la mise à jour Flatpak |

```fish
update                    # pull + rebuild + switch
update --inputs           # met à jour toutes les entrées, puis rebuild
update --inputs nixpkgs   # met à jour uniquement nixpkgs
```

Sur une machine qui suit `dev` et veut toujours des entrées fraîches, mets `roudix.update.bumpInputs = true;` dans `local.nix` : un simple `update` se comporte alors comme `update --inputs`.

> Après `update --inputs`, `flake.lock` est une modification locale : commit et push-le (ou `git checkout flake.lock`), sinon le prochain pull de l'auto-update peut refuser de tourner si la CI a touché le lock entre-temps.

## Compositeurs en tuilage uniquement (Niri, Hyprland, MangoWC & Umbriel)

| Alias | Action |
|-------|--------|
| `roudix-shell-switch <shell>` | Change de shell graphique (s'applique au prochain redémarrage) |
| `roudix-noctalia-switch <template>` | Change le template de réglages Noctalia (`roudix.noctalia.template`), appliqué tout de suite — uniquement avec le shell Noctalia |

### Utilisation

```fish
# Changer d'environnement de bureau
roudix-switch niri
roudix-switch hyprland
roudix-switch mangowc
roudix-switch umbriel
roudix-switch gnome
roudix-switch kde
roudix-switch cinnamon
roudix-switch cosmic

# Changer de variante de kernel — la liste dépend de hardware.myGpu, voir docs/installation.fr.md
# AMD/Intel (xddxdd) :
roudix-kernel-switch cachyos-latest-v3
roudix-kernel-switch cachyos-lts-lto-v3
roudix-kernel-switch cachyos-bore
# Nvidia (Chaotic-Nyx — jeu plus restreint, nécessaire pour le cache binaire nvidia_cachyos) :
roudix-kernel-switch cachyos
roudix-kernel-switch cachyos-lts
# Kernels nixpkgs bruts — disponibles sur les deux chemins GPU, en dehors de l'overlay CachyOS
# (sur Nvidia, ceux-ci retombent sur un module Nvidia recompilé localement, pas de cache nvidia_cachyos) :
roudix-kernel-switch zen
roudix-kernel-switch nixpkgs-lts
roudix-kernel-switch nixpkgs-latest
roudix-kernel-switch nixpkgs-testing
roudix-kernel-switch xanmod-lts
roudix-kernel-switch xanmod-latest

# Changer de shell graphique (Niri, Hyprland, MangoWC & Umbriel)
roudix-shell-switch noctalia
roudix-shell-switch dms
roudix-shell-switch caelestia # uniquement pour hyprland

# Changer de template Noctalia (shell Noctalia uniquement)
roudix-noctalia-switch roudix
roudix-noctalia-switch lysec
roudix-noctalia-switch minimal
roudix-noctalia-switch none
```

`roudix-switch`, `roudix-kernel-switch` et `roudix-shell-switch` modifient automatiquement `hosts/<hostname>/local.nix` (le dossier portant le nom d'hôte de la machine) et lancent `nh os boot` — aucun rebuild manuel nécessaire. **Les changements s'appliquent au prochain redémarrage.**

`roudix-noctalia-switch` fait exception : il lance `nh os switch`, donc le nouveau template est actif tout de suite. Voir [Templates Noctalia](noctalia.md).

| Commande | Rebuild avec | Effet |
|----------|--------------|-------|
| `rebuild`, `update` | `nh os switch` | immédiat |
| `roudix-noctalia-switch` | `nh os switch` | immédiat |
| `roudix-switch`, `roudix-kernel-switch`, `roudix-shell-switch` | `nh os boot` | au prochain redémarrage |

> **Note :** `roudix-kernel-switch` écrit automatiquement dans `hardware.myKernel` ou `hardware.myKernelChaotic` selon votre `hardware.myGpu` actuel — passez le nom de la variante correspondant à la liste de votre GPU (voir tableau ci-dessus).
