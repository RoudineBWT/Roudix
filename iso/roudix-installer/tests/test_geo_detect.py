"""Location guess -> language / timezone / keyboard defaults. No network, no machine state."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from roudix_installer import choices, geo_detect as g, i18n  # noqa: E402
from roudix_installer.geo_detect import GeoGuess  # noqa: E402
from roudix_installer.state import InstallState  # noqa: E402


def offered(fn):
    return {v for v, _ in fn()}


class Table(unittest.TestCase):
    def test_every_row_only_uses_values_the_wizard_offers(self):
        rows = list(g.PLACES.items()) + [(r[0] + "*", r[2]) for r in g.REGIONS]
        for key, p in rows:
            self.assertIn(p.tz, offered(choices._timezones), key)
            self.assertIn(p.locale, offered(choices._locales), key)
            if p.keymap:
                self.assertIn(p.keymap, offered(choices._keymaps), key)
            if p.xkb:
                self.assertIn(p.xkb, offered(choices._gfx_keyboard_layouts), key)

    def test_ui_language_falls_back_to_a_translation_or_english(self):
        self.assertEqual(g.ui_language("fr"), "fr")
        self.assertEqual(g.ui_language("pt"), "pt_BR")
        self.assertEqual(g.ui_language("zh"), "zh_CN")
        self.assertEqual(g.ui_language("cs"), "en")


class Proposal(unittest.TestCase):
    def test_wallonia(self):
        p = g.proposal(GeoGuess("BE", "wallonia", "Europe/Brussels", "ip"), "fr", "")
        self.assertEqual(p, {"timezone": "Europe/Brussels", "locale": "fr_BE.UTF-8",
                             "keymap": "be-latin1", "gfx": "be:"})

    def test_flanders_is_dutch(self):
        p = g.proposal(GeoGuess("BE", "Flanders"), "en", "")
        self.assertEqual(p["locale"], "nl_BE.UTF-8")

    def test_french_speaking_swiss_canton_and_quebec(self):
        self.assertEqual(g.proposal(GeoGuess("CH", "Vaud"), "fr", "")["keymap"], "fr_CH")
        self.assertEqual(g.proposal(GeoGuess("CA", "Quebec"), "fr", "")["locale"], "fr_CA.UTF-8")
        self.assertEqual(g.proposal(GeoGuess("CA", "Ontario"), "en", "")["locale"], "en_CA.UTF-8")

    def test_picking_another_installer_language_wins_for_the_locale(self):
        p = g.proposal(GeoGuess("BE"), "en", "fr_BE.UTF-8")
        self.assertEqual(p["locale"], "en_US.UTF-8")
        self.assertEqual(p["keymap"], "be-latin1")        # the keyboard is the country's, not the language's

    def test_english_forced_by_a_missing_translation_keeps_the_country_locale(self):
        self.assertEqual(g.proposal(GeoGuess("CZ"), "en", "")["locale"], "cs_CZ.UTF-8")
        self.assertEqual(g.proposal(GeoGuess("JP"), "en", "")["locale"], "ja_JP.UTF-8")

    def test_service_timezone_must_be_offered_else_the_country_one(self):
        self.assertEqual(g.proposal(GeoGuess("US", "", "America/Chicago"), "en", "")["timezone"], "America/Chicago")
        self.assertEqual(g.proposal(GeoGuess("US", "", "America/Boise"), "en", "")["timezone"], "America/New_York")
        self.assertNotIn("timezone", g.proposal(GeoGuess("XX", "", "Mars/Olympus"), "en", ""))

    def test_live_keyboard_beats_the_country(self):
        p = g.proposal(GeoGuess("BE"), "fr", "", live_keymap="de-latin1")
        self.assertEqual((p["keymap"], p["gfx"]), ("de-latin1", "de:"))

    def test_unknown_live_keymap_is_ignored(self):
        p = g.proposal(GeoGuess("BE"), "fr", "", live_keymap="klingon")
        self.assertEqual(p["keymap"], "be-latin1")

    def test_offline_follows_the_installer_language_only(self):
        self.assertEqual(g.proposal(None, "en", "fr_BE.UTF-8"), {"locale": "en_US.UTF-8"})
        self.assertEqual(g.proposal(None, "fr", "fr_BE.UTF-8"), {})   # already French: untouched

    def test_unknown_country_gives_only_the_timezone_when_offered(self):
        self.assertEqual(g.proposal(GeoGuess("PE", "", "America/Lima"), "es", "es_ES.UTF-8"),
                         {"timezone": "America/Lima"})


class Reading(unittest.TestCase):
    def test_vconsole(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d, "vconsole.conf")
            f.write_text('FONT=Lat2-Terminus16\nKEYMAP=be-latin1\n')
            self.assertEqual(g.live_keymap(str(f)), "be-latin1")
            f.write_text("KEYMAP=us\n")
            self.assertEqual(g.live_keymap(str(f)), "")
            self.assertEqual(g.live_keymap(str(Path(d, "missing"))), "")

    def test_geoip_answers_of_the_known_shapes(self):
        a = g._parse_geoip(json.dumps({"country_code": "be", "time_zone": "Europe/Brussels", "region": "Wallonia"}).encode())
        self.assertEqual((a.country, a.timezone, a.region), ("BE", "Europe/Brussels", "wallonia"))
        b = g._parse_geoip(json.dumps({"countryCode": "FR", "timezone": "Europe/Paris"}).encode())
        self.assertEqual(b.country, "FR")

    def test_garbage_is_no_guess(self):
        for bad in (b"", b"<html>", b"[]", b'{"country_code": "BELGIUM"}', b'{"foo": 1}'):
            self.assertIsNone(g._parse_geoip(bad), bad)

    def test_hostile_timezone_is_dropped(self):
        a = g._parse_geoip(b'{"country_code":"BE","time_zone":"x\\"; rm -rf /"}')
        self.assertEqual(a.timezone, "")

    def test_opt_out_and_clear_text_never_connect(self):
        with mock.patch("urllib.request.urlopen") as opened:
            with mock.patch.dict(os.environ, {"ROUDIX_NO_GEOIP": "1"}):
                self.assertIsNone(g.fetch_geoip())
            with mock.patch.dict(os.environ, {"ROUDIX_GEOIP_URL": "http://insecure.example/"}, clear=False):
                os.environ.pop("ROUDIX_NO_GEOIP", None)
                self.assertIsNone(g.fetch_geoip())
            opened.assert_not_called()

    def test_a_stuck_lookup_is_given_up(self):
        import time
        started = time.monotonic()
        self.assertIsNone(g.detect(timeout=0.2, fetch=lambda: time.sleep(5)))
        self.assertLess(time.monotonic() - started, 2)


class Apply(unittest.TestCase):
    def test_fills_the_state(self):
        s = InstallState()
        s.geo = GeoGuess("DE", "", "Europe/Berlin", "ip")
        applied = g.apply_to_state(s, ui_lang="en", live="")
        self.assertEqual((s.timezone, s.locale, s.keymap, s.keyboard_layout, s.keyboard_variant),
                         ("Europe/Berlin", "de_DE.UTF-8", "de-latin1", "de", ""))
        self.assertIn("keyboard_layout", applied)

    def test_a_profile_value_wins(self):
        s = InstallState()
        s.geo = GeoGuess("DE", "", "Europe/Berlin", "ip")
        g.apply_to_state(s, seeded={"timezone", "keyboard_layout"}, ui_lang="de", live="")
        self.assertEqual(s.timezone, "Europe/Brussels")     # untouched default
        self.assertEqual(s.keyboard_layout, "us")
        self.assertEqual(s.keymap, "de-latin1")

    def test_no_guess_changes_nothing(self):
        s = InstallState()
        before = (s.timezone, s.locale, s.keymap, s.keyboard_layout)
        g.apply_to_state(s, ui_lang="fr", live="")
        self.assertEqual(before, (s.timezone, s.locale, s.keymap, s.keyboard_layout))

    def test_installed_system_uses_its_own_settings(self):
        s = InstallState()
        with mock.patch.object(g, "local_facts", return_value={"timezone": "Europe/Paris", "locale": "fr_FR.UTF-8"}):
            g.apply_to_state(s, existing=True, ui_lang="fr", live="")
        self.assertEqual((s.timezone, s.locale), ("Europe/Paris", "fr_FR.UTF-8"))


if __name__ == "__main__":
    unittest.main()
