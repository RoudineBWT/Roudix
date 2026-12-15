"""roudix-transfer, command line: save -> restore round trip in temp dirs (no GTK, no network, no git)."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "roudix-transfer.py"
CORE = HERE.parents[2] / "iso/roudix-installer/src/roudix_installer"


class CliTests(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.tmp = Path(self._t.name)
        # the package installs import_local.py next to the script: do the same
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        for src in (SCRIPT, CORE / "import_local.py"):
            (self.bin / src.name).write_bytes(src.read_bytes())
        self.cfg = self._tree("cfg", "# mine\n")
        self.new = self._tree("new", "# generated\n")

    def _tree(self, name, text):
        root = self.tmp / name
        (root / "hosts/roudix").mkdir(parents=True)
        (root / "modules/home").mkdir(parents=True)
        (root / "flake.nix").write_text("{}")
        (root / "hosts/roudix/local.nix").write_text(text)
        if name == "cfg":
            (root / "modules/home/niri-custom.nix").write_text("# niri\n")
        return root

    def run_cli(self, *args, cfg=None):
        env = dict(os.environ, HOME=str(self.tmp / "home"), LANGUAGE="C", LC_ALL="C", WAYLAND_DISPLAY="", DISPLAY="")
        return subprocess.run([sys.executable, str(self.bin / "roudix-transfer.py"), "--config-dir", str(cfg or self.cfg), *args],
                              capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL)

    def test_list(self):
        r = self.run_cli("list")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("hosts/roudix/local.nix", r.stdout)
        self.assertIn("modules/home/niri-custom.nix", r.stdout)

    def test_archive_round_trip_keeps_the_old_file(self):
        arc = self.tmp / "b.tar.gz"
        self.assertEqual(self.run_cli("save", str(arc)).returncode, 0)
        self.assertTrue(arc.is_file())
        r = self.run_cli("restore", str(arc), "--yes", cfg=self.new)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual((self.new / "hosts/roudix/local.nix").read_text(), "# mine\n")
        self.assertEqual((self.new / "hosts/roudix/local.nix.pre-restore.bak").read_text(), "# generated\n")
        self.assertTrue((self.new / "modules/home/niri-custom.nix").is_file())

    def test_folder_for_a_usb_stick(self):
        usb = self.tmp / "usb"
        usb.mkdir()
        self.assertEqual(self.run_cli("save", str(usb)).returncode, 0)
        self.assertTrue((usb / "roudix-transfer/hosts/roudix/local.nix").is_file())
        self.assertEqual(self.run_cli("restore", str(usb), "--yes", cfg=self.new).returncode, 0)

    def test_restore_needs_a_yes_without_a_terminal(self):
        arc = self.tmp / "b.tar.gz"
        self.run_cli("save", str(arc))
        self.assertEqual(self.run_cli("restore", str(arc), cfg=self.new).returncode, 2)
        self.assertEqual((self.new / "hosts/roudix/local.nix").read_text(), "# generated\n")

    def test_boot_local_is_a_machine_file(self):
        (self.cfg / "modules/system/boot").mkdir(parents=True)
        (self.cfg / "modules/system/boot/boot.local.nix").write_text("# partuuid\n")
        arc = self.tmp / "b.tar.gz"
        self.run_cli("save", str(arc))
        self.run_cli("restore", str(arc), "--yes", cfg=self.new)
        self.assertFalse((self.new / "modules/system/boot/boot.local.nix").exists())
        self.run_cli("restore", str(arc), "--yes", "--all", cfg=self.new)
        self.assertTrue((self.new / "modules/system/boot/boot.local.nix").exists())

    def test_bad_source_is_an_error_not_a_traceback(self):
        r = self.run_cli("restore", "nonsense", "--yes")
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
