<p align="center"><img src="icons/roudix-hardware.svg" width="96" alt="Roudix Hardware"></p>

# roudix-hardware

One GTK4/Adwaita app for what sits close to your hardware: the kernel, the SCX
scheduler and the CPU/GPU settings. It replaces the three separate windows of
Kernel Switcher, SCX Scheduler and Hardware Sync.

| Page | Use it to | When it takes effect |
|------|-----------|----------------------|
| [Kernel](#kernel) | pick a kernel variant | after a rebuild and a reboot |
| [Scheduler](#scheduler) | choose an SCX scheduler | immediately |
| [Hardware](#hardware) | match your config to a new CPU or GPU | after a rebuild and a reboot |

## Kernel

Shows the active kernel and its source, then the variants grouped in lists. Pick
one and confirm: the app writes it to `local.nix` and runs `nh os boot`.

![Kernel page](../../assets/screenshot/roudix-kernel-switcher.png)

Details and catalogue: [roudix-kernel-switcher](docs/kernel.md).

## Scheduler

Choose a scheduler, a profile and optional flags, then **Apply**. **Disable**
goes back to the kernel's default scheduler. No rebuild is needed. The page is
only shown when `scx-switch` is installed.

![Scheduler page](../../assets/screenshot/roudix-scheduler.png)

Details: [roudix-scheduler](docs/scheduler.md).

## Hardware

Detects your CPU and GPU and lets you correct them. **Apply** only edits
`local.nix`; **Apply & Rebuild** also builds the new system.

![Hardware page](../../assets/screenshot/roudix-hw-sync.png)

Every option it touches: [roudix-hw-sync](docs/hw-sync.md).

## Run

```bash
roudix-hardware                     # opens on Kernel
roudix-hardware --page scheduler    # kernel | scheduler | hardware
```

The old commands still work and open the matching page:
`roudix-kernel-switcher`, `roudix-scheduler`, `roudix-hw-sync-gui`.
The `roudix-hw-sync` command-line tool is unchanged.

## Files

| Path | Role |
|------|------|
| `roudix-hardware.py` | Window and sidebar |
| `default.nix` | Package, old command names, `.desktop` entry |
| `pages/` | Code of each page |
| `roudix-hw-sync` | Command-line hardware detection, used by the Hardware page |
| `po/`, `icons/`, `docs/` | Translations, icon, details of each page |
| `../roudix-common/` | Code shared between Roudix apps |
