"""roudix_config_backends — one backend per compositor.

A backend knows, for ONE compositor:
  * how to list the open windows / outputs right now (its own CLI),
  * how to read the config it runs with (so the app shows real values),
  * how to turn the app's neutral data into that compositor's native settings
    and render the marked Nix block written into <comp>-custom.nix.

The data kept in the block is neutral (see roudix_config_core.build_rule):
    window_rule : [ {match:{app_id,title}, default_output, default_workspace,
                     default_floating|default_maximize|default_fullscreen,
                     blur, opacity, block_capture (Umbriel only)} ]
    overrides.output[name]  : {mode:"WxH@R", scale, transform, position:[x,y],
                               vrr:"off"|"on"|"fullscreen", [workspaces]}
    overrides.workspace_layout[output] : {"<position>": "scrolling"|"dwindle"|"master"|"stacking"}
                               (Umbriel only: per-workspace tiling mode)
    overrides.keybinds      : compositor-specific (see each backend)
Backends that need a different native shape (Niri, Mango) also store it under
`native`, which is what their Nix block consumes.
"""
from __future__ import annotations

import copy
import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

from roudix_config_core import (
    BEGIN, END, TRANSFORMS, _collect, _run_json, config_home, nix_escape, state_dir, tr, tr_noop,
)


# ───────────────────────── curated settings ─────────────────────────
#
# "Settings" tab: a short, curated list of the knobs most people want to change
# (gaps, corners, blur, animations, touchpad, cursor, focus...). Each one is
# stored by id in overrides.settings and turned into a per-key lib.mkForce in
# the -custom.nix block, so it wins over the repo's default without touching
# the repo. Only values that differ from the live config are kept.

# One-line explanation shown under each curated setting in the GUI (and used by its search).
# Keyed by Setting id; ids shared by several compositors share the text.
SETTING_DESCS = {
    "gap": tr_noop("Space between tiled windows."),
    "gaps": tr_noop("Space between tiled windows."),
    "gap_inner": tr_noop("Space between tiled windows."),
    "gap_outer": tr_noop("Margin between the windows and the screen edges."),
    "border": tr_noop("Thickness of the window borders."),
    "corner": tr_noop("Roundness of the window corners. 0 gives square corners."),
    "blur": tr_noop("Frosted-glass effect behind translucent windows and panels."),
    "blur_passes": tr_noop("More passes look smoother but use more of the graphics card."),
    "blur_radius": tr_noop("Strength of the blur."),
    "shadow": tr_noop("Soft shadow around windows."),
    "shadows": tr_noop("Soft shadow around windows."),
    "no_csd": tr_noop("Asks apps to let the desktop draw their title bars, for a consistent look."),
    "title_glyph": tr_noop("When to show the symbols on the title bar buttons."),
    "unfocused": tr_noop("Opacity of windows that don't have focus (1 = fully opaque)."),
    "focused": tr_noop("Opacity of the window that has focus (1 = fully opaque)."),
    "layout": tr_noop("How new windows are arranged by default."),
    "center": tr_noop("Keeps the focused column in the middle of the screen."),
    "col_width": tr_noop("Share of the screen a new column takes (0.5 = half)."),
    "master_width": tr_noop("Share of the screen the main window takes (0.5 = half)."),
    "master_factor": tr_noop("Share of the screen the main window takes (0.5 = half)."),
    "scroller_width": tr_noop("Share of the screen a new window takes in the scrolling layout (0.5 = half)."),
    "smart_gaps": tr_noop("Removes gaps and margins when a workspace has a single window."),
    "no_border_single": tr_noop("Removes the border when a workspace has a single window."),
    "anim": tr_noop("Smooth transitions when windows open, close and move."),
    "focus_fade": tr_noop("Fades windows slightly when they lose focus."),
    "slowdown": tr_noop("Above 1 animations are slower, below 1 they are faster."),
    "tap": tr_noop("Tap the touchpad to click."),
    "natural": tr_noop("Content follows your fingers, like on a phone."),
    "accel": tr_noop("Flat: constant pointer speed. Adaptive: faster movements go further."),
    "follow": tr_noop("Focus moves to the window under the pointer, without clicking."),
    "warp": tr_noop("Moves the pointer to the window that receives focus."),
    "hide_typing": tr_noop("Hides the pointer while you type."),
    "numlock": tr_noop("Turns Num Lock on when the session starts."),
    "repeat_rate": tr_noop("How many characters per second a held key repeats."),
    "repeat_delay": tr_noop("How long to hold a key before it starts repeating."),
    "cursor_size": tr_noop("Size of the mouse pointer."),
    "cursor_theme": tr_noop("Name of an installed cursor theme, for example Bibata-Modern-Ice."),
    "activate": tr_noop("Switches to a window that asks for attention instead of only flagging it."),
    "back_forth": tr_noop("Selecting the current workspace again goes back to the previous one."),
    "cheatsheet": tr_noop("Shows the list of shortcuts when the session starts."),
    "hot_corner": tr_noop("Moving the pointer to the top-left corner opens the overview."),
    "hotkey_overlay": tr_noop("Doesn't show the shortcut popup when the session starts."),
    "focus_ring": tr_noop("Thickness of the ring drawn around the focused window."),
    "always_center": tr_noop("Centers the column when it is the only one on the workspace."),
    "dwt": tr_noop("Ignores the touchpad while you type."),
    "accel_speed": tr_noop("Touchpad pointer speed, from -1 (slowest) to 1 (fastest)."),
    "shadow_size": tr_noop("Size of the window shadows."),
    "no_radius_single": tr_noop("Square corners when a workspace has a single window."),
    "new_is_master": tr_noop("New windows become the main window instead of joining the stack."),
    "anim_open": tr_noop("How long the window opening animation lasts, in milliseconds."),
    "anim_close": tr_noop("How long the window closing animation lasts, in milliseconds."),
    "anim_move": tr_noop("How long the animation when a window moves lasts, in milliseconds."),
    "anim_tag": tr_noop("How long the animation when you switch workspace lasts, in milliseconds."),
    "anim_type": tr_noop("Style of the window opening and closing animation."),
    "natural_mouse": tr_noop("Natural scrolling for the mouse wheel."),
    "focus_activate": tr_noop("Focuses a window that asks for attention."),
    "focus_cross_monitor": tr_noop("Lets focus moves by direction go to another monitor."),
    "idle_fullscreen": tr_noop("Keeps the screen on while a window is fullscreen."),
    "float_snap": tr_noop("Floating windows snap to the screen edges and to other windows."),
    "snap_distance": tr_noop("How close (in pixels) a floating window must get to snap."),
}


class Setting:
    def __init__(self, id, group, title, kind, path="", lo=None, hi=None, step=1,
                 choices=(), keys=(), kdl=(), invert=False, as_int=False, default=None):
        self.id, self.group, self.kind, self.path = id, group, kind, path
        self.title = tr(title)
        self.desc = tr(SETTING_DESCS[id]) if id in SETTING_DESCS else ""
        self.doc_url = ""   # page of the upstream docs that explains this option (Advanced page)
        self.lo, self.hi, self.step, self.choices = lo, hi, step, tuple(choices)
        self.keys, self.kdl, self.invert, self.as_int = tuple(keys), tuple(kdl), invert, as_int
        # Compositor's built-in value, used when the live config.toml doesn't set the key
        # (e.g. Umbriel's animation.windows_opacity is on upstream but absent from the file).
        self.default = default


GROUPS = {
    "look": tr("Appearance"),
    "titlebar": tr("Title bar"),
    "layout": tr("Layout"),
    "anim": tr("Animations"),
    "input": tr("Mouse, keyboard, cursor"),
    "behavior": tr("Behavior"),
    "other": tr("Detected in your config"),
}


def _nest(out: dict, parts: list[str], value) -> None:
    for p in parts[:-1]:
        out = out.setdefault(p, {})
    out[parts[-1]] = value


def _coerce_setting(s: "Setting", value):
    if s.kind == "bool":
        return bool(value)
    if s.kind == "int":
        return max(s.lo, min(s.hi, int(round(float(value))))) if s.lo is not None else int(round(float(value)))
    if s.kind == "float":
        v = round(float(value), 4)
        return max(s.lo, min(s.hi, v)) if s.lo is not None else v
    if s.kind == "choice":
        if value not in s.choices:
            raise ValueError(tr("unknown value: {value}").format(value=value))
        return value
    value = str(value).strip()
    if not value or any(c in value for c in "\"\n$"):
        raise ValueError(tr("empty text or forbidden characters"))
    return value


def _S(*a, **k) -> "Setting":
    return Setting(*a, **k)


# ───────────────────────── adapting to upstream changes ─────────────────────────
#
# The catalogs below are hand-written, but the compositors change their variables
# (a bool becomes a string enum, an int becomes a float, a new key appears...). Three
# safety nets keep the app working until the catalog is updated:
#   * _adapt_setting : a curated setting is re-typed to what the live config really holds;
#   * _discover      : leaves of the live config that the catalog doesn't know show up
#                      automatically in the "Detected in your config" group (Umbriel);
#   * Backend.reconcile : stored overrides that no longer fit (type changed, setting gone)
#                      are dropped and reported instead of being written as a broken mkForce.

_MISSING = object()


def _toml_get(live: dict, path: str):
    cur = live
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return _MISSING
        cur = cur[part]
    return cur


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _fits(s: "Setting", v) -> bool:
    if s.kind == "bool":
        return isinstance(v, bool)
    if s.kind == "int":
        return isinstance(v, int) and not isinstance(v, bool)
    if s.kind == "float":
        return _is_num(v)
    return isinstance(v, str)             # choice / text


def _num_bounds(v) -> tuple:
    hi = max(100, int(abs(v)) * 10)
    return (0 if v >= 0 else -hi), hi


def _adapt_setting(s: "Setting", v) -> "Setting":
    """`s` itself when the live value `v` fits it, else a copy typed like `v`."""
    if v is _MISSING or v is None or isinstance(v, (dict, list)):
        return s
    a = copy.copy(s)
    if s.kind == "choice" and isinstance(v, str):
        if v in s.choices:
            return s
        a.choices = s.choices + (v,)       # new enum value in use upstream: offer it too
        return a
    if _fits(s, v):
        return s
    if isinstance(v, bool):
        a.kind = "bool"
    elif isinstance(v, int):
        a.kind = "int"
    elif isinstance(v, float):
        a.kind = "float"
    else:
        a.kind = "text"
    if a.kind in ("int", "float"):
        a.lo, a.hi = _num_bounds(v)
        a.step = 1 if a.kind == "int" else 0.1
    return a


_SKIP_TOP = {"output", "keybinds", "window_rule", "layer_rule", "workspace", "scratchpad",
             "colors", "environment", "include", "binds"}
_KEY_OK = re.compile(r"[A-Za-z0-9_-]+")


def _discover(live: dict, known: set) -> list:
    """Scalar leaves of the live config that the catalog doesn't cover (Setting id `x:<path>`)."""
    out: list = []

    def walk(node: dict, parts: list) -> None:
        for k in sorted(node, key=str):
            if not isinstance(k, str) or not _KEY_OK.fullmatch(k):
                continue
            v, p = node[k], parts + [k]
            if len(p) == 1 and k in _SKIP_TOP:
                continue
            if isinstance(v, dict):
                if len(p) < 4:
                    walk(v, p)
                continue
            path = ".".join(p)
            if path in known or v is None or isinstance(v, list):
                continue
            title = _humanize(path)
            if isinstance(v, bool):
                out.append(Setting("x:" + path, "other", title, "bool", path))
            elif isinstance(v, int):
                lo, hi = _num_bounds(v)
                out.append(Setting("x:" + path, "other", title, "int", path, lo, hi))
            elif isinstance(v, float):
                lo, hi = _num_bounds(v)
                out.append(Setting("x:" + path, "other", title, "float", path, lo, hi, 0.1))
            elif isinstance(v, str) and len(v) <= 80 and not any(c in v for c in '"\n$'):
                out.append(Setting("x:" + path, "other", title, "text", path))

    walk(live, [])
    return out


# ── Umbriel's own schema: `umbriel config schema --json` ──
# The installed binary lists every key it accepts ({path, type, min, max, values, default,
# format}); it comes from the parser itself, so it is always the right one for the build
# that is installed. Cached per binary (the Nix store path changes with each version) and
# kept on disk as a fallback. Empty when umbriel isn't available: the live-config logic
# above then takes over.

