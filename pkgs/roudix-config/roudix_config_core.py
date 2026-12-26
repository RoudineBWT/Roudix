"""roudix_config_core — logic shared by the TUI (roudix-config.py) and the GUI
(roudix-config-gui.py): the managed block in <compositor>-custom.nix, live
config, overrides, open windows / installed apps / outputs, availability check.
Everything compositor-specific lives in roudix_config_backends.py; the functions
below delegate to the active backend. No UI code here."""
from __future__ import annotations

import argparse
import json
import os
import hashlib
import threading
import socket
import getpass
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path



# ───────────────────────── language (same idiom as the other Roudix apps) ─────────────────────────

# ── translations (gettext) ───────────────────────────────────────────────────
# Messages are written in English: tr("…"). Catalogs live in po/<lang>.po and the Nix
# package compiles them to share/locale/<lang>/LC_MESSAGES/roudix-config.mo. The language comes
# from LANGUAGE / LC_ALL / LC_MESSAGES / LANG; a missing catalog falls back to English.
import gettext as _gettext
import glob as _glob

_DOMAIN = "roudix-config"


def _find_localedir(domain):
    cands = [os.environ.get("ROUDIX_LOCALEDIR", "")]
    d = os.path.dirname(os.path.realpath(__file__))
    while True:
        cands += [os.path.join(d, "share", "locale"), os.path.join(d, "locale")]
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    for c in cands:
        if c and _glob.glob(os.path.join(c, "*", "LC_MESSAGES", domain + ".mo")):
            return c
    return None


_translation = _gettext.translation(_DOMAIN, _find_localedir(_DOMAIN), fallback=True)
tr = _translation.gettext        # tr("text")
trc = _translation.pgettext      # trc("context", "text")


def tr_noop(text):
    """Mark a string for extraction now, translate it later with tr()."""
    return text


def backend():
    """The backend of the active compositor (roudix.desktop.type). Falls back to
    Umbriel when the type is unknown so read-only helpers never crash; the UIs
    check availability() first. ROUDIX_BACKEND forces one (tests)."""
    from roudix_config_backends import BACKENDS
    return BACKENDS.get(os.environ.get("ROUDIX_BACKEND") or desktop_type() or "") or BACKENDS["umbriel"]


# ───────────────────────── paths & -custom.nix block ─────────────────────────
#
# Everything the tool manages lives in ONE marked block inside the user's own
# modules/home/umbriel-custom.nix (gitignored). The block is an inline module
# inside `imports`, so it never clashes with attributes the user wrote by hand.
# The tool reads its state back from that block; what is outside it is never
# touched (the "Mon -custom.nix" tab lets you edit all of it).

def repo_root() -> Path:
    """The roudix checkout holding modules/home/<comp>-custom.nix.
    ROUDIX_DIR wins; else walk up from this file to the folder with flake.nix
    (running from a checkout); else ~/.config/roudix (installed package, where
    this file lives in the Nix store — same default as NH_FLAKE)."""
    env = os.environ.get("ROUDIX_DIR")
    if env:
        return Path(env).expanduser()
    for p in Path(__file__).resolve().parents:
        if (p / "flake.nix").exists():
            return p
    return Path.home() / ".config" / "roudix"


def home_dir() -> Path:
    return repo_root() / "modules" / "home"


def custom_path() -> Path:
    return home_dir() / backend().custom_name


def state_dir() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local/state")
    return Path(base) / "roudix-config"


BEGIN = "# >>> roudix-config >>>"
END = "# <<< roudix-config <<<"

def nix_escape(s: str) -> str:
    """Escape text for a Nix indented string ('' ... '')."""
    return s.replace("''", "'''").replace("${", "''${")


def nix_unescape(s: str) -> str:
    return re.sub(r"'''|''\$\{", lambda m: "''" if m.group(0) == "'''" else "${", s)


def render_block(data: dict) -> str:
    return backend().render_block(data)


_BLOCK_RE = re.compile(r"^[ \t]*" + re.escape(BEGIN) + r".*?^[ \t]*" + re.escape(END) + r"[^\n]*\n?",
                       re.S | re.M)
_JSON_RE = re.compile(r"fromJSON ''\n(.*?)\n[ \t]*'';", re.S)


def _strip_trailing_commas(raw: str) -> str:
    """Drop `,` directly before a `]` or `}` (outside strings). A hand edit of the
    JSON in the Nix tab often leaves one behind; it is unambiguous to repair."""
    out: list[str] = []
    in_str = esc = False
    for i, ch in enumerate(raw):
        if in_str:
            out.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == ",":
            rest = raw[i + 1:].lstrip()
            if rest[:1] in ("]", "}"):
                continue
        out.append(ch)
    return "".join(out)


def block_json_error(text: str) -> str | None:
    """None if the managed block's embedded JSON is valid *for Nix* (builtins.fromJSON
    is strict: no trailing commas), else a short message with line/column.
    The Nix syntax check cannot see this: to it the JSON is just a string."""
    m = _BLOCK_RE.search(text)
    j = _JSON_RE.search(m.group(0)) if m else None
    if not j:
        return None
    try:
        json.loads(nix_unescape(j.group(1)))
    except json.JSONDecodeError as e:
        line = text[: m.start() + j.start(1)].count("\n") + e.lineno
        return tr("Invalid JSON in the roudix-config block (line {line}, column {colno}): "
                "{msg} — trailing comma before ] or }} ?").format(line=line, colno=e.colno, msg=e.msg)
    return None


