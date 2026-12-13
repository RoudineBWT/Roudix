"""
Where is this machine? Pre-fills the language, timezone and keyboard answers.

Nothing here decides anything for the user: it only picks the *default* of three
questions (timezone, system language, keyboards) and the entry pre-selected in the
installer-language list. Every value is checked against the lists the wizard really
offers (choices.py) before it is used, so a wrong guess can never produce an answer
the wizard cannot show or Nix cannot build.

Three independent signals, from the most to the least reliable for what they say:

  1. The keyboard the live session booted with. The ISO has one boot entry per layout
     (iso-configuration.nix, `specialisation`), which ends up in /etc/vconsole.conf: a
     deliberate choice of the person at the keyboard, so it beats any guess from the
     country. "us" is also the default entry, so it says nothing and is ignored.
  2. The country, from the public IP address (a small HTTPS request, see GEOIP_URLS):
     language, locale, keyboard and timezone that people there mostly use. Belgium,
     Switzerland and Canada are split by region (Flanders / French-speaking cantons /
     Quebec). Skipped with ROUDIX_NO_GEOIP=1 or `roudix-installer --no-geoip`; any
     failure (offline, captive portal, service gone, slow DNS) just means "no guess".
  3. On an already-installed NixOS: what that system is configured with (timezone,
     locale, console keymap) — no network involved.

The installer language the person picked on the first screen also counts: a Belgian
who picks English gets an English system language, not French.

Pure functions (proposal, lookup, ...) are tested without network; the network and
file reads are the thin layer around them.
"""
import json
import os
import re
import threading
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from roudix_installer import choices, i18n

# Public IP -> country services, tried in order. The first one that answers wins. The
# response is read tolerantly (see _parse_geoip): country_code / countryCode / country,
# time_zone / timezone, region / region_name. ROUDIX_GEOIP_URL replaces the whole list.
GEOIP_URLS = (
    "https://geoip.kde.org/v1/calamares",
    "https://ipapi.co/json/",
)
GEOIP_TIMEOUT = 3.0    # seconds, per request
DETECT_TIMEOUT = 4.0   # seconds, whole detection (DNS lookups are not covered by the socket timeout)


@dataclass(frozen=True)
class GeoGuess:
    country: str = ""     # ISO 3166-1 alpha-2, upper case ("" = unknown)
    region: str = ""      # as reported (free text, lower-cased), only used for BE / CH / CA
    timezone: str = ""    # IANA name as reported ("" = unknown)
    source: str = ""      # "ip" | "local"


@dataclass(frozen=True)
class Place:
    lang: str      # language people there speak (code of the *language*, not necessarily an installer language)
    locale: str    # i18n.defaultLocale
    keymap: str    # console.keyMap ("" = leave alone)
    xkb: str       # roudix.keyboardLayout:roudix.keyboardVariant ("" = leave alone)
    tz: str        # timezone when the service gives none / one the wizard does not list


