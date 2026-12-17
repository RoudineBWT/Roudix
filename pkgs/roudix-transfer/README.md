<p align="center"><img src="io.roudix.transfer.svg" width="96" alt="Roudix Transfer"></p>

# roudix-transfer

GTK4/libadwaita app (Python) + CLI to **save and bring back the personal files of a Roudix**:
your `local.nix`, `firewall.local.nix`, the `*-custom.nix` of the compositors and `boot.local.nix`.

![Preview](../../assets/screenshot/roudix-transfer.png)

These files are **gitignored**, so a `git clone`, a fresh install or a new PC never gives them back.
roudix-transfer keeps them somewhere safe (an archive, a folder / USB stick, or your own Git
repository) in a form the Roudix installer reads directly (*Options → Previous Roudix*).

## What is saved

| File | Written by |
|---|---|
| `hosts/<host>/local.nix` | the wizard, the Customizer, the Store, Hardware Sync… or by hand |
| `hosts/<host>/firewall.local.nix` | roudix-firewall |
| `modules/home/local.nix` | Home Manager tweaks |
| `modules/home/*-custom.nix` | niri / mango / umbriel / hyprland blocks |
| `modules/system/boot/boot.local.nix` | other systems of the Limine menu |

Not saved on purpose: `hardware-configuration.nix` (it belongs to this machine and is regenerated)
and `username.nix` (it comes from the wizard).

Which files count is decided by the installer's own `import_local.py`. `default.nix` ships that very
file next to the app, so the installer and roudix-transfer can never disagree about what a backup
holds or what an import reads.

## Save

- **To an archive**: a single `.tar.gz` you can copy anywhere (default `~/roudix-transfer-<date>.tar.gz`, mode `0600`).
- **To a folder or a USB stick**: creates a `roudix-transfer/` folder inside the one you pick, same layout as the repository.
- **To your Git repository**: commits and pushes into a repo of your own. It works from any PC with a network,
  the installer can clone it, no USB stick needed. Your usual git / SSH setup is used, and the repository and
  branch are remembered after the first time. Each push is a plain commit and mirrors the current state:
  a file you no longer have disappears from the repository too. If nothing changed, nothing is pushed.

> **Keep the repository private.** These files describe your machine and your choices.

## Restore

From an archive (`.tar.gz`, `.tgz`, `.tar.xz`, `.tar.bz2`, `.tar`, `.zip`), a folder, or a Git repository.
The files go back into your Roudix folder (`~/.config/roudix`, then `/etc/nixos`), after a confirmation that
lists them. A file that would replace one of yours is flagged, and **yours is kept as `*.pre-restore.bak`**.

- A profile (`hosts/<host>`) that does not exist in this checkout is skipped.
- `boot.local.nix` is skipped too: it holds the PARTUUIDs of the old disk. `--all` restores it, for the same PC only.
- Rebuild afterwards to apply (the `update` alias, or `nh os switch`).

For a **brand-new PC**, use the installer instead (*Options → Previous Roudix*): it keeps the hardware of
the machine it runs on.

## Command line

```
roudix-transfer                  the window (desktop session), or the help in a terminal
roudix-transfer list             what would be saved
roudix-transfer save [PATH]      a .tar.gz, or a folder / USB stick (<folder>/roudix-transfer/)
roudix-transfer push [URL]       commit + push into your Git repository (--branch, default main)
roudix-transfer restore SOURCE   archive, folder or Git URL → back into your Roudix folder
                                 (--yes: do not ask, --all: also boot.local.nix, --branch)
```

Global option: `--config-dir DIR` (the Roudix checkout; also `ROUDIX_CONFIG_DIR`).
For a private repository over HTTPS, `restore` reads an access token from `ROUDIX_BACKUP_TOKEN`
(read-only is enough); over SSH your usual setup is used.

```sh
roudix-transfer save ~/backup.tar.gz
roudix-transfer push git@github.com:you/roudix-files.git
roudix-transfer restore git@github.com:you/roudix-files.git --yes
```

## Wire it into the flake (2 small edits)

`flake.nix`:
```nix
roudix-transfer = pkgs.callPackage ./pkgs/roudix-transfer {};
```
`modules/home/common.nix`: add `roudix-transfer` to the argument set (line 1) and to the package list.

`git` is added to the wrapper's PATH by `default.nix`.

## Translations

gettext, same scheme as the other apps: `po/fr.po`, template `po/roudix-transfer.pot`,
compiled to `share/locale/<lang>/LC_MESSAGES/roudix-transfer.mo` at build time.
Update them with `scripts/i18n.sh` (component `transfer`).

## Tests

```
python3 tests/test_roudix_transfer.py
```
