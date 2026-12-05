#!/usr/bin/env python3
"""Regenerate the AMD GPU PCI-ID tables used by roudix-hw-sync and the installer.

    scripts/gen-amd-gpu-ids.py            # prints the bash and the python tables

Sources (fetched from the kernel tree, master):
  - drivers/gpu/drm/amd/amdgpu/amdgpu_drv.c : amdgpu's pciidlist, with the chip
    family and the AMD_IS_APU flag of every ID,
  - include/drm/drm_pciids.h                : radeon's list, used for the pre-GCN
    (TeraScale and older) families that amdgpu does not drive.
The recent chips (RDNA2/3/4, Phoenix, Strix...) use CHIP_IP_DISCOVERY and are
matched by PCI class, so the kernel has no ID for them: the APUs among them are
listed by hand in EXTRA_APU (checked against libdrm's amdgpu.ids), every other
unknown ID falls back to "unknown" (the caller keeps the current setting). The
discrete ones sit in 0x7440-0x75ff (EXTRA_MODERN).

Classes written:
  legacy  GCN 1.x/2.x (SI/CIK: Tahiti..Hainan, Bonaire/Hawaii, Kaveri/Kabini/Mullins) -> amd-legacy
  igpu    AMD APU (Carrizo and newer)                                                   -> amd-igpu
  modern  discrete GCN 3+ / RDNA                                                        -> amd
  tera    TeraScale and older (radeon only, no amdgpu, no Vulkan)                       -> unsupported

An ID is classified when it lies inside a run of same-class listed IDs, so IDs the
kernel table does not list individually (new SKUs of a known chip) still resolve.
"""
import re
import urllib.request

BASE = "https://raw.githubusercontent.com/torvalds/linux/master/"
LEGACY = {"TAHITI", "PITCAIRN", "VERDE", "OLAND", "HAINAN",
          "BONAIRE", "HAWAII", "KAVERI", "KABINI", "MULLINS"}
# Radeon families that are pre-GCN (everything radeon lists that is not SI/CIK).
RADEON_GCN = LEGACY
# APUs on CHIP_IP_DISCOVERY (no per-ID entry in the kernel): Mendocino 1506, Phoenix 15bf,
# Hawk Point 15c8, Raphael 164e, Strix Point 150e, Strix Halo 1586, Krackan 1114,
# Van Gogh 163f, Steam Deck OLED 1435, Phoenix/Hawk Point 1900-1902.
EXTRA_APU = [0x1114, 0x1435, 0x1506, 0x150E, 0x1586, 0x15BF, 0x15C8, 0x163F,
             0x164E, 0x1900, 0x1901, 0x1902]


# Discrete RDNA3/4 and Instinct accelerators on CHIP_IP_DISCOVERY: every AMD ID in
# 0x7440-0x75ff (Navi31/32/33/44/48, MI300/MI350) is a discrete card, never an APU.
EXTRA_MODERN = range(0x7440, 0x7600)


def fetch(path):
    with urllib.request.urlopen(BASE + path, timeout=60) as r:
        return r.read().decode()


def classify():
    ids = {}
    amdgpu = fetch("drivers/gpu/drm/amd/amdgpu/amdgpu_drv.c")
    amdgpu = amdgpu[amdgpu.index("pciidlist[] = {"):]
    for m in re.finditer(r"PCI_DEVICE\(0x1002, (0x[0-9A-Fa-f]+)\), \.driver_data = CHIP_(\w+)((?:\|\w+)*)", amdgpu):
        dev, fam, flags = int(m.group(1), 16), m.group(2), m.group(3)
        ids[dev] = ("legacy" if fam in LEGACY else "igpu" if "AMD_IS_APU" in flags else "modern")
    for dev in EXTRA_APU:
        ids[dev] = "igpu"
    for dev in EXTRA_MODERN:
        ids.setdefault(dev, "modern")
    radeon = fetch("include/drm/drm_pciids.h")
    for m in re.finditer(r"\{0x1002, (0x[0-9A-Fa-f]+),[^}]*CHIP_(\w+)", radeon):
        dev, fam = int(m.group(1), 16), m.group(2)
        if dev in ids:
            continue
        ids[dev] = "legacy" if fam in RADEON_GCN else "tera"
    return ids


def runs(ids):
    out, start, prev, cls = [], None, None, None
    for dev in sorted(ids):
        if ids[dev] != cls:
            if cls is not None:
                out.append((start, prev, cls))
            start, cls = dev, ids[dev]
        prev = dev
    out.append((start, prev, cls))
    return out


if __name__ == "__main__":
    r = runs(classify())
    print("# --- bash (roudix-hw-sync) ---")
    print("amd_runs=(")
    for lo, hi, c in r:
        print(f"  {lo:04x}-{hi:04x}:{c}")
    print(")")
    print("\n# --- python (installer hardware_detect.py) ---")
    print("_AMD_RUNS = (")
    for lo, hi, c in r:
        print(f'    (0x{lo:04X}, 0x{hi:04X}, "{c}"),')
    print(")")