# lang, locale, console keymap, xkb "layout:variant", default timezone.
# Only combinations that exist in choices.py: tests/test_geo_detect.py checks every row.
PLACES = {
    "BE": Place("fr", "fr_BE.UTF-8", "be-latin1", "be:", "Europe/Brussels"),
    "FR": Place("fr", "fr_FR.UTF-8", "fr", "fr:", "Europe/Paris"),
    "CH": Place("de", "de_CH.UTF-8", "ch", "ch:de", "Europe/Zurich"),
    "DE": Place("de", "de_DE.UTF-8", "de-latin1", "de:", "Europe/Berlin"),
    "AT": Place("de", "de_AT.UTF-8", "at", "at:", "Europe/Vienna"),
    "NL": Place("nl", "nl_NL.UTF-8", "nl", "nl:", "Europe/Amsterdam"),
    "GB": Place("en", "en_GB.UTF-8", "uk", "gb:", "Europe/London"),
    "IE": Place("en", "en_IE.UTF-8", "", "", "Europe/Dublin"),
    "ES": Place("es", "es_ES.UTF-8", "es", "es:", "Europe/Madrid"),
    "PT": Place("pt", "pt_PT.UTF-8", "pt-latin1", "pt:", "Europe/Lisbon"),
    "IT": Place("it", "it_IT.UTF-8", "it", "it:", "Europe/Rome"),
    "PL": Place("pl", "pl_PL.UTF-8", "pl2", "pl:", "Europe/Warsaw"),
    "CZ": Place("cs", "cs_CZ.UTF-8", "cz-lat2", "cz:", "Europe/Prague"),
    "SK": Place("sk", "sk_SK.UTF-8", "sk-qwerty", "sk:", "Europe/Bratislava"),
    "HU": Place("hu", "hu_HU.UTF-8", "hu", "hu:", "Europe/Budapest"),
    "RO": Place("ro", "ro_RO.UTF-8", "ro", "ro:", "Europe/Bucharest"),
    "GR": Place("el", "el_GR.UTF-8", "gr", "gr:", "Europe/Athens"),
    "SE": Place("sv", "sv_SE.UTF-8", "sv-latin1", "se:", "Europe/Stockholm"),
    "NO": Place("nb", "nb_NO.UTF-8", "no-latin1", "no:", "Europe/Oslo"),
    "DK": Place("da", "da_DK.UTF-8", "dk-latin1", "dk:", "Europe/Copenhagen"),
    "FI": Place("fi", "fi_FI.UTF-8", "fi-latin1", "fi:", "Europe/Helsinki"),
    "TR": Place("tr", "tr_TR.UTF-8", "trq", "tr:", "Europe/Istanbul"),
    "RU": Place("ru", "ru_RU.UTF-8", "ru", "ru:", "Europe/Moscow"),
    "UA": Place("uk", "uk_UA.UTF-8", "ua", "ua:", "Europe/Kiev"),
    "US": Place("en", "en_US.UTF-8", "us", "us:", "America/New_York"),
    "CA": Place("en", "en_CA.UTF-8", "us", "us:", "America/Toronto"),
    "MX": Place("es", "es_MX.UTF-8", "la-latin1", "latam:", "America/Mexico_City"),
    "AR": Place("es", "es_AR.UTF-8", "la-latin1", "latam:", "America/Buenos_Aires"),
    "CO": Place("es", "es_CO.UTF-8", "la-latin1", "latam:", "America/Bogota"),
    "CL": Place("es", "es_CL.UTF-8", "la-latin1", "latam:", "America/Santiago"),
    "BR": Place("pt", "pt_BR.UTF-8", "br-abnt2", "br:", "America/Sao_Paulo"),
    "JP": Place("ja", "ja_JP.UTF-8", "jp106", "jp:", "Asia/Tokyo"),
    "CN": Place("zh", "zh_CN.UTF-8", "us", "us:", "Asia/Shanghai"),
    "TW": Place("zh", "zh_TW.UTF-8", "us", "us:", "Asia/Taipei"),
    "KR": Place("ko", "ko_KR.UTF-8", "us", "us:", "Asia/Seoul"),
    "IN": Place("en", "en_IN.UTF-8", "us", "us:", "Asia/Kolkata"),
    "IL": Place("he", "he_IL.UTF-8", "il", "il:", "Asia/Jerusalem"),
    "SA": Place("ar", "ar_SA.UTF-8", "arabic", "ara:", "Asia/Riyadh"),
    "EG": Place("ar", "ar_EG.UTF-8", "arabic", "ara:", "Africa/Cairo"),
    "ZA": Place("en", "en_ZA.UTF-8", "us", "us:", "Africa/Johannesburg"),
    "AU": Place("en", "en_AU.UTF-8", "us", "us:", "Australia/Sydney"),
    "NZ": Place("en", "en_NZ.UTF-8", "us", "us:", "Pacific/Auckland"),
}

# Regions that speak another language than the rest of their country: (country, words found
# in the region name) -> the Place to use instead. Matching is on lower-case substrings.
REGIONS = (
    # Belgium: Flanders is Dutch-speaking; Wallonia and Brussels stay French (the default).
    ("BE", ("flanders", "flemish", "vlaanderen", "vlaams"),
     Place("nl", "nl_BE.UTF-8", "be-latin1", "be:", "Europe/Brussels")),
    # Switzerland: the French-speaking cantons.
    ("CH", ("geneva", "genève", "geneve", "vaud", "neuchâtel", "neuchatel", "jura", "fribourg", "valais"),
     Place("fr", "fr_CH.UTF-8", "fr_CH", "ch:fr", "Europe/Zurich")),
    # Canada: Quebec.
    ("CA", ("quebec", "québec"),
     Place("fr", "fr_CA.UTF-8", "cf", "ca:fr", "America/Toronto")),
)

# Language -> the installer language that serves it best (i18n.LANGUAGES), when it is not offered itself.
UI_FALLBACK = {"pt": "pt_BR", "zh": "zh_CN"}

# Installer language -> system locale when the country says nothing (offline, unknown country).
LANG_LOCALE = {
    "en": "en_US.UTF-8", "fr": "fr_FR.UTF-8", "es": "es_ES.UTF-8", "pt_BR": "pt_BR.UTF-8",
    "ru": "ru_RU.UTF-8", "zh_CN": "zh_CN.UTF-8", "hi": "hi_IN.UTF-8", "ar": "ar_SA.UTF-8",
}