_SCHEMA_MIN_OPTIONS = 20            # fewer than that = not a real schema, don't trust it
_schema_mem: dict = {}


def umbriel_schema() -> tuple:
    """(key, {path: option}) for the installed umbriel, or (None, {})."""
    exe = shutil.which("umbriel")
    if not exe:
        return None, {}
    key = os.path.realpath(exe)
    if _schema_mem.get("key") == key:
        return key, _schema_mem["opts"]
    cache = state_dir() / "umbriel-schema.json"
    raw = None
    try:
        r = subprocess.run([exe, "config", "schema", "--json"], capture_output=True, text=True,
                           timeout=10, check=True)
        raw = json.loads(r.stdout)
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps({"key": key, "schema": raw}))
        except OSError:
            pass
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
        try:
            c = json.loads(cache.read_text())
            if c.get("key") == key:
                raw = c.get("schema")
        except (OSError, json.JSONDecodeError):
            pass
    items = raw.get("options") if isinstance(raw, dict) else None
    opts = {o["path"]: o for o in items or [] if isinstance(o, dict) and isinstance(o.get("path"), str)}
    if len(opts) < _SCHEMA_MIN_OPTIONS:
        return None, {}
    _schema_mem.update(key=key, opts=opts)
    return key, opts


def _schema_kind(o: dict):
    """Setting kind for a schema option, or None for tables / maps / arrays / unknown."""
    t = str(o.get("type", "")).lower()
    if t == "bool":
        return "bool"
    if t in ("int", "integer"):
        return "int"
    if t in ("float", "double", "number"):
        return "float"
    if t == "enum" and o.get("values"):
        return "choice"
    if t == "string" and o.get("format") not in ("regex", "path"):
        return "text"
    return None


# ── Making raw schema options readable (the schema has types and ranges, but no prose) ──
_DOCS_BASE = "https://docs.noctalia.dev/umbriel/"
_DOC_PAGES = {"animation": "animation", "appearance": "appearance", "effects": "effects",
              "input": "input", "layout": "layout", "general": "configuration",
              "workspaces": "workspaces-configuration"}
_SECTION_NAMES = {
    "animation": tr_noop("Animations (details)"), "appearance": tr_noop("Appearance (details)"),
    "effects": tr_noop("Visual effects"), "general": tr_noop("General"),
    "hot_corners": tr_noop("Hot corners"), "input": tr_noop("Input devices (details)"),
    "layout": tr_noop("Layout (details)"), "overview": tr_noop("Overview"),
    "workspaces": tr_noop("Workspaces"),
}
_UNIT_SUFFIX = {"ms": "ms", "px": "px", "s": "s", "pct": "%", "percent": "%"}
_UNIT_WORDS = {"ms": tr_noop("milliseconds"), "px": tr_noop("pixels"), "s": tr_noop("seconds"),
               "pct": tr_noop("percent"), "percent": tr_noop("percent")}
_docs_mem: dict = {}


def _section_name(top: str) -> str:
    return tr(_SECTION_NAMES[top]) if top in _SECTION_NAMES else top.replace("_", " ").capitalize()


def _humanize(path: str, drop: int = 1) -> str:
    """appearance.blur.passes_ms → "Blur › Passes (ms)" (the first `drop` segments are the group title)."""
    parts = path.split(".")
    keep = parts[drop:] or parts[-1:]
    out = []
    for i, seg in enumerate(keep):
        seg = seg.replace("-", "_")
        words = seg.split("_")
        unit = ""
        if i == len(keep) - 1 and len(words) > 1 and words[-1] in _UNIT_SUFFIX:
            unit = " (" + _UNIT_SUFFIX[words.pop()] + ")"
        text = " ".join(words)
        out.append(text[:1].upper() + text[1:] + unit)
    return " › ".join(out)


def _unit_word(path: str) -> str:
    words = path.rsplit(".", 1)[-1].replace("-", "_").split("_")
    if words[-1] in _UNIT_WORDS:
        return tr(_UNIT_WORDS[words[-1]])
    if {"duration", "timeout", "delay"} & set(words):
        return tr(_UNIT_WORDS["ms"])
    return ""


def _fmt(v) -> str:
    return ("%g" % v) if isinstance(v, float) else str(v)


def _auto_desc(kind: str, o: dict) -> str:
    """What the schema itself tells us: kind of value, unit, range, default."""
    d = o.get("default")
    has_d = "default" in o and not isinstance(d, (dict, list))
    if kind == "bool":
        s = tr("On or off.")
        if isinstance(d, bool):
            s += " " + tr("Default: {d}.").format(d=tr("on") if d else tr("off"))
        return s
    if kind in ("int", "float"):
        unit = _unit_word(str(o.get("path", "")))
        s = tr("A number in {unit}").format(unit=unit) if unit else tr("A number")
        lo, hi = o.get("min"), o.get("max")
        if _is_num(lo) and _is_num(hi):
            s += tr(", from {lo} to {hi}").format(lo=_fmt(lo), hi=_fmt(hi))
        s += "."
        if has_d:
            s += " " + tr("Default: {d}.").format(d=_fmt(d))
        return s
    if kind == "choice":
        s = tr("One of: {values}.").format(values=", ".join(str(v) for v in o.get("values", [])))
        if has_d:
            s += " " + tr("Default: {d}.").format(d=d)
        return s
    s = tr("Text.")
    if has_d and d != "":
        s += " " + tr("Default: {d}.").format(d=d)
    return s


def option_docs() -> dict:
    """path -> {"d": description, "u": url} from umbriel-option-docs.json, written by
    scripts/sync-umbriel-docs.py (read next to this file, or in the state dir). Empty if never generated."""
    if "v" in _docs_mem:
        return _docs_mem["v"]
    out: dict = {}
    for p in (Path(__file__).resolve().parent / "umbriel-option-docs.json", state_dir() / "umbriel-option-docs.json"):
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw.get("options"), dict):
                out.update(raw["options"])
        except (OSError, ValueError, AttributeError):
            continue
    _docs_mem["v"] = out
    return out


def _doc_url(path: str) -> str:
    u = (option_docs().get(path) or {}).get("u")
    if u:
        return u
    top = path.split(".")[0]
    return _DOCS_BASE + _DOC_PAGES.get(top, "configuration") + "/"


def _doc_desc(path: str) -> str:
    return str((option_docs().get(path) or {}).get("d") or "")


# ── Long tail for Niri and MangoWC: neither binary has a schema, so scripts/sync-niri-options.py and
# scripts/sync-mango-options.py write niri-options.json / mango-options.json from the revisions
# flake.lock pins (names, types, defaults). Plain-language text below is ours; the rest of the
# options get the automatic "kind of value, range, default" line.
_NIRI_WIKI = "https://github.com/YaLTeR/niri/wiki/Configuration:-"
_NIRI_PAGES = {"input": "Input", "layout": "Layout", "animations": "Animations", "gestures": "Gestures"}
_MANGO_WIKI = "https://github.com/DreamMaoMao/mango/wiki/"
_NIRI_SECTIONS = {
    "input.keyboard": tr_noop("Keyboard"), "input.mouse": tr_noop("Mouse"), "input.touchpad": tr_noop("Touchpad"),
    "input.trackpoint": tr_noop("Trackpoint"), "input.trackball": tr_noop("Trackball"),
    "input.touch": tr_noop("Touchscreen"), "input.tablet": tr_noop("Drawing tablet"),
    "input": tr_noop("Input devices (details)"), "layout": tr_noop("Layout (details)"),
    "cursor": tr_noop("Cursor"), "animations": tr_noop("Animations (details)"), "overview": tr_noop("Overview"),
    "gestures": tr_noop("Gestures"), "hotkey-overlay": tr_noop("Shortcut popup"), "clipboard": tr_noop("Clipboard"),
    "config-notification": tr_noop("Config notification"), "blur": tr_noop("Blur"),
    "recent-windows": tr_noop("Recent windows"), "screenshot": tr_noop("Screenshots"), "general": tr_noop("General"),
}
_MANGO_SECTIONS = {
    "effects": tr_noop("Visual effects"), "animation": tr_noop("Animations (details)"),
    "overview": tr_noop("Overview and hot corner"), "layout": tr_noop("Layout (details)"),
    "colors": tr_noop("Colors"), "input": tr_noop("Input devices (details)"),
    "behavior": tr_noop("Focus and floating windows"), "other": tr_noop("Other options"),
}
_MANGO_RULES = (
    (r"^(blur|shadow|layer_shadow|dim_|focused_opacity|unfocused_opacity|border_radius|no_radius)", "effects"),
    (r"^(animation|layer_animations|tag_animation|zoom_|fade_)", "animation"),
    (r"^(workspace_overview|overview_|overcircle|hotarea|enable_hotarea|title_message)", "overview"),
    (r"^(scroller|edge_scroller|dwindle|monocle|deck|new_is_master|default_master|smart_gaps|no_border|gap_|tag_num|scratchpad)", "layout"),
    (r"_color$", "colors"),
    (r"^(trackpad|mouse|tap_|disable_trackpad|drag_lock|swipe|axis_bind|repeat|xkb|numlock|cursor)", "input"),
    (r"^(focus|sloppy|warp|enable_floating|snap|float|idle_inhibit)", "behavior"),
)
_MANGO_SKIP = {"bind", "mousebind", "axisbind", "gesturebind", "switchbind", "windowrule", "monitorrule",
               "tag_rule", "layer_rule", "env", "exec", "exec-once", "keymode"}

