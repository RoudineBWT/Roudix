#!/usr/bin/env python3
"""roudix-noctalia-apply — activation-time helper for roudix.noctalia.

Noctalia layers its configuration: ~/.config/noctalia/*.toml (declarative) then
~/.local/state/noctalia/settings.toml (written by its Settings app, loaded
last, so it wins). This helper keeps the two honest when switching between
"home-manager" and "unmanaged", and when a template changes.

  prepare   run BEFORE Home Manager links its files (mode "home-manager" only):
            on a switch from "unmanaged", back up the user's own config files
            and settings.toml, and clear the *.toml files out of the way.
  finalize  run AFTER Home Manager linked its files:
            home-manager: when the mode or the template content changed, reset
                          settings.toml to the GUI-owned sections (theme,
                          wallpaper by default) so the template really applies.
            unmanaged:    right after a switch from "home-manager", restore the
                          backup (keeping the current theme / wallpaper);
                          otherwise seed the template once if nothing is there.

Theme and wallpaper (the GUI-owned sections) are never reset, never lost.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import tomllib
import urllib.parse

import tomli_w

HOME = os.path.expanduser("~")
CONFIG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.join(HOME, ".config")), "noctalia")
STATE_HOME = os.environ.get("XDG_STATE_HOME", os.path.join(HOME, ".local", "state"))
SETTINGS = os.path.join(STATE_HOME, "noctalia", "settings.toml")
ROUDIX_STATE = os.path.join(STATE_HOME, "roudix", "noctalia")
MARKER = os.path.join(ROUDIX_STATE, "applied.json")
BACKUP = os.path.join(ROUDIX_STATE, "unmanaged-backup")
RESTORED = os.path.join(ROUDIX_STATE, "unmanaged-backup.restored")
SETTINGS_BACKUPS = os.path.join(ROUDIX_STATE, "settings-backups")
KEEP_SETTINGS_BACKUPS = 5
PLUGIN_SOURCES_DIR = os.path.join(STATE_HOME, "noctalia", "plugins", "sources")
# What Noctalia seeds when no [[plugins.source]] is declared anywhere.
DEFAULT_PLUGIN_SOURCES = [
    {"name": "official", "kind": "git", "location": "https://github.com/noctalia-dev/official-plugins"},
    {"name": "community", "kind": "git", "location": "https://github.com/noctalia-dev/community-plugins"},
]


def log(msg):
    print(f"noctalia: {msg}", flush=True)


def is_store_link(path):
    return os.path.islink(path) and os.readlink(path).startswith("/nix/store/")


def own_toml_files():
    """Top-level *.toml in the config dir that are the user's (not Home Manager's)."""
    if not os.path.isdir(CONFIG_DIR):
        return []
    return sorted(
        n for n in os.listdir(CONFIG_DIR)
        if n.endswith(".toml") and not is_store_link(os.path.join(CONFIG_DIR, n))
    )


def any_toml_files():
    return os.path.isdir(CONFIG_DIR) and any(n.endswith(".toml") for n in os.listdir(CONFIG_DIR))


def read_marker():
    try:
        with open(MARKER) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def write_marker(mode, signature, overrides):
    os.makedirs(ROUDIX_STATE, exist_ok=True)
    tmp = MARKER + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"mode": mode, "signature": signature, "overrides": overrides}, f)
    os.replace(tmp, MARKER)


def load_toml(path):
    try:
        with open(path, "rb") as f:
            return tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def write_toml_atomic(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".roudix-tmp"
    with open(tmp, "wb") as f:
        tomli_w.dump(data, f)
    os.replace(tmp, path)


def replace_dir(src_new, dst):
    """Make dst the (new) backup dir, keeping the previous one as dst + '.prev'."""
    if os.path.exists(dst):
        prev = dst + ".prev"
        shutil.rmtree(prev, ignore_errors=True)
        os.replace(dst, prev)
    os.replace(src_new, dst)


def prepare(args):
    if args.mode != "home-manager":
        return
    marker = read_marker()
    if marker.get("mode") == "home-manager":
        return  # already managed: nothing of the user's to move
    own = own_toml_files()
    has_settings = os.path.isfile(SETTINGS)
    if not own and not has_settings:
        return
    os.makedirs(ROUDIX_STATE, exist_ok=True)
    tmp = BACKUP + ".new"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(os.path.join(tmp, "config"))
    for n in own:
        shutil.move(os.path.join(CONFIG_DIR, n), os.path.join(tmp, "config", n))
    if has_settings:
        shutil.copy2(SETTINGS, os.path.join(tmp, "settings.toml"))
    with open(os.path.join(tmp, "meta.json"), "w") as f:
        json.dump({"time": int(time.time()), "files": own, "settings": has_settings}, f)
    replace_dir(tmp, BACKUP)
    log(f"backed up your own config ({len(own)} file(s)"
        f"{' + settings.toml' if has_settings else ''}) to {BACKUP}")


def backup_settings():
    os.makedirs(SETTINGS_BACKUPS, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SETTINGS, os.path.join(SETTINGS_BACKUPS, f"settings-{stamp}.toml"))
    old = sorted(os.listdir(SETTINGS_BACKUPS))
    for n in old[:-KEEP_SETTINGS_BACKUPS]:
        os.remove(os.path.join(SETTINGS_BACKUPS, n))


def plugin_sources(data):
    """The [[plugins.source]] entries of a parsed config (dicts only)."""
    sources = data.get("plugins", {}).get("source", []) if isinstance(data.get("plugins"), dict) else []
    return [s for s in sources if isinstance(s, dict)] if isinstance(sources, list) else []


def usable_source(source):
    return bool(source.get("name")) and bool(source.get("location"))


def declared_sources():
    """Plugin sources the Nix side declares (the *.toml in the config dir, last file wins),
    or Noctalia's defaults when none declares any."""
    effective = {}
    if os.path.isdir(CONFIG_DIR):
        for n in sorted(os.listdir(CONFIG_DIR)):
            if n.endswith(".toml"):
                merge(effective, load_toml(os.path.join(CONFIG_DIR, n)))
    return plugin_sources(effective) or [dict(s) for s in DEFAULT_PLUGIN_SOURCES]


