<p align="center"><img src="../../assets/logo/roudix-logo.svg" width="96" alt="Roudix Welcome"></p>

# roudix-welcome

GTK4/Adwaita welcome screen for Roudix, in the spirit of CachyOS Hello. It opens on the
first login, gives one-click access to every Roudix tool, runs the usual maintenance
tasks, and walks you through the Easy Anti-Cheat (EAC) setup.

![Welcome](../../assets/screenshot/roudix-welcome.png)

## Pages

### Welcome

Launcher tiles for the Roudix apps, a **System tools** group, and quick links
(documentation, source code, release notes, bug reports).

| Group | Tiles |
|---|---|
| Main | Software Store (`roudix-store`), Customizer (`roudix-switcher`), Kernel Switcher (`roudix-kernel-switcher`), SCX Scheduler (`roudix-scheduler`) |
| System tools | Disks (`roudix-disk`), Firewall (`roudix-firewall`), Hardware Sync (`roudix-hw-sync-gui`), Compositor Config (`roudix-config`) |

Apps start as fully detached processes, so closing the welcome window never closes
them. A tile whose binary is not installed is hidden (`roudix-config`, for example,
only exists on Umbriel, Niri and MangoWC).

The **Show at startup** switch at the bottom controls whether the window comes back
at every login.

### Tweaks

![Tweaks](../../assets/screenshot/roudix-welcome-tweaks.png)

The common maintenance tasks, same as the shell aliases in
[`docs/aliases.md`](../../docs/aliases.md):

| Action | Same as | How it runs |
|---|---|---|
| Check for updates | `roudix-update --check` | Output window, nothing is changed |
| Update system | `update` | In a terminal, it needs your password |
| Apply configuration | `rebuild` | Output window, `nh os switch` through `pkexec` |
| Clean old generations | `cleanup` | Output window, keeps the last 3 generations, then garbage-collects |
| Show last update log | `roudix-update --log` | Output window |

Destructive or long actions ask for a confirmation first. The page also has a shortcut
to your configuration folder (`~/.config/roudix`).

### EAC

Easy Anti-Cheat for Linux (v2) wants Secure Boot, a TPM 2.0 and a kernel signed by a
well-known vendor. Roudix adds a separate "NixOS EAC" boot entry for it, and your
normal system is not touched. Pick the vendor whose signed kernel the entry boots
(**CachyOS** or **openSUSE**) and press **Check my setup**.

![EAC](../../assets/screenshot/roudix-welcome-eac.png)

The page lists each step with its state and offers the action for the next one:
UEFI firmware, TPM 2.0, Limine bootloader, signing keys, the EAC boot entry, keys in
the firmware, signed bootloader, Secure Boot, the "NixOS EAC" boot entry and the EAC
service. Steps the page can do itself (create keys, enable the entry, sign the
bootloader, enroll keys) run from there; steps that need the firmware setup restart
the PC into it.

![EAC ready](../../assets/screenshot/roudix-welcome-eac-ready.png)

When everything is in place, **Restart into EAC** boots the "NixOS EAC" entry once
(the next restart goes back to your normal system). **Check the requirements** then
tests that boot against Epic's published requirements. Epic has not confirmed yet that
this setup is accepted. See [`docs/secure-boot-eac.md`](../../docs/secure-boot-eac.md)
for the details.

## Auto-start

The home-manager module `modules/home/roudix-welcome.nix` (`roudix.welcome.enable`,
on by default) installs the app and starts it from a systemd user service at login.
The service is skipped when this marker file exists:

```
~/.local/state/roudix-welcome/disabled
```

The **Show at startup** switch creates and removes it.

## Files

| File | Role |
|------|------|
| `roudix-welcome.py` | The app |
| `default.nix` | Package, wrapper, `.desktop` entry and translations |
| `po/` | gettext catalogs: `ar`, `es`, `fr`, `hi`, `pt_BR`, `ru`, `zh_CN` |

The window icon is `roudix-logo`, installed by `roudix-branding`.

## Run

```bash
roudix-welcome
```