def parse_block(text: str) -> dict | None:
    m = _BLOCK_RE.search(text)
    if not m:
        return None
    j = _JSON_RE.search(m.group(0))
    if not j:
        return None
    raw = nix_unescape(j.group(1))
    for candidate in (raw, _strip_trailing_commas(raw)):     # 2nd pass self-heals trailing commas
        try:
            data = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        return data if isinstance(data, dict) else None
    return None


def splice_block(text: str, block: str | None) -> str:
    """Replace / insert / remove the managed block. Inserts into an existing
    `imports = [` list, or creates one right after the module's opening `{`."""
    if _BLOCK_RE.search(text):
        return _BLOCK_RE.sub(lambda _m: block or "", text, count=1)
    if block is None:
        return text
    m = re.search(r"^[ \t]*imports\s*=\s*\[", text, re.M)
    if m:
        return text[: m.end()] + "\n" + block.rstrip("\n") + "\n" + text[m.end():]
    m = re.search(r"^\{[ \t]*\n", text, re.M)
    if not m:
        raise ValueError(tr("module body not found in {name}").format(name=custom_path().name))
    return text[: m.end()] + "  imports = [\n" + block + "  ];\n" + text[m.end():]


def bootstrap() -> list[str]:
    """Make sure <comp>-custom.nix exists (copied from the .example if not) and
    migrate what the previous version stored in umbriel-managed.json."""
    msgs: list[str] = []
    custom = custom_path()
    example = custom.with_name(custom.name + ".example")

    if not custom.exists():
        if not example.exists():
            raise FileNotFoundError(tr("missing file: {example}").format(example=example))
        shutil.copyfile(example, custom)
        msgs.append(tr("{name} created from {name2}").format(name=custom.name, name2=example.name))

    text = custom.read_text()
    # v2 imported a separate umbriel-managed.nix from the custom file: drop that.
    cleaned = re.sub(r"^[ \t]*imports = \[ \./umbriel-managed\.nix \];[^\n]*\n", "", text, flags=re.M)
    if cleaned != text:
        text = cleaned
        custom.write_text(text)
        msgs.append(tr("Removed the old umbriel-managed.nix import (obsolete)"))
    elif "umbriel-managed.nix" in text:
        msgs.append(tr("NOTE: umbriel-custom.nix still mentions umbriel-managed.nix — remove it by hand, that file is obsolete."))

    old = home_dir() / "umbriel-managed.json"       # only ever written by the Umbriel-only v2
    if backend().id == "umbriel" and old.exists():
        try:
            legacy = json.loads(old.read_text())
        except json.JSONDecodeError:
            legacy = {}
        if parse_block(text) is None:
            data = {k: legacy[k] for k in ("window_rule", "overrides") if legacy.get(k)}
            if data:
                save_data(data)
                msgs.append(tr("Rules and settings moved from {name} to {name2}").format(name=old.name, name2=custom.name))
        seen = legacy.get("seen")
        if isinstance(seen, dict) and seen:
            merged = {**load_seen(), **seen}
            _save_seen(merged)
        old.rename(old.with_name(old.name + ".migrated"))
    msgs += reconcile_settings()
    return msgs


def reconcile_settings() -> list[str]:
    """Adapt the stored Settings overrides to what the compositor config offers now
    (a variable changed type or disappeared upstream): see Backend.reconcile."""
    data = load_data()
    if not data:
        return []
    new, msgs = backend().reconcile(data)
    if new != data:
        save_data(new)
    return msgs


# ───────────────────────── managed data ─────────────────────────

def load_data() -> dict:
    """What the app manages, read back from the block. `native` is derived from
    the rest on every save (and is what Nix consumes), so it is never kept."""
    try:
        data = dict(parse_block(custom_path().read_text()) or {})
    except OSError:
        return {}
    data.pop("native", None)
    return data


def save_data(data: dict) -> None:
    data = {k: v for k, v in data.items() if v}
    custom = custom_path()
    text = custom.read_text()
    if _BLOCK_RE.search(text) and parse_block(text) is None:
        # Unreadable block (JSON broken beyond repair): keep a copy before regenerating it.
        shutil.copyfile(custom, custom.with_name(custom.name + ".broken.bak"))
    new = splice_block(text, render_block(data) if data else None)
    if new != text:
        tmp = custom.with_name(custom.name + ".tmp")
        tmp.write_text(new)
        tmp.replace(custom)


def load_rules() -> list[dict]:
    return list(load_data().get("window_rule", []))


def save_rules(rules: list[dict]) -> None:
    data = load_data()
    data["window_rule"] = rules
    save_data(data)


def _seen_path() -> Path:
    return state_dir() / "seen.json"


def load_seen() -> dict[str, str]:
    """app_id -> last title for every window ever seen open by this tool (kept
    outside -custom.nix: it's a cache, not configuration)."""
    try:
        seen = json.loads(_seen_path().read_text())
        return seen if isinstance(seen, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save_seen(seen: dict) -> None:
    p = _seen_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(dict(list(seen.items())[-300:]), indent=2, ensure_ascii=False) + "\n")


def remember_windows(windows: list[dict]) -> None:
    if not windows:
        return
    seen = load_seen()
    changed = False
    for w in windows:
        if seen.get(w["app_id"]) != w["title"]:
            seen[w["app_id"]] = w["title"]
            changed = True
    if changed:
        _save_seen(seen)


# ───────────────────────── system sources ─────────────────────────

def _run_json(cmd: list[str]):
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=5, check=True).stdout
        return json.loads(out)
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        return None


