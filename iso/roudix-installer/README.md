# Roudix Installer

Remplace Calamares. Un seul installeur, deux interfaces : un wizard
GTK4/libadwaita **ou** un wizard dans le terminal (TUI, qui remplace l'ancien
`roudix-installer.sh`). **disko** remplace KPMCore pour le partitionnement.

## Pourquoi

Calamares + son module Python `nixos.py` + `packagechooser` YAML
forçaient à contourner le système de modules `roudix.*` pour exposer
des options simples (bootloader, matrixClient, waydroid...). KPMCore
ajoutait en prime des bugs de détection de partitions et de chemin
`hardware-configuration.nix`.

Ici :
- **Partitionnement** → disko décrit le layout en Nix, converti en
  `parted`/`mkfs`/mount par le paquet `disko` lui-même. Fiable, versionné,
  testable hors ISO.
- **Config système** → `config_gen.py` écrit directement le bloc
  `roudix.*`, sans passer par les hacks Calamares.
- **UI** → wizard GTK4/libadwaita en 5 écrans (Welcome → Disk → Options
  → Summary → Progress), thème sombre Catppuccin Mocha pour matcher le
  reste de la branding Roudix. Le même parcours existe en terminal (`--tui`) :
  il n'a qu'une seule logique à maintenir, `runner.py`, `questions.py` et
  `choices.py` sont partagés.

## Structure

```
src/roudix_installer/
  main.py              # point d'entrée : choisit GUI ou TUI (--gui / --tui / auto)
  gui.py               # fenêtre GTK + navigation entre pages
  tui.py               # wizard terminal (bibliothèque standard uniquement, aucun import de gi)
  runner.py            # l'installation elle-même (partition, config, nixos-install) — partagé GUI/TUI
  questions.py         # les questions d'options en données + règles de visibilité (TUI)
  choices.py           # listes de choix (noyaux, bureaux, navigateurs…) — partagées GUI/TUI
  summary_rows.py      # le récapitulatif avant installation — partagé GUI/TUI
  disks.py             # lsblk : disques et partitions — partagé GUI/TUI
  multiboot.py         # autres systèmes du menu EFI -> entrées Limine (efibootmgr), GUI et TUI
  sysutil.py           # lecture « best effort » de faits système (efibootmgr, dmidecode…)
  state.py             # InstallState, un seul objet partagé entre les pages
  i18n.py              # gettext : tr() / trc() / tr_noop(), langue changeable à chaud
  disko_gen.py         # DiskChoice -> disko.nix
  btrfs_patch.py       # adaptation du layout btrfs
  config_gen.py        # InstallState -> bloc roudix.* pour configuration.nix
  existing_nixos.py    # mode « NixOS déjà installé » (sauvegarde /etc/nixos, pré-vérifs)
  import_local.py      # réinstallation : reprend local.nix / *-custom.nix d'une ancienne Roudix (sans GTK)
  hardware_detect.py   # détection GPU / CPU / VM / écrans / SMBus et référence de la RAM
  host_defaults.py / host_profile.py   # valeurs par défaut et profil d'hôte
  ui_helpers.py
  pages/
    welcome.py · disk.py · options.py · summary.py · progress.py   # pages GTK
  style.css
data/disko/
  simple-efi-swap-root.nix · simple-btrfs-subvolumes.nix   # layouts de référence
tests/
  test_tui.py          # python3 -m unittest discover -s iso/roudix-installer/tests
po/
  roudix-installer.pot       # modèle (généré, ne pas éditer à la main)
  fr.po es.po pt_BR.po ru.po zh_CN.po hi.po ar.po
```

## Fonctionnement

- **ISO** : wizard complet (Welcome → Disk → Options → Summary → Progress), partitionnement via disko, puis `nixos-install`.
  Lancé avec un écran, c'est le wizard graphique ; sans écran (TTY, SSH) c'est le wizard terminal.
- **NixOS déjà installé** (`nix run "github:RoudineBWT/Roudix?dir=iso/roudix-installer"`) : pas de page disque, config clonée dans `~/.config/roudix`, appliquée avec `nixos-rebuild boot` ; `/etc/nixos` est sauvegardé dans `/var/backups/roudix/` avec un `RESTORE.txt`.
- **Sans les fonctionnalités expérimentales de Nix** (`experimental Nix feature 'nix-command' is disabled`) : `nix --extra-experimental-features 'nix-command flakes' run "github:RoudineBWT/Roudix?dir=iso/roudix-installer"` (branche par défaut, pas de `ref=`) ; ajoutez `-- --tui` pour la version terminal.
- Bouton *Simuler* sur la page de résumé : génère la config dans un dossier temporaire et fait évaluer le système par Nix, sans rien modifier.
- Voir [Installation](../../docs/installation.fr.md) pour le détail côté utilisateur.

