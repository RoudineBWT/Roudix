"""
Hibernation (suspend-to-disk) next to zram — everything that does not need GTK.

How the pieces fit:
  * disko_gen.py creates a swap partition (>= RAM) *without* random encryption;
  * the installed system's hardware-configuration.nix (nixos-generate-config) lists it in
    `swapDevices`; modules/system/boot/hibernation.nix then picks the first on-disk block
    device (zram is skipped) as `boot.resumeDevice` once
    `roudix.boot.hibernation.enable = true` is written to local.nix (config_gen.py);
  * zram (priority 100) stays the first swap in use; the disk swap (default priority -2)
    is only the overflow and the place the hibernation image is written to — the kernel
    writes the image to the resume device whatever the priorities are.

This module is the safety net for the middle step: if nixos-generate-config missed the
swap partition (it only lists what is active when it runs), declare it ourselves, so the
resume device never silently disappears.
"""
import re
from typing import Optional


def parse_proc_swaps(text: str) -> list[dict]:
    """/proc/swaps -> [{"path", "type", "size_kib", "priority"}]."""
    rows = []
    for line in text.splitlines()[1:]:          # first line is the header
        parts = line.split()
        if len(parts) < 5 or not parts[2].isdigit():
            continue
        try:
            priority = int(parts[4])
        except ValueError:
            continue
        rows.append({"path": parts[0].replace("\\040", " "), "type": parts[1],
                     "size_kib": int(parts[2]), "priority": priority})
    return rows


def disk_swap_partitions(text: str) -> list[dict]:
    """Active swaps that are a real block device (not a file, not zram), biggest first."""
    rows = [r for r in parse_proc_swaps(text)
            if r["type"] == "partition" and r["path"].startswith("/dev/") and "zram" not in r["path"]]
    return sorted(rows, key=lambda r: r["size_kib"], reverse=True)


def has_disk_swap(proc_swaps: Optional[str] = None) -> bool:
    """True when the running system already swaps on a disk partition (zram and swap files
    do not count): then hibernation only needs `roudix.boot.hibernation.enable`, no swap
    file. Unreadable /proc/swaps -> False (the swap file question is simply offered)."""
    if proc_swaps is None:
        try:
            with open("/proc/swaps", encoding="utf-8") as f:
                proc_swaps = f.read()
        except OSError:
            return False
    return bool(disk_swap_partitions(proc_swaps))


def swap_declared(hw_text: str, device: str) -> bool:
    """True when `device` already appears in hardware-configuration.nix."""
    return device in hw_text


_SWAP_LIST = re.compile(r"(swapDevices\s*=\s*\[)")


def declare_swap(hw_text: str, device: str) -> str:
    """hardware-configuration.nix text with `device` added to swapDevices.

    nixos-generate-config writes either `swapDevices = [ ];` or a list of
    `{ device = "..."; }`; in both cases the new entry goes right after the opening bracket.
    Without any swapDevices line the attribute is added before the closing brace of the
    module. The device is a /dev path from blkid/lsblk (checked by the caller)."""
    if swap_declared(hw_text, device):
        return hw_text
    entry = f'{{ device = "{device}"; }}'
    if _SWAP_LIST.search(hw_text):
        return _SWAP_LIST.sub(lambda m: f"{m.group(1)} {entry}", hw_text, count=1)
    block = f"  swapDevices = [ {entry} ];\n"
    end = hw_text.rstrip().rfind("}")
    if end < 0:
        return hw_text + "\n" + block
    return hw_text[:end] + block + hw_text[end:]


def safe_device(path: Optional[str]) -> bool:
    """Only plain /dev/... paths go into a Nix string."""
    return bool(path) and re.fullmatch(r"/dev/[A-Za-z0-9_./:+-]+", path) is not None
