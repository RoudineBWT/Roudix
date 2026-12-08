"""NixBackend state snapshot round trip and change detection (no GTK, no nix/flatpak needed)."""
import os, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["HOME"] = tempfile.mkdtemp()

from roudix_store import cache, nix_backend  # noqa: E402
from roudix_store.nix_backend import NixBackend  # noqa: E402


class StateTests(unittest.TestCase):
    def fake(self):
        NixBackend._flatpak_list = staticmethod(lambda: {("org.x.App", "flathub", "system")})
        NixBackend._profile_list = staticmethod(lambda: {"nixpkgs#htop": "htop"})
        NixBackend._nix_paths = classmethod(lambda cls: {"user": {"/nix/store/aaa-vlc-3.0"}, "system": {"/nix/store/bbb-htop-3.3"}})
        NixBackend._desktop_apps = classmethod(lambda cls: {"user": {"vlc.desktop": {"Name": "VLC", "pname": "vlc", "version": "3.0"}}, "system": {}})

    def test_roundtrip_and_equality(self):
        self.fake()
        b = NixBackend(lazy=True)          # nothing cached yet: empty but usable
        self.assertEqual(b.nix_actual, {"user": set(), "system": set()})
        state = b.collect_state()
        self.assertIn("vlc", state["nix_actual"]["user"])
        NixBackend.save_state_snapshot(state)
        b2 = NixBackend(lazy=True)         # next start: instantly what was installed
        self.assertEqual(b2.current_state(), state)
        self.assertEqual(b2.flatpak_actual, {("org.x.App", "flathub", "system")})

    def test_changes_are_detected_and_state_can_be_handed_over(self):
        self.fake()
        b = NixBackend(lazy=True)
        state = b.collect_state()
        NixBackend._flatpak_list = staticmethod(lambda: set())
        self.assertNotEqual(b.collect_state(), state)
        c = NixBackend(lazy=True, state=state, index={"x": {}})
        self.assertEqual(c.current_state(), state)
        self.assertEqual(c._index, {"x": {}})

    def test_broken_snapshot_is_ignored(self):
        cache.STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
        cache.STATE_FILE.write_text("{oops")
        self.assertFalse(NixBackend(lazy=True).load_state_snapshot())


if __name__ == "__main__":
    unittest.main()
