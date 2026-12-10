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
import shutil
import sys
import time
import tomllib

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


def write_marker(mode, signature):
    os.makedirs(ROUDIX_STATE, exist_ok=True)
    tmp = MARKER + ".tmp"
    with open(tmp, "w") as f:
        json.dump({"mode": mode, "signature": signature}, f)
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


def reset_settings(gui_owned):
    if not os.path.isfile(SETTINGS):
        return
    data = load_toml(SETTINGS)
    kept = {k: v for k, v in data.items() if k in gui_owned or k == "config_version"}
    if kept == data:
        return
    os.makedirs(SETTINGS_BACKUPS, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    shutil.copy2(SETTINGS, os.path.join(SETTINGS_BACKUPS, f"settings-{stamp}.toml"))
    old = sorted(os.listdir(SETTINGS_BACKUPS))
    for n in old[:-KEEP_SETTINGS_BACKUPS]:
        os.remove(os.path.join(SETTINGS_BACKUPS, n))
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


def finalize(args):
    gui_owned = [k for k in args.gui_owned.split(",") if k]
    marker = read_marker()
    if args.mode == "home-manager":
        changed = marker.get("mode") != "home-manager" or marker.get("signature") != args.signature
        if changed:
            reset_settings(gui_owned)
    else:
        if marker.get("mode") == "home-manager" and os.path.isdir(BACKUP):
            restore(gui_owned)
        else:
            seed(args.seed)
    write_marker(args.mode, args.signature)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["prepare", "finalize"])
    p.add_argument("--mode", required=True, choices=["home-manager", "unmanaged"])
    p.add_argument("--signature", default="")
    p.add_argument("--seed", default="")
    p.add_argument("--gui-owned", default="theme,wallpaper")
    args = p.parse_args()
    {"prepare": prepare, "finalize": finalize}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
