"""
Disk discovery shared by the GTK disk page and the TUI. No GTK here.
"""
import json
import subprocess

from roudix_installer.i18n import tr

# index-based, not string-based, so the mapping doesn't depend on language
MOUNTPOINT_VALUES = [None, "/", "/boot", "swap"]


def list_disks() -> list[dict]:
    out = subprocess.run(
        ["lsblk", "-J", "-o", "NAME,SIZE,MODEL,TYPE"],
        capture_output=True, text=True, check=True,
    ).stdout
    data = json.loads(out)
    return [
        {"path": f"/dev/{d['name']}", "size": d.get("size", "?"),
         "model": d.get("model") or tr("Unknown disk")}
        for d in data.get("blockdevices", [])
        # zram devices are compressed RAM (the live ISO's swap), never an install target
        if d.get("type") == "disk" and not d.get("name", "").startswith("zram")
    ]


FORMAT_FS_ROOT = [("ext4", "ext4"), ("btrfs", "btrfs"), ("xfs", "XFS")]


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "K", "M", "G", "T"):
        if size < 1024 or unit == "T":
            return f"{size:.0f}{unit}" if unit == "B" or size >= 100 else f"{size:.1f}{unit}"
        size /= 1024
    return str(n)


def disk_size_bytes(disk_path: str) -> int:
    try:
        out = subprocess.run(["lsblk", "-bdn", "-o", "SIZE", disk_path],
                             capture_output=True, text=True, check=True).stdout
        return int(out.split()[0])
    except Exception:  # noqa: BLE001 — only used to draw the bar
        return 0


def list_partitions(disk_path: str) -> list[dict]:
    name = disk_path.removeprefix("/dev/")
    out = subprocess.run(
        ["lsblk", "-J", "-b", "-o", "NAME,SIZE,FSTYPE,TYPE,LABEL,FSUSE%", f"/dev/{name}"],
        capture_output=True, text=True, check=True,
    ).stdout
    data = json.loads(out)
    parts = []
    for d in data.get("blockdevices", []):
        for child in d.get("children", []):
            if child.get("type") == "part":
                nbytes = int(child.get("size") or 0)
                parts.append({
                    "path": f"/dev/{child['name']}",
                    "size": human_size(nbytes) if nbytes else "?",
                    "bytes": nbytes,
                    "fstype": child.get("fstype") or "?",
                    "label": child.get("label") or "",
                    "used": child.get("fsuse%") or "",
                })
    return parts