def _collect(node, key: str) -> list[dict]:
    """Dicts holding `key`, wherever they sit in the JSON (shape-tolerant)."""
    found: list[dict] = []
    if isinstance(node, dict):
        if key in node and isinstance(node[key], str):
            found.append(node)
        else:
            for v in node.values():
                found += _collect(v, key)
    elif isinstance(node, list):
        for v in node:
            found += _collect(v, key)
    return found


def list_windows() -> list[dict]:
    """Open windows: [{app_id, title}], one per app_id (via the active compositor's CLI)."""
    return backend().list_windows()


def list_outputs() -> list[str]:
    return list(list_outputs_full())


def _desktop_dirs() -> list[Path]:
    dirs = []
    data_home = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local/share")
    dirs.append(Path(data_home) / "applications")
    for d in (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":"):
        if d:
            dirs.append(Path(d) / "applications")
    dirs += [
        Path("/run/current-system/sw/share/applications"),
        Path.home() / ".nix-profile/share/applications",
        Path("/etc/profiles/per-user") / os.environ.get("USER", "") / "share/applications",
    ]
    out, seen = [], set()
    for d in dirs:
        if d.is_dir() and d.resolve() not in seen:
            seen.add(d.resolve())
            out.append(d)
    return out


def list_desktop_apps() -> list[dict]:
    """Installed apps: [{name, candidates}]. The real app_id of an app that has
    never been opened here is unknown: candidates are StartupWMClass, the
    .desktop file name and the executable name (plus lowercase variants).
    Xwayland apps expose their X11 class instead, so the guess can miss."""
    apps: dict[str, dict] = {}
    for d in _desktop_dirs():
        for f in sorted(d.glob("*.desktop")):
            entry: dict[str, str] = {}
            in_entry = False
            try:
                lines = f.read_text(errors="ignore").splitlines()
            except OSError:
                continue
            for line in lines:
                s = line.strip()
                if s.startswith("["):
                    in_entry = s == "[Desktop Entry]"
                elif in_entry and "=" in s and not s.startswith("#"):
                    k, v = s.split("=", 1)
                    entry.setdefault(k, v)
            if entry.get("Type") != "Application" or entry.get("NoDisplay", "").lower() == "true":
                continue
            exec_bin = ""
            if entry.get("Exec"):
                parts = [t for t in entry["Exec"].split() if not t.startswith("%") and "=" not in t.split("/")[-1]]
                exec_bin = Path(parts[0]).name if parts else ""
            cands: list[str] = []
            for c in (entry.get("StartupWMClass"), f.stem, exec_bin):
                for v in (c, c.lower() if c else c):
                    if v and v not in cands:
                        cands.append(v)
            apps.setdefault(cands[0], {"name": entry.get("Name", f.stem), "candidates": cands})
    return sorted(apps.values(), key=lambda a: a["name"].lower())


# ───────────────────────── rule building ─────────────────────────

_REGEX_SPECIAL = set(".^$*+?()[]{}|\\")


def exact_pattern(text: str) -> str:
    """app_id -> anchored ECMAScript regex (escapes only what must be)."""
    return "^" + "".join("\\" + c if c in _REGEX_SPECIAL else c for c in text) + "$"


def pattern_for(candidates: list[str]) -> str:
    if len(candidates) == 1:
        return exact_pattern(candidates[0])
    return "^(" + "|".join(exact_pattern(c)[1:-1] for c in candidates) + ")$"


def build_sources(windows: list[dict], seen: dict[str, str], apps: list[dict]) -> list[dict]:
    """One searchable list: open windows, then previously seen, then installed.
    Each item: {kind, label, pattern}."""
    items: list[dict] = []
    known: set[str] = set()
    for w in windows:
        items.append({"kind": "open", "label": f"● {w['app_id']} — {w['title'][:50]}",
                      "pattern": exact_pattern(w["app_id"])})
        known.add(w["app_id"])
    for app_id, title in sorted(seen.items()):
        if app_id not in known:
            items.append({"kind": "seen", "label": f"○ {app_id} — {title[:50]} " + tr("(seen open before)"),
                          "pattern": exact_pattern(app_id)})
            known.add(app_id)
    for a in apps:
        if known.isdisjoint(a["candidates"]):
            items.append({"kind": "installed", "label": f"  {a['name']} " + tr("(installed, app_id guessed)"),
                          "pattern": pattern_for(a["candidates"])})
    return items


def filter_sources(items: list[dict], query: str) -> list[dict]:
    q = query.strip().lower()
    return [i for i in items if q in i["label"].lower()] if q else items


# Internal keys are stable English ids; labels are translated for display.
PLACEMENTS = {
    "floating": "default_floating",
    "maximize": "default_maximize",
    "fullscreen": "default_fullscreen",
}


def placement_label(key: str) -> str:
    return {"floating": tr("Floating"), "maximize": tr("Maximized"),
            "fullscreen": tr("Fullscreen")}[key]


def blur_label(value) -> str:
    return {True: tr("On"), False: tr("Off")}[value]


def capture_label(value) -> str:
    return {True: tr("Hidden from captures"), False: tr("Shown in captures")}[value]