# Console keymaps (choices._keymaps) that are not the keymap of a country above, with their XKB layout.
EXTRA_KEYMAP_XKB = {
    "us-acentos": "us:intl", "fr-latin9": "fr:", "fr_CH": "ch:fr", "de": "de:", "es-cp850": "es:",
    "it-latin1": "it:", "pt-latin1": "pt:", "dvorak": "us:dvorak", "colemak": "us:colemak",
    "be-latin1": "be:", "uk": "gb:",
}


def _base(lang: str) -> str:
    return lang.replace("-", "_").split("_")[0].lower()


def keymap_to_xkb(keymap: str) -> str:
    """"layout:variant" for a console keymap, "" when unknown."""
    if keymap in EXTRA_KEYMAP_XKB:
        return EXTRA_KEYMAP_XKB[keymap]
    for place in PLACES.values():
        if place.keymap == keymap and place.xkb:
            return place.xkb
    return ""


# ── what the wizard can show ────────────────────────────────────────────

def _offered(choices_fn) -> set:
    return {value for value, _label in choices_fn()}


def lookup(country: str, region: str = "") -> Optional[Place]:
    """The Place for an ISO country code (and, for BE / CH / CA, a region name), or None."""
    code = (country or "").strip().upper()
    place = PLACES.get(code)
    if place is None:
        return None
    reg = (region or "").strip().lower()
    for rcountry, words, regional in REGIONS:
        if rcountry == code and reg and any(w in reg for w in words):
            return regional
    return place


def ui_language(country_lang: str) -> str:
    """The installer language (i18n.LANGUAGES) to pre-select for people who speak `country_lang`: itself,
    its closest translation, else English."""
    codes = {code for code, _name, _prompt in i18n.LANGUAGES}
    if country_lang in codes:
        return country_lang
    mapped = UI_FALLBACK.get(_base(country_lang), "")
    return mapped if mapped in codes else "en"


def suggested_ui_language(geo: Optional[GeoGuess]) -> str:
    """Installer language to pre-select on the first screen ("" = no idea: keep the default)."""
    place = lookup(geo.country, geo.region) if geo else None
    return ui_language(place.lang) if place else ""


def _english_only_choice(place: Place, ui_lang: str) -> bool:
    """True when the person could only pick English because the installer has no translation of
    the country's language (Czech, Italian, Japanese...): that choice says nothing about the
    language they want for their system, so the country's locale stays."""
    codes = {_base(code) for code, _name, _prompt in i18n.LANGUAGES}
    return _base(ui_lang) == "en" and _base(place.lang) not in codes


def proposal(geo: Optional[GeoGuess], ui_lang: str, current_locale: str = "",
             live_keymap: str = "") -> dict:
    """The answers to pre-fill: {"timezone", "locale", "keymap", "gfx"} (a subset; "gfx" is "layout:variant").

    Every value is one the wizard offers. Precedence per answer:
      timezone  the service's own timezone > the country's usual one
      locale    the country's, when its language is the installer language the person picked; otherwise
                that language's usual locale (and nothing if the current answer already speaks it)
      keyboard  the live session's layout (a deliberate boot-menu choice) > the country's"""
    out = {}
    place = lookup(geo.country, geo.region) if geo else None

    tz_ok = _offered(choices._timezones)
    if geo and geo.timezone in tz_ok:
        out["timezone"] = geo.timezone
    elif place and place.tz in tz_ok:
        out["timezone"] = place.tz

    locale_ok = _offered(choices._locales)
    if place and (not ui_lang or _base(place.lang) == _base(ui_lang) or _english_only_choice(place, ui_lang)):
        locale = place.locale
    elif ui_lang and _base(current_locale) != _base(ui_lang):
        locale = LANG_LOCALE.get(ui_lang, "")
    else:
        locale = ""
    if locale in locale_ok:
        out["locale"] = locale

    keymap_ok = _offered(choices._keymaps)
    gfx_ok = _offered(choices._gfx_keyboard_layouts)
    keymap, xkb = "", ""
    if live_keymap and live_keymap in keymap_ok:
        keymap, xkb = live_keymap, keymap_to_xkb(live_keymap)
    elif place:
        keymap, xkb = place.keymap, place.xkb
    if keymap in keymap_ok:
        out["keymap"] = keymap
    if xkb in gfx_ok:
        out["gfx"] = xkb
    return out


# ── reading the machine ─────────────────────────────────────────────────

def live_keymap(vconsole: str = "/etc/vconsole.conf") -> str:
    """The console keymap the running system booted with, "" when it is the default ("us"
    cannot be told apart from "nobody chose") or unreadable."""
    try:
        text = Path(vconsole).read_text()
    except OSError:
        return ""
    m = re.search(r'^\s*KEYMAP\s*=\s*"?([A-Za-z0-9_.+-]+)"?\s*$', text, re.M)
    keymap = m.group(1) if m else ""
    return "" if keymap in ("", "us") else keymap