def merged_sources(user_sources):
    """What to keep in settings.toml: every declared source (a settings.toml array REPLACES the
    declared one, so it must stay complete), a declared source with a lost `location` repaired,
    and the sources you added yourself. Entries with no location are dropped: git would end up
    with an `origin` that has no URL and every plugin install would fail."""
    declared = {s["name"]: s for s in declared_sources() if usable_source(s)}
    result = [dict(s) for s in declared.values()]
    seen = set(declared)
    for s in user_sources:
        if usable_source(s) and s["name"] not in seen:
            result.append(s)
            seen.add(s["name"])
    return result


def user_added_sources(data):
    declared = {s.get("name") for s in declared_sources()}
    return [s for s in plugin_sources(data) if usable_source(s) and s["name"] not in declared]


def repair_plugin_sources():
    """settings.toml: a source whose `location` got lost (a template saved with
    `--credentials omit`, an old GUI write) is repaired from the declared one, else dropped."""
    if not os.path.isfile(SETTINGS):
        return
    data = load_toml(SETTINGS)
    current = plugin_sources(data)
    if not current or all(usable_source(s) for s in current):
        return
    fixed = merged_sources(current)
    backup_settings()
    data["plugins"]["source"] = fixed
    write_toml_atomic(SETTINGS, data)
    log("plugins.source: entries without a location repaired or dropped "
        f"({', '.join(sorted(s.get('name', '?') for s in current if not usable_source(s)))})")