def build_rule(app_id: str, title: str = "", output: str | None = None,
               workspace=None, placement: str | None = None,
               blur: bool | None = None, opacity: float | None = None,
               block_capture: bool | None = None) -> dict:
    match: dict = {}
    if app_id:
        match["app_id"] = app_id
    if title:
        match["title"] = title
    if not match:
        raise ValueError(tr("app_id or title required"))
    rule: dict = {"match": match}
    if output:
        rule["default_output"] = output
    if workspace is not None:
        rule["default_workspace"] = workspace
    if placement:
        rule[PLACEMENTS[placement]] = True
    if blur is not None:
        rule["blur"] = blur
    if opacity is not None:
        if not 0.0 <= opacity <= 1.0:
            raise ValueError(tr("opacity must be between 0 and 1"))
        rule["opacity"] = opacity
    if block_capture is not None:         # Umbriel only (Backend.capture_choices)
        rule["block_capture"] = block_capture
    if len(rule) == 1:
        raise ValueError(tr("choose at least one setting"))
    return rule


def rule_preview(rule: dict) -> str:
    """What the rule becomes in the active compositor's own syntax."""
    return backend().preview_rule(rule)


def rule_summary(rule: dict) -> str:
    return ", ".join(f"{k.removeprefix('default_')}={v}" for k, v in rule.items() if k != "match")


# ───────────────────────── availability (which compositor?) ─────────────────────────

SUPPORTED = {"umbriel", "niri", "mangowc"}
TRANSFORMS = ["normal", "90", "180", "270", "flipped", "flipped-90", "flipped-180", "flipped-270"]


def config_home() -> Path:
    # ROUDIX_REF_DIR: reference config of an inactive compositor (see use_wm).
    return Path(os.environ.get("ROUDIX_REF_DIR")
                or os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def data_home() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")


def desktop_type() -> str | None:
    """roudix.desktop.type, written by Home-Manager to ~/.local/share/roudix/desktop-type.
    Falls back to the running session name before the first rebuild."""
    f = data_home() / "roudix" / "desktop-type"
    try:
        v = f.read_text().strip().lower()
        if v:
            return v
    except OSError:
        pass
    sess = (os.environ.get("XDG_CURRENT_DESKTOP", "") + ":" + os.environ.get("XDG_SESSION_DESKTOP", "")).lower()
    for name, needle in (("umbriel", "umbriel"), ("niri", "niri"), ("hyprland", "hyprland"),
                         ("mangowc", "mango"), ("gnome", "gnome"), ("kde", "kde"),
                         ("kde", "plasma"), ("cinnamon", "cinnamon"), ("xfce", "xfce"),
                         ("cosmic", "cosmic")):
        if needle in sess:
            return name
    return None


_REF_LOCK = threading.Lock()


def _fingerprint(wm: str) -> str:
    """Hash of everything in the repo that can change `wm`'s config."""
    from roudix_config_backends import BACKENDS
    root = repo_root().resolve()
    own = BACKENDS[wm].custom_name
    others = {b.custom_name for b in BACKENDS.values()} - {own}
    h = hashlib.sha256()
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "__pycache__"))
        for name in sorted(files):
            p = Path(folder) / name
            if name in others or name.endswith(".bak") or not p.is_file():
                continue
            data = p.read_bytes()
            example = p.with_name(name + ".example")
            # An untouched template counts as "no custom file yet".
            if name == own and example.exists() and data == example.read_bytes():
                continue
            h.update(str(p.relative_to(root)).encode() + b"\0" + hashlib.sha256(data).digest())
    return h.hexdigest()


def build_ref(wm: str) -> Path:
    """Folder holding `wm`'s config, rebuilt by Nix only when the repo changed."""
    out = Path.home() / ".cache" / "roudix" / f"ref-{wm}"
    stamp = out.with_name(out.name + ".hash")
    key = _fingerprint(wm)

    def fresh() -> bool:
        return out.exists() and stamp.exists() and stamp.read_text() == key

    if fresh():
        return out
    with _REF_LOCK:
        if not fresh():
            _nix_build(wm, out)
            stamp.write_text(key)
    return out


def prefetch_refs() -> None:
    """Build the inactive compositors ahead of time (errors show up when picked)."""
    from roudix_config_backends import BACKENDS
    for wm in BACKENDS:
        if wm != desktop_type():
            try:
                build_ref(wm)
            except Exception:  # noqa: BLE001
                pass


def use_wm(wm: str) -> None:
    """Edit `wm` even when it isn't the active compositor. Its default config is
    built by Nix from the repo (nothing is activated). Raises on failure."""
    if wm == desktop_type():
        os.environ.pop("ROUDIX_BACKEND", None)
        os.environ.pop("ROUDIX_REF_DIR", None)
        return
    out = build_ref(wm)
    os.environ["ROUDIX_BACKEND"] = wm
    os.environ["ROUDIX_REF_DIR"] = str(out)