## Réinstaller : récupérer `local.nix` et les `*-custom.nix` (`import_local.py`)

Ces fichiers sont dans le `.gitignore` : un clone neuf ne les a pas, donc une réinstallation (ou une
conversion d'un NixOS qui tourne déjà sous Roudix) les perdait. L'installeur peut maintenant les reprendre.

| Importé (relatif à la racine du dépôt) | |
|---|---|
| `hosts/<hôte>/local.nix`, `hosts/<hôte>/firewall.local.nix` | options système, pare-feu |
| `modules/home/local.nix`, `modules/home/*-custom.nix` | home-manager, blocs niri / mango / umbriel / hyprland |
| `modules/system/boot/boot.local.nix` | autres systèmes du menu Limine |

Jamais importés : `hardware-configuration.nix` (propre à la machine, régénéré) et `username.nix` (vient de l'assistant).

- **Où il cherche** : `~/.config/roudix`, `/etc/nixos`, `/mnt/etc/nixos`, `/mnt/home/*/.config/roudix`, et les supports
  montés (`/run/media`, `/media`, `/mnt/*`). Sur l'ISO, monte l'ancien disque ou la clé **avant** de lancer l'installeur,
  ou donne le dossier : `roudix-installer --import-from /chemin/vers/roudix`.
- **Question** : le TUI la pose après l'utilisateur, la GUI affiche un groupe « Ancienne Roudix » sur la page Résumé.
  Rien n'est demandé s'il n'y a rien à reprendre. Défaut **oui** sur un NixOS existant (l'ancien checkout est déplacé
  de côté), **non** sur l'ISO (un vieux disque monté est proposé, pas présumé).
- **Ordre** : les fichiers sont copiés dans un dossier temporaire **avant** tout partitionnement / déplacement
  (la source peut être sur le disque qui va être effacé), puis écrits **après** `config_gen.write_config()`.
  La version générée par l'assistant reste à côté en `<fichier>.installer.bak` (ignoré par git via `*.bak`).
- **Conséquence à connaître** : l'ancien `local.nix` remplace celui des réponses — GPU, CPU, bootloader… viennent donc de
  l'ancien fichier. Une option supprimée ou renommée depuis fait échouer la construction : *Simuler* évalue le système
  avec les fichiers importés avant d'installer.
- **Installation fraîche** : les fichiers importés sont dans le `.gitignore`, donc `git add -A` les saute ; le runner les
  force avec `git add -f` (`_force_add_files`), sinon le fetcher git de Nix ne les verrait pas.
- Un fichier est ignoré s'il est un lien symbolique, binaire ou de plus de 1 Mio.

## Disque : XFS, swap, hibernation

- Systèmes de fichiers du mode simple (`choices._filesystems`) : ext4, btrfs, **XFS**. `disko_gen.py` génère le layout ;
  `/boot` reste en FAT dans les trois cas.
- **Hibernation** (`DiskChoice.hibernation`) : partition swap ≥ RAM (`swap.hibernation_swap_gb`), **sans**
  `randomEncryption` (une clé aléatoire rend l'image illisible au reboot), `roudix.boot.hibernation.enable = true`
  dans `local.nix` (`config_gen._hibernation`), et `hibernation.py` vérifie que la partition est dans
  `hardware-configuration.nix`. zram (priorité 100) passe toujours en premier ; le swap disque (-2) ne reçoit
  que le débordement et l'image d'hibernation. En mode manuel : la partition assignée à « swap » sert de reprise.

## Détection de la langue / du fuseau / du clavier (`geo_detect.py`)

Ne fait que choisir les *valeurs par défaut* (tout reste modifiable). Ordre : clavier de la session live
(`/etc/vconsole.conf`, hors `us` qui est aussi l'entrée par défaut) > pays (requête HTTPS vers un service GeoIP,
3 s, échec silencieux) ; la langue d'installeur choisie sur le premier écran compte aussi. Sur un NixOS déjà
installé : réglages du système, aucun réseau. Désactivation : `--no-geoip` ou `ROUDIX_NO_GEOIP=1` ;
`ROUDIX_GEOIP_URL=https://…` remplace les services. Tableau pays → valeurs : `PLACES` (testé contre les listes de
`choices.py` par `tests/test_geo_detect.py`).

## Wizard terminal (TUI)

```bash
roudix-installer              # GUI si un écran est disponible, sinon TUI
roudix-installer --tui        # force le terminal (remplace roudix-installer.sh)
roudix-installer --gui        # force le graphique
roudix-installer --dry-run    # génère et vérifie la config, ne touche à rien (GUI comme TUI)
roudix-installer --lang fr    # saute la question de la langue
ROUDIX_INSTALLER_UI=tui       # idem --tui, pour un script / une unité systemd
```

Mêmes écrans que la GUI : langue → profil → disque (ISO) → utilisateur → options → résumé →
installation. Entrée garde la valeur par défaut `[entre crochets]`, un numéro choisit dans une
liste, du texte filtre une longue liste (fuseaux, locales…), les options oui/non regroupées
(jeux, apps, plugins OBS…) sont des listes à cocher. Après le résumé, *Modifier les options* repasse
sur toutes les questions avec tes réponses comme valeurs par défaut. Ctrl-C / Ctrl-D quittent sans rien
modifier tant que l'installation n'a pas démarré.

Particularités :

- **Sans dépendance** : bibliothèque standard seulement. Sur la console Linux (`TERM=linux`) seules les langues
  en alphabet latin sont proposées (le noyau ne sait pas dessiner le reste) et les symboles ✓ ⚠ → deviennent `[ok]` `[!]` `->`.
- **NixOS déjà installé** : `sudo -v` est demandé une fois au début, puis l'installation tourne sans
  interruption (pas de polkit dans un terminal).
- **Autres systèmes (multi-boot)** : si le bootloader est Limine en UEFI, `efibootmgr -v` liste les autres
  systèmes du menu firmware et tu choisis lesquels ajouter. Ils sont écrits dans
  `modules/system/boot/boot.local.nix` (ce que faisait l'ancien script). Même choix dans la GUI : interrupteurs sous l'option Bootloader.
- **Texte libre** (SMBus, SKU, intervalle…) : refusé s'il contient `"` `'` `$` `{` `}` `\` ou un retour à
  la ligne, car il est écrit tel quel dans une chaîne Nix de `local.nix`.

> Quand tu ajoutes ou changes une option : la liste des choix va dans `choices.py` (partagée), la question
> dans `questions.py` (TUI) **et** la ligne correspondante dans `pages/options.py` (GTK) tant que la page GTK
> n'est pas reconstruite à partir de `questions.py`. `tests/test_tui.py` vérifie que chaque option de
> `host_defaults.py` a bien une question.

## Tester en local (hors ISO)

```bash
nix develop   # ou nix run .# une fois le flake complet
python3 -m unittest discover -s iso/roudix-installer/tests -v   # TUI, questions, multiboot, runner (sans GTK, sans root)
python3 -m roudix_installer.main --tui --dry-run                 # parcours complet sans rien écrire
```

Attention : `runner.py` appelle réellement `disko` et `nixos-install` —
à tester en VM, pas sur ta machine principale (ou avec `--dry-run`).

## Traductions

Les textes sont écrits **en anglais** dans le code : `tr("Some text")`. Les traductions
vivent dans `po/<langue>.po` : `fr` (langue de référence, 100 % obligatoire en CI), `es`, `pt_BR`,
`ru`, `zh_CN`, `hi` et `ar`. L'anglais n'a pas de catalogue (c'est la langue source).
La liste proposée sur la page d'accueil est `LANGUAGES` dans `src/roudix_installer/i18n.py`.

| Fonction | Usage |
|----------|-------|
| `tr("text")` | traduit `text` |
| `trc("contexte", "text")` | idem, quand un même mot anglais a deux traductions (ex. « none » → « aucun » / « aucune ») |
| `tr_noop("text")` | marque un texte à extraire sans le traduire (tableaux), puis `tr()` à l'affichage |

Pour un texte avec des valeurs, garde des champs nommés dans le texte traduit et
formate **après** la traduction : `tr("Branch '{branch}' selected").format(branch=b)`.
N'utilise pas de f-string pour le texte à traduire (`xgettext` ne lit pas dedans).

```bash
nix develop                       # fournit gettext, just…
scripts/i18n.sh update            # après avoir ajouté/modifié des tr(...) : met à jour .pot et .po
# → traduis les entrées vides ou « fuzzy » de po/fr.po (les autres langues peuvent rester
#   en retard : l'anglais s'affiche pour les entrées manquantes, la CI ne l'exige que pour fr)
scripts/i18n.sh check             # vérifie que tout est complet (lancé aussi par la CI)
scripts/i18n.sh compile           # nécessaire pour lancer l'installeur depuis les sources
scripts/i18n.sh new de            # nouvelle langue : ajoute-la ensuite à LANGUAGES (i18n.py) ;
                                  # écriture de droite à gauche (ar, he…) : aussi à RTL_LANGS
```

Nix compile les `.po` en `.mo` à la construction du paquet (`preBuild` dans `flake.nix`).
Si un catalogue manque dans le paquet, l'installeur le dit sur stderr au lieu
de s'afficher en anglais sans rien dire.
