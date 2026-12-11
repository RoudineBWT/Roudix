"""Gaming Mode options of the installer: written to local.nix only where the module supports them."""
import re
import unittest
from pathlib import Path

from roudix_installer import config_gen
from roudix_installer.state import InstallState, gaming_mode_available

EXAMPLE = (Path(__file__).resolve().parents[3] / "hosts/roudix/local.nix.example").read_text()
SESSION = "roudix.gaming.gamescopeSession.enable"
AUTOSTART = "roudix.gaming.gamescopeSession.autoStart"


def written(**kw):
    s = InstallState()
    for k, v in kw.items():
        setattr(s, k, v)
    text = config_gen.patch_local_nix(s, EXAMPLE)
    return {k: re.search(rf"^\s*#?\s*{re.escape(k)}\s*=\s*(\w+)", text, re.M).group(1) == "true"
            for k in (SESSION, AUTOSTART)}


class GamingModeTest(unittest.TestCase):
    def test_session_and_autostart(self):
        self.assertEqual(written(gaming=True, desktop="niri", gaming_gamescope_session=True,
                                 gaming_gamescope_autostart=True), {SESSION: True, AUTOSTART: True})

    def test_session_alone(self):
        self.assertEqual(written(gaming=True, desktop="kde", gaming_gamescope_session=True),
                         {SESSION: True, AUTOSTART: False})

    def test_autostart_needs_session(self):
        self.assertEqual(written(gaming=True, desktop="gnome", gaming_gamescope_autostart=True),
                         {SESSION: False, AUTOSTART: False})

    def test_unsupported_desktop(self):
        for desktop in ("cinnamon",):
            self.assertFalse(gaming_mode_available(InstallState(gaming=True, desktop=desktop)))
            self.assertEqual(written(gaming=True, desktop=desktop, gaming_gamescope_session=True,
                                     gaming_gamescope_autostart=True), {SESSION: False, AUTOSTART: False})

    def test_cosmic_supported(self):
        self.assertEqual(written(gaming=True, desktop="cosmic", gaming_gamescope_session=True,
                                 gaming_gamescope_autostart=True), {SESSION: True, AUTOSTART: True})

    def test_old_gpu_forces_cinnamon(self):
        self.assertEqual(written(gaming=True, desktop="niri", gpu="nouveau", gaming_gamescope_session=True,
                                 gaming_gamescope_autostart=True), {SESSION: False, AUTOSTART: False})

    def test_gaming_off(self):
        self.assertEqual(written(gaming=False, desktop="niri", gaming_gamescope_session=True,
                                 gaming_gamescope_autostart=True), {SESSION: False, AUTOSTART: False})


if __name__ == "__main__":
    unittest.main()