def _nix_build(wm: str, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    prefix = json.dumps({"mangowc": "mango"}.get(wm, wm) + "/")
    expr = f"""
      let
        sys = (builtins.getFlake {json.dumps("path:" + str(repo_root().resolve()))})
          .nixosConfigurations.{json.dumps(socket.gethostname())};
        other = sys.extendModules {{ modules = [ ({{ lib, ... }}: {{
          roudix.desktop.type = lib.mkForce {json.dumps(wm)}; }}) ]; }};
        lib = sys.pkgs.lib;
        hm = other.config.home-manager.users.{json.dumps(getpass.getuser())};
        # Home-Manager targets are relative to $HOME: ".config/niri/config.kdl".
        base = lib.removePrefix "${{hm.home.homeDirectory}}/" hm.xdg.configHome + "/";
        files = builtins.filter (f: f.enable && lib.hasPrefix (base + {prefix}) f.target)
          (builtins.attrValues hm.xdg.configFile);
      in
        assert files != [ ];
        sys.pkgs.linkFarm "roudix-ref" (map (f: {{ name = lib.removePrefix base f.target; path = f.source; }}) files)
    """
    r = subprocess.run(["nix", "--extra-experimental-features", "nix-command flakes", "build",
                        "--impure", "--accept-flake-config", "--out-link", str(out), "--expr", expr],
                       capture_output=True, text=True)
    if r.returncode:
        raise ValueError(r.stderr.strip()[-1500:])


def needs_wm() -> bool:
    """True on a desktop the app can't configure (GNOME, KDE…) until a compositor is picked."""
    return desktop_type() not in SUPPORTED and not os.environ.get("ROUDIX_BACKEND")


def availability() -> str | None:
    """None when the tool can run, else the reason it can't."""
    if desktop_type():
        return None
    return tr("Can't determine the desktop (roudix.desktop.type). Rebuild so that "
             "~/.local/share/roudix/desktop-type gets created.")


# ───────────────────────── live config & overrides ─────────────────────────

def load_live() -> dict:
    """The config the compositor actually runs with (generated by Home-Manager)."""
    return backend().load_live()


def get_overrides(data: dict | None = None) -> dict:
    ov = (data if data is not None else load_data()).get("overrides", {})
    return ov if isinstance(ov, dict) else {}


def effective_outputs(live: dict, ov: dict) -> dict[str, dict]:
    """name -> {mode:'WxH@R', scale, transform[, workspaces]}: live config + pending overrides."""
    return backend().effective_outputs(live, ov)


def effective_binds(live: dict, ov: dict) -> dict:
    return backend().effective_binds(live, ov)


def bind_action(v) -> str:
    return backend().bind_action(v)


def set_bind(table: dict, key: str, action: str, old_key: str | None = None) -> dict:
    """Return the new table with `key` bound to `action` (backend rules decide moves/limits)."""
    return backend().set_bind(table, key, action, old_key)


_MODE_RE = re.compile(r"(\d+)x(\d+)(?:@(\d+(?:\.\d+)?))?")


def _same(a, b) -> bool:
    """Equal as config values: 1 == 1.0, '2560x1440@240' == '2560x1440@240.000'."""
    if a is None or b is None:
        return a is b
    ma, mb = (_MODE_RE.fullmatch(str(x)) for x in (a, b))
    if ma and mb:
        key = lambda m: (int(m[1]), int(m[2]), None if m[3] is None else round(float(m[3]), 3))  # noqa: E731
        return key(ma) == key(mb)
    if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (a, b)):
        return abs(a - b) < 1e-9
    return a == b


def save_output_override(name: str, desired: dict) -> None:
    """`desired` is the full state the form shows for this output. Only what differs
    from the live config is stored (so the rest keeps following the repo's defaults),
    and it REPLACES any previous override of that output: clearing or restoring a
    field drops its override.

    The pseudo-field `ws_layout` ({position: tiling mode}, backends with ws_layout_modes)
    is not an output key: it goes to overrides.workspace_layout[name], again only where it
    differs from what the repo's workspace rules already give."""
    B = backend()
    desired = dict(desired)
    ws_desired = desired.pop("ws_layout", None)
    live = B.load_live()
    base = B.effective_outputs(live, {}).get(name, {})
    data = load_data()
    ov = data.setdefault("overrides", {})
    # A key already overridden stays: after a rebuild the live config contains it,
    # so comparing with `live` alone would silently drop it on the next save.
    prev = ov.get("output", {}).get(name, {})
    keep = {k: v for k, v in desired.items() if k in prev or not _same(base.get(k), v)}
    outs = ov.setdefault("output", {})
    if keep:
        outs[name] = keep
    else:
        outs.pop(name, None)
    if not outs:
        ov.pop("output", None)
    if ws_desired is not None and B.ws_layout_modes:
        rules, default = B.ws_layout_rules(live, name), B.ws_layout_default(live, name)
        wl = ov.setdefault("workspace_layout", {})
        prev_ws = wl.get(name, {})
        keep_ws = {str(i): m for i, m in sorted(ws_desired.items())
                   if m in B.ws_layout_modes
                   and (str(i) in prev_ws or m != rules.get(int(i), default))}
        if keep_ws:
            wl[name] = keep_ws
        else:
            wl.pop(name, None)
        if not wl:
            ov.pop("workspace_layout", None)
    if not ov:
        data.pop("overrides", None)
    save_data(data)


def reset_override(section: str, name: str | None = None) -> None:
    data = load_data()
    ov = data.get("overrides", {})
    if section == "output" and name:
        ov.get("output", {}).pop(name, None)
        if not ov.get("output"):
            ov.pop("output", None)
        ov.get("workspace_layout", {}).pop(name, None)
        if not ov.get("workspace_layout"):
            ov.pop("workspace_layout", None)
    elif section == "keybinds":
        ov.pop(backend().binds_table_key, None)
        ov.pop(backend().binds_diff_key, None)
    else:
        ov.pop(section, None)
        if section == "output":                  # "all screens" also covers their workspace tiling
            ov.pop("workspace_layout", None)
    if not ov:
        data.pop("overrides", None)
    save_data(data)


def save_binds_override(table: dict) -> None:
    if not table and backend().binds_mode == "keys":     # nothing left that differs from the defaults
        reset_override("keybinds")
        return
    data = load_data()
    data.setdefault("overrides", {})["keybinds"] = table
    save_data(data)