def git_origin(repo):
    r = subprocess.run(["git", "-C", repo, "config", "--get", "remote.origin.url"],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def heal_plugin_caches():
    """A plugin source clone whose `origin` has no URL makes every install fail with
    "'origin' does not appear to be a git repository". Fix it from the declared location, or
    delete the clone (Noctalia clones it again on the next start)."""
    if not os.path.isdir(PLUGIN_SOURCES_DIR):
        return
    if shutil.which("git") is None:
        # Home Manager's activation PATH has no git. Without it git_origin() would report
        # "no origin" for every clone and we would delete healthy ones: do nothing instead.
        log("plugin caches: git not found in PATH, check skipped")
        return
    known = {s["name"]: s["location"] for s in declared_sources() + plugin_sources(load_toml(SETTINGS))
             if usable_source(s)}
    for name in sorted(os.listdir(PLUGIN_SOURCES_DIR)):
        repo = os.path.join(PLUGIN_SOURCES_DIR, name, "repo")
        if not os.path.isdir(os.path.join(repo, ".git")) or git_origin(repo):
            continue
        if name in known:
            subprocess.run(["git", "-C", repo, "remote", "set-url", "origin", known[name]], check=False)
            log(f"plugin source '{name}': empty git origin set back to {known[name]}")
        else:
            shutil.rmtree(os.path.join(PLUGIN_SOURCES_DIR, name), ignore_errors=True)
            log(f"plugin source '{name}': clone had no origin URL and the source is unknown, removed")


def safe_location(location):
    """False for a URL that carries a secret (https://user:token@host/...)."""
    parsed = urllib.parse.urlsplit(location)
    if parsed.password is not None:
        return False
    return not (parsed.scheme in ("http", "https") and parsed.username is not None)


def reset_settings(gui_owned):
    if not os.path.isfile(SETTINGS):
        return
    data = load_toml(SETTINGS)
    kept = {k: v for k, v in data.items() if k in gui_owned or k == "config_version"}
    extra = user_added_sources(data)
    if extra and "plugins" not in kept:
        kept["plugins"] = {"source": merged_sources(extra)}  # your plugin repos survive a template change
    if kept == data:
        return
    backup_settings()
    write_toml_atomic(SETTINGS, kept)
    log(f"reset settings.toml to {sorted(gui_owned)} (previous copy kept in {SETTINGS_BACKUPS})")


def seed(seed_dir):
    if any_toml_files() or not seed_dir or not os.path.isdir(seed_dir):
        return
    names = sorted(n for n in os.listdir(seed_dir) if n.endswith(".toml"))
    if not names:
        return
    os.makedirs(CONFIG_DIR, exist_ok=True)
    for n in names:
        dst = os.path.join(CONFIG_DIR, n)
        shutil.copyfile(os.path.join(seed_dir, n), dst)  # follows the link: a normal file
        os.chmod(dst, 0o644)
    log(f"copied the template once to {CONFIG_DIR} ({len(names)} file(s)); they are yours now")


def restore(gui_owned):
    with open(os.path.join(BACKUP, "meta.json")) as f:
        meta = json.load(f)
    cfg_src = os.path.join(BACKUP, "config")
    os.makedirs(CONFIG_DIR, exist_ok=True)
    for n in meta.get("files", []):
        dst = os.path.join(CONFIG_DIR, n)
        if not os.path.lexists(dst):
            shutil.copy2(os.path.join(cfg_src, n), dst)
    saved = os.path.join(BACKUP, "settings.toml")
    if os.path.isfile(saved):
        data = load_toml(saved)
        current = load_toml(SETTINGS)
        for k in gui_owned:           # theme / wallpaper chosen meanwhile win
            if k in current:
                data[k] = current[k]
        write_toml_atomic(SETTINGS, data)
    if os.path.exists(RESTORED):
        shutil.rmtree(RESTORED, ignore_errors=True)
    os.replace(BACKUP, RESTORED)
    log("restored your own config from the backup (current theme and wallpaper kept)")


def unset_changed(old, new):
    """A toggle that changed must not stay masked by an older GUI value in
    settings.toml: drop exactly those keys (previous copy kept)."""
    changed = [k for k in set(old) | set(new) if old.get(k) != new.get(k)]
    if not changed or not os.path.isfile(SETTINGS):
        return
    data = load_toml(SETTINGS)
    dropped = []
    for key in sorted(changed):
        *parents, leaf = key.split(".")
        table = data
        for p in parents:
            table = table.get(p) if isinstance(table, dict) else None
        if isinstance(table, dict) and leaf in table:
            del table[leaf]
            dropped.append(key)
    if dropped:
        backup_settings()
        write_toml_atomic(SETTINGS, data)
        log(f"toggles changed: {', '.join(dropped)} now follow Roudix")


def merge(base, top):
    for k, v in top.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            merge(base[k], v)
        else:
            base[k] = v
    return base


def monitor_stat(widgets, name):
    """Same rule as _monitors.nix: what system stat does this widget show?"""
    aliases = {"cpu": "cpu_usage", "temp": "cpu_temp", "ram": "ram_used"}
    widget = widgets.get(name, {})
    kind = widget.get("type", name)
    if kind != "sysmon" and kind not in aliases:
        return None
    stat = widget.get("stat", aliases.get(kind, "cpu_usage"))
    return "ram_used" if stat == "ram_pct" else stat


def dedupe_monitors():
    """A monitor you added in Noctalia's Settings (only settings.toml knows it,
    Nix doesn't) must not be doubled by the one from systemMonitor."""
    if not os.path.isfile(SETTINGS):
        return
    settings = load_toml(SETTINGS)
    effective = {}
    if os.path.isdir(CONFIG_DIR):
        for n in sorted(os.listdir(CONFIG_DIR)):
            if n.endswith(".toml"):
                merge(effective, load_toml(os.path.join(CONFIG_DIR, n)))
    merge(effective, load_toml(SETTINGS))
    widgets = effective.get("widget", {})
    changed = []
    for name, bar in effective.get("bar", {}).items():
        if not isinstance(bar, dict):
            continue
        groups = {f"group:{g.get('id')}": g.get("members", []) for g in bar.get("capsule_group", [])}
        shown = [w for side in ("start", "center", "end") for e in bar.get(side, [])
                 for w in groups.get(e, [e])]
        yours = {monitor_stat(widgets, w) for w in shown if not w.startswith("roudix_")} - {None}
        center = bar.get("center", [])
        kept = [w for w in center
                if not (w.startswith("roudix_") and monitor_stat(widgets, w) in yours)]
        if kept != center:
            settings.setdefault("bar", {}).setdefault(name, {})["center"] = kept
            changed.append(name)
    if changed:
        backup_settings()
        write_toml_atomic(SETTINGS, settings)
        log(f"monitor already on the bar, not added twice ({', '.join(changed)})")


def copy_template(home_modules, source, target):
    """Start your own template from an existing one."""
    for root in (os.path.join(home_modules, "noctalia-templates"),
                 os.path.join(home_modules, "desktop", "noctalia", "templates")):
        folder = os.path.join(root, source)
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", source) and os.path.isdir(folder):
            break
    else:
        sys.exit(f"no template named '{source}'")
    if os.path.abspath(folder) == os.path.abspath(target):
        sys.exit("source and destination are the same template")
    shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(folder, target)
    # the source may be read-only (store): these files are meant to be edited
    for dirpath, _dirs, files in os.walk(target):
        os.chmod(dirpath, 0o755)
        for f in files:
            os.chmod(os.path.join(dirpath, f), 0o644)
    log(f"'{source}' copied to {target}: edit it freely")
    log(f'use it with: roudix.noctalia.template = "{os.path.basename(target)}";')


def set_config_template(home_modules, old, new):
    """Follow a rename or removal in local.nix. new=None drops the line (back to
    the default template). Returns True if local.nix used `old`."""
    path = os.path.join(home_modules, "local.nix")
    try:
        with open(path) as f:
            content = f.read()
    except FileNotFoundError:
        return False
    line = re.compile(r'(?m)^([ \t]*roudix\.noctalia\.template\s*=\s*)"%s"(\s*;[^\n]*\n?)' % re.escape(old))
    content, count = line.subn(lambda m: f'{m[1]}"{new}"{m[2]}' if new else "", content)
    if count:
        with open(path + ".tmp", "w") as f:
            f.write(content)
        shutil.copymode(path, path + ".tmp")
        os.replace(path + ".tmp", path)
    return bool(count)


def manage(args, home_modules):
    """Rename or remove one of YOUR templates; Roudix's are never touched."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", args.name or ""):
        sys.exit("usage: roudix-noctalia-save <name> --rename <new> | --remove")
    root = os.path.join(home_modules, "noctalia-templates")
    folder = os.path.join(root, args.name)
    if not os.path.isdir(folder):
        sys.exit(f"'{args.name}' is not one of your templates (Roudix's can't be renamed or removed)")
    builtin = os.path.join(home_modules, "desktop", "noctalia", "templates")
    if args.remove:
        # gitignored, so git can't bring it back: keep a copy
        trash = os.path.join(ROUDIX_STATE, "removed-templates",
                             f"{args.name}-{time.strftime('%Y%m%d-%H%M%S')}")
        os.makedirs(os.path.dirname(trash), exist_ok=True)
        shutil.move(folder, trash)
        log(f"'{args.name}' removed (copy kept in {trash})")
        # same name as a Roudix template: that one takes over, nothing to change
        if not os.path.isdir(os.path.join(builtin, args.name)) \
                and set_config_template(home_modules, args.name, None):
            log("it was in use: back to the default template, rebuild to apply")
        return
    new = args.rename
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", new) or new == "none":
        sys.exit("invalid new name (letters, digits, - and _)")
    if os.path.exists(os.path.join(root, new)) or os.path.exists(os.path.join(builtin, new)):
        sys.exit(f"'{new}' already exists")
    os.rename(folder, os.path.join(root, new))
    log(f"'{args.name}' renamed to '{new}'")
    if set_config_template(home_modules, args.name, new):
        log("local.nix updated, rebuild to apply")


def restore_source_locations(data):
    """`--credentials omit` also strips the `location` of every git plugin source, and a source
    without a location breaks plugin installs. Put the ones back that carry no secret."""
    sources = plugin_sources(data)
    missing = [s for s in sources if s.get("kind", "git") == "git" and not s.get("location")]
    if not missing:
        return
    result = subprocess.run(["noctalia", "config", "export", "--credentials", "keep"],
                            capture_output=True, text=True)
    live = {s.get("name"): s.get("location", "") for s in plugin_sources(tomllib.loads(result.stdout))} \
        if result.returncode == 0 else {}
    for s in missing:
        location = live.get(s.get("name"), "")
        if location and safe_location(location):
            s["location"] = location
        else:
            log(f"plugin source '{s.get('name')}': its URL may hold a secret, not saved in the template "
                "(add it yourself in the template if it is safe)")


def save(args):
    """`noctalia config export` -> modules/home/noctalia-templates/<name>/."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", args.name or "") or args.name == "none":
        sys.exit("usage: roudix-noctalia-save <name> [--from <template>] [--force]   (letters, digits, - and _)")
    flake = os.environ.get("NH_FLAKE") or os.path.join(HOME, ".config", "roudix")
    home_modules = os.path.join(flake, "modules", "home")
    if args.remove or args.rename is not None:
        manage(args, home_modules)
        return
    target = os.path.join(home_modules, "noctalia-templates", args.name)
    builtin = os.path.join(home_modules, "desktop", "noctalia", "templates", args.name)
    if not args.force and (os.path.exists(target) or os.path.exists(builtin)):
        sys.exit(f"'{args.name}' already exists (--force to replace it)")
    if args.source:
        copy_template(home_modules, args.source, target)
        return
    result = subprocess.run(["noctalia", "config", "export", "--credentials", "omit"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"noctalia config export failed: {result.stderr.strip()}")
    data = tomllib.loads(result.stdout)
    restore_source_locations(data)
    # theme and wallpaper stay yours, a template never carries them
    data.pop("theme", None)
    data.pop("wallpaper", None)
    shutil.rmtree(target, ignore_errors=True)
    write_toml_atomic(os.path.join(target, "50-config.toml"), data)
    log(f"saved to {target}")
    log(f'use it with: roudix.noctalia.template = "{args.name}";')


def finalize(args):
    gui_owned = [k for k in args.gui_owned.split(",") if k]
    marker = read_marker()
    overrides = json.loads(args.overrides)
    if args.mode == "home-manager":
        unset_changed(marker.get("overrides", {}), overrides)
        changed = marker.get("mode") != "home-manager" or marker.get("signature") != args.signature
        if changed:
            reset_settings(gui_owned)
        repair_plugin_sources()
        heal_plugin_caches()
        dedupe_monitors()
    else:
        if marker.get("mode") == "home-manager" and os.path.isdir(BACKUP):
            restore(gui_owned)
        else:
            seed(args.seed)
    write_marker(args.mode, args.signature, overrides)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["prepare", "finalize", "save"])
    p.add_argument("name", nargs="?", help="template name (save)")
    p.add_argument("--from", dest="source", help="copy this template instead (save)")
    p.add_argument("--force", action="store_true", help="replace an existing template (save)")
    manage_group = p.add_mutually_exclusive_group()
    manage_group.add_argument("--rename", metavar="NEW", help="rename one of your templates (save)")
    manage_group.add_argument("--remove", action="store_true", help="remove one of your templates (save)")
    p.add_argument("--mode", choices=["home-manager", "unmanaged"])
    p.add_argument("--signature", default="")
    p.add_argument("--seed", default="")
    p.add_argument("--gui-owned", default="theme,wallpaper")
    p.add_argument("--overrides", default="{}")
    args = p.parse_args()
    if args.action != "save" and not args.mode:
        p.error("--mode is required")
    {"prepare": prepare, "finalize": finalize, "save": save}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