NIRI_DESCS = {
    "input.touchpad.dwtp": tr_noop("Ignores the touchpad while you use the trackpoint."),
    "input.touchpad.disabled-on-external-mouse": tr_noop("Turns the touchpad off while an external mouse is connected."),
    "input.touchpad.middle-emulation": tr_noop("Pressing the left and right buttons together acts as a middle click."),
    "input.touchpad.drag": tr_noop("Tap, then drag, to move things."),
    "input.touchpad.drag-lock": tr_noop("Keeps a tap-drag going for a moment after you lift your finger."),
    "input.touchpad.left-handed": tr_noop("Swaps the left and right buttons."),
    "input.touchpad.accel-profile": tr_noop("Flat: constant speed. Adaptive: faster movements go further."),
    "input.touchpad.click-method": tr_noop("How a click is read: by areas at the bottom of the touchpad, or by the number of fingers."),
    "input.touchpad.scroll-method": tr_noop("How the touchpad scrolls: with two fingers, along the edge, or with a button held."),
    "input.touchpad.tap-button-map": tr_noop("Which button a tap with one, two or three fingers gives."),
    "input.mouse.natural-scroll": tr_noop("Natural scrolling for the mouse wheel."),
    "input.mouse.accel-speed": tr_noop("Mouse pointer speed, from -1 (slowest) to 1 (fastest)."),
    "input.mouse.left-handed": tr_noop("Swaps the left and right buttons."),
    "input.trackpoint.natural-scroll": tr_noop("Natural scrolling for the trackpoint."),
    "layout.focus-ring.width": tr_noop("Thickness of the ring drawn around the focused window."),
    "layout.border.width": tr_noop("Thickness of the border drawn around windows."),
    "layout.empty-workspace-above-first": tr_noop("Keeps an empty workspace above the first one."),
    "layout.default-column-display": tr_noop("How columns show their windows by default: stacked normally, or as tabs."),
    "cursor.hide-after-inactive-ms": tr_noop("Hides the pointer after this many milliseconds without moving."),
    "hotkey-overlay.hide-not-bound": tr_noop("Hides the actions that have no shortcut from the shortcut popup."),
    "clipboard.disable-primary": tr_noop("Turns off the primary (middle-click) clipboard."),
    "config-notification.disable-failed": tr_noop("Doesn't show a notification when the config fails to load."),
    "overview.zoom": tr_noop("How far the overview zooms the workspaces out."),
}
MANGO_DESCS = {
    "blur_layer": tr_noop("Also blurs what is behind panels and menus."),
    "blur_optimized": tr_noop("Caches the blurred background to use less of the graphics card."),
    "blur_params_noise": tr_noop("Amount of noise added to the blurred background."),
    "blur_params_brightness": tr_noop("Brightness applied to the blurred background."),
    "blur_params_contrast": tr_noop("Contrast applied to the blurred background."),
    "blur_params_saturation": tr_noop("Color saturation applied to the blurred background."),
    "layer_shadows": tr_noop("Shadows under panels and menus."),
    "shadow_only_floating": tr_noop("Draws shadows only under floating windows."),
    "shadows_blur": tr_noop("Softness of the window shadows."),
    "shadows_position_x": tr_noop("Horizontal offset of the window shadows."),
    "shadows_position_y": tr_noop("Vertical offset of the window shadows."),
    "shadows_color": tr_noop("Color of the window shadows, as 0xRRGGBBAA."),
    "dim_enable": tr_noop("Overlays a color on windows to dim them."),
    "layer_animations": tr_noop("Animations for panels and menus."),
    "animation_fade_in": tr_noop("Fades windows in as they open."),
    "animation_fade_out": tr_noop("Fades windows out as they close."),
    "animation_type_open": tr_noop("Style of the window opening animation."),
    "animation_type_close": tr_noop("Style of the window closing animation."),
    "animation_duration_focus": tr_noop("How long the focus change animation lasts, in milliseconds."),
    "fade_in_begin_opacity": tr_noop("Opacity a window starts from when it fades in."),
    "fade_out_begin_opacity": tr_noop("Opacity a window starts from when it fades out."),
    "zoom_initial_ratio": tr_noop("Size a window starts from in the zoom animation (1 = full size)."),
    "scroller_focus_center": tr_noop("Keeps the focused window centered in the scroller layout."),
    "default_master_count": tr_noop("Number of main windows by default."),
    "enable_hotarea": tr_noop("Turns on the hot corner."),
    "hotarea_size": tr_noop("Size of the hot corner area, in pixels."),
    "hotarea_disable_on_fullscreen": tr_noop("Turns the hot corner off while a window is fullscreen."),
    "overview_gap_inner": tr_noop("Space between windows in the overview, in pixels."),
    "overview_gap_outer": tr_noop("Margin around the overview, in pixels."),
    "workspace_overview_border_width": tr_noop("Border width in the workspace overview, in pixels."),
    "workspace_overview_gap": tr_noop("Space between workspaces in the overview, in pixels."),
    "workspace_overview_scroll_direction": tr_noop("Direction in which the workspace overview scrolls."),
    "focus_cross_tag": tr_noop("Lets focus moves by direction go to another workspace."),
    "idle_inhibit_ignore_visible": tr_noop("Only counts windows that are visible when keeping the screen on."),
    "disable_trackpad": tr_noop("Turns the touchpad off."),
    "tap_and_drag": tr_noop("Tap, then drag, to move things."),
    "drag_lock": tr_noop("Keeps a tap-drag going for a moment after you lift your finger."),
    "trackpad_left_handed": tr_noop("Swaps the left and right touchpad buttons."),
    "trackpad_middle_button_emulation": tr_noop("Pressing both touchpad buttons together acts as a middle click."),
    "xkb_rules_layout": tr_noop("Keyboard layout, for example us or fr."),
    "scratchpad_width_ratio": tr_noop("Share of the screen width a scratchpad window takes."),
    "scratchpad_height_ratio": tr_noop("Share of the screen height a scratchpad window takes."),
    "root_color": tr_noop("Background color behind windows, as 0xRRGGBBAA."),
    "border_color": tr_noop("Border color of windows without focus, as 0xRRGGBBAA."),
    "focus_color": tr_noop("Border color of the focused window, as 0xRRGGBBAA."),
    "urgent_color": tr_noop("Border color of a window asking for attention, as 0xRRGGBBAA."),
    "scratchpad_color": tr_noop("Border color of scratchpad windows, as 0xRRGGBBAA."),
    "maximized_screen_color": tr_noop("Border color of a maximized window, as 0xRRGGBBAA."),
}


def _json_options(name: str) -> dict:
    """The "options" table of a generated JSON (next to this file, or in the state dir)."""
    k = "j:" + name
    if k not in _docs_mem:
        out: dict = {}
        for p in (Path(__file__).resolve().parent / name, state_dir() / name):
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(raw.get("options"), dict):
                    out.update(raw["options"])
            except (OSError, ValueError, AttributeError):
                continue
        _docs_mem[k] = out
    return _docs_mem[k]


def _extra_bounds(kind: str, d, key: str) -> tuple:
    """(lo, hi, step) for a long-tail number, guessed from its name and default."""
    leaf = key.rsplit(".", 1)[-1].replace("-", "_")
    num = isinstance(d, (int, float)) and not isinstance(d, bool)
    if "accel_speed" in leaf:
        return -1.0, 1.0, 0.1
    if kind == "int":
        if {"duration", "delay", "timeout", "interval", "ms"} & set(leaf.split("_")):
            return 0, 60000, 10
        return 0, max(200, int(abs(d)) * 10) if num else 200, 1
    if (num and 0 <= d <= 1) or {"opacity", "ratio", "proportion", "factor"} & set(leaf.split("_")):
        return 0.0, 1.0, 0.05
    hi = max(10.0, abs(float(d)) * 10) if num else 100.0
    return (-hi if "offset" in leaf or leaf in ("x", "y") else 0.0), hi, 0.1


def _niri_extra(known: set) -> list:
    out: list = []
    for path, o in _json_options("niri-options.json").items():
        if path in known or "custom-shader" in path or o.get("kind") not in ("bool", "int", "float", "text", "choice"):
            continue
        parts = path.split(".")
        sec = ".".join(parts[:2]) if parts[0] == "input" and len(parts) >= 3 else (parts[0] if len(parts) >= 2 else "general")
        gid = "all:" + sec
        GROUPS.setdefault(gid, tr(_NIRI_SECTIONS[sec]) if sec in _NIRI_SECTIONS else sec.rsplit(".", 1)[-1].replace("-", " ").capitalize())
        kind, d = o["kind"], o.get("default")
        lo = hi = None
        step = 1
        if kind in ("int", "float"):
            lo, hi, step = _extra_bounds(kind, d, path)
        sp = Setting("x:" + path, gid, _humanize(path, 2 if parts[0] == "input" and len(parts) >= 3 else min(1, len(parts) - 1)),
                     kind, path, lo, hi, step, choices=o.get("choices") or (), kdl=tuple(parts), default=d)
        sp.desc = tr(NIRI_DESCS[path]) if path in NIRI_DESCS else _auto_desc(
            kind, {"path": path, "default": d, "min": lo, "max": hi, "values": o.get("choices", [])})
        sp.doc_url = _NIRI_WIKI + _NIRI_PAGES.get(parts[0], "Miscellaneous")
        out.append(sp)
    return out


def _mango_extra(live: dict, known: set) -> list:
    opts = dict(_json_options("mango-options.json"))
    for k, vals in live.items():          # keys of your config the list doesn't know: a newer mango
        if k in opts or k in _MANGO_SKIP or len(vals) != 1 or not _KEY_OK.fullmatch(k):
            continue
        v = vals[0].strip()
        opts[k] = ({"kind": "int", "default": int(v)} if re.fullmatch(r"-?\d+", v)
                   else {"kind": "float", "default": float(v)} if re.fullmatch(r"-?\d*\.\d+", v)
                   else {"kind": "text", "default": v})
    out: list = []
    for key in sorted(opts):
        o = opts[key]
        if key in known or key in _MANGO_SKIP or o.get("kind") not in ("bool", "int", "float", "text", "choice"):
            continue
        sec = next((sid for pat, sid in _MANGO_RULES if re.search(pat, key)), "other")
        gid = "all:" + sec
        GROUPS.setdefault(gid, tr(_MANGO_SECTIONS[sec]))
        kind, d = o["kind"], o.get("default")
        lo = hi = None
        step = 1
        if kind in ("int", "float"):
            lo, hi, step = _extra_bounds(kind, d, key)
        sp = Setting("x:" + key, gid, _humanize(key), kind, key, lo, hi, step, choices=o.get("choices") or (),
                     keys=(key,), as_int=(kind == "bool"), default=d)
        sp.desc = tr(MANGO_DESCS[key]) if key in MANGO_DESCS else _auto_desc(
            kind, {"path": key, "default": d, "min": lo, "max": hi, "values": o.get("choices", [])})
        sp.doc_url = _MANGO_WIKI
        out.append(sp)
    return out


def _schema_desc(o: dict) -> str:
    """First line of the option's own documentation, if the schema carries one."""
    for k in ("description", "doc", "help", "summary"):
        v = o.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip().splitlines()[0]
    return ""


def _from_schema(s: "Setting", o: dict) -> "Setting":
    """Curated setting `s` re-typed / re-ranged / re-defaulted from schema option `o`."""
    kind = _schema_kind(o)
    if kind is None:
        return s
    a = copy.copy(s)
    a.desc = s.desc or _schema_desc(o) or _doc_desc(s.path)  # ours (translated) first
    a.doc_url = _doc_url(s.path)
    a.kind = kind
    if kind == "choice":
        a.choices = tuple(str(v) for v in o["values"])
    elif kind in ("int", "float"):
        lo, hi = o.get("min"), o.get("max")
        if _is_num(lo) and _is_num(hi):
            a.lo, a.hi = lo, hi
        elif a.lo is None or s.kind != kind:
            a.lo, a.hi = _num_bounds(o.get("default") if _is_num(o.get("default")) else 0)
        a.step = s.step if s.kind == kind else (1 if kind == "int" else 0.1)
    if "default" in o and not isinstance(o["default"], (dict, list)):
        a.default = o["default"]
    return a


_SCHEMA_SKIP_TOP = _SKIP_TOP | {"drm", "events", "global_shortcuts", "idle", "screencast"}


def _discover_schema(opts: dict, known: set) -> list:
    out: list = []
    for path in sorted(opts):
        if path in known or "[" in path or "<" in path:
            continue
        top = path.split(".")[0]
        if top in _SCHEMA_SKIP_TOP or not all(_KEY_OK.fullmatch(x) for x in path.split(".")):
            continue
        o = opts[path]
        kind = _schema_kind(o)
        if kind is None:
            continue
        gid = "all:" + top
        GROUPS.setdefault(gid, _section_name(top))
        sp = Setting("x:" + path, gid, _humanize(path), kind, path)
        a = _from_schema(sp, o)
        if not a.desc:  # no official text for it: at least say what kind of value it takes
            a.desc = _auto_desc(a.kind, dict(o, path=path))
        out.append(a)
    return out


UMBRIEL_SETTINGS = [
    _S("gap", "look", tr_noop("Gap between windows (px)"), "int", "layout.gap", 0, 60),
    _S("corner", "look", tr_noop("Corner radius (px)"), "int", "appearance.corner_radius", 0, 40),
    _S("blur", "look", tr_noop("Blur"), "bool", "appearance.blur.enabled"),
    _S("blur_passes", "look", tr_noop("Blur: passes"), "int", "appearance.blur.passes", 1, 8),
    _S("shadow", "look", tr_noop("Window shadows"), "bool", "appearance.shadow.enabled"),
    _S("title_mode", "titlebar", tr_noop("Title bar with window buttons"), "choice", "appearance.title_bar.mode", choices=("off", "negotiated", "on", "forced"), default="off"),
    _S("no_csd", "titlebar", tr_noop("Prefer server-side decorations"), "bool", "appearance.prefer_no_csd"),
    _S("title_side", "titlebar", tr_noop("Button side"), "choice", "appearance.title_bar.button_position", choices=("left", "right"), default="right"),
    _S("title_align", "titlebar", tr_noop("Title position"), "choice", "appearance.title_bar.title_align", choices=("left", "center", "right"), default="left"),
    _S("title_height", "titlebar", tr_noop("Title bar height (px)"), "int", "appearance.title_bar.height", 16, 64, default=28),
    _S("title_glyph", "titlebar", tr_noop("Title bar button symbols"), "choice", "appearance.title_bar.button_glyph", choices=("always", "hover", "never"), default="hover"),
    _S("title_button_bg", "titlebar", tr_noop("Coloured button backgrounds"), "bool", "appearance.title_bar.button_background", default=True),
    _S("layout", "layout", tr_noop("Default layout"), "choice", "layout.mode", choices=("scrolling", "dwindle", "master", "stacking")),
    _S("center", "layout", tr_noop("Center the focused column"), "choice", "layout.scrolling.center_focused", choices=("never", "always", "on_overflow")),
    _S("col_width", "layout", tr_noop("Default column width"), "float", "layout.scrolling.default_extent_fraction", 0.2, 1.0, 0.05),
    _S("master_width", "layout", tr_noop("Master area width"), "float", "layout.master.default_width_fraction", 0.2, 0.8, 0.05),
    _S("anim", "anim", tr_noop("Animations"), "bool", "animation.enabled"),
    _S("dim_unfocused", "look", tr_noop("Darken unfocused windows"), "float", "animation.dim_unfocused.dim", 0.0, 0.8, 0.05, default=0.0),
    _S("focus_fade", "anim", tr_noop("Fade window opacity and blur on focus change"), "bool", "animation.windows_opacity.enabled", default=True),
    _S("tap", "input", tr_noop("Tap to click (touchpad)"), "bool", "input.touchpad.tap"),
    _S("natural", "input", tr_noop("Natural scrolling (touchpad)"), "bool", "input.touchpad.natural_scroll"),
    _S("accel", "input", tr_noop("Mouse acceleration"), "choice", "input.mouse.accel_profile", choices=("flat", "adaptive")),
    # Umbriel: string since the focus rework ("off" | "sloppy" | "always"), no longer a bool.
    _S("follow", "input", tr_noop("Focus follows mouse"), "choice", "input.focus.follows_mouse", choices=("off", "sloppy", "always"), default="off"),
    _S("hide_typing", "input", tr_noop("Hide the cursor while typing"), "bool", "input.cursor.hide_when_typing"),
    _S("cursor_size", "input", tr_noop("Cursor size"), "int", "input.cursor.size", 16, 64),
    _S("cursor_theme", "input", tr_noop("Cursor theme"), "text", "input.cursor.theme"),
    _S("activate", "behavior", tr_noop("Focus windows that ask for attention"), "bool", "general.focus_on_activate"),
    _S("switcher", "behavior", tr_noop("Umbriel window switcher style"), "choice", "overview.switcher.style", choices=("carousel", "grid", "compact", "icons"), default="carousel"),
    _S("back_forth", "behavior", tr_noop("Workspace back-and-forth"), "bool", "workspaces.back_and_forth"),
    _S("cheatsheet", "behavior", tr_noop("Shortcut cheatsheet at startup"), "bool", "general.show_cheatsheet"),
]