def changed_bind_keys(ov: dict) -> set:
    """Shortcuts shown with ✎ (changed/added by the user). Only meaningful in "keys" mode,
    and only while the stored data is the per-key diff (not a complete table)."""
    B = backend()
    d = ov.get(B.binds_diff_key) if B.binds_mode == "keys" else None
    if B.binds_diff_key == B.binds_table_key and not isinstance(d, dict):
        return set()
    return set(d) if isinstance(d, dict) else set()


def binds_frozen(ov: dict) -> bool:
    """True when a complete table is stored (new repo defaults no longer reach the user)."""
    B = backend()
    return B.binds_mode == "keys" and B.binds_table_fallback and isinstance(ov.get(B.binds_table_key), dict)


def _put_binds(data: dict, *, diff: dict | None = None, table: dict | None = None) -> None:
    """Store EITHER the per-key diff OR the complete table (never both: they'd conflict in Nix)."""
    B = backend()
    ov = data.setdefault("overrides", {})
    ov.pop(B.binds_diff_key, None)
    ov.pop(B.binds_table_key, None)
    if table is not None:
        ov[B.binds_table_key] = table
    elif diff:
        ov[B.binds_diff_key] = diff
    if not ov:
        data.pop("overrides", None)
    save_data(data)


def edit_bind(key: str, action: str, old_key: str | None = None) -> None:
    """Add / change / move a shortcut.

    "keys" mode stores only the delta (overrides.<diff_key>): the previous delta is the
    starting point, NOT the effective table compared to the live config. The live config is
    the already-built one, so it contains the user's earlier overrides: comparing against it
    would drop them on the next save.
    A complete table is only stored when a default bind has to disappear (move/delete)."""
    B = backend()
    key, action = key.strip(), action.strip()
    data = load_data()
    ov = get_overrides(data)
    live = B.load_live()
    base = B.effective_binds(live, ov)
    if B.binds_mode != "keys" or binds_frozen(ov):
        _put_binds(data, table=B.set_bind(base, key, action, old_key))
        return
    B.set_bind({}, key, action, old_key)        # validation (and Niri's "no move" error)
    diff = json.loads(json.dumps(ov.get(B.binds_diff_key) or {}))
    built = B.effective_binds(live, {})
    if old_key and old_key != key:
        if old_key in diff and old_key not in built:     # added by the user, never built yet
            diff.pop(old_key)
        else:                                            # a default bind goes away -> full table
            _put_binds(data, table=B.set_bind(base, key, action, old_key))
            return
    prev = base.get(key)
    diff[key] = B.set_bind({key: prev} if prev is not None else {}, key, action)[key]
    if key in built and _same(built[key], diff[key]) and key not in (ov.get(B.binds_diff_key) or {}):
        return                                           # no-op: already what runs today
    _put_binds(data, diff=diff)


def delete_bind(key: str) -> None:
    B = backend()
    if not B.can_delete_binds:
        raise ValueError(tr("{label}: deleting a default shortcut is done in the File tab.").format(label=B.label))
    data = load_data()
    ov = get_overrides(data)
    live = B.load_live()
    table = B.effective_binds(live, ov)
    if B.binds_mode == "keys" and not binds_frozen(ov):
        diff = json.loads(json.dumps(ov.get(B.binds_diff_key) or {}))
        if key in diff and key not in B.effective_binds(live, {}):
            diff.pop(key)
            _put_binds(data, diff=diff)
            return
    table.pop(key, None)
    _put_binds(data, table=table)


def reset_bind(key: str) -> None:
    """Drop the user's change of ONE shortcut (back to the repo default)."""
    B = backend()
    data = load_data()
    ov = get_overrides(data)
    diff = json.loads(json.dumps(ov.get(B.binds_diff_key) or {}))
    if B.binds_mode == "keys" and not binds_frozen(ov) and diff.pop(key, None) is not None:
        _put_binds(data, diff=diff)


# ── special workspaces (scratchpads, temporary named workspaces) ──

RESERVED_PADS = {"default", "misc", "communication", "music"}   # used by Umbriel / the repo


def load_pads() -> list[dict]:
    return list(load_data().get("scratchpad", []))


def _key_id(key: str) -> tuple:
    *mods, last = key.strip().lower().split("+")
    return tuple(sorted("mod" if m == "super" else m for m in mods)), last


