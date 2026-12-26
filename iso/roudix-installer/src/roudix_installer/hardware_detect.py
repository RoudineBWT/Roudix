"""
Best-effort hardware auto-detection for the installer (GTK and TUI).

sysfs/procfs detection (PCI vendor IDs, /proc/cpuinfo…). Runs once when the
options are built and only picks a sensible default — it never locks
anything in, the user can always override it afterwards.
"""
import re
import subprocess
from pathlib import Path

from roudix_installer.sysutil import run_maybe_root


def is_bios_boot() -> bool:
    """True when the running system was booted in legacy BIOS mode.

    The kernel only exposes /sys/firmware/efi when it was started by UEFI
    firmware, so its absence is the standard test (same one the
    rename-uefi-entry service uses). The live ISO's boot mode is the one the
    installed system will have, since the same firmware boots both.
    """
    return not Path("/sys/firmware/efi").exists()


_PCI_VENDOR_IDS = {
    "0x1002": "amd",
    "0x10de": "nvidia",
    "0x8086": "intel",
}


def _pci_display_vendors() -> set:
    """
    Scan /sys/bus/pci/devices/*/{vendor,class} for display controllers
    (PCI class 0x03xxxx) and return the set of vendors found among
    {"amd", "nvidia", "intel"}.
    """
    vendors = set()
    pci_root = _PCI_ROOT
    if not pci_root.is_dir():
        return vendors

    for device in pci_root.iterdir():
        try:
            pci_class = (device / "class").read_text().strip()
            pci_vendor = (device / "vendor").read_text().strip()
        except OSError:
            continue
        if not pci_class.startswith("0x03"):
            continue
        vendor = _PCI_VENDOR_IDS.get(pci_vendor)
        if vendor:
            vendors.add(vendor)

    return vendors


def detect_gpu():
    """
    Returns (gpu, nvidia_laptop):
      gpu           -> "amd" | "amd-igpu" | "amd-legacy" | "amd-terascale" |
                       "nvidia" | "nouveau" | "intel" | None (nothing detected)
      nvidia_laptop -> True if an NVIDIA dGPU was found alongside an
                       Intel/AMD iGPU (Optimus/PowerXpress laptop)

    The AMD flavour comes from the card's PCI device ID (detect_amd_flavour):
    GCN 1.x/2.x -> "amd-legacy", APU -> "amd-igpu", TeraScale and older ->
    "amd-terascale", discrete RDNA / GCN 3+ -> "amd". An AMD ID the table does
    not know (a recent chip) gives plain "amd".

    An NVIDIA card is "nvidia" (proprietary driver, with a legacy branch for
    Maxwell..Kepler: detect_nvidia_legacy_branch) except Fermi and older, which
    no proprietary driver serves on a recent kernel: those get "nouveau".
    """
    vendors = _pci_display_vendors()

    if "nvidia" in vendors:
        nvidia_laptop = "intel" in vendors or "amd" in vendors
        if detect_nvidia_generation() in _NVIDIA_OPEN_SOURCE_ONLY:
            return "nouveau", nvidia_laptop
        return "nvidia", nvidia_laptop
    if "amd" in vendors:
        return detect_amd_flavour(), False
    if "intel" in vendors:
        return "intel", False
    return None, False


_PCI_ROOT = Path("/sys/bus/pci/devices")   # (module-level so tests can point elsewhere)
_NVIDIA_TURING_FIRST_ID = 0x1E00    # TU102 starts at 0x1E02: RTX 20xx, GTX 16xx and everything newer
_NVIDIA_MAXWELL_FIRST_ID = 0x1340   # GM108 starts here; below it is Kepler or older

# Below 0x1340 the generation comes from a table of runs (first_id, last_id, class): an ID
# inside a run takes its class, so new SKUs of a known chip resolve too. Whatever is below
# 0x1340 and in no run (Tesla architecture, GeForce 8/9/GT 1xx-3xx, Curie and older) is
# "tesla-or-older". Generated from pci.ids by scripts/gen-nvidia-gpu-ids.py; the same table
# is in roudix-hw-sync (pkgs/roudix-hardware/roudix-hw-sync): keep them in sync.
_NVIDIA_RUNS = (
    (0x06C0, 0x06DF, "fermi"),
    (0x0DC0, 0x0F06, "fermi"),
    (0x0FA0, 0x0FA5, "kepler"),
    (0x0FC0, 0x103F, "kepler"),
    (0x1040, 0x109B, "fermi"),
    (0x1140, 0x1140, "fermi"),
    (0x1180, 0x11FF, "kepler"),
    (0x1200, 0x1251, "fermi"),
    (0x1280, 0x130B, "kepler"),
)