MANGO_SETTINGS = [
    _S("gap_inner", "look", tr_noop("Gap between windows (px)"), "int", "", 0, 40, keys=("gap_inner_horizontal", "gap_inner_vertical")),
    _S("gap_outer", "look", tr_noop("Outer margin (px)"), "int", "", 0, 60, keys=("gap_outer_horizontal", "gap_outer_vertical")),
    _S("border", "look", tr_noop("Border width (px)"), "int", "", 0, 10, keys=("border_px",)),
    _S("corner", "look", tr_noop("Corner radius (px)"), "int", "", 0, 40, keys=("border_radius",)),
    _S("blur", "look", tr_noop("Blur"), "bool", "", keys=("blur",), as_int=True),
    _S("blur_radius", "look", tr_noop("Blur: radius"), "int", "", 1, 30, keys=("blur_params_radius",)),
    _S("shadows", "look", tr_noop("Window shadows"), "bool", "", keys=("shadows",), as_int=True),
    _S("unfocused", "look", tr_noop("Unfocused window opacity"), "float", "", 0.3, 1.0, 0.05, keys=("unfocused_opacity",)),
    _S("focused", "look", tr_noop("Focused window opacity"), "float", "", 0.3, 1.0, 0.05, keys=("focused_opacity",)),
    _S("smart_gaps", "layout", tr_noop("No gaps with a single window"), "bool", "", keys=("smart_gaps",), as_int=True),
    _S("no_border_single", "layout", tr_noop("No border with a single window"), "bool", "", keys=("no_border_when_single",), as_int=True),
    _S("master_factor", "layout", tr_noop("Master area width"), "float", "", 0.2, 0.8, 0.05, keys=("default_master_factor",)),
    _S("scroller_width", "layout", tr_noop("Default scroller width"), "float", "", 0.2, 1.0, 0.05, keys=("scroller_default_proportion",)),
    _S("anim", "anim", tr_noop("Animations"), "bool", "", keys=("animations",), as_int=True),
    _S("tap", "input", tr_noop("Tap to click (touchpad)"), "bool", "", keys=("tap_to_click",), as_int=True),
    _S("natural", "input", tr_noop("Natural scrolling (touchpad)"), "bool", "", keys=("trackpad_natural_scrolling",), as_int=True),
    _S("follow", "input", tr_noop("Focus follows mouse"), "bool", "", keys=("sloppy_focus",), as_int=True),
    _S("warp", "input", tr_noop("Cursor follows focus"), "bool", "", keys=("warp_cursor",), as_int=True),
    _S("numlock", "input", tr_noop("Num Lock on at startup"), "bool", "", keys=("numlock_on",), as_int=True),
    _S("repeat_rate", "input", tr_noop("Key repeat rate (per second)"), "int", "", 10, 80, keys=("repeat_rate",)),
    _S("repeat_delay", "input", tr_noop("Key repeat delay (ms)"), "int", "", 150, 1000, 50, keys=("repeat_delay",)),
    _S("cursor_size", "input", tr_noop("Cursor size"), "int", "", 16, 64, keys=("cursor_size",)),
    _S("cursor_theme", "input", tr_noop("Cursor theme"), "text", "", keys=("cursor_theme",)),
    _S("shadow_size", "look", tr_noop("Shadow size (px)"), "int", "", 0, 60, keys=("shadows_size",)),
    _S("blur_passes", "look", tr_noop("Blur: passes"), "int", "", 1, 8, keys=("blur_params_num_passes",)),
    _S("no_radius_single", "look", tr_noop("Square corners with a single window"), "bool", "", keys=("no_radius_when_single",), as_int=True),
    _S("new_is_master", "layout", tr_noop("New windows become the master"), "bool", "", keys=("new_is_master",), as_int=True),
    _S("anim_open", "anim", tr_noop("Window opening animation (ms)"), "int", "", 0, 2000, 10, keys=("animation_duration_open",)),
    _S("anim_close", "anim", tr_noop("Window closing animation (ms)"), "int", "", 0, 2000, 10, keys=("animation_duration_close",)),
    _S("anim_move", "anim", tr_noop("Window move animation (ms)"), "int", "", 0, 2000, 10, keys=("animation_duration_move",)),
    _S("anim_tag", "anim", tr_noop("Workspace switch animation (ms)"), "int", "", 0, 2000, 10, keys=("animation_duration_tag",)),
    _S("anim_type", "anim", tr_noop("Window animation style"), "choice", "", choices=("slide", "zoom"), keys=("animation_type_open", "animation_type_close")),
    _S("dwt", "input", tr_noop("Disable touchpad while typing"), "bool", "", keys=("trackpad_disable_while_typing",), as_int=True),
    _S("natural_mouse", "input", tr_noop("Natural scrolling (mouse)"), "bool", "", keys=("mouse_natural_scrolling",), as_int=True),
    _S("focus_activate", "behavior", tr_noop("Focus windows that ask for attention"), "bool", "", keys=("focus_on_activate",), as_int=True),
    _S("focus_cross_monitor", "behavior", tr_noop("Focus can cross to another monitor"), "bool", "", keys=("focus_cross_monitor",), as_int=True),
    _S("idle_fullscreen", "behavior", tr_noop("Keep the screen on in fullscreen"), "bool", "", keys=("idle_inhibit_when_fullscreen",), as_int=True),
    _S("float_snap", "behavior", tr_noop("Floating windows snap to edges"), "bool", "", keys=("enable_floating_snap",), as_int=True),
    _S("snap_distance", "behavior", tr_noop("Snap distance (px)"), "int", "", 0, 100, keys=("snap_distance",)),
]

NIRI_SETTINGS = [
    _S("gaps", "look", tr_noop("Gap between windows (px)"), "int", "layout.gaps", 0, 60, kdl=("layout", "gaps")),
    _S("no_csd", "look", tr_noop("Prefer server-side decorations"), "bool", "prefer-no-csd", kdl=("prefer-no-csd",)),
    _S("center", "layout", tr_noop("Center the focused column"), "choice", "layout.center-focused-column", choices=("never", "always", "on-overflow"), kdl=("layout", "center-focused-column")),
    _S("anim", "anim", tr_noop("Animations"), "bool", "animations.enable", kdl=("animations", "off"), invert=True),
    _S("slowdown", "anim", tr_noop("Animation slowdown (×)"), "float", "animations.slowdown", 0.1, 5.0, 0.1, kdl=("animations", "slowdown")),
    _S("tap", "input", tr_noop("Tap to click (touchpad)"), "bool", "input.touchpad.tap", kdl=("input", "touchpad", "tap")),
    _S("natural", "input", tr_noop("Natural scrolling (touchpad)"), "bool", "input.touchpad.natural-scroll", kdl=("input", "touchpad", "natural-scroll")),
    _S("accel", "input", tr_noop("Mouse acceleration"), "choice", "input.mouse.accel-profile", choices=("flat", "adaptive"), kdl=("input", "mouse", "accel-profile")),
    _S("follow", "input", tr_noop("Focus follows mouse"), "bool", "input.focus-follows-mouse.enable", kdl=("input", "focus-follows-mouse")),
    _S("numlock", "input", tr_noop("Num Lock on at startup"), "bool", "input.keyboard.numlock", kdl=("input", "keyboard", "numlock")),
    _S("cursor_size", "input", tr_noop("Cursor size"), "int", "cursor.size", 16, 64, kdl=("cursor", "xcursor-size")),
    _S("cursor_theme", "input", tr_noop("Cursor theme"), "text", "cursor.theme", kdl=("cursor", "xcursor-theme")),
    _S("back_forth", "behavior", tr_noop("Workspace back-and-forth"), "bool", "input.workspace-auto-back-and-forth", kdl=("input", "workspace-auto-back-and-forth")),
    # niri-flake has no `gestures.hot-corners.enable`: the corners are booleans of a submodule, and
    # niri's own default is "top-left on" (hence default=True when the config doesn't mention it).
    _S("hot_corner", "behavior", tr_noop("Hot corner (overview)"), "bool", "gestures.hot-corners.top-left", kdl=("gestures", "hot-corners", "top-left"), default=True),
    _S("hotkey_overlay", "behavior", tr_noop("Hide the shortcut overlay at startup"), "bool", "hotkey-overlay.skip-at-startup", kdl=("hotkey-overlay", "skip-at-startup")),
    _S("focus_ring", "look", tr_noop("Focus ring width (px)"), "int", "layout.focus-ring.width", 0, 20, kdl=("layout", "focus-ring", "width")),
    _S("always_center", "layout", tr_noop("Center a lone column"), "bool", "layout.always-center-single-column", kdl=("layout", "always-center-single-column")),
    _S("dwt", "input", tr_noop("Disable touchpad while typing"), "bool", "input.touchpad.dwt", kdl=("input", "touchpad", "dwt")),
    _S("accel_speed", "input", tr_noop("Touchpad speed"), "float", "input.touchpad.accel-speed", -1.0, 1.0, 0.1, kdl=("input", "touchpad", "accel-speed")),
    _S("repeat_rate", "input", tr_noop("Key repeat rate (per second)"), "int", "input.keyboard.repeat-rate", 10, 80, kdl=("input", "keyboard", "repeat-rate")),
    _S("repeat_delay", "input", tr_noop("Key repeat delay (ms)"), "int", "input.keyboard.repeat-delay", 150, 1000, 50, kdl=("input", "keyboard", "repeat-delay")),
    _S("hide_typing", "input", tr_noop("Hide the cursor while typing"), "bool", "cursor.hide-when-typing", kdl=("cursor", "hide-when-typing")),
]


# ───────────────────────── KDL (just what niri configs use) ─────────────────────────

class KdlError(ValueError):
    pass


class Node:
    __slots__ = ("name", "args", "props", "children")

    def __init__(self, name: str):
        self.name = name
        self.args: list = []
        self.props: dict = {}
        self.children: list[Node] = []

    def child(self, name: str):
        return next((c for c in self.children if c.name == name), None)

    def __repr__(self) -> str:  # debugging aid
        return f"Node({self.name!r}, {self.args!r}, {self.props!r}, {len(self.children)} children)"


_BARE_STOP = set(' \t\r\n{}();[]=",\\')


