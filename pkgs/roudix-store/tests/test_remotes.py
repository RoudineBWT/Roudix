import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from roudix_store import localnix, remotes
from roudix_store.appstream_catalog import AppStreamCatalog
from roudix_store.models import AppEntry
import platform


class RemotesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        arch = platform.machine()
        for name in ("flathub", "kde-nightly", "mine"):
            (root / "sys" / name / arch / "active").mkdir(parents=True)
        decl = root / "decl.json"
        decl.write_text(json.dumps({"remotes": {"kde-nightly": {"url": "https://x/k.flatpakrepo", "label": "KDE Nightly"},
                                                "bad name": {"url": "u"}}}))
        env = mock.patch.dict(os.environ, {"ROUDIX_STORE_FLATPAK_REMOTES": str(decl)})
        env.start()
        self.addCleanup(env.stop)
        roots = mock.patch.object(remotes, "appstream_roots", lambda: [root / "sys", root / "none"])
        roots.start()
        self.addCleanup(roots.stop)

    def test_names_order_and_filter(self):
        self.assertEqual(remotes.names(), ["flathub", "flathub-beta", "kde-nightly", "mine"])

    def test_register_adds_scopes(self):
        remotes.register()
        self.assertEqual(localnix.FLATPAK_SCOPES[("mine", False)], "flatpak-x-user:mine")
        self.assertEqual(localnix.FLATPAK_SCOPE_INFO["flatpak-x:kde-nightly"], ("kde-nightly", "system"))
        self.assertEqual(localnix.FLATPAK_REMOTE_LABELS["kde-nightly"], "KDE Nightly")
        self.assertNotIn("flatpak-x:mine", localnix.SCOPES)  # never written to local.nix

    def test_merge_orders_remotes(self):
        remotes.register()
        mk = lambda: AppEntry(appstream_id="org.a", name="A", summary="", description="", source="flatpak")
        apps = AppStreamCatalog._merge(
            ["s1", "s2"], {"s1": "mine", "s2": "flathub"}, {"s1": [mk()], "s2": [mk()]})
        self.assertEqual(apps[0].repo_ids, ["flathub", "mine"])


if __name__ == "__main__":
    unittest.main()