# Newest first: with several NVIDIA cards the newest one decides (one driver cannot drive an
# old and a recent card together).
_NVIDIA_NEWEST_FIRST = ("turing+", "maxwell-volta", "kepler", "fermi", "tesla-or-older")
# hardware.nvidiaLegacyBranch of the generations that need a legacy proprietary driver.
_NVIDIA_LEGACY_BRANCH = {"maxwell-volta": "580", "kepler": "470", "fermi": "390"}
# Generations with no proprietary driver worth using on a recent kernel: nouveau.
_NVIDIA_OPEN_SOURCE_ONLY = ("fermi", "tesla-or-older")


def nvidia_generation(device_id: int) -> str:
    """NVIDIA generation class from a PCI device ID:
      "turing+"         Turing and newer — the current driver, open kernel modules
      "maxwell-volta"   Maxwell / Pascal / Volta (GTX 750 Ti, 9xx, 10xx, Titan V) —
                        dropped from the 590 driver branch, they need legacy_580
      "kepler"          GeForce GT/GTX 6xx / 7xx, Quadro K — legacy_470
      "fermi"           GeForce GT/GTX 4xx / 5xx — legacy_390 (X11 only, broken on kernel
                        >= 7.2) or, by default, nouveau
      "tesla-or-older"  GeForce 8/9, GT 1xx-3xx and older — nouveau
    Same table and thresholds as roudix-hw-sync (pkgs/roudix-hardware/roudix-hw-sync): keep them in sync."""
    if device_id >= _NVIDIA_TURING_FIRST_ID:
        return "turing+"
    if device_id >= _NVIDIA_MAXWELL_FIRST_ID:
        return "maxwell-volta"
    for first, last, cls in _NVIDIA_RUNS:
        if first <= device_id <= last:
            return cls
    return "tesla-or-older"


def _nvidia_generations() -> list:
    """Generation of every NVIDIA display card found (PCI class 0x03xxxx, vendor 0x10de)."""
    gens = []
    if _PCI_ROOT.is_dir():
        for device in _PCI_ROOT.iterdir():
            try:
                if not (device / "class").read_text().strip().startswith("0x03"):
                    continue
                if (device / "vendor").read_text().strip().lower() != "0x10de":
                    continue
                gens.append(nvidia_generation(int((device / "device").read_text().strip(), 16)))
            except (OSError, ValueError):
                continue
    return gens


def detect_nvidia_generation():
    """Generation of the newest NVIDIA display card found (see nvidia_generation), or None
    when there is no NVIDIA card."""
    gens = _nvidia_generations()
    for gen in _NVIDIA_NEWEST_FIRST:
        if gen in gens:
            return gen
    return None


def detect_nvidia_legacy_branch() -> str:
    """hardware.nvidiaLegacyBranch for the NVIDIA card found: "580" (Maxwell / Pascal / Volta),
    "470" (Kepler) or "390" (Fermi); "" when the current driver fits (Turing and newer) or when
    only nouveau can drive the card (Tesla and older), or when there is no NVIDIA card."""
    return _NVIDIA_LEGACY_BRANCH.get(detect_nvidia_generation() or "", "")


def detect_nvidia_legacy() -> bool:
    """True when the NVIDIA card found needs hardware.nvidiaLegacy on the proprietary driver
    (Maxwell / Pascal / Volta, Kepler, Fermi). With several NVIDIA cards the newest one decides."""
    return bool(detect_nvidia_legacy_branch())


# AMD generation from the PCI device ID. A run is (first_id, last_id, class): an ID inside
# a run takes its class, so new SKUs of a known chip resolve too. Classes:
#   "modern"  discrete RDNA / GCN 3+        -> hardware.myGpu = "amd"
#   "igpu"    APU, Carrizo and newer        -> "amd-igpu"
#   "legacy"  GCN 1.x/2.x (SI/CIK)          -> "amd-legacy"
#   "tera"    TeraScale and older (radeon only, no amdgpu, no Vulkan) -> "amd-terascale"
# Generated from the kernel's amdgpu / radeon ID lists by scripts/gen-amd-gpu-ids.py; the
# same table is in roudix-hw-sync (pkgs/roudix-hardware/roudix-hw-sync): keep them in sync.
_AMD_RUNS = (
    (0x1114, 0x1114, "igpu"),
    (0x1304, 0x131D, "legacy"),
    (0x13DB, 0x1902, "igpu"),
    (0x3150, 0x5E4F, "tera"),
    (0x6600, 0x666F, "legacy"),
    (0x66A0, 0x66AF, "modern"),
    (0x6700, 0x677B, "tera"),
    (0x6780, 0x67BE, "legacy"),
    (0x67C0, 0x67FF, "modern"),
    (0x6800, 0x683F, "legacy"),
    (0x6840, 0x6849, "tera"),
    (0x684C, 0x684C, "legacy"),
    (0x6850, 0x6859, "tera"),
    (0x6860, 0x687F, "modern"),
    (0x6880, 0x68FE, "tera"),
    (0x6900, 0x6FDF, "modern"),
    (0x7100, 0x7297, "tera"),
    (0x7300, 0x75FF, "modern"),
    (0x7834, 0x980A, "tera"),
    (0x9830, 0x985F, "legacy"),
    (0x9870, 0x98E4, "igpu"),
    (0x9900, 0x99A4, "tera"),
)