class _Kdl:
    def __init__(self, text: str):
        self.s = text
        self.i = 0

    def peek(self, k: int = 0) -> str:
        j = self.i + k
        return self.s[j] if j < len(self.s) else ""

    def skip_space(self, newlines: bool) -> None:
        s = self.s
        while self.i < len(s):
            c = s[self.i]
            if c in " \t\ufeff":
                self.i += 1
            elif c in "\r\n":
                if not newlines:
                    return
                self.i += 1
            elif c == "\\" and self.peek(1) in ("\n", "\r"):  # line continuation
                self.i += 2
                if self.peek() == "\n" and s[self.i - 1] == "\r":
                    self.i += 1
            elif c == "/" and self.peek(1) == "/":
                while self.i < len(s) and s[self.i] not in "\r\n":
                    self.i += 1
            elif c == "/" and self.peek(1) == "*":
                depth, self.i = 1, self.i + 2
                while self.i < len(s) and depth:
                    if s.startswith("/*", self.i):
                        depth, self.i = depth + 1, self.i + 2
                    elif s.startswith("*/", self.i):
                        depth, self.i = depth - 1, self.i + 2
                    else:
                        self.i += 1
            else:
                return

    def string(self) -> str:
        s = self.s
        if s[self.i] == "r" or s[self.i] == "#":  # raw string r#"..."#
            j = self.i + (1 if s[self.i] == "r" else 0)
            h = 0
            while s[j] == "#":
                h, j = h + 1, j + 1
            if s[j] != '"':
                raise KdlError("bad raw string")
            end = s.find('"' + "#" * h, j + 1)
            if end < 0:
                raise KdlError("unterminated raw string")
            self.i = end + 1 + h
            return s[j + 1:end]
        self.i += 1
        out = []
        esc = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "s": " "}
        while self.i < len(s):
            c = s[self.i]
            if c == '"':
                self.i += 1
                return "".join(out)
            if c == "\\":
                n = s[self.i + 1]
                if n == "u" and s[self.i + 2] == "{":
                    e = s.index("}", self.i)
                    out.append(chr(int(s[self.i + 3:e], 16)))
                    self.i = e + 1
                    continue
                out.append(esc.get(n, n))
                self.i += 2
                continue
            out.append(c)
            self.i += 1
        raise KdlError("unterminated string")

    def bare(self) -> str:
        j = self.i
        while j < len(self.s) and self.s[j] not in _BARE_STOP:
            j += 1
        w = self.s[self.i:j]
        self.i = j
        return w

    @staticmethod
    def convert(word: str):
        if word in ("true", "#true"):
            return True
        if word in ("false", "#false"):
            return False
        if word in ("null", "#null"):
            return None
        try:
            return int(word, 0) if re.fullmatch(r"[+-]?(0x[0-9a-fA-F_]+|\d[\d_]*)", word) else float(word)
        except ValueError:
            return word

    def value(self):
        c = self.peek()
        if c == '"' or (c == "r" and self.peek(1) in ('"', "#")) or (c == "#" and self.peek(1) in ('"', "#")):
            return self.string()
        return self.convert(self.bare())

    def nodes(self, top: bool) -> list[Node]:
        out: list[Node] = []
        while True:
            self.skip_space(True)
            c = self.peek()
            if c == "":
                if not top:
                    raise KdlError("unexpected end of file")
                return out
            if c == "}":
                if top:
                    raise KdlError("unexpected }")
                self.i += 1
                return out
            if c == ";":
                self.i += 1
                continue
            drop = False
            if c == "/" and self.peek(1) == "-":
                self.i += 2
                self.skip_space(True)
                drop = True
            node = self.node()
            if not drop:
                out.append(node)

    def node(self) -> Node:
        c = self.peek()
        name = self.string() if c == '"' or (c == "r" and self.peek(1) in ('"', "#")) else self.bare()
        if not name:
            raise KdlError(f"bad node name at offset {self.i}")
        node = Node(name)
        while True:
            self.skip_space(False)
            c = self.peek()
            if c in ("", "\n", "\r", ";", "}"):
                if c == ";":
                    self.i += 1
                return node
            if c == "{":
                self.i += 1
                node.children = self.nodes(False)
                self.skip_space(False)
                if self.peek() == ";":
                    self.i += 1
                return node
            drop = False
            if c == "/" and self.peek(1) == "-":
                self.i += 2
                self.skip_space(False)
                drop = True
                if self.peek() == "{":
                    self.i += 1
                    self.nodes(False)
                    continue
            start = self.i
            if self.peek() == '"' or (self.peek() == "r" and self.peek(1) in ('"', "#")):
                first = self.string()
                quoted = True
            else:
                first = self.bare()
                quoted = False
            if self.peek() == "=":  # property
                self.i += 1
                v = self.value()
                if not drop:
                    node.props[first] = v
            else:
                self.i = start
                v = self.value()
                if not drop:
                    node.args.append(v)
            _ = quoted


def parse_kdl(text: str) -> list[Node]:
    return _Kdl(text).nodes(True)


# ───────────────────────── helpers shared by backends ─────────────────────────

def _fmt_refresh(mhz: float) -> str:
    return f"{mhz / 1000:.3f}"


def mode_from_string(mode: str) -> tuple[int, int, float | None]:
    m = re.fullmatch(r"(\d+)x(\d+)(?:@(\d+(?:\.\d+)?))?", mode.strip())
    if not m:
        raise ValueError(tr("Mode: use 2560x1440 or 2560x1440@240"))
    return int(m.group(1)), int(m.group(2)), float(m.group(3)) if m.group(3) else None


def _norm_mode(mode) -> str:
    """'2560x1440@240.000000' -> '2560x1440@240.000'."""
    m = re.fullmatch(r"(\d+)x(\d+)(?:@(\d+(?:\.\d+)?))?", str(mode))
    if not m:
        return str(mode)
    return f"{m.group(1)}x{m.group(2)}" + (f"@{float(m.group(3)):.3f}" if m.group(3) else "")


def _render(template: str, begin_comment: str, data: dict) -> str:
    js = nix_escape(json.dumps(data, indent=2, ensure_ascii=False))
    return template.format(begin=BEGIN, end=END, json=js, comment=begin_comment)


_HEAD = """\
    {begin} {comment}
    ({{ lib, ... }}:
      let
        data = builtins.fromJSON ''
{json}
        '';
"""


def _int_pair(v) -> list[int] | None:
    """[x, y] from a list/tuple/{x,y} (anything else -> None)."""
    try:
        if isinstance(v, dict):
            return [int(v["x"]), int(v["y"])]
        if isinstance(v, (list, tuple)) and len(v) == 2:
            return [int(v[0]), int(v[1])]
    except (KeyError, TypeError, ValueError):
        pass
    return None


def _runtime_extra(o: dict) -> dict:
    """Optional facts about a connected output, read defensively from whatever the
    compositor's CLI prints (missing keys are simply left out)."""
    info: dict = {}
    pos = _int_pair(o.get("position"))
    if pos is None and "x" in o and "y" in o:
        pos = _int_pair({"x": o["x"], "y": o["y"]})
    if pos is not None:
        info["position"] = pos
    if isinstance(o.get("scale"), (int, float)) and not isinstance(o.get("scale"), bool):
        info["scale"] = float(o["scale"])
    if isinstance(o.get("transform"), str):
        info["transform"] = o["transform"]
    label = " ".join(str(o[k]) for k in ("make", "model") if o.get(k)).strip()
    if label:
        info["label"] = label
    return info


class Backend:
    id = ""
    custom_name = ""           # file under modules/home/
    label = ""
    features = frozenset({"rules", "screens", "binds"})
    workspace_names = False    # can the app rename workspaces?
    binds_mode = "table"       # "table": whole table replaced · "keys": per-key overrides only
    binds_diff_key = "keybinds"        # overrides.<key> holding ONLY the changed/added binds ("keys" mode)
    binds_table_key = "keybinds"       # overrides.<key> holding the COMPLETE table (frozen)
    binds_table_fallback = False       # "keys" mode: may promote to a complete table when a
                                       # default bind is moved/deleted (Nix can't delete a key
                                       # from a merged attrset, only replace the whole table)
    can_delete_binds = True
    can_move_binds = True
    modifiers = ["Mod", "Super", "Ctrl", "Alt", "Shift"]
    placements = ("floating", "maximize", "fullscreen")
    blur_choices = (True, False)   # values offered besides "unchanged"
    capture_choices = ()           # block_capture window rule (screenshots / recordings); Umbriel only
    vrr_choices: tuple = ()        # values of the output's `vrr` offered by the Screens page
    ws_layout_modes: tuple = ()    # tiling modes selectable per workspace on the Screens page
    cli = ""

    # ── what the UIs show ──
    def key_help(self) -> str:
        return tr("e.g. Mod+Q, Mod+Shift+Return, XF86AudioMute")

    def action_help(self) -> str:
        return ""

    def compose_key(self, mods: list[str], key: str) -> str:
        return "+".join(mods + ([key] if key else []))

    def parse_key(self, raw: str) -> tuple[list[str], str]:
        parts = raw.strip().split("+")
        return parts[:-1], (parts[-1] if parts else "")

    def bind_action(self, v) -> str:
        return v if isinstance(v, str) else str(v.get("action", "")) if isinstance(v, dict) else str(v)

    def validate_bind(self, key: str, action: str) -> None:
        if not key.strip() or not action.strip():
            raise ValueError(tr("shortcut and action required"))

    def workspace_choices(self) -> list[tuple[str, object]]:
        return [(str(i), i) for i in range(1, 11)]

    # ── per-workspace tiling mode (backends with ws_layout_modes only) ──
    def ws_layout_default(self, live: dict, name: str) -> str:
        """Mode a workspace of output `name` gets when no workspace rule says otherwise."""
        return ""

    def ws_layout_rules(self, live: dict, name: str) -> dict[int, str]:
        """{position: mode} set by the live config's workspace rules on output `name`."""
        return {}

    def ws_layouts_effective(self, live: dict, ov: dict, name: str) -> dict[int, str]:
        """Live rules + the user's pending overrides, as {position: mode}."""
        return {}

    def ws_count(self, live: dict, cfg: dict, name: str) -> int:
        """How many workspace positions the Screens page lists for output `name`."""
        return 0

    # ── runtime ──
    def list_windows(self) -> list[dict]:
        return []

    def outputs_runtime(self) -> dict[str, dict]:
        """name -> {modes: ['2560x1440@240.000', ...], current: str|None,
        and when the compositor tells: position:[x,y], scale, transform, label}"""
        return {}

    # ── config ──
    def load_live(self) -> dict:
        return {}

    def effective_outputs(self, live: dict, ov: dict) -> dict[str, dict]:
        raise NotImplementedError

    def effective_binds(self, live: dict, ov: dict) -> dict:
        raise NotImplementedError

    def set_bind(self, table: dict, key: str, action: str, old_key: str | None = None) -> dict:
        raise NotImplementedError

    def preview_rule(self, rule: dict) -> str:
        raise NotImplementedError

    def render_block(self, data: dict) -> str:
        raise NotImplementedError

    # ── curated settings (see UMBRIEL_SETTINGS & co) ──
    def settings_catalog(self) -> list:
        return []

    def live_setting(self, live: dict, s):
        """Value the compositor runs with right now, or None when unknown."""
        return None

    def native_settings(self, values: dict) -> dict:
        return {}

    def _chosen(self, values: dict):
        return [s for s in self.settings_catalog() if s.id in values]

    def _can_judge(self) -> bool:
        return True

    def reconcile(self, data: dict) -> tuple[dict, list[str]]:
        """Fit the stored settings overrides to the current catalog: a value of the wrong
        type (the compositor changed it) or for a setting that is gone is dropped, with a
        message, instead of being forced into the config where it would break the build."""
        st = (data.get("overrides") or {}).get("settings")
        if not isinstance(st, dict) or not st:
            return data, []
        cat = {s.id: s for s in self.settings_catalog()}
        can_judge = self._can_judge()
        keep: dict = {}
        msgs: list[str] = []
        for sid, val in st.items():
            spec = cat.get(sid)
            if spec is None:
                if sid.startswith("x:") and not can_judge:      # no schema, no live config: can't judge
                    keep[sid] = val
                else:
                    msgs.append(tr("Setting “{sid}” no longer exists in the compositor config: "
                                   "your value was removed.").format(sid=sid))
                continue
            if not _fits(spec, val) and spec.kind in ("int", "float") and _is_num(val):
                val = int(round(val)) if spec.kind == "int" else float(val)
            try:
                if not _fits(spec, val):
                    raise ValueError
                keep[sid] = _coerce_setting(spec, val)
            except (TypeError, ValueError):
                msgs.append(tr("Setting “{title}” changed type in the compositor config: "
                               "your old value was removed.").format(title=spec.title))
        if keep == st and not msgs:
            return data, []
        new = copy.deepcopy(data)
        ov = new.setdefault("overrides", {})
        if keep:
            ov["settings"] = keep
        else:
            ov.pop("settings", None)
        if not ov:
            new.pop("overrides", None)
        return new, msgs


