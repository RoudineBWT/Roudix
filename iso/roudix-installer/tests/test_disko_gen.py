"""disko.nix generation: filesystems (ext4, btrfs, XFS) and the swap partition (plain / hibernation)."""
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from roudix_installer import disko_gen  # noqa: E402
from roudix_installer.state import DiskChoice  # noqa: E402


def disk(**kw) -> DiskChoice:
    return DiskChoice(device="/dev/vda", **kw)


class Filesystems(unittest.TestCase):
    def test_ext4_is_the_default_and_unchanged(self):
        out = disko_gen.generate(disk())
        self.assertIn('format = "ext4";', out)
        self.assertNotIn("xfs", out)
        self.assertNotIn("swap", out)

    def test_xfs_root(self):
        out = disko_gen.generate(disk(filesystem="xfs"))
        self.assertIn('format = "xfs";', out)
        self.assertIn('mountpoint = "/";', out)
        self.assertNotIn("ext4", out)
        self.assertNotIn("btrfs", out)

    def test_xfs_keeps_a_fat_boot_the_bootloader_can_read(self):
        out = disko_gen.generate(disk(filesystem="xfs"))
        self.assertIn('format = "vfat";', out)
        self.assertIn('mountpoint = "/boot";', out)

    def test_btrfs_subvolumes(self):
        out = disko_gen.generate(disk(filesystem="btrfs"))
        for sub in ('"@"', '"@home"', '"@nix"', '"@log"'):
            self.assertIn(sub, out)

    def test_bios_adds_the_boot_partition_for_xfs_too(self):
        out = disko_gen.generate(disk(filesystem="xfs", bios=True))
        self.assertIn('type = "EF02";', out)

    def test_braces_balance_everywhere(self):
        for fs in ("ext4", "btrfs", "xfs"):
            for hib in (False, True):
                out = disko_gen.generate(disk(filesystem=fs, enable_swap=hib, hibernation=hib))
                self.assertEqual(out.count("{"), out.count("}"), (fs, hib))
                self.assertEqual(out.count("["), out.count("]"), (fs, hib))


class Swap(unittest.TestCase):
    def test_plain_swap_is_randomly_encrypted(self):
        out = disko_gen.generate(disk(enable_swap=True, swap_size_gb=8))
        self.assertIn('size = "8G";', out)
        self.assertIn("randomEncryption = true;", out)

    def test_hibernation_swap_is_not_randomly_encrypted(self):
        # a random key is lost at reboot: the hibernation image could never be read back
        for fs in ("ext4", "btrfs", "xfs"):
            out = disko_gen.generate(disk(filesystem=fs, enable_swap=True, hibernation=True, swap_size_gb=16))
            self.assertIn('type = "swap";', out, fs)
            self.assertIn('size = "16G";', out, fs)
            self.assertNotIn("randomEncryption", out, fs)

    def test_hibernation_implies_a_swap_partition(self):
        out = disko_gen.generate(disk(hibernation=True, enable_swap=False, swap_size_gb=12))
        self.assertIn('size = "12G";', out)

    def test_swap_comes_before_root_so_root_takes_the_rest(self):
        out = disko_gen.generate(disk(filesystem="xfs", hibernation=True, swap_size_gb=8))
        self.assertLess(out.index("swap = {"), out.index("root = {"))
        self.assertEqual(len(re.findall(r'size = "100%";', out)), 1)


if __name__ == "__main__":
    unittest.main()
