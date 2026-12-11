[🇬🇧](autoupdate.md "English") · **🇫🇷** · [🇪🇸](autoupdate.es.md "Español") · [🇧🇷](autoupdate.pt_BR.md "Português (Brasil)") · [🇷🇺](autoupdate.ru.md "Русский") · [🇨🇳](autoupdate.zh_CN.md "简体中文") · [🇮🇳](autoupdate.hi.md "हिन्दी") · [🇸🇦](autoupdate.ar.md "العربية")

<img src="../assets/mascot/stickers/pandoudix-sleepy.png" align="right" width="110" alt="Pandoudix"/>

# Mise à jour automatique

Quand `roudix.autoupdate.enable = true`, le système vérifie GitHub toutes les heures (et 5 min après le démarrage).
Si de nouveaux commits sont détectés sur la branche suivie (`main` par défaut), il fait un pull et lance `nixos-rebuild boot --flake path:...` (en root, sans `nh`) — la nouvelle config s'applique au prochain redémarrage.
Vos fichiers `local.nix`, `username.nix`, `hardware-configuration.nix`, les fichiers optionnels `modules/home/niri-custom.nix` / `modules/home/umbriel-custom.nix` / `modules/home/mango-custom.nix` / `modules/home/hyprland-custom.nix` et tout ce qui se trouve sous `dotfiles/perso/` sont ignorés par git et jamais touchés par le pull.

Pour configurer l'intervalle ou la branche, surchargez dans `local.nix` :

```nix
{ ... }:
{
  roudix.autoupdate.enable   = true;  # false = ni timer ni pull automatique (utilisez `update` à la main)
  roudix.autoupdate.interval = "6h";   # vérifier toutes les 6 heures au lieu de 1h
  roudix.autoupdate.branch   = "main"; # branche à suivre : "main" (stable), "testing" ou "dev" — définie par l'installateur
  roudix.autoupdate.onBootDelay = "5min"; # délai avant la première vérification après le démarrage
  roudix.autoupdate.minFreeSpaceGB = 5;   # abandonne (et notifie) s\'il reste moins de place sur /nix/store
  roudix.autoupdate.configPath = "/home/<user>/.config/roudix"; # dépôt à mettre à jour
}
```

La branche se choisit dans l'installateur (script et installateur graphique de l'ISO). Tu peux la changer plus tard depuis **Roudix Switcher → Système → Branche de mise à jour**, qui bascule aussi ton dépôt local `~/.config/roudix` sur cette branche avant la reconstruction.

L'auto-update ne fait que des fast-forward : si ta machine a des commits locaux absents de GitHub (ou a divergé), il n'y touche pas et te notifie à la place.

Vérifier la dernière exécution :

```bash
systemctl status roudix-autoupdate
journalctl -u roudix-autoupdate -n 20
```

Pour déclencher une mise à jour manuellement à tout moment :

```fish
update
```

Il fait le même pull (même branche, même règle fast-forward uniquement, même verrou : il ne chevauche jamais une auto-update en cours), puis rebuild et met à jour tes Flatpaks. Voir [`update`](aliases.fr.md#update) pour ses options.

Le build dispose de 2 heures avant que systemd abandonne. Si le lancement est tué ou s'arrête de façon inattendue (timeout, crash), une notification est envoyée ; une erreur « normale » notifie déjà d'elle-même. Après une auto-update, `update --changes` montre ce qui sera appliqué au prochain démarrage.
