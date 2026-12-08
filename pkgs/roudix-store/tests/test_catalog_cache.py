"""Catalog cache: runs without GTK / libappstream (parsers are stubbed).

    python3 -I -m unittest discover -s pkgs/roudix-store/tests
"""
import os, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
_TMP = tempfile.mkdtemp()
os.environ["HOME"] = _TMP
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP, "data")
os.environ.pop("ROUDIX_STORE_CATALOG", None)

from roudix_store import appstream_catalog as ac, cache  # noqa: E402
from roudix_store.models import AppEntry  # noqa: E402


def app(name, **kw):
    return AppEntry(appstream_id=name, name=name, summary="s", description="d", pkg_names=[name], **kw)


class FakeCatalog(ac.AppStreamCatalog):
    def __init__(self):
        self.nix_parses = 0
        self.flatpak_parses = 0

    def _parse_nix(self):
        self.nix_parses += 1
        return [app("vlc"), app("gimp")]

    def _parse_flatpak_shard(self, xml, remote, active):
        self.flatpak_parses += 1
        return [app(f"org.{remote}.App", source="flatpak", repo_ids=[remote])]


class CacheTests(unittest.TestCase):
    def setUp(self):
        self.flat = Path(os.environ["XDG_DATA_HOME"]) / "flatpak/appstream/flathub"
        import platform
        self.active = self.flat / platform.machine() / "active"
        self.active.mkdir(parents=True, exist_ok=True)
        self.xml = self.active / "appstream.xml.gz"
        self.xml.write_bytes(b"one")
        self.addCleanup(lambda: __import__("shutil").rmtree(cache.CACHE_ROOT, ignore_errors=True))

    def test_first_start_has_no_snapshot_then_everything_is_cached(self):
        c = FakeCatalog()
        self.assertIsNone(c.load_snapshot())
        apps, changed = c.revalidate()
        self.assertTrue(changed)
        self.assertEqual([a.name for a in apps], ["gimp", "org.flathub.App", "vlc"])
        c2 = FakeCatalog()
        snap = c2.load_snapshot()
        self.assertEqual([a.name for a in snap], [a.name for a in apps])
        self.assertEqual((c2.nix_parses, c2.flatpak_parses), (0, 0))

    def test_unchanged_sources_never_parse_again(self):
        FakeCatalog().revalidate()
        c = FakeCatalog()
        _, changed = c.revalidate()
        self.assertFalse(changed)
        self.assertEqual((c.nix_parses, c.flatpak_parses), (0, 0))

    def test_touched_but_identical_file_is_not_a_change(self):
        FakeCatalog().revalidate()
        os.utime(self.xml, (1, 1))
        c = FakeCatalog()
        _, changed = c.revalidate()
        self.assertFalse(changed)
        self.assertEqual(c.flatpak_parses, 0)

    def test_new_flathub_only_rebuilds_flathub(self):
        FakeCatalog().revalidate()
        self.xml.write_bytes(b"two!")
        c = FakeCatalog()
        _, changed = c.revalidate()
        self.assertTrue(changed)
        self.assertEqual((c.nix_parses, c.flatpak_parses), (0, 1))

    def test_locale_formats_do_not_matter_but_language_does(self):
        old = {k: os.environ.get(k) for k in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE")}
        try:
            os.environ.update(LC_ALL="", LC_MESSAGES="", LANG="fr_BE.UTF-8", LANGUAGE="")
            FakeCatalog().revalidate()
            os.environ.update(LANGUAGE="fr:en", LANG="fr_BE.utf8")
            c = FakeCatalog(); c.revalidate()
            self.assertEqual((c.nix_parses, c.flatpak_parses), (0, 0))
            os.environ.update(LANG="en_US.UTF-8")
            c = FakeCatalog(); c.revalidate()
            self.assertEqual(c.nix_parses, 1)
        finally:
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def test_removed_remote_is_dropped_and_broken_shard_rebuilt(self):
        FakeCatalog().revalidate()
        cache.shard_file("nix").write_text("not json")
        self.assertIsNone(FakeCatalog().load_snapshot())
        c = FakeCatalog(); c.revalidate()
        self.assertEqual(c.nix_parses, 1)
        self.xml.unlink()
        c = FakeCatalog(); apps, changed = c.revalidate()
        self.assertTrue(changed)
        self.assertEqual([a.name for a in apps], ["gimp", "vlc"])
        self.assertFalse(cache.shard_file("flatpak-user-flathub").exists())


if __name__ == "__main__":
    unittest.main()