# ───────────────────────── Umbriel ─────────────────────────

PAD_ACTIONS = ("window-move-to-scratchpad", "scratchpad-toggle", "window-restore-from-scratchpad",
               "window-toggle-scratchpad", "scratchpad-focus-next", "scratchpad-window-show-next",
               "scratchpad-window-show-previous", "scratchpad-window-cycle", "scratchpad-window-cycle-previous")
PAD_LAYOUTS = ("", "scrolling", "dwindle", "master", "stacking")   # "" = not set


def pads_native(pads: list) -> dict:
    """Special workspaces -> the Umbriel settings Nix merges in: scratchpads, or (temporary)
    named workspaces that only exist while they are used."""
    entries, spaces, rules, binds = [], [], [], {}
    for p in pads:
        name = p.get("name")
        if not name:
            continue
        if p.get("temporary"):
            w: dict = {"name": name, "persistent": False}
            if p.get("output"):
                w["home_output"] = p["output"]
            if p.get("layout"):
                w["layout"] = {"mode": p["layout"]}
            if p.get("private"):
                w["block_capture"] = True
            spaces.append(w)
            if p.get("app_id"):
                rules.append({"match": {"app_id": p["app_id"]}, "default_workspace": name})
            if p.get("key"):
                binds[p["key"]] = f"workspace-switch {name}"
            if p.get("send_key"):
                binds[p["send_key"]] = f"window-move-to-workspace {name}"
            continue
        e: dict = {"name": name}
        if p.get("command"):
            e["spawn_when_empty"] = p["command"]
        if p.get("layout") in PAD_LAYOUTS[1:]:
            e["layout"] = {"mode": p["layout"]}
        for flag in ("sticky", "hide_when_empty"):
            if p.get(flag):
                e[flag] = True
        if p.get("non_modal"):
            e["modal"] = False
        entries.append(e)
        if p.get("app_id"):
            r: dict = {"match": {"app_id": p["app_id"]}, "default_scratchpad": name}
            if p.get("size"):
                r["default_floating_size"] = {"width": p["size"], "height": p["size"]}
            rules.append(r)
        if p.get("key"):
            binds[p["key"]] = f"scratchpad-toggle {name}"
        if p.get("send_key"):
            binds[p["send_key"]] = f"window-toggle-scratchpad {name}"
    out: dict = {}
    if entries:
        out["scratchpad"] = entries
    if spaces:
        out["workspace"] = spaces
    if rules:
        out["window_rule"] = rules
    if binds:
        out["keybinds"] = binds
    return out


class Umbriel(Backend):
    id = "umbriel"
    custom_name = "umbriel-custom.nix"
    label = "Umbriel"
    workspace_names = True
    binds_mode = "keys"
    binds_diff_key = "keybinds_set"    # per-key mkForce: only what the user changed/added
    binds_table_key = "keybinds"       # legacy / fallback: complete table (mkForce on all)
    binds_table_fallback = True
    capture_choices = (True, False)
    # "fullscreen" is the value the repo uses; "on"/"off" follow the same naming
    vrr_choices = ("off", "on", "fullscreen")
    ws_layout_modes = ("scrolling", "dwindle", "master", "stacking")
    cli = "umbriel"
    features = Backend.features | {"pads"}

    TEMPLATE = _HEAD + """\
        ov = data.overrides or {{ }};
        n = data.native or {{ }};
        pads = n.keybinds or {{ }};
      in
      {{
        # window_rule: appended AFTER the repo's rules (Umbriel applies the last match).
        # overrides.output: per-output keys replacing the repo's (mkForce per leaf).
        # overrides.keybinds_set: ONLY the binds you changed/added (one mkForce per key);
        #   everything else keeps following the repo's defaults.
        # overrides.keybinds: the COMPLETE table replacing the repo's one (only written when
        #   a default bind is deleted or moved: Nix can't remove a key from a merged attrset).
        # native.settings: the Settings tab (one mkForce per changed key).
        # overrides.workspace_layout: per-workspace tiling mode, {{ output = {{ "<position>" = mode; }}; }}.
        #   Written as [[workspace]] index+output rules appended AFTER the repo's own (the most
        #   specific, latest rule wins), so a position you did not touch keeps the repo's mode.
        programs.umbriel.settings = lib.mkMerge [
          (lib.mkAfter {{ window_rule = (data.window_rule or [ ]) ++ (n.window_rule or [ ]); }})
          (lib.optionalAttrs (n ? scratchpad) {{ scratchpad = lib.mkAfter n.scratchpad; }})
          (lib.optionalAttrs (n ? workspace) {{ workspace = lib.mkAfter n.workspace; }})
          (lib.mkIf (ov ? workspace_layout) (lib.mkAfter {{
            workspace = lib.concatLists (lib.mapAttrsToList
              (out: modes: lib.mapAttrsToList
                (idx: mode: {{ output = out; index = lib.toInt idx; layout.mode = mode; }})
                modes)
              ov.workspace_layout);
          }}))
          (lib.optionalAttrs (n ? settings) (lib.mapAttrsRecursive (_: lib.mkForce) n.settings))
          (lib.optionalAttrs (ov ? output) {{
            output = lib.mapAttrsRecursive (_: lib.mkForce) ov.output;
          }})
          # Priority 40: stronger than the repo's own mkForce (Mod+Return, Mod+B...).
          (lib.optionalAttrs (!(ov ? keybinds) && (ov ? keybinds_set || pads != {{ }})) {{
            keybinds = lib.mapAttrs (_: lib.mkOverride 40) ((ov.keybinds_set or {{ }}) // pads);
          }})
          (lib.optionalAttrs (ov ? keybinds) {{ keybinds = lib.mkOverride 40 (ov.keybinds // pads); }})
        ];
      }})
    {end}
"""

    def action_help(self) -> str:
        return "window-close · spawn ghostty · spawn noctalia msg panel-toggle launcher"

    def list_windows(self) -> list[dict]:
        data = _run_json(["umbriel", "windows", "--json"])
        seen: dict[str, dict] = {}
        for w in _collect(data, "app_id") if data is not None else []:
            a = w.get("app_id", "")
            if a and a not in seen:
                seen[a] = {"app_id": a, "title": w.get("title", "")}
        return list(seen.values())

    def outputs_runtime(self) -> dict[str, dict]:
        data = _run_json(["umbriel", "outputs", "--json"])
        res: dict[str, dict] = {}
        for o in _collect(data, "name") if data is not None else []:
            modes, current = [], None
            for m in o.get("modes", []) or []:
                if not isinstance(m, dict) or "width" not in m:
                    continue
                s = f"{m['width']}x{m['height']}@{_fmt_refresh(m.get('refresh_mhz', 0))}"
                if s not in modes:
                    modes.append(s)
                if m.get("current"):
                    current = s
            res[o["name"]] = {"modes": modes, "current": current, **_runtime_extra(o)}
        return res

    def load_live(self) -> dict:
        try:
            import tomllib
            return tomllib.loads((config_home() / "umbriel" / "config.toml").read_text())
        except (OSError, ValueError, ImportError):
            return {}

    def effective_outputs(self, live: dict, ov: dict) -> dict[str, dict]:
        out = {n: dict(c) for n, c in (live.get("output") or {}).items() if isinstance(c, dict)}
        for n, c in (ov.get("output") or {}).items():
            out.setdefault(n, {}).update(c)
        return out

    def ws_layout_default(self, live: dict, name: str) -> str:
        out = (live.get("output") or {}).get(name)
        for node in (out if isinstance(out, dict) else {}), live:
            lay = node.get("layout")
            mode = lay.get("mode") if isinstance(lay, dict) else None
            if mode in self.ws_layout_modes:
                return mode
        return "scrolling"                                # Umbriel's own default

    def ws_layout_rules(self, live: dict, name: str) -> dict[int, str]:
        rules: dict[int, str] = {}
        for r in live.get("workspace") or []:
            if not isinstance(r, dict) or r.get("output") != name:
                continue
            idx, lay = r.get("index"), r.get("layout")
            mode = lay.get("mode") if isinstance(lay, dict) else None
            if isinstance(idx, int) and not isinstance(idx, bool) and mode in self.ws_layout_modes:
                rules[idx] = mode                         # declared later = wins
        return rules

    def ws_layouts_effective(self, live: dict, ov: dict, name: str) -> dict[int, str]:
        eff = self.ws_layout_rules(live, name)
        mine = (ov.get("workspace_layout") or {}).get(name)
        for k, mode in (mine if isinstance(mine, dict) else {}).items():
            try:
                idx = int(k)
            except (TypeError, ValueError):
                continue
            if mode in self.ws_layout_modes:
                eff[idx] = mode
        return eff

    def ws_count(self, live: dict, cfg: dict, name: str) -> int:
        ws = cfg.get("workspaces")
        if isinstance(ws, list):
            n = len(ws)
        elif isinstance(ws, int) and not isinstance(ws, bool):
            n = ws
        else:                                             # "dynamic" / "global": what is known
            floor = cfg.get("min_workspaces")
            n = max([int(floor) if isinstance(floor, int) else 1, *self.ws_layout_rules(live, name)])
        return max(1, min(n, 64))

    def effective_binds(self, live: dict, ov: dict) -> dict:
        if isinstance(ov.get("keybinds"), dict):          # complete (frozen) table
            return json.loads(json.dumps(ov["keybinds"]))
        table = json.loads(json.dumps(live.get("keybinds") or {}))
        table.update(json.loads(json.dumps(ov.get("keybinds_set") or {})))
        return table

    def set_bind(self, table: dict, key: str, action: str, old_key: str | None = None) -> dict:
        self.validate_bind(key, action)
        key, action = key.strip(), action.strip()
        new = dict(table)
        prev = new.pop(old_key, None) if old_key else None
        if prev is None:
            prev = table.get(key)
        value = dict(prev, action=action) if isinstance(prev, dict) else action
        new[key] = value
        return new

    def preview_rule(self, rule: dict) -> str:
        def val(v):
            return "true" if v is True else "false" if v is False else json.dumps(v, ensure_ascii=False)
        lines = ["[[window_rule]]"]
        for k, v in rule["match"].items():
            lines.append(f"match.{k} = {val(v)}")
        for k, v in rule.items():
            if k != "match":
                lines.append(f"{k} = {val(v)}")
        return "\n".join(lines)

    _cat_key = None
    _cat = None

    def settings_catalog(self) -> list:
        """The curated list, fitted to the installed Umbriel: its own schema when available
        (a curated key that no longer exists is hidden, new keys are added), otherwise the
        live config.toml (re-typed + extra leaves). Cached per binary / config generation."""
        skey, opts = umbriel_schema()
        p = config_home() / "umbriel" / "config.toml"
        try:
            st = os.stat(p)
            lkey = (os.path.realpath(p), st.st_mtime_ns, st.st_size)
        except OSError:
            lkey = None
        key = (skey, lkey)
        if key == self._cat_key and self._cat is not None:
            return self._cat
        if opts:
            cat = [_from_schema(s, opts[s.path]) for s in UMBRIEL_SETTINGS if s.path in opts]
            cat += _discover_schema(opts, {s.path for s in UMBRIEL_SETTINGS})
        elif lkey is None:
            return UMBRIEL_SETTINGS
        else:
            live = self.load_live()
            cat = [_adapt_setting(s, _toml_get(live, s.path)) for s in UMBRIEL_SETTINGS]
            cat += _discover(live, {s.path for s in UMBRIEL_SETTINGS})
        Umbriel._cat_key, Umbriel._cat = key, cat
        return cat

    def _can_judge(self) -> bool:
        return bool(umbriel_schema()[1]) or bool(self.load_live())

    def live_setting(self, live: dict, s):
        cur = live
        for part in s.path.split("."):
            if not isinstance(cur, dict) or part not in cur:
                return s.default
            cur = cur[part]
        return cur if not isinstance(cur, (dict, list)) else s.default

    def native_settings(self, values: dict) -> dict:
        out: dict = {}
        for s in self._chosen(values):
            _nest(out, s.path.split("."), values[s.id])
        return out

    def reconcile(self, data: dict) -> tuple[dict, list[str]]:
        data, msgs = super().reconcile(data)
        # The repo now always names its scratchpad "misc": stored bare actions would do nothing.
        new = copy.deepcopy(data)
        for key in ("keybinds", "keybinds_set"):
            table = (new.get("overrides") or {}).get(key)
            for k, v in (table.items() if isinstance(table, dict) else []):
                action = self.bind_action(v)
                if action in PAD_ACTIONS:
                    table[k] = dict(v, action=action + " misc") if isinstance(v, dict) else action + " misc"
        return new, msgs

    def _clean_ws_layouts(self, data: dict) -> dict:
        """Drop workspace-layout overrides that would break the build (unknown mode, bad index)."""
        wl = (data.get("overrides") or {}).get("workspace_layout")
        if not isinstance(wl, dict):
            return data
        keep: dict = {}
        for out, modes in wl.items():
            good = {str(int(k)): m for k, m in (modes.items() if isinstance(modes, dict) else [])
                    if str(k).isdigit() and 1 <= int(k) <= 64 and m in self.ws_layout_modes}
            if good:
                keep[out] = good
        if keep == wl:
            return data
        new = copy.deepcopy(data)
        ov = new["overrides"]
        if keep:
            ov["workspace_layout"] = keep
        else:
            ov.pop("workspace_layout", None)
        if not ov:
            new.pop("overrides", None)
        return new

    def render_block(self, data: dict) -> str:
        data, _ = self.reconcile(data)          # never write an override that no longer fits
        data = self._clean_ws_layouts(data)
        nat = self.native_settings((data.get("overrides") or {}).get("settings") or {})
        native = {"settings": nat} if nat else {}
        native.update(pads_native(data.get("scratchpad") or []))
        full = dict(data, native=native) if native else data
        return _render(self.TEMPLATE, tr("generated by Roudix Config — edit it through the app"), full)


