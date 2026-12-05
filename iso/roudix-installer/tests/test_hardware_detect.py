import tempfile
import unittest
from pathlib import Path

from roudix_installer import hardware_detect as hd


class NvidiaGenerationTest(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(hd.nvidia_generation(0x1C82), "maxwell-volta")   # GTX 1050 Ti (Pascal)
        self.assertEqual(hd.nvidia_generation(0x1380), "maxwell-volta")   # GTX 750 Ti (Maxwell)
        self.assertEqual(hd.nvidia_generation(0x1D81), "maxwell-volta")   # Titan V (Volta)
        self.assertEqual(hd.nvidia_generation(0x2184), "turing+")         # GTX 1660 (Turing)
        self.assertEqual(hd.nvidia_generation(0x1E04), "turing+")         # RTX 2080 Ti
        self.assertEqual(hd.nvidia_generation(0x2504), "turing+")         # RTX 3060 (Ampere)
        self.assertEqual(hd.nvidia_generation(0x1287), "kepler")          # GT 730 (GK208B)
        self.assertEqual(hd.nvidia_generation(0x1180), "kepler")          # GTX 680 (GK104)
        self.assertEqual(hd.nvidia_generation(0x0FC1), "kepler")          # GT 640 (GK107)
        self.assertEqual(hd.nvidia_generation(0x1004), "kepler")          # GTX 780 (GK110)
        self.assertEqual(hd.nvidia_generation(0x1080), "fermi")           # GTX 580 (GF110)
        self.assertEqual(hd.nvidia_generation(0x1200), "fermi")           # GTX 560 Ti (GF114)
        self.assertEqual(hd.nvidia_generation(0x0DE1), "fermi")           # GT 430 (GF108)
        self.assertEqual(hd.nvidia_generation(0x1140), "fermi")           # GT 720M (GF117)
        self.assertEqual(hd.nvidia_generation(0x0A20), "tesla-or-older")  # GT 220 (GT216)
        self.assertEqual(hd.nvidia_generation(0x0611), "tesla-or-older")  # 8800 GT (G92)
        self.assertEqual(hd.nvidia_generation(0x0191), "tesla-or-older")  # 8800 GTX (G80)
        self.assertEqual(hd.nvidia_generation(0x1340), "maxwell-volta")   # 830M: first Maxwell ID


class DetectNvidiaLegacyTest(unittest.TestCase):
    def detect(self, *cards, fn="detect_nvidia_legacy"):
        """cards: (vendor, device_id) pairs, written as a fake /sys/bus/pci/devices."""
        with tempfile.TemporaryDirectory() as tmp:
            for i, (vendor, device) in enumerate(cards):
                d = Path(tmp) / f"0000:0{i}:00.0"
                d.mkdir()
                (d / "class").write_text("0x030000\n")
                (d / "vendor").write_text(vendor + "\n")
                (d / "device").write_text(device + "\n")
            old, hd._PCI_ROOT = hd._PCI_ROOT, Path(tmp)
            try:
                return getattr(hd, fn)()
            finally:
                hd._PCI_ROOT = old

    def test_pascal_needs_legacy(self):
        self.assertTrue(self.detect(("0x10de", "0x1c82")))

    def test_optimus_pascal_needs_legacy(self):
        self.assertTrue(self.detect(("0x8086", "0x3e9b"), ("0x10de", "0x1c8c")))

    def test_turing_and_newer_do_not(self):
        self.assertFalse(self.detect(("0x10de", "0x2184")))
        self.assertFalse(self.detect(("0x10de", "0x2504")))

    def test_mixed_old_and_new_keeps_the_current_driver(self):
        self.assertFalse(self.detect(("0x10de", "0x1c82"), ("0x10de", "0x2504")))

    def test_kepler_needs_legacy_470(self):
        self.assertTrue(self.detect(("0x10de", "0x1287")))
        self.assertEqual(self.detect(("0x10de", "0x1287"), fn="detect_nvidia_legacy_branch"), "470")

    def test_fermi_needs_legacy_390(self):
        self.assertTrue(self.detect(("0x10de", "0x1080")))
        self.assertEqual(self.detect(("0x10de", "0x1080"), fn="detect_nvidia_legacy_branch"), "390")

    def test_branch_per_generation(self):
        branch = lambda dev: self.detect(("0x10de", dev), fn="detect_nvidia_legacy_branch")  # noqa: E731
        self.assertEqual(branch("0x1c82"), "580")   # Pascal
        self.assertEqual(branch("0x2504"), "")      # Ampere: the current driver
        self.assertEqual(branch("0x0a20"), "")      # Tesla: nouveau only, no legacy branch
        self.assertEqual(self.detect(fn="detect_nvidia_legacy_branch"), "")

    def test_newest_card_decides_the_branch(self):
        self.assertEqual(
            self.detect(("0x10de", "0x1080"), ("0x10de", "0x1c82"), fn="detect_nvidia_legacy_branch"), "580")

    def test_tesla_has_no_legacy_driver(self):
        self.assertFalse(self.detect(("0x10de", "0x0a20")))

    def test_no_nvidia(self):
        self.assertFalse(self.detect(("0x1002", "0x73bf")))
        self.assertFalse(self.detect())


class AmdGenerationTest(unittest.TestCase):
    def test_classes(self):
        self.assertEqual(hd.amd_generation(0x744C), "modern")   # RX 7900 XT (RDNA3)
        self.assertEqual(hd.amd_generation(0x7550), "modern")   # RX 9070 XT (RDNA4)
        self.assertEqual(hd.amd_generation(0x67DF), "modern")   # RX 580 (Polaris)
        self.assertEqual(hd.amd_generation(0x687F), "modern")   # Vega 64
        self.assertEqual(hd.amd_generation(0x15BF), "igpu")     # Radeon 780M (Phoenix)
        self.assertEqual(hd.amd_generation(0x1681), "igpu")     # Radeon 680M (Rembrandt)
        self.assertEqual(hd.amd_generation(0x15D8), "igpu")     # Vega 8 (Picasso)
        self.assertEqual(hd.amd_generation(0x9874), "igpu")     # Carrizo
        self.assertEqual(hd.amd_generation(0x679A), "legacy")   # HD 7970 (Tahiti, GCN 1)
        self.assertEqual(hd.amd_generation(0x6658), "legacy")   # R7 260 (Bonaire, GCN 2)
        self.assertEqual(hd.amd_generation(0x67B1), "legacy")   # R9 290 (Hawaii)
        self.assertEqual(hd.amd_generation(0x1313), "legacy")   # Kaveri (A10-7800)
        self.assertEqual(hd.amd_generation(0x6739), "tera")     # HD 6850 (TeraScale 2)
        self.assertEqual(hd.amd_generation(0x9901), "tera")     # Trinity (A10-5800K)
        self.assertEqual(hd.amd_generation(0x1A00), "unknown")


class DetectGpuTest(unittest.TestCase):
    def detect(self, *cards):
        with tempfile.TemporaryDirectory() as tmp:
            for i, (vendor, device) in enumerate(cards):
                d = Path(tmp) / f"0000:0{i}:00.0"
                d.mkdir()
                (d / "class").write_text("0x030000\n")
                (d / "vendor").write_text(vendor + "\n")
                (d / "device").write_text(device + "\n")
            old, hd._PCI_ROOT = hd._PCI_ROOT, Path(tmp)
            try:
                return hd.detect_gpu()
            finally:
                hd._PCI_ROOT = old

    def test_amd_flavours(self):
        self.assertEqual(self.detect(("0x1002", "0x744c")), ("amd", False))
        self.assertEqual(self.detect(("0x1002", "0x15bf")), ("amd-igpu", False))
        self.assertEqual(self.detect(("0x1002", "0x679a")), ("amd-legacy", False))

    def test_apu_next_to_a_discrete_card_is_plain_amd(self):
        self.assertEqual(self.detect(("0x1002", "0x73bf"), ("0x1002", "0x164e")), ("amd", False))

    def test_terascale_has_its_own_profile(self):
        self.assertEqual(self.detect(("0x1002", "0x6739")), ("amd-terascale", False))   # HD 6850
        self.assertEqual(self.detect(("0x1002", "0x9901")), ("amd-terascale", False))   # Trinity APU

    def test_terascale_next_to_a_better_amd_gpu_does_not_win(self):
        self.assertEqual(self.detect(("0x1002", "0x6739"), ("0x1002", "0x73bf")), ("amd", False))
        self.assertEqual(self.detect(("0x1002", "0x6739"), ("0x1002", "0x679a")), ("amd-legacy", False))

    def test_unknown_ids_stay_amd(self):
        self.assertEqual(self.detect(("0x1002", "0x1a00")), ("amd", False))

    def test_nvidia_profiles(self):
        self.assertEqual(self.detect(("0x10de", "0x2504")), ("nvidia", False))   # Ampere
        self.assertEqual(self.detect(("0x10de", "0x1c82")), ("nvidia", False))   # Pascal: legacy_580
        self.assertEqual(self.detect(("0x10de", "0x1287")), ("nvidia", False))   # Kepler: legacy_470
        self.assertEqual(self.detect(("0x10de", "0x1080")), ("nouveau", False))  # Fermi
        self.assertEqual(self.detect(("0x10de", "0x0a20")), ("nouveau", False))  # Tesla

    def test_optimus_with_an_old_nvidia_keeps_the_laptop_flag(self):
        self.assertEqual(self.detect(("0x8086", "0x0116"), ("0x10de", "0x1140")), ("nouveau", True))

    def test_optimus_keeps_nvidia(self):
        self.assertEqual(self.detect(("0x1002", "0x15bf"), ("0x10de", "0x2786")), ("nvidia", True))


if __name__ == "__main__":
    unittest.main()