def build_pad(name: str, key: str, send_key: str = "", app_id: str = "", command: str = "",
              layout: str = "", size: str = "", sticky: bool = False, non_modal: bool = False,
              hide_when_empty: bool = False, index: int | None = None,
              temporary: bool = False, output: str = "", private: bool = False) -> dict:
    """Validate one special workspace. `index` = position of the one being edited."""
    name, key, send_key = name.strip(), key.strip(), send_key.strip()
    pads = load_pads()
    if index is not None:
        pads.pop(index)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError(tr("Name: letters, digits, - and _ only"))
    if name in RESERVED_PADS or any(p["name"] == name for p in pads):
        raise ValueError(tr("This name is already taken"))
    if temporary:
        if name.isdigit():
            raise ValueError(tr("The name cannot be only digits"))
        live = load_live()
        ours = {p["name"] for p in load_pads()}          # may still be in the last build
        taken = {w.get("name") for w in live.get("workspace") or []}
        for o in (live.get("output") or {}).values():
            if isinstance(o.get("workspaces"), list):
                taken.update(o["workspaces"])
        if name in taken - ours:
            raise ValueError(tr("This name is already taken"))
        command, size, sticky, non_modal, hide_when_empty = "", "", False, False, False
    else:
        output, private = "", False
    if not key:
        raise ValueError(tr("A show / hide shortcut is required"))
    if send_key and _key_id(send_key) == _key_id(key):
        raise ValueError(tr("The two shortcuts must be different"))
    used: dict = {}
    for k, v in effective_binds(load_live(), get_overrides()).items():
        action = bind_action(v).split()
        # ignore our own pads' binds still present in the last build (the repo never
        # switches workspaces by name, only with --index)
        if len(action) == 2 and action[1] not in RESERVED_PADS and (
                "scratchpad" in action[0] or action[0] in ("workspace-switch", "window-move-to-workspace")):
            continue
        used[_key_id(k)] = bind_action(v)
    for p in pads:
        for k in (p.get("key"), p.get("send_key")):
            if k:
                used[_key_id(k)] = p["name"]
    for k in (key, send_key):
        if k and _key_id(k) in used:
            raise ValueError(tr("{key} is already used by: {action}").format(key=k, action=used[_key_id(k)]))
    pad: dict = {"name": name, "key": key}
    for field, value in (("send_key", send_key), ("app_id", app_id.strip()), ("command", command.strip()),
                         ("layout", layout), ("sticky", sticky), ("non_modal", non_modal),
                         ("hide_when_empty", hide_when_empty), ("temporary", temporary), ("output", output),
                         ("private", private)):
        if value:
            pad[field] = value
    size = str(size).strip().rstrip("%")
    if size:
        try:
            pct = float(size)
        except ValueError:
            raise ValueError(tr("Size: a percentage between 20 and 100"))
        pct = pct * 100 if pct <= 1 else pct
        if not 20 <= pct <= 100:
            raise ValueError(tr("Size: a percentage between 20 and 100"))
        pad["size"] = round(pct / 100, 3)
    return pad


def save_pad(pad: dict | None, index: int | None = None) -> None:
    """Add (index None), replace, or delete (pad None) a special workspace."""
    data = load_data()
    pads = list(data.get("scratchpad", []))
    old = pads[index] if index is not None else None
    if pad is None:
        pads.pop(index)
    elif index is None:
        pads.append(pad)
    else:
        pads[index] = pad
    data["scratchpad"] = pads
    # a frozen shortcut table built earlier may still hold the old pad's binds
    table = (data.get("overrides") or {}).get("keybinds")
    if old and isinstance(table, dict):
        for k, v in list(table.items()):
            if bind_action(v) in {f"{a} {old['name']}" for a in (
                    "scratchpad-toggle", "window-toggle-scratchpad",
                    "workspace-switch", "window-move-to-workspace")}:
                del table[k]
    save_data(data)


def pad_summary(pad: dict) -> str:
    parts = [tr("Temporary workspace") if pad.get("temporary") else "Scratchpad", pad.get("key", "")]
    if pad.get("send_key"):
        parts.append(tr("send: {key}").format(key=pad["send_key"]))
    parts += [pad[k] for k in ("output", "app_id", "command", "layout") if pad.get(k)]
    if pad.get("private"):
        parts.append(tr("Hidden from captures"))
    return "  ·  ".join(parts)


# ── Settings tab (curated knobs, see roudix_config_backends.*_SETTINGS) ──

def settings_catalog() -> list:
    return backend().settings_catalog()


def effective_settings(live: dict, ov: dict) -> dict:
    """id -> value shown: the user's override if any, else what the compositor runs with
    (None when unknown, e.g. no live config yet)."""
    B = backend()
    mine = ov.get("settings") or {}
    return {s.id: (mine[s.id] if s.id in mine else B.live_setting(live, s)) for s in B.settings_catalog()}


def set_setting_override(sid: str, value) -> None:
    """Store `value` for setting `sid`; if it equals what the compositor already runs
    with, the override is dropped so the setting keeps following the repo's default."""
    from roudix_config_backends import _coerce_setting
    B = backend()
    spec = next((s for s in B.settings_catalog() if s.id == sid), None)
    if spec is None:
        raise ValueError(tr("unknown setting: {sid}").format(sid=sid))
    value = _coerce_setting(spec, value)
    base = B.live_setting(B.load_live(), spec)
    data = load_data()
    ov = data.setdefault("overrides", {})
    st = ov.setdefault("settings", {})
    if base is not None and _same(base, value):
        st.pop(sid, None)
    else:
        st[sid] = value
    if not st:
        ov.pop("settings", None)
    if not ov:
        data.pop("overrides", None)
    save_data(data)


def reset_setting(sid: str) -> None:
    data = load_data()
    ov = data.get("overrides", {})
    ov.get("settings", {}).pop(sid, None)
    if not ov.get("settings"):
        ov.pop("settings", None)
    if not ov:
        data.pop("overrides", None)
    save_data(data)


# ── rebuild (same command as the `rebuild` alias of the shell modules) ──

def rebuild_argv() -> list[str]:
    nh = shutil.which("nh")
    if not nh:
        raise ValueError(tr("`nh` not found: run the rebuild by hand (the `rebuild` alias)."))
    flake = os.environ.get("NH_FLAKE") or str(repo_root())
    if not flake.startswith(("path:", "github:", "git+")):
        flake = "path:" + flake          # `path:` so the gitignored -custom.nix is part of the build
    return [nh, "os", "switch", "--accept-flake-config", flake]


_TERMINALS = ("ghostty", "kitty", "foot", "alacritty", "wezterm", "konsole",
              "gnome-terminal", "ptyxis", "velocitty", "xfce4-terminal", "xterm")
