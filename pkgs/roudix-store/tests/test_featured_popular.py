import json, os, sys, tempfile, unittest, datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["HOME"] = tempfile.mkdtemp()
os.environ.pop("ROUDIX_STORE_POPULAR", None)

from roudix_store import featured  # noqa: E402


class Resp:
    def __init__(self, payload): self.raw = json.dumps(payload).encode()
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self, n=-1): return self.raw


class PopularTests(unittest.TestCase):
    def setUp(self):
        featured.POPULAR_CACHE = os.path.join(tempfile.mkdtemp(), "popular.json")

    def test_parser_accepts_the_usual_shapes(self):
        self.assertEqual(featured._parse_popular({"hits": [{"app_id": "org.a.A"}, {"id": "org.b.B"}, "org.c.C", {"x": 1}]}),
                         ["org.a.A", "org.b.B", "org.c.C"])
        self.assertEqual(featured._parse_popular(["org.a.A", "org.a.A"]), ["org.a.A"])
        self.assertEqual(featured._parse_popular("junk"), [])

    def test_refresh_caches_for_a_day_and_survives_failures(self):
        with mock.patch("urllib.request.urlopen", return_value=Resp({"hits": [{"app_id": "org.a.A"}]})) as u:
            self.assertTrue(featured.refresh_popular())
            self.assertEqual(featured.popular_ids(), ["org.a.A"])
            self.assertFalse(featured.refresh_popular())  # due again tomorrow only
            self.assertEqual(u.call_count, 1)
        with mock.patch("urllib.request.urlopen", side_effect=OSError("offline")):
            d = json.load(open(featured.POPULAR_CACHE)); d["last_ok"] = 0
            json.dump(d, open(featured.POPULAR_CACHE, "w"))
            self.assertFalse(featured.refresh_popular())
        self.assertEqual(featured.popular_ids(), ["org.a.A"])  # last good ranking kept

    def test_paging_refused_falls_back_to_plain_url(self):
        calls = []
        def fake(req, timeout=0):
            calls.append(req.full_url)
            if "per_page" in req.full_url: raise OSError("422")
            return Resp(["org.a.A"])
        with mock.patch("urllib.request.urlopen", side_effect=fake):
            self.assertTrue(featured.refresh_popular())
        self.assertEqual(len(calls), 2)

    def test_select_order_and_opt_out(self):
        have = {"org.a.A", "org.b.B", "x", "faugus"}
        with mock.patch.object(featured, "wanted_for", return_value={"pinned": ["faugus"], "pool": ["x"]}):
            out = featured.select("flatpak", have.__contains__, limit=4, popular=["org.zzz.Z", "org.b.B", "org.a.A"],
                                  today=datetime.date(2026, 1, 1))
        self.assertEqual(out, ["faugus", "org.b.B", "org.a.A", "x"])
        os.environ["ROUDIX_STORE_POPULAR"] = "0"
        try:
            self.assertEqual(featured.popular_ids(), [])
            self.assertFalse(featured.refresh_popular())
        finally:
            del os.environ["ROUDIX_STORE_POPULAR"]


if __name__ == "__main__":
    unittest.main()