def amd_generation(device_id: int) -> str:
    """"modern" | "igpu" | "legacy" | "tera" | "unknown" for an AMD PCI device ID."""
    for first, last, cls in _AMD_RUNS:
        if first <= device_id <= last:
            return cls
    return "unknown"


def detect_amd_flavour() -> str:
    """hardware.myGpu value for the AMD display cards found: "amd" | "amd-igpu" | "amd-legacy"
    | "amd-terascale". With several AMD cards the most capable kind decides: discrete modern >
    GCN 1.x/2.x > APU > TeraScale (an APU next to a discrete card is the usual desktop case and
    stays on "amd"). An ID the table does not know (a recent chip) gives "amd"."""
    gens = set()
    if _PCI_ROOT.is_dir():
        for device in _PCI_ROOT.iterdir():
            try:
                if not (device / "class").read_text().strip().startswith("0x03"):
                    continue
                if (device / "vendor").read_text().strip().lower() != "0x1002":
                    continue
                gens.add(amd_generation(int((device / "device").read_text().strip(), 16)))
            except (OSError, ValueError):
                continue
    if "modern" in gens:
        return "amd"
    if "legacy" in gens:
        return "amd-legacy"
    if "igpu" in gens:
        return "amd-igpu"
    if "tera" in gens:
        return "amd-terascale"
    return "amd"


def detect_cpu():
    """Returns "amd" | "intel" | None, read from /proc/cpuinfo's vendor_id."""
    try:
        text = Path("/proc/cpuinfo").read_text()
    except OSError:
        return None

    if "AuthenticAMD" in text:
        return "amd"
    if "GenuineIntel" in text:
        return "intel"
    return None


def detect_prime_bus_ids() -> dict:
    """
    PCI bus IDs for NixOS' hardware.nvidia.prime on an Optimus laptop:
    {"nvidiaBusId": "PCI:1:0:0", "intelBusId": ..., "amdgpuBusId": ...}
    (only the keys that were found). NixOS wants the IDs in DECIMAL, sysfs
    addresses are hex: 0000:c1:00.0 -> PCI:193:0:0.
    """
    keys = {"0x10de": "nvidiaBusId", "0x8086": "intelBusId", "0x1002": "amdgpuBusId"}
    found = {}
    for dev in sorted(Path("/sys/bus/pci/devices").glob("*")):
        try:
            if not (dev / "class").read_text().startswith("0x03"):
                continue
            key = keys.get((dev / "vendor").read_text().strip())
            if key is None or key in found:
                continue
            _domain, bus, rest = dev.name.split(":")
            device, function = rest.split(".")
            found[key] = f"PCI:{int(bus, 16)}:{int(device, 16)}:{int(function, 16)}"
        except (OSError, ValueError):
            continue
    return found


# ── Screens (Limine boot wallpaper format) ───────────────────────────────────
# Same algorithm as scripts/detect-boot-aspect.sh (keep them in sync): the MAIN
# screen is the connected one with the highest resolution, and the wallpaper
# format is the roudix.boot.wallpaperAspect value whose ratio is the closest.
_DRM_ROOT = Path("/sys/class/drm")                          # (module-level so tests can point elsewhere)
_FB_SIZE = Path("/sys/class/graphics/fb0/virtual_size")
_ASPECT_RATIOS = {"16x9": 16 / 9, "16x10": 16 / 10, "21x9": 21 / 9, "4x3": 4 / 3}