# ───────────────────────── MangoWC ─────────────────────────

MANGO_RR = {i: t for i, t in enumerate(TRANSFORMS)}          # rr 0..7 == wl_output transforms
MANGO_RR_REV = {t: i for i, t in MANGO_RR.items()}


def parse_mango_conf(text: str) -> dict[str, list[str]]:
    """config.conf -> {key: [values...]} (repeated keys keep every line)."""
    out: dict[str, list[str]] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out.setdefault(k.strip(), []).append(v.strip())
    return out


def parse_mango_props(rule: str) -> dict[str, str]:
    """'name:^DP-1$,width:2560,...' -> ordered dict (values may contain ':' or ',' only if regex)."""
    props: dict[str, str] = {}
    for part in re.split(r",(?=[A-Za-z_]+:)", rule):
        if ":" in part:
            k, v = part.split(":", 1)
            props[k.strip()] = v.strip()
    return props


def mango_rule_name(props: dict[str, str]) -> str | None:
    n = props.get("name")
    return re.sub(r"^\^|\$$", "", n) if n else None


class Mango(Backend):
    id = "mangowc"
    custom_name = "mango-custom.nix"
    label = "MangoWC"
    modifiers = ["SUPER", "CTRL", "ALT", "SHIFT"]
    placements = ("floating", "fullscreen")      # no clean "maximized" rule in mango
    blur_choices = (False,)                      # window_rule only offers no_blur
    vrr_choices = ("off", "on")                  # monitor_rule vrr:0|1
    cli = "mmsg"

    TEMPLATE = _HEAD + """\
        n = data.native or {{ }};
      in
      {{
        # window_rule: added to the repo's. monitor_rule / bind: Mango applies the FIRST
        # matching monitor rule and has no way to drop a bind, so when the app changes
        # them it replaces the whole list (taken from your live config.conf).
        wayland.windowManager.mango.settings = lib.mkMerge [
          (lib.mkAfter {{ window_rule = n.window_rule or [ ]; }})
          (lib.optionalAttrs (n ? settings) (lib.mapAttrs (_: lib.mkForce) n.settings))
          (lib.optionalAttrs (n ? monitor_rule) {{ monitor_rule = lib.mkForce n.monitor_rule; }})
          (lib.optionalAttrs (n ? bind) {{ bind = lib.mkForce n.bind; }})
        ];
      }})
    {end}
"""

    def key_help(self) -> str:
        return tr("e.g. SUPER,Q · SUPER+SHIFT,Return · NONE,XF86AudioMute  (modifiers, key)")

    def action_help(self) -> str:
        return "killclient · spawn,ghostty · togglefloating · view,3"

    def compose_key(self, mods: list[str], key: str) -> str:
        return ("+".join(mods) if mods else "NONE") + "," + key

    def parse_key(self, raw: str) -> tuple[list[str], str]:
        if "," not in raw:
            return [], raw.strip()
        mods, key = raw.split(",", 1)
        m = [] if mods.strip().upper() == "NONE" else [x.strip().upper() for x in mods.split("+") if x.strip()]
        return m, key.strip()

    def validate_bind(self, key: str, action: str) -> None:
        super().validate_bind(key, action)
        if "," not in key:
            raise ValueError(tr("Mango shortcut: “MODS,KEY” (e.g. SUPER,Q)"))

    def workspace_choices(self) -> list[tuple[str, object]]:
        return [(str(i), i) for i in range(1, 10)]

    def _conf(self) -> dict[str, list[str]]:
        try:
            return parse_mango_conf((config_home() / "mango" / "config.conf").read_text())
        except OSError:
            return {}

    def list_windows(self) -> list[dict]:
        data = _run_json(["mmsg", "get", "all-clients"])
        seen: dict[str, dict] = {}
        key = "app_id" if data is not None and _collect(data, "app_id") else "appid"   # 0.18 renamed it
        for w in _collect(data, key) if data is not None else []:
            a = w.get(key, "")
            if a and a not in seen:
                seen[a] = {"app_id": a, "title": w.get("title", "")}
        return list(seen.values())

    def outputs_runtime(self) -> dict[str, dict]:
        res: dict[str, dict] = {}
        data = _run_json(["mmsg", "get", "all-monitors"])
        for m in _collect(data, "name") if data is not None else []:
            res[m["name"]] = {"modes": [], "current": None}
        # modes come from wlr-randr when it is installed (mmsg doesn't list them)
        if shutil.which("wlr-randr"):
            rr = _run_json(["wlr-randr", "--json"])
            for o in _collect(rr, "name") if rr is not None else []:
                modes, current = [], None
                for m in o.get("modes", []) or []:
                    if "width" not in m:
                        continue
                    s = f"{m['width']}x{m['height']}@{float(m.get('refresh', 0)):.3f}"
                    if s not in modes:
                        modes.append(s)
                    if m.get("current"):
                        current = s
                res[o["name"]] = {"modes": modes, "current": current, **_runtime_extra(o)}
        return res

    def load_live(self) -> dict:
        return self._conf()

    def settings_catalog(self) -> list:
        known = {k for s in MANGO_SETTINGS for k in s.keys}
        return MANGO_SETTINGS + _mango_extra(self.load_live(), known)

    def live_setting(self, live: dict, s):
        vals = live.get(s.keys[0]) if s.keys else None
        if not vals:
            return s.default
        raw = vals[-1].strip()
        try:
            if s.kind == "bool":
                return raw.lower() in ("1", "true", "yes", "on")
            if s.kind == "int":
                return int(float(raw))
            if s.kind == "float":
                return float(raw)
        except ValueError:
            return None
        return raw.strip('"')

    def native_settings(self, values: dict) -> dict:
        out: dict = {}
        for s in self._chosen(values):
            v = values[s.id]
            v = int(v) if s.as_int and isinstance(v, bool) else v
            for k in s.keys:
                out[k] = v
        return out

    def _monitor_rules(self, live: dict) -> list[dict[str, str]]:
        return [parse_mango_props(r) for r in live.get("monitor_rule", [])]

    def effective_outputs(self, live: dict, ov: dict) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for p in self._monitor_rules(live):
            name = mango_rule_name(p)
            if not name or name in out:           # first matching rule wins
                continue
            cfg: dict = {}
            if "width" in p and "height" in p:
                cfg["mode"] = f"{p['width']}x{p['height']}" + (f"@{float(p['refresh']):.3f}" if "refresh" in p else "")
            if "scale" in p:
                cfg["scale"] = float(p["scale"])
            if "rr" in p and p["rr"].isdigit() and int(p["rr"]) in MANGO_RR:
                cfg["transform"] = MANGO_RR[int(p["rr"])]
            if p.get("x", "").lstrip("-").isdigit() and p.get("y", "").lstrip("-").isdigit():
                cfg["position"] = [int(p["x"]), int(p["y"])]
            if p.get("vrr") in ("0", "1"):
                cfg["vrr"] = "on" if p["vrr"] == "1" else "off"
            out[name] = cfg
        for n, c in (ov.get("output") or {}).items():
            out.setdefault(n, {}).update({k: v for k, v in c.items() if k != "workspaces"})
        return out

    def native_monitor_rules(self, live: dict, ov_out: dict) -> list[str] | None:
        """Full monitor_rule list: the live one with the overrides applied in place."""
        if not ov_out:
            return None
        rules = self._monitor_rules(live)
        done: set[str] = set()
        result: list[dict[str, str]] = []
        for p in rules:
            name = mango_rule_name(p)
            if name in ov_out and name not in done:
                done.add(name)
                p = self._apply_output(dict(p), ov_out[name])
            result.append(p)
        for name, c in ov_out.items():                    # outputs with no rule yet
            if name not in done:
                result.append(self._apply_output({"name": f"^{name}$"}, c))
        return [",".join(f"{k}:{v}" for k, v in p.items()) for p in result]

    @staticmethod
    def _apply_output(p: dict[str, str], c: dict) -> dict[str, str]:
        if "mode" in c:
            w, h, r = mode_from_string(c["mode"])
            p["width"], p["height"] = str(w), str(h)
            if r is not None:
                p["refresh"] = f"{r:g}"
        if "scale" in c:
            p["scale"] = f"{c['scale']:g}"
        if "transform" in c:
            p["rr"] = str(MANGO_RR_REV.get(c["transform"], 0))
        pos = _int_pair(c.get("position"))
        if pos is not None:
            p["x"], p["y"] = str(pos[0]), str(pos[1])
        if c.get("vrr") in ("off", "on", "fullscreen"):
            p["vrr"] = "0" if c["vrr"] == "off" else "1"
        return p

    def effective_binds(self, live: dict, ov: dict) -> dict:
        if isinstance(ov.get("keybinds"), dict):
            return dict(ov["keybinds"])
        table: dict[str, str] = {}
        for line in live.get("bind", []):
            parts = line.split(",", 2)
            if len(parts) < 3:
                continue
            table[f"{parts[0].strip()},{parts[1].strip()}"] = parts[2].strip()
        return table

    def set_bind(self, table: dict, key: str, action: str, old_key: str | None = None) -> dict:
        self.validate_bind(key, action)
        new = dict(table)
        if old_key:
            new.pop(old_key, None)
        new[key.strip()] = action.strip()
        return new

    # neutral rule -> mango window_rule line
    def native_window_rule(self, r: dict) -> str:
        parts: list[str] = []
        if "default_workspace" in r:
            parts.append(f"tags:{r['default_workspace']}")
        if "default_output" in r:
            parts.append(f"monitor:{r['default_output']}")
        if r.get("default_floating"):
            parts.append("is_floating:1")
        if r.get("default_fullscreen"):
            parts.append("is_fullscreen:1")
        if r.get("blur") is False:
            parts.append("no_blur:1")
        if "opacity" in r:
            parts += [f"focused_opacity:{r['opacity']:g}", f"unfocused_opacity:{r['opacity']:g}"]
        for k in ("app_id", "title"):
            if k in r["match"]:
                parts.append(f"{k}:{r['match'][k]}")
        return ",".join(parts)

    def preview_rule(self, rule: dict) -> str:
        return "window_rule=" + self.native_window_rule(rule)

    def native(self, data: dict) -> dict:
        ov = data.get("overrides", {})
        nat: dict = {"window_rule": [self.native_window_rule(r) for r in data.get("window_rule", [])]}
        live = self._conf()
        mon = self.native_monitor_rules(live, ov.get("output", {}))
        if mon:
            nat["monitor_rule"] = mon
        st = self.native_settings(ov.get("settings") or {})
        if st:
            nat["settings"] = st
        if isinstance(ov.get("keybinds"), dict):
            nat["bind"] = [f"{k},{v}" for k, v in ov["keybinds"].items()]
        return nat

    def render_block(self, data: dict) -> str:
        full = dict(data, native=self.native(data))
        return _render(self.TEMPLATE, tr("generated by Roudix Config — edit it through the app"), full)


# ───────────────────────── Niri ─────────────────────────

