#!/usr/bin/env python3
"""Regenerate the NVIDIA (pre-Maxwell) GPU PCI-ID tables used by roudix-hw-sync and the installer.

    scripts/gen-nvidia-gpu-ids.py [path/to/pci.ids]   # prints the bash and the python tables

Source: the pci.ids database (https://github.com/pciutils/pciids). Without an argument it
is fetched from the master branch. Every NVIDIA display entry carries its chip codename
(GF108, GK107...), which gives the architecture:

  fermi   GF1xx  (GeForce 400/500 and the 28 nm GF117 rebrands)  -> legacy_390 or nouveau
  kepler  GK1xx / GK2xx  (GeForce 600/700, Quadro K, Tesla K)    -> legacy_470 (or nouveau)
  (older) Tesla (G80..GT218), Curie (G7x), NV4x/NV3x, nForce IGPs -> nouveau (no table: it is
          what is left below 0x1340 once Fermi and Kepler are taken out)

Maxwell and newer are NOT in the table: they are told apart by two thresholds (Maxwell GM108
starts at 0x1340, Turing at 0x1E00), see nvidia_generation() in the installer's
hardware_detect.py and nv_classify() in roudix-hw-sync.

Audio / bridge / SoC functions of the vendor are dropped, so they cannot cut a run in two.
An ID is classified when it lies inside a run of same-class listed IDs, so IDs the database
does not list individually (new SKUs of a known chip) still resolve.
"""
import re
import sys
import urllib.request

URL = "https://raw.githubusercontent.com/pciutils/pciids/master/pci.ids"
NOT_A_GPU = re.compile(
    r"Audio|HDMI|USB|Serial|SMBus|Memory|PCI Bridge|PCI Express|Ethernet|IDE|SATA|ISA|LPC|"
    r"nForce|Host Bridge|RAID|OHCI|EHCI|Co-processor|Tegra|Orin|NPU|Root (?:Complex|Port)|Endpoint",
    re.I)
IS_A_GPU = re.compile(r"VGA|3D|GeForce|Quadro|Tesla|NVS|TITAN", re.I)
FIRST_MAXWELL = 0x1340


def load(path):
    if path:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().split("\n")
    with urllib.request.urlopen(URL, timeout=60) as r:
        return r.read().decode("utf-8", "replace").split("\n")


def classify(lines):
    inside, ids = False, {}
    for ln in lines:
        if re.match(r"^10de  ", ln):
            inside = True
            continue
        if inside and re.match(r"^[0-9a-f]{4}  ", ln):
            break
        m = re.match(r"^\t([0-9a-f]{4})  (.*)$", ln) if inside else None
        if not m:
            continue
        dev, name = int(m.group(1), 16), m.group(2)
        if dev >= FIRST_MAXWELL:
            continue
        if NOT_A_GPU.search(name) and not IS_A_GPU.search(name):
            continue
        code = name.split()[0]
        if re.match(r"GF\d", code):
            ids[dev] = "fermi"
        elif re.match(r"GK\d", code):
            ids[dev] = "kepler"
        else:
            ids[dev] = "old"      # only here to cut a Fermi/Kepler run, not written out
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
    return [r for r in out if r[2] != "old"]


if __name__ == "__main__":
    r = runs(classify(load(sys.argv[1] if len(sys.argv) > 1 else None)))
    print("# --- bash (roudix-hw-sync) ---")
    print("nv_runs=(")
    for lo, hi, c in r:
        print(f"  {lo:04x}-{hi:04x}:{c}")
    print(")")
    print("\n# --- python (installer hardware_detect.py) ---")
    print("_NVIDIA_RUNS = (")
    for lo, hi, c in r:
        print(f'    (0x{lo:04X}, 0x{hi:04X}, "{c}"),')
    print(")")