def _connected_screens() -> list:
    """[(width, height)] of every connected screen (first listed DRM mode =
    preferred / native), falling back to the framebuffer size."""
    screens = []
    drm = _DRM_ROOT
    if drm.is_dir():
        for card in sorted(drm.glob("card*-*")):
            try:
                if (card / "status").read_text().strip() != "connected":
                    continue
                first = (card / "modes").read_text().splitlines()[0]
            except (OSError, IndexError):
                continue
            m = re.match(r"(\d+)x(\d+)", first)
            if m:
                screens.append((int(m.group(1)), int(m.group(2))))
    if not screens:
        try:
            w, h = _FB_SIZE.read_text().strip().split(",")
            screens.append((int(w), int(h)))
        except (OSError, ValueError):
            pass
    return screens


def aspect_of(width: int, height: int) -> str:
    """The roudix.boot.wallpaperAspect value closest to width:height."""
    ratio = width / height
    return min(_ASPECT_RATIOS, key=lambda k: abs(ratio - _ASPECT_RATIOS[k]))


def detect_screen_count() -> int:
    """How many screens are connected (0 when none could be read)."""
    return len(_connected_screens())


def detect_main_screen():
    """Returns (resolution, aspect) of the main screen ("2560x1600", "16x10")
    or (None, None) when no screen could be read. Main = highest resolution
    (width*height); the first one found wins a tie."""
    screens = _connected_screens()
    if not screens:
        return None, None
    width, height = max(screens, key=lambda wh: wh[0] * wh[1])
    return f"{width}x{height}", aspect_of(width, height)


# DMI chassis types that are portable machines: Portable, Laptop, Notebook,
# Sub Notebook, Convertible, Detachable.
_LAPTOP_CHASSIS = {8, 9, 10, 14, 31, 32}


def _read(path: str) -> str:
    try:
        return Path(path).read_text().strip()
    except OSError:
        return ""


def detect_laptop() -> bool:
    """
    True when the machine looks like a laptop: DMI chassis type says so, or a
    system battery is present. Peripheral batteries (wireless mouse, gamepad)
    are ignored: the kernel marks them scope=Device. Best effort, only used to
    pre-select the "Laptop (TLP)" switch.
    """
    chassis = _read("/sys/class/dmi/id/chassis_type")
    if chassis.isdigit() and int(chassis) in _LAPTOP_CHASSIS:
        return True
    ps = Path("/sys/class/power_supply")
    if ps.is_dir():
        for dev in ps.iterdir():
            if (_read(f"{dev}/type") == "Battery"
                    and _read(f"{dev}/scope").lower() != "device"):
                return True
    return False


def detect_thinkpad() -> bool:
    """True on Lenovo ThinkPads (thinkpad_acpi charge thresholds)."""
    ident = " ".join(
        _read(f"/sys/class/dmi/id/{f}") for f in ("product_family", "product_version")
    )
    return "thinkpad" in ident.lower()


# ── Detection the old bash installer did (VM, RAM SMBus bus and part number) ──

_VM_DMI_HINTS = ("qemu", "kvm", "virtualbox", "vmware", "xen", "bochs", "parallels",
                 "virtual machine")


def detect_vm() -> str:
    """Name of the hypervisor ("kvm", "oracle", "vmware"…), "" on bare metal.

    `systemd-detect-virt --vm` first (containers are not VMs), then the DMI
    strings for a live system where it is missing."""
    try:
        proc = subprocess.run(["systemd-detect-virt", "--vm"], capture_output=True,
                              text=True, timeout=5, stdin=subprocess.DEVNULL)
        out = proc.stdout.strip()
        if out and out != "none":
            return out
    except (OSError, subprocess.SubprocessError):
        pass
    ident = " ".join(_read(f"/sys/class/dmi/id/{f}") for f in ("sys_vendor", "product_name")).lower()
    return next((hint for hint in _VM_DMI_HINTS if hint in ident), "")


def detect_smbus() -> str:
    """i2c bus of the chipset SMBus ("i2c-0"…) where the RAM RGB sits, "" if unknown.
    Needs `i2cdetect` (i2c-tools)."""
    for line in run_maybe_root(["i2cdetect", "-l"]).splitlines():
        if re.search(r"smbus|i801|piix4|nforce", line, re.I) and line.split():
            return line.split()[0]
    return ""


_NO_SKU = {"", "unknown", "notspecified", "nodimm", "undefined", "[empty]", "empty"}


def detect_ram_sku() -> str:
    """Part number of the first populated memory module ("CMH64GX5M2B5200C40"), "" if unknown.
    Needs `dmidecode` and root."""
    for line in run_maybe_root(["dmidecode", "-t", "memory"]).splitlines():
        m = re.match(r"\s*Part Number:\s*(.*)$", line)
        if not m:
            continue
        sku = re.sub(r"\s+", "", m.group(1))
        if sku.lower() not in _NO_SKU:
            return sku
    return ""
