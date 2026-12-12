"""
Turns a DiskChoice into a disko.nix, or returns the user-supplied one
in advanced mode. This replaces KPMCore entirely: disko takes a plain
Nix description of the layout and does parted/mkfs/mount itself when
`disko --mode disko` runs.

Three presets in "simple" mode:
  - ext4: straightforward single-partition root, no subvolumes.
  - xfs: same single-partition layout, XFS root (fast on big files and
    parallel I/O, cannot be shrunk later). /boot stays FAT, so the
    bootloader never has to read XFS.
  - btrfs: @ / @home / @nix / @log subvolumes, zstd compression,
    noatime. No swapfile handling — see swap note below.

/boot defaults to 4G (min. 2G): CachyOS kernels are large, and Limine
keeps multiple generations bootable, so the classic 512M ESP fills up
fast. No swap partition by default — zram already covers that role;
enable_swap exists for people who want one anyway, and hibernation needs
one (see _swap_block).
"""
from pathlib import Path

from roudix_installer.state import DiskChoice


def _bios_boot_block() -> str:
    # 1 MiB BIOS boot partition (EF02): where Limine's stage 1.5 lives on a
    # GPT disk. Must come first so GPT-on-BIOS boots on picky firmware.
    return """\
            boot = {
              size = "1M";
              type = "EF02";
              priority = 1;
            };
"""


def _esp_block(boot_size_gb: int, bios: bool = False) -> str:
    # In BIOS mode this is still the /boot partition (FAT, readable by
    # Limine), it just is not a real ESP, so no EF00 type.
    ptype = "8300" if bios else "EF00"
    bios_part = _bios_boot_block() if bios else ""
    return f"""\
{bios_part}            ESP = {{
              size = "{boot_size_gb}G";
              type = "{ptype}";
              content = {{
                type = "filesystem";
                format = "vfat";
                mountpoint = "/boot";
                mountOptions = [ "umask=0077" ];
              }};
            }};"""


def _swap_block(swap_size_gb: int, hibernation: bool = False) -> str:
    # A plain swap partition is encrypted with a throw-away random key at every boot
    # (nothing readable is left on the disk). That is exactly what makes it useless for
    # hibernation: after the reboot the key is gone and the saved image cannot be read.
    # With hibernation the partition is therefore left as a normal swap. zram is
    # unaffected either way: it has priority 100, this partition the default (-2),
    # so it only receives what zram cannot hold — and the hibernation image.
    encryption = "" if hibernation else "\n                randomEncryption = true;"
    return f"""\
            swap = {{
              size = "{swap_size_gb}G";
              content = {{
                type = "swap";{encryption}
              }};
            }};"""


def _swap_part(disk: DiskChoice) -> str:
    """The swap partition block (with its leading newline), or "" when none is wanted.
    Hibernation always implies one."""
    if not (disk.enable_swap or disk.hibernation):
        return ""
    return f"\n{_swap_block(disk.swap_size_gb, disk.hibernation)}"


def _single_fs_template(disk: DiskChoice, fmt: str) -> str:
    """ESP [+ swap] + one root partition formatted `fmt` (ext4 | xfs)."""
    swap = _swap_part(disk)
    return f"""\
{{
  disko.devices = {{
    disk = {{
      main = {{
        type = "disk";
        device = "{disk.device}";
        content = {{
          type = "gpt";
          partitions = {{
{_esp_block(disk.boot_size_gb, disk.bios)}{swap}
            root = {{
              size = "100%";
              content = {{
                type = "filesystem";
                format = "{fmt}";
                mountpoint = "/";
              }};
            }};
          }};
        }};
      }};
    }};
  }};
}}
"""


def _ext4_template(disk: DiskChoice) -> str:
    return _single_fs_template(disk, "ext4")


def _xfs_template(disk: DiskChoice) -> str:
    return _single_fs_template(disk, "xfs")


def _btrfs_template(disk: DiskChoice) -> str:
    # No swapfile/swap subvolume here on purpose: a proper btrfs swapfile
    # needs a nodatacow subvolume of its own and disko's story for that is
    # fiddly. Since swap is opt-in and zram is the recommended default,
    # enable_swap on btrfs still gets a plain swap *partition* alongside —
    # simpler and avoids the nodatacow gotcha entirely.
    swap = _swap_part(disk)
    return f"""\
{{
  disko.devices = {{
    disk = {{
      main = {{
        type = "disk";
        device = "{disk.device}";
        content = {{
          type = "gpt";
          partitions = {{
{_esp_block(disk.boot_size_gb, disk.bios)}{swap}
            root = {{
              size = "100%";
              content = {{
                type = "btrfs";
                extraArgs = [ "-f" ];
                subvolumes = {{
                  "@" = {{
                    mountpoint = "/";
                    mountOptions = [ "compress=zstd:1" "noatime" ];
                  }};
                  "@home" = {{
                    mountpoint = "/home";
                    mountOptions = [ "compress=zstd:1" "noatime" ];
                  }};
                  "@nix" = {{
                    mountpoint = "/nix";
                    mountOptions = [ "compress=zstd:1" "noatime" ];
                  }};
                  "@log" = {{
                    mountpoint = "/var/log";
                    mountOptions = [ "compress=zstd:1" "noatime" ];
                  }};
                }};
              }};
            }};
          }};
        }};
      }};
    }};
  }};
}}
"""


def generate(disk: DiskChoice) -> str:
    """Returns the disko.nix *contents* as a string, ready to write to disk."""
    if disk.mode == "advanced":
        return Path(disk.advanced_disko_path).read_text()

    if not disk.device:
        raise ValueError("Aucun disque sélectionné")

    if disk.filesystem == "btrfs":
        return _btrfs_template(disk)
    if disk.filesystem == "xfs":
        return _xfs_template(disk)
    return _ext4_template(disk)
