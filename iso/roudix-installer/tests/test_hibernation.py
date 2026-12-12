"""Hibernation next to zram: sizing, hardware-configuration patch, local.nix."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
ROOT = Path(__file__).resolve().parents[3]

from roudix_installer import config_gen, hibernation, swap  # noqa: E402
from roudix_installer.state import InstallState  # noqa: E402

KIB_GIB = 1024 * 1024

SWAPS = """Filename\t\t\t\tType\t\tSize\t\tUsed\t\tPriority
/dev/zram0                              partition\t8388604\t\t0\t\t100
/dev/nvme0n1p2                          partition\t16777212\t\t0\t\t-2
/mnt/.roudix-install-swap               file\t\t4194304\t\t0\t\t10
"""


class Sizing(unittest.TestCase):
    def test_swap_is_the_ram_rounded_up(self):
        self.assertEqual(swap.hibernation_swap_gb(int(15.4 * KIB_GIB)), 16)
        self.assertEqual(swap.hibernation_swap_gb(int(31.2 * KIB_GIB)), 32)
        self.assertEqual(swap.hibernation_swap_gb(int(7.6 * KIB_GIB)), 8)

    def test_bounds_and_unknown_ram(self):
        self.assertEqual(swap.hibernation_swap_gb(1 * KIB_GIB), swap.HIBERNATION_MIN_GIB)
        self.assertEqual(swap.hibernation_swap_gb(512 * KIB_GIB), swap.HIBERNATION_MAX_GIB)
        self.assertEqual(swap.hibernation_swap_gb(0), 8)

    def test_fits(self):
        self.assertTrue(swap.swap_fits_hibernation(16 * KIB_GIB, int(15.4 * KIB_GIB)))
        self.assertFalse(swap.swap_fits_hibernation(8 * KIB_GIB, int(15.4 * KIB_GIB)))
        self.assertTrue(swap.swap_fits_hibernation(1, 0))   # unknown RAM: no false alarm


class ProcSwaps(unittest.TestCase):
    def test_zram_and_swap_files_are_not_candidates(self):
        parts = hibernation.disk_swap_partitions(SWAPS)
        self.assertEqual([p["path"] for p in parts], ["/dev/nvme0n1p2"])

    def test_priorities_show_zram_comes_first(self):
        rows = {r["path"]: r["priority"] for r in hibernation.parse_proc_swaps(SWAPS)}
        self.assertGreater(rows["/dev/zram0"], rows["/dev/nvme0n1p2"])

    def test_nothing_but_zram(self):
        self.assertEqual(hibernation.disk_swap_partitions(SWAPS.splitlines()[0] + "\n" + SWAPS.splitlines()[1]), [])


class HardwareConfig(unittest.TestCase):
    DEV = "/dev/disk/by-uuid/1234-abcd"

    def test_empty_list(self):
        out = hibernation.declare_swap("{\n  swapDevices = [ ];\n}\n", self.DEV)
        self.assertIn(f'{{ device = "{self.DEV}"; }}', out)
        self.assertEqual(out.count("swapDevices"), 1)

    def test_generated_multiline_list(self):
        hw = '{\n  swapDevices =\n    [ { device = "/dev/disk/by-uuid/other"; }\n    ];\n}\n'
        out = hibernation.declare_swap(hw, self.DEV)
        self.assertIn(self.DEV, out)
        self.assertIn("/dev/disk/by-uuid/other", out)
        self.assertEqual(out.count("swapDevices"), 1)

    def test_no_swapdevices_line(self):
        out = hibernation.declare_swap("{\n  boot.x = 1;\n}\n", self.DEV)
        self.assertEqual(out.count("swapDevices"), 1)
        self.assertTrue(out.rstrip().endswith("}"))

    def test_already_declared_is_left_alone(self):
        hw = f'{{\n  swapDevices = [ {{ device = "{self.DEV}"; }} ];\n}}\n'
        self.assertEqual(hibernation.declare_swap(hw, self.DEV), hw)

    def test_only_plain_dev_paths_reach_nix(self):
        self.assertTrue(hibernation.safe_device("/dev/disk/by-uuid/1234-abcd"))
        self.assertFalse(hibernation.safe_device('/dev/x"; evil = "'))
        self.assertFalse(hibernation.safe_device("/dev/x${y}"))
        self.assertFalse(hibernation.safe_device(""))


class LocalNix(unittest.TestCase):
    def setUp(self):
        self.example = (ROOT / "hosts/roudix/local.nix.example").read_text()

    def patched(self, **disk) -> str:
        s = InstallState(mode="fresh")
        for k, v in disk.items():
            setattr(s.disk, k, v)
        return config_gen.patch_local_nix(s, self.example)

    def test_off_by_default_the_line_stays_commented(self):
        out = self.patched()
        self.assertRegex(out, r"(?m)^\s*#\s*roudix\.boot\.hibernation\.enable\s*=\s*false;")

    def test_simple_with_hibernation(self):
        out = self.patched(mode="simple", hibernation=True, enable_swap=True)
        self.assertRegex(out, r"(?m)^\s*roudix\.boot\.hibernation\.enable\s*=\s*true;")

    def test_manual_needs_a_swap_partition(self):
        no_swap = self.patched(mode="manual", hibernation=True, manual_partitions={"/dev/vda2": "/"})
        self.assertNotRegex(no_swap, r"(?m)^\s*roudix\.boot\.hibernation\.enable\s*=\s*true")
        with_swap = self.patched(mode="manual", hibernation=True,
                                 manual_partitions={"/dev/vda2": "/", "/dev/vda3": "swap"})
        self.assertRegex(with_swap, r"(?m)^\s*roudix\.boot\.hibernation\.enable\s*=\s*true;")

    def test_installed_nixos_never_gets_it(self):
        s = InstallState(mode="existing")
        s.disk.hibernation = True
        out = config_gen.patch_local_nix(s, self.example)
        self.assertNotRegex(out, r"(?m)^\s*roudix\.boot\.hibernation\.enable\s*=\s*true")

    def test_profile_without_the_line_gets_it_added(self):
        bare = self.example.replace(
            next(l for l in self.example.splitlines() if "roudix.boot.hibernation.enable" in l), "")
        s = InstallState(mode="fresh")
        s.disk.hibernation = True
        out = config_gen.patch_local_nix(s, bare)
        self.assertRegex(out, r"(?m)^\s*roudix\.boot\.hibernation\.enable\s*=\s*true;")

    def test_verification_sees_it(self):
        s = InstallState(mode="fresh")
        s.disk.hibernation = True
        out = config_gen.patch_local_nix(s, self.example)
        self.assertNotIn("roudix.boot.hibernation.enable", config_gen.verify_local_nix(s, self.example, out))


if __name__ == "__main__":
    unittest.main()