def _kdl_text(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    if isinstance(v, (int, float)):
        return f"{v:g}" if isinstance(v, float) else str(v)
    return v if re.fullmatch(r"[A-Za-z0-9_./%+\-]+", v) and not re.fullmatch(r"[+-]?\d[\d.]*", v) \
        else json.dumps(v, ensure_ascii=False)


def niri_action_text(node: Node) -> str:
    parts = [node.name] + [_kdl_text(a) for a in node.args] + [f"{k}={_kdl_text(v)}" for k, v in node.props.items()]
    return " ".join(parts)


def parse_niri_action(text: str) -> tuple[str, list]:
    """'spawn "a b" 3 focus=false' -> ('spawn', ['a b', 3, {'focus': False}])"""
    try:
        toks = shlex.split(text.strip())
    except ValueError as e:
        raise ValueError(tr("Action: unbalanced quotes")) from e
    if not toks:
        raise ValueError(tr("Empty action"))
    name, args, props = toks[0], [], {}

    def conv(w: str):
        if w in ("true", "false"):
            return w == "true"
        if re.fullmatch(r"[+-]?\d+", w):
            return int(w)
        if re.fullmatch(r"[+-]?\d+\.\d+", w):
            return float(w)
        return w
    for t in toks[1:]:
        m = re.fullmatch(r"([A-Za-z][A-Za-z0-9-]*)=(.+)", t)
        if m:
            props[m.group(1)] = conv(m.group(2))
        else:
            args.append(conv(t))
    if not re.fullmatch(r"[a-z][a-z0-9-]*", name):
        raise ValueError(tr("Invalid action name (e.g. spawn, close-window, focus-workspace)"))
    return name, args + ([props] if props else [])


class Niri(Backend):
    id = "niri"
    custom_name = "niri-custom.nix"
    label = "Niri"
    binds_mode = "keys"
    can_delete_binds = False
    can_move_binds = False
    workspace_names = False
    vrr_choices = ("off", "on", "fullscreen")       # false / true / "on-demand"
    cli = "niri"

    TEMPLATE = _HEAD + """\
        n = data.native or {{ }};
        force = lib.mapAttrsRecursive (_: lib.mkForce);
      in
      {{
        # window-rules: appended AFTER the repo's (niri applies later rules last).
        # outputs: per-leaf mkForce. binds: only the keys you changed/added; the whole
        # `action` is forced (niri-flake requires exactly one action per bind).
        # (modifiers go on each field, never around the whole `settings`: niri-flake's
        # submodule type doesn't accept a wrapped value there.)
        programs.niri.settings =
          {{ window-rules = lib.mkAfter (n.window-rules or [ ]); }}
          // lib.optionalAttrs (n ? settings) (force n.settings)
          // lib.optionalAttrs (n ? outputs) {{ outputs = force n.outputs; }}
          // lib.optionalAttrs (n ? binds) {{
            binds = lib.mapAttrs (_: b: {{ action = lib.mkForce b.action; }}) n.binds;
          }};
      }})
    {end}
"""

    def action_help(self) -> str:
        return 'spawn "ghostty" · close-window · focus-workspace "web" · spawn-sh "noctalia msg …"'

    def workspace_choices(self) -> list[tuple[str, object]]:
        names: list[str] = []
        ws = _run_json(["niri", "msg", "--json", "workspaces"])
        for w in _collect(ws, "output") if ws is not None else []:   # idx/id are ints, output is a string
            if w.get("name") and w["name"] not in names:
                names.append(w["name"])
        for n in self._kdl():
            if n.name == "workspace" and n.args and str(n.args[0]) not in names:
                names.append(str(n.args[0]))
        return [(n, n) for n in names]

    def _kdl(self) -> list[Node]:
        try:
            return parse_kdl((config_home() / "niri" / "config.kdl").read_text())
        except (OSError, KdlError, ValueError, IndexError):
            return []

    def list_windows(self) -> list[dict]:
        data = _run_json(["niri", "msg", "--json", "windows"])
        seen: dict[str, dict] = {}
        for w in _collect(data, "app_id") if data is not None else []:
            a = w.get("app_id") or ""
            if a and a not in seen:
                seen[a] = {"app_id": a, "title": w.get("title", "")}
        return list(seen.values())

    def outputs_runtime(self) -> dict[str, dict]:
        data = _run_json(["niri", "msg", "--json", "outputs"])
        res: dict[str, dict] = {}
        for o in _collect(data, "name") if data is not None else []:
            modes = [f"{m['width']}x{m['height']}@{_fmt_refresh(m['refresh_rate'])}"
                     for m in o.get("modes", []) or [] if "width" in m]
            cur = o.get("current_mode")
            info = {"modes": list(dict.fromkeys(modes)),
                    "current": modes[cur] if isinstance(cur, int) and 0 <= cur < len(modes) else None}
            logical = o.get("logical")
            if isinstance(logical, dict):          # null when the output is off
                info.update(_runtime_extra({"x": logical.get("x"), "y": logical.get("y"),
                                            "scale": logical.get("scale"),
                                            "transform": self.from_niri_transform(logical.get("transform"))}))
            info.update(_runtime_extra({"make": o.get("make"), "model": o.get("model")}))
            res[o["name"]] = info
        return res

    @staticmethod
    def from_niri_transform(t) -> str | None:
        """niri prints 'Normal', '90', 'Flipped180'... -> our names ('normal', '90', 'flipped-180')."""
        if not isinstance(t, str):
            return None
        m = re.fullmatch(r"(?i)(flipped)?[-_ ]?(normal|\d+)?", t.strip())
        if not m or not (m.group(1) or m.group(2)):
            return None
        rot = (m.group(2) or "normal").lower()
        if m.group(1):
            return "flipped" if rot in ("normal", "0") else f"flipped-{rot}"
        return "normal" if rot in ("normal", "0") else rot

    def load_live(self) -> dict:
        nodes = self._kdl()
        live: dict = {"output": {}, "binds": {}}
        for n in nodes:
            if n.name == "output" and n.args:
                cfg: dict = {}
                for c in n.children:
                    if c.name == "mode" and c.args:
                        cfg["mode"] = _norm_mode(c.args[0])
                    elif c.name == "scale" and c.args:
                        cfg["scale"] = float(c.args[0])
                    elif c.name == "transform" and c.args:
                        cfg["transform"] = str(c.args[0])
                    elif c.name == "position":
                        pos = _int_pair({"x": c.props.get("x"), "y": c.props.get("y")})
                        if pos is not None:
                            cfg["position"] = pos
                    elif c.name == "variable-refresh-rate":
                        cfg["vrr"] = "fullscreen" if c.props.get("on-demand") else "on"
                live["output"][str(n.args[0])] = cfg
            elif n.name == "binds":
                for b in n.children:
                    act = b.children[0] if b.children else None
                    if act is not None:
                        live["binds"][b.name] = niri_action_text(act)
        live["nodes"] = nodes          # for the Settings tab (live_setting)
        return live

    def settings_catalog(self) -> list:
        return NIRI_SETTINGS + _niri_extra({s.path for s in NIRI_SETTINGS})

    def live_setting(self, live: dict, s):
        nodes = live.get("nodes") or []
        if not nodes:
            return None                # no config.kdl read: absence would be meaningless
        cur = None
        level = nodes
        parent_missing = False
        for i, name in enumerate(s.kdl):
            cur = next((n for n in level if n.name == name), None)
            if cur is None:
                parent_missing = i < len(s.kdl) - 1
                break
            level = cur.children
        if s.kind == "bool":
            if cur is None and not s.invert and parent_missing and s.default is not None:
                return s.default       # the section isn't in the config: niri's own default applies
            return (cur is None) if s.invert else (cur is not None)
        if cur is None or not cur.args:
            return s.default
        v = cur.args[0]
        try:
            if s.kind == "int":
                return int(float(v))
            if s.kind == "float":
                return float(v)
        except (TypeError, ValueError):          # niri changed the value's type: unknown, not a crash
            return None
        return str(v)

    def native_settings(self, values: dict) -> dict:
        out: dict = {}
        for s in self._chosen(values):
            _nest(out, s.path.split("."), values[s.id])
        return out

    def effective_outputs(self, live: dict, ov: dict) -> dict[str, dict]:
        out = {n: dict(c) for n, c in (live.get("output") or {}).items()}
        for n, c in (ov.get("output") or {}).items():
            out.setdefault(n, {}).update({k: v for k, v in c.items() if k != "workspaces"})
        return out

    def effective_binds(self, live: dict, ov: dict) -> dict:
        table = dict(live.get("binds") or {})
        table.update(ov.get("keybinds") or {})
        return table

    def validate_bind(self, key: str, action: str) -> None:
        super().validate_bind(key, action)
        parse_niri_action(action)

    def set_bind(self, table: dict, key: str, action: str, old_key: str | None = None) -> dict:
        self.validate_bind(key, action)
        if old_key and old_key != key:
            raise ValueError(tr("Niri: moving a shortcut isn't supported (use the File tab)."))
        # overrides.keybinds only holds what changed
        new = dict(table)
        new[key.strip()] = action.strip()
        return new

    # neutral rule -> niri-flake window rule
    def native_window_rule(self, r: dict) -> dict:
        match = {"app-id": r["match"]["app_id"]} if "app_id" in r["match"] else {}
        if "title" in r["match"]:
            match["title"] = r["match"]["title"]
        rule: dict = {"matches": [match]}
        if "default_output" in r:
            rule["open-on-output"] = r["default_output"]
        if "default_workspace" in r:
            rule["open-on-workspace"] = str(r["default_workspace"])
        if r.get("default_floating"):
            rule["open-floating"] = True
        if r.get("default_maximize"):
            rule["open-maximized"] = True
        if r.get("default_fullscreen"):
            rule["open-fullscreen"] = True
        if "blur" in r:                       # niri-flake: background-effect { blur … }
            rule["background-effect"] = {"blur": r["blur"]}
        if "opacity" in r:
            rule["opacity"] = float(r["opacity"])
        return rule

    def preview_rule(self, rule: dict) -> str:
        nat = self.native_window_rule(rule)
        lines = ["window-rule {"]
        for m in nat["matches"]:
            lines.append("    match " + " ".join(f"{k}={json.dumps(v, ensure_ascii=False)}" for k, v in m.items()))
        for k, v in nat.items():
            if k == "matches":
                continue
            if isinstance(v, dict):
                lines.append(f"    {k} {{ " + " ".join(f"{a} {_kdl_text(b)};" for a, b in v.items()) + " }")
            else:
                lines.append(f"    {k} {_kdl_text(v)}")
        lines.append("}")
        return "\n".join(lines)

    @staticmethod
    def native_transform(t: str) -> dict:
        if t in (None, "", "normal"):
            return {"rotation": 0, "flipped": False}
        flipped = t.startswith("flipped")
        rot = re.search(r"(\d+)$", t)
        return {"rotation": int(rot.group(1)) if rot else 0, "flipped": flipped}

    def native(self, data: dict) -> dict:
        ov = data.get("overrides", {})
        nat: dict = {"window-rules": [self.native_window_rule(r) for r in data.get("window_rule", [])]}
        outs: dict = {}
        for name, c in (ov.get("output") or {}).items():
            o: dict = {}
            if "mode" in c:
                w, h, r = mode_from_string(c["mode"])
                o["mode"] = {"width": w, "height": h, "refresh": r}
            if "scale" in c:
                o["scale"] = float(c["scale"])
            if "transform" in c:
                o["transform"] = self.native_transform(c["transform"])
            pos = _int_pair(c.get("position"))
            if pos is not None:
                o["position"] = {"x": pos[0], "y": pos[1]}
            if c.get("vrr") in ("off", "on", "fullscreen"):
                o["variable-refresh-rate"] = {"off": False, "on": True, "fullscreen": "on-demand"}[c["vrr"]]
            if o:
                outs[name] = o
        if outs:
            nat["outputs"] = outs
        binds = {}
        for key, text in (ov.get("keybinds") or {}).items():
            name, args = parse_niri_action(text)
            binds[key] = {"action": {name: args if args else {}}}
        if binds:
            nat["binds"] = binds
        st = self.native_settings(ov.get("settings") or {})
        if st:
            nat["settings"] = st
        return nat

    def render_block(self, data: dict) -> str:
        full = dict(data, native=self.native(data))
        return _render(self.TEMPLATE, tr("generated by Roudix Config — edit it through the app"), full)


BACKENDS: dict[str, Backend] = {b.id: b for b in (Umbriel(), Niri(), Mango())}