def local_facts(zoneinfo_link: str = "/etc/localtime", env_lang: Optional[str] = None,
                locale_conf: str = "/etc/locale.conf") -> dict:
    """What an already-installed NixOS is configured with: {"timezone", "locale"} (what is readable
    and offered by the wizard). The keymap comes from live_keymap()."""
    out = {}
    try:
        target = os.readlink(zoneinfo_link)
        m = re.search(r"zoneinfo/(.+)$", target)
        if m and m.group(1) in _offered(choices._timezones):
            out["timezone"] = m.group(1)
    except OSError:
        pass
    lang = env_lang if env_lang is not None else os.environ.get("LANG", "")
    if not lang:
        try:
            m = re.search(r'^\s*LANG\s*=\s*"?([^"\n]+)"?', Path(locale_conf).read_text(), re.M)
            lang = m.group(1) if m else ""
        except OSError:
            pass
    if lang in _offered(choices._locales) and lang != "C.UTF-8":
        out["locale"] = lang
    return out


def _parse_geoip(payload: bytes) -> Optional[GeoGuess]:
    """Read the answer of a GeoIP service tolerantly (the services differ in key names)."""
    try:
        data = json.loads(payload.decode("utf-8", "replace"))
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None

    def first(*keys):
        for key in keys:
            value = data.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return ""

    country = first("country_code", "countryCode", "country_code2", "country")
    if not re.fullmatch(r"[A-Za-z]{2}", country):
        return None
    tz = first("time_zone", "timezone", "tz")
    if not re.fullmatch(r"[A-Za-z_]+(/[A-Za-z0-9_+-]+)*", tz or "x"):
        tz = ""
    region = first("region", "region_name", "regionName", "region_code")
    return GeoGuess(country=country.upper(), region=region.lower(), timezone=tz, source="ip")


def fetch_geoip(urls=None, timeout: float = GEOIP_TIMEOUT) -> Optional[GeoGuess]:
    """Ask the GeoIP services, in order. Blocking; None when none answers usefully."""
    if os.environ.get("ROUDIX_NO_GEOIP"):
        return None
    override = os.environ.get("ROUDIX_GEOIP_URL")
    for url in ([override] if override else list(urls or GEOIP_URLS)):
        if not url.startswith("https://"):
            continue          # never ask in clear text
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "roudix-installer", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:   # noqa: S310 — https only, checked above
                guess = _parse_geoip(resp.read(65536))
        except Exception:  # noqa: BLE001 — offline, DNS, TLS, 4xx/5xx...: just no guess
            continue
        if guess:
            return guess
    return None


def detect(timeout: float = DETECT_TIMEOUT, fetch: Callable[[], Optional[GeoGuess]] = fetch_geoip) -> Optional[GeoGuess]:
    """fetch() in a helper thread, given up after `timeout` seconds (a stuck DNS lookup ignores the
    socket timeout). The thread is a daemon: it never keeps the installer alive."""
    box = []
    worker = threading.Thread(target=lambda: box.append(fetch()), daemon=True)
    worker.start()
    worker.join(timeout)
    return box[0] if box else None


def detect_async(callback: Callable[[Optional[GeoGuess]], None], fetch: Callable[[], Optional[GeoGuess]] = fetch_geoip) -> None:
    """Run fetch() in the background and hand the result to `callback` (called from that thread:
    a GTK front-end hops to its main loop inside it)."""
    threading.Thread(target=lambda: callback(fetch()), daemon=True).start()


# ── applying it ─────────────────────────────────────────────────────────

# state attribute <- proposal key; "gfx" fills two attributes
_ATTRS = {"timezone": "timezone", "locale": "locale", "keymap": "keymap"}


def apply_to_state(state, seeded=(), existing: bool = False, ui_lang: Optional[str] = None,
                   live: Optional[str] = None) -> dict:
    """Pre-fill state.timezone / locale / keymap / keyboard_layout / keyboard_variant. `seeded` holds the
    attributes a host profile already set (a profile describes one machine: it wins). Returns what was applied.

    Call after host_defaults.seed_state (which resets every answer) and before the questions are shown."""
    geo = getattr(state, "geo", None)
    lang = i18n.LANG if ui_lang is None else ui_lang
    keymap = live_keymap() if live is None else live
    prop = proposal(geo, lang, current_locale=state.locale, live_keymap=keymap)
    if existing:
        # An installed system knows better than a guess: its own timezone and locale.
        prop.update(local_facts())
    applied = {}
    for key, value in prop.items():
        if key == "gfx":
            attrs = {"keyboard_layout": value.split(":", 1)[0], "keyboard_variant": value.split(":", 1)[1]}
        else:
            attrs = {_ATTRS[key]: value}
        if any(a in seeded for a in attrs):
            continue
        for attr, val in attrs.items():
            setattr(state, attr, val)
        applied.update(attrs)
    return applied