_EXEC_FLAG = {"gnome-terminal": ["--"], "ptyxis": ["--"], "xfce4-terminal": ["-x"], "wezterm": ["start", "--"]}


def spawn_rebuild() -> str:
    """Run the rebuild in a terminal window (live output, sudo password prompt works) and
    return the terminal's name. The window stays open until Enter so the result can be read."""
    argv = rebuild_argv()
    script = (f'{shlex.join(argv)}; rc=$?; echo; '
              f'if [ $rc -eq 0 ]; then echo "{tr("Rebuild done ✔ — reload the compositor config if needed.")}"; '
              f'else echo "{tr("Rebuild failed ✘ (code $rc) — read the messages above.")}"; fi; '
              f'printf "%s" "{tr("Press Enter to close… ")}"; read _')
    for t in ([os.environ["TERMINAL"]] if os.environ.get("TERMINAL") else []) + list(_TERMINALS):
        exe = shutil.which(t)
        if not exe:
            continue
        flag = _EXEC_FLAG.get(Path(exe).name, ["-e"])
        subprocess.Popen([exe, *flag, "sh", "-c", script], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return Path(exe).name
    raise ValueError(tr("No terminal found: run the rebuild by hand (the `rebuild` alias)."))


# ── screens read from the kernel: works from any desktop (GNOME, KDE, X11…) ──

DRM_ROOT = Path("/sys/class/drm")


def _edid_timings(edid: bytes):
    """(width, height, refresh) of every detailed timing: base block, CTA, DisplayID."""
    def dtd(d: bytes):
        clock = int.from_bytes(d[0:2], "little") * 10_000
        if not clock or d[17] & 0x80:          # text descriptor / interlaced
            return
        w, hb = d[2] | (d[4] & 0xF0) << 4, d[3] | (d[4] & 0x0F) << 8
        h, vb = d[5] | (d[7] & 0xF0) << 4, d[6] | (d[7] & 0x0F) << 8
        if w and h:
            yield w, h, clock / ((w + hb) * (h + vb))

    for start in range(0, len(edid) - 127, 128):
        b = edid[start:start + 128]
        if start == 0 or b[0] == 0x02:
            first = 54 if start == 0 else b[2]
            for i in range(first, 126 - 17, 18) if first >= 4 else ():
                yield from dtd(b[i:i + 18])
        elif b[0] == 0x70:                     # DisplayID: high refresh rates live here
            i, end = 5, min(5 + b[2], 127)
            while i + 3 <= end:
                tag, size = b[i], b[i + 2]
                unit = {0x03: 10_000, 0x22: 1_000}.get(tag)
                for j in range(i + 3, i + 3 + size - 19, 20) if unit else ():
                    t = b[j:j + 20]
                    if len(t) < 20 or t[3] & 0x10:
                        continue
                    n = lambda k: int.from_bytes(t[k:k + 2], "little") + 1
                    clock = (int.from_bytes(t[0:3], "little") + 1) * unit
                    w, hb, h, vb = n(4), n(6), n(12), n(14)
                    yield w, h, clock / ((w + hb) * (h + vb))
                i += 3 + size


def drm_outputs() -> dict[str, dict]:
    """Connected screens as the kernel sees them (same names as the compositors).
    Position, scale and current mode are left to the config."""
    res: dict[str, dict] = {}
    for folder in sorted(DRM_ROOT.glob("card*-*")):
        try:
            if (folder / "status").read_text().strip() != "connected":
                continue
            edid = (folder / "edid").read_bytes()
        except OSError:
            continue
        found = sorted(set(_edid_timings(edid)), key=lambda m: (m[0] * m[1], m[2]), reverse=True)
        info = {"modes": list(dict.fromkeys(f"{w}x{h}@{r:.3f}" for w, h, r in found)),
                "current": None}
        for i in range(54, min(len(edid), 126) - 17, 18):
            if edid[i:i + 4] == b"\0\0\0\xfc":    # monitor name descriptor
                info["label"] = edid[i + 5:i + 18].split(b"\n")[0].decode("ascii", "replace").strip()
        res[folder.name.split("-", 1)[1]] = info
    return res


def list_outputs_full() -> dict[str, dict]:
    """name -> {modes: ["2560x1440@240.000", ...], current: str|None}"""
    return backend().outputs_runtime() or drm_outputs()


def screen_names(effective: dict, detected: dict) -> list[str]:
    """Screens to show: only the detected ones, configured ones first. The config may
    name screens this machine doesn't have (repo defaults, VM, other cabling). If
    detection returns nothing, fall back to the config so the page isn't empty."""
    if not detected:
        return list(effective)
    return [n for n in effective if n in detected] + [n for n in detected if n not in effective]


def nix_parse_check(text: str) -> tuple[bool, str]:
    """(ok, message). Checks the managed block's JSON, then `nix-instantiate --parse`
    (unchecked if nix is absent)."""
    jerr = block_json_error(text)
    if jerr:
        return False, jerr
    exe = shutil.which("nix-instantiate")
    if not exe:
        return True, tr("syntax not checked, nix-instantiate not found")
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".nix", delete=False) as f:
        f.write(text)
        path = f.name
    try:
        r = subprocess.run([exe, "--parse", path], capture_output=True, text=True, timeout=15)
    finally:
        os.unlink(path)
    if r.returncode == 0:
        return True, tr("valid Nix syntax")
    return False, (r.stderr.strip().splitlines() or [tr("syntax error")])[-1]


