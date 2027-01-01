#!/usr/bin/env python3
"""
roudix-transfer — save and bring back the personal files of a Roudix.

local.nix, home/local.nix, the *-custom.nix of the compositors, firewall.local.nix and boot.local.nix are
gitignored, and /etc/roudix-user (personal flake and modules) is outside the repository: `git clone` never gives them back. This tool keeps them somewhere safe, in a form the
Roudix installer reads directly (Options → Previous Roudix):

    roudix-transfer save [PATH]      a .tar.gz (default ~/roudix-transfer-<date>.tar.gz), or a folder
                                   (a USB stick: <folder>/roudix-transfer/)
    roudix-transfer push [URL]       commit + push into YOUR Git repository (keep it private)
    roudix-transfer restore SOURCE   archive, folder or Git URL -> back into ~/.config/roudix
    roudix-transfer list             what would be saved
    roudix-transfer                  the window (a desktop session), or this help in a terminal

Which files count is decided by import_local.py, the very module the installer uses: a copy of it is
installed next to this script, so the two can never disagree.
"""
import argparse
import json
import os
import shutil
import socket
import sys
import threading
import time
from pathlib import Path

_HERE = os.path.dirname(os.path.realpath(__file__))
for _cand in (os.path.join(_HERE, "..", "lib", "roudix-transfer"), _HERE):
    if os.path.isfile(os.path.join(_cand, "import_local.py")):
        sys.path.insert(0, _cand)
        break
import import_local as il  # noqa: E402

# ── translations (gettext), same scheme as roudix-welcome ────────────────────
import gettext as _gettext  # noqa: E402
import glob as _glob  # noqa: E402

_DOMAIN = "roudix-transfer"


def _find_localedir(domain):
    cands = [os.environ.get("ROUDIX_LOCALEDIR", "")]
    d = _HERE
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
tr = _translation.gettext


def tr_noop(text):
    return text


# Messages of import_local (English, GUI-free): marked here, translated where shown.
_MESSAGES = (
    tr_noop("invalid repository URL"),
    tr_noop("invalid repository URL (expected an HTTPS address: host/owner/repo)"),
    tr_noop("only https:// repositories can be cloned from here"),
    tr_noop("do not put a password in the URL — use the access token field"),
    tr_noop("invalid branch name"),
    tr_noop("git is not available on this system"),
    tr_noop("the clone took too long — check the network"),
    tr_noop("repository not found, or private — add an access token (read-only is enough)"),
    tr_noop("cannot reach the server — check the network"),
    tr_noop("that branch does not exist in the repository"),
    tr_noop("git clone failed"),
    tr_noop("archive: too many files"),
    tr_noop("the repository did not answer in time"),
    tr_noop("cannot reach the repository"),
)


def _msg(exc) -> str:
    text = str(exc)
    if text.startswith("nothing to save"):
        return tr("Nothing to save: no local.nix / *-custom.nix found in {path}").format(path=text.split(" in ", 1)[-1])
    return tr(text)


# ── where things are ─────────────────────────────────────────────────────────

PRIVATE_NOTE = tr_noop("These files describe your machine and your choices: keep the repository private.")
RESTART_NOTE = tr_noop("Rebuild to apply them (the `update` alias, or `nh os switch`).")


def config_dir(arg=None) -> Path:
    """The Roudix checkout: --config-dir, $ROUDIX_CONFIG_DIR, ~/.config/roudix (where autoupdate and nh
    look), then /etc/nixos (a system installed by the ISO leaves a copy there)."""
    for cand in (arg, os.environ.get("ROUDIX_CONFIG_DIR"), str(Path.home() / ".config" / "roudix"), "/etc/nixos"):
        if cand and (Path(cand) / "flake.nix").is_file():
            return Path(cand)
    return Path(arg or os.environ.get("ROUDIX_CONFIG_DIR") or Path.home() / ".config" / "roudix")


def user_dir() -> Path:
    """The personal flake folder: $ROUDIX_USER_DIR or /etc/roudix-user."""
    return Path(os.environ.get("ROUDIX_USER_DIR") or il.USER_DIR)


def user_dir_ready() -> bool:
    return user_dir().is_dir() and os.access(user_dir(), os.W_OK)


def skipped_user_files(src) -> bool:
    """True when `src` holds personal flake files that this system cannot take yet."""
    return not user_dir_ready() and any(r.startswith(il.USER_PREFIX) for r in src.files)


NO_USER_DIR_NOTE = tr_noop("roudix-user files left out: {path} is missing or not writable. "
                           "Update and rebuild Roudix first, then restore again.")


def state_file() -> Path:
    base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "roudix-transfer" / "settings.json"


def load_settings() -> dict:
    try:
        return json.loads(state_file().read_text())
    except (OSError, ValueError):
        return {}


def save_settings(**kw):
    data = {**load_settings(), **kw}
    path = state_file()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
        os.chmod(path, 0o600)
    except OSError:
        pass


def workdir() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / "roudix-transfer" / "repo"


def default_archive() -> Path:
    return Path.home() / f"roudix-transfer-{time.strftime('%Y%m%d-%H%M')}.tar.gz"


# ── operations (shared by the CLI and the window) ────────────────────────────

def op_save(cfg: Path, target) -> tuple:
    """Archive when `target` looks like one, else a folder. Returns (path written, files)."""
    target = Path(target)
    if il.is_archive(target):
        return target, il.make_archive(cfg, target, user_dir=user_dir())
    dest = target if target.name == "roudix-transfer" else target / "roudix-transfer"
    return dest, il.copy_to_dir(cfg, dest, user_dir=user_dir())


def op_push(cfg: Path, remote: str, branch: str = "main") -> str:
    result = il.git_backup(cfg, remote, workdir(), branch=branch, user_dir=user_dir())
    save_settings(remote=remote, branch=branch)
    return result


def open_source(source: str, branch: str = "", token: str = ""):
    """archive / folder / Git URL -> Source (a temp dir for the first and last: remove it when done)."""
    host = "*"
    if il.is_archive(source) and Path(source).is_file():
        return il.inspect(il.extract_archive(source), host, kind="archive")
    if Path(source).is_dir():
        return il.resolve_folder(source, host) or il.inspect(source, host)
    return il.inspect(il.git_clone(source, branch=branch, token=token, allow_ssh=True), host, kind="git")


def op_restore_plan(cfg: Path, src, include_machine_files: bool = False) -> list:
    """Files of `src` that can go into `cfg`: a profile that does not exist in this checkout is
    skipped, and so is boot.local.nix (PARTUUIDs of the old disk) unless asked."""
    out = []
    for rel in src.files:
        parts = Path(rel).parts
        if parts[0] == "hosts" and not (cfg / "hosts" / parts[1]).is_dir():
            continue
        if rel in il.MACHINE_FILES and not include_machine_files:
            continue
        if rel.startswith(il.USER_PREFIX) and not user_dir_ready():
            continue
        out.append(rel)
    return out


def op_restore(cfg: Path, src, rels: list) -> list:
    snap = Path(src.path)
    return il.restore(snap, rels, cfg, bak_suffix=".pre-restore.bak", user_dir=user_dir())


def replaces(cfg: Path, src, rel: str) -> bool:
    """True when restoring `rel` would change a file that is already there."""
    try:
        dst = il.locate(cfg, rel, user_dir())
        return dst.is_file() and dst.read_bytes() != (Path(src.path) / rel).read_bytes()
    except OSError:
        return False


def cleanup(src):
    if src is not None and src.kind in ("git", "archive"):
        shutil.rmtree(src.path, ignore_errors=True)


# ── command line ─────────────────────────────────────────────────────────────

def cmd_list(args) -> int:
    cfg = config_dir(args.config_dir)
    rels = il.collect(cfg, "*", user_dir())
    print(tr("Roudix configuration: {path}").format(path=cfg))
    if not rels:
        print(tr("Nothing to save: no local.nix / *-custom.nix found in {path}").format(path=cfg))
        return 1
    for rel in rels:
        print("  " + rel)
    return 0


def cmd_save(args) -> int:
    cfg = config_dir(args.config_dir)
    target = args.path or default_archive()
    try:
        dest, rels = op_save(cfg, target)
    except il.ImportSourceError as exc:
        print(_msg(exc), file=sys.stderr)
        return 1
    print(tr("✓ {count} file(s) saved: {dest}").format(count=len(rels), dest=dest))
    for rel in rels:
        print("  " + rel)
    print(tr("Import it from the installer (Options → Previous Roudix), or: roudix-transfer restore {dest}").format(dest=dest))
    return 0


def cmd_push(args) -> int:
    cfg = config_dir(args.config_dir)
    saved = load_settings()
    remote = args.url or saved.get("remote")
    if not remote:
        print(tr("Give the repository: roudix-transfer push {address}").format(address="git@github.com:you/roudix-files.git"), file=sys.stderr)
        return 2
    branch = args.branch or saved.get("branch") or "main"
    try:
        result = op_push(cfg, remote, branch)
    except il.ImportSourceError as exc:
        print(_msg(exc), file=sys.stderr)
        return 1
    print(tr("✓ nothing changed since the last backup.") if result == "unchanged"
          else tr("✓ saved and pushed to {remote}").format(remote=remote))
    print(tr(PRIVATE_NOTE))
    return 0


def cmd_restore(args) -> int:
    cfg = config_dir(args.config_dir)
    token = os.environ.get("ROUDIX_BACKUP_TOKEN", "")
    try:
        src = open_source(args.source, branch=args.branch or "", token=token)
    except il.ImportSourceError as exc:
        print(_msg(exc), file=sys.stderr)
        return 1
    try:
        rels = op_restore_plan(cfg, src, args.all)
        if skipped_user_files(src):
            print(tr(NO_USER_DIR_NOTE).format(path=user_dir()), file=sys.stderr)
        if not rels:
            print(tr("Nothing to restore from {source} for the profiles of this system.").format(source=args.source),
                  file=sys.stderr)
            return 1
        print(tr("Into {path}:").format(path=cfg))
        for rel in rels:
            print("  " + rel + ("   " + tr("(replaces yours, kept as .pre-restore.bak)") if replaces(cfg, src, rel) else ""))
        if not args.yes and sys.stdin.isatty():
            if input(tr("Restore these files? [y/N] ")).strip().lower() not in ("y", "yes", "o", "oui"):
                print(tr("Nothing was changed."))
                return 0
        elif not args.yes:
            print(tr("Not a terminal: add --yes to restore."), file=sys.stderr)
            return 2
        done = op_restore(cfg, src, rels)
    finally:
        cleanup(src)
    print(tr("✓ {count} file(s) restored.").format(count=len(done)))
    print(tr(RESTART_NOTE))
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="roudix-transfer", description=tr("Save and restore the personal files of a Roudix."))
    p.add_argument("--config-dir", metavar="DIR", help=tr("the Roudix checkout (default: ~/.config/roudix)"))
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("list", help=tr("show what would be saved")).set_defaults(fn=cmd_list)
    s = sub.add_parser("save", help=tr("write an archive (.tar.gz) or a folder (a USB stick)"))
    s.add_argument("path", nargs="?", help=tr("archive file or folder (default: ~/roudix-transfer-<date>.tar.gz)"))
    s.set_defaults(fn=cmd_save)
    s = sub.add_parser("push", help=tr("commit and push into your own Git repository"))
    s.add_argument("url", nargs="?", help=tr("repository (remembered after the first time)"))
    s.add_argument("--branch", help=tr("branch (default: main)"))
    s.set_defaults(fn=cmd_push)
    s = sub.add_parser("restore", help=tr("bring the files back from an archive, a folder or a Git URL"))
    s.add_argument("source")
    s.add_argument("--branch", help=tr("branch to clone"))
    s.add_argument("--all", action="store_true",
                   help=tr("also restore boot.local.nix (other systems of the Limine menu: same PC only)"))
    s.add_argument("--yes", "-y", action="store_true", help=tr("do not ask"))
    s.set_defaults(fn=cmd_restore)
    return p


# ── window ───────────────────────────────────────────────────────────────────

def run_gui(config_arg=None) -> int:
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio, GLib, Gtk

    class Window(Adw.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app, title="Roudix Transfer")
            self.set_default_size(640, 760)
            self.cfg = config_dir(config_arg)
            self.busy = False

            view = Adw.ToolbarView()
            view.add_top_bar(Adw.HeaderBar())
            self.toasts = Adw.ToastOverlay()
            page = Adw.PreferencesPage()
            self.toasts.set_child(page)
            view.set_content(self.toasts)
            self.set_content(view)

            # ── what is saved
            self.files_group = Adw.PreferencesGroup(
                title=tr("Your personal files"),
                description=tr("Gitignored, so a fresh install or a new PC would not have them."))
            page.add(self.files_group)
            self._file_rows = []

            # ── save
            save = Adw.PreferencesGroup(
                title=tr("Save"),
                description=tr("The Roudix installer reads all of these (Options → Previous Roudix)."))
            page.add(save)
            row = Adw.ActionRow(title=tr("To an archive"), subtitle=tr("A single .tar.gz file you can copy anywhere."))
            btn = Gtk.Button(label=tr("Choose…"), valign=Gtk.Align.CENTER)
            btn.connect("clicked", lambda *_: self.save_archive())
            row.add_suffix(btn)
            save.add(row)
            row = Adw.ActionRow(title=tr("To a folder or a USB stick"),
                                subtitle=tr("Creates a roudix-transfer folder inside the one you pick."))
            btn = Gtk.Button(label=tr("Choose…"), valign=Gtk.Align.CENTER)
            btn.connect("clicked", lambda *_: self.save_folder())
            row.add_suffix(btn)
            save.add(row)

            git = Adw.PreferencesGroup(
                title=tr("To your Git repository"),
                description=tr("Works from any PC with network: the installer can clone it, no USB stick needed. "
                               "Keep the repository private — it describes your machine and your choices. "
                               "Your usual git / SSH setup is used."))
            page.add(git)
            saved = load_settings()
            self.remote_row = Adw.EntryRow(title=tr("Repository ({address})").format(address="git@github.com:you/roudix-files.git"))
            self.remote_row.set_text(saved.get("remote", ""))
            self.branch_row = Adw.EntryRow(title=tr("Branch"))
            self.branch_row.set_text(saved.get("branch", "main"))
            self.push_btn = Gtk.Button(label=tr("Push"), valign=Gtk.Align.CENTER, css_classes=["suggested-action"])
            self.push_btn.connect("clicked", lambda *_: self.push())
            self.remote_row.add_suffix(self.push_btn)
            git.add(self.remote_row)
            git.add(self.branch_row)

            # ── restore
            rest = Adw.PreferencesGroup(
                title=tr("Restore on this system"),
                description=tr("Puts the files back into your Roudix folder; yours are kept as .pre-restore.bak. "
                               "For a brand-new PC use the installer instead: it keeps this PC's hardware."))
            page.add(rest)
            row = Adw.ActionRow(title=tr("From an archive"))
            btn = Gtk.Button(label=tr("Choose…"), valign=Gtk.Align.CENTER)
            btn.connect("clicked", lambda *_: self.restore_archive())
            row.add_suffix(btn)
            rest.add(row)
            row = Adw.ActionRow(title=tr("From a folder"))
            btn = Gtk.Button(label=tr("Choose…"), valign=Gtk.Align.CENTER)
            btn.connect("clicked", lambda *_: self.restore_folder())
            row.add_suffix(btn)
            rest.add(row)
            self.restore_url_row = Adw.EntryRow(title=tr("From a Git repository"))
            self.restore_url_row.set_text(saved.get("remote", ""))
            btn = Gtk.Button(label=tr("Fetch"), valign=Gtk.Align.CENTER)
            btn.connect("clicked", lambda *_: self.restore_git())
            self.restore_url_row.add_suffix(btn)
            rest.add(self.restore_url_row)

            self.refresh_files()

        # ── helpers
        def toast(self, text):
            self.toasts.add_toast(Adw.Toast(title=text, timeout=6))

        def refresh_files(self):
            for row in self._file_rows:
                self.files_group.remove(row)
            self._file_rows.clear()
            rels = il.collect(self.cfg, "*", user_dir())
            if not rels:
                rels_text = tr("Nothing found in {path}").format(path=self.cfg)
                row = Adw.ActionRow(title=rels_text)
                self.files_group.add(row)
                self._file_rows.append(row)
                return
            for rel in rels:
                row = Adw.ActionRow(title=Path(rel).name, subtitle=rel)
                self.files_group.add(row)
                self._file_rows.append(row)

        def run_bg(self, work, done):
            """work() in a thread -> done(result, error message or '') on the main loop."""
            if self.busy:
                return
            self.busy = True

            def target():
                try:
                    res, err = work(), ""
                except il.ImportSourceError as exc:
                    res, err = None, _msg(exc)
                except OSError as exc:
                    res, err = None, str(exc)
                GLib.idle_add(finish, res, err)

            def finish(res, err):
                self.busy = False
                done(res, err)
                return False

            threading.Thread(target=target, daemon=True).start()

        # ── save
        def save_archive(self):
            dialog = Gtk.FileDialog(title=tr("Save the archive"))
            dialog.set_initial_name(default_archive().name)
            dialog.set_initial_folder(Gio.File.new_for_path(str(Path.home())))

            def cb(d, res):
                try:
                    path = d.save_finish(res).get_path()
                except GLib.Error:
                    return
                if not il.is_archive(path):
                    path += ".tar.gz"
                self._save(path)

            dialog.save(self, None, cb)

        def save_folder(self):
            dialog = Gtk.FileDialog(title=tr("Choose the folder or the USB stick"))

            def cb(d, res):
                try:
                    path = d.select_folder_finish(res).get_path()
                except GLib.Error:
                    return
                self._save(path)

            dialog.select_folder(self, None, cb)

        def _save(self, target):
            def done(res, err):
                if err:
                    self.toast(err)
                else:
                    dest, rels = res
                    self.toast(tr("✓ {count} file(s) saved: {dest}").format(count=len(rels), dest=dest))

            self.run_bg(lambda: op_save(self.cfg, target), done)

        def push(self):
            remote, branch = self.remote_row.get_text().strip(), self.branch_row.get_text().strip() or "main"
            if not remote:
                self.toast(tr("Type the repository first."))
                return
            self.push_btn.set_sensitive(False)

            def done(res, err):
                self.push_btn.set_sensitive(True)
                if err:
                    self.toast(err)
                else:
                    self.toast(tr("✓ nothing changed since the last backup.") if res == "unchanged"
                               else tr("✓ saved and pushed."))

            self.run_bg(lambda: op_push(self.cfg, remote, branch), done)

        # ── restore
        def restore_archive(self):
            dialog = Gtk.FileDialog(title=tr("Choose the archive"))
            flt = Gtk.FileFilter()
            flt.set_name(tr("Roudix backup (.tar.gz, .zip)"))
            for pat in ("*.tar.gz", "*.tgz", "*.tar.xz", "*.tar.bz2", "*.tar", "*.zip"):
                flt.add_pattern(pat)
            filters = Gio.ListStore.new(Gtk.FileFilter)
            filters.append(flt)
            dialog.set_filters(filters)

            def cb(d, res):
                try:
                    self._restore_from(d.open_finish(res).get_path())
                except GLib.Error:
                    pass

            dialog.open(self, None, cb)

        def restore_folder(self):
            dialog = Gtk.FileDialog(title=tr("Choose the folder"))

            def cb(d, res):
                try:
                    self._restore_from(d.select_folder_finish(res).get_path())
                except GLib.Error:
                    pass

            dialog.select_folder(self, None, cb)

        def restore_git(self):
            url = self.restore_url_row.get_text().strip()
            if url:
                self._restore_from(url)

        def _restore_from(self, source):
            def done(src, err):
                if err:
                    self.toast(err)
                    return
                rels = op_restore_plan(self.cfg, src)
                if skipped_user_files(src):
                    self.toast(tr(NO_USER_DIR_NOTE).format(path=user_dir()))
                if not rels:
                    cleanup(src)
                    self.toast(tr("Nothing to restore from there for the profiles of this system."))
                    return
                self._confirm(src, rels)

            self.run_bg(lambda: open_source(source), done)

        def _confirm(self, src, rels):
            lines = "\n".join(("• " + r + ("  (" + tr("replaces yours") + ")" if replaces(self.cfg, src, r) else ""))
                              for r in rels)
            dialog = Adw.AlertDialog(heading=tr("Restore these files?"),
                                     body=tr("Into {path}:").format(path=self.cfg) + "\n\n" + lines)
            dialog.add_response("cancel", tr("Cancel"))
            dialog.add_response("restore", tr("Restore"))
            dialog.set_response_appearance("restore", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.set_default_response("cancel")

            def answered(d, response):
                try:
                    if response == "restore":
                        done = op_restore(self.cfg, src, rels)
                        self.toast(tr("✓ {count} file(s) restored.").format(count=len(done)) + " " + tr(RESTART_NOTE))
                        self.refresh_files()
                finally:
                    cleanup(src)

            dialog.connect("response", answered)
            dialog.present(self)

    class App(Adw.Application):
        def __init__(self):
            super().__init__(application_id="io.roudix.Transfer", flags=Gio.ApplicationFlags.FLAGS_NONE)

        def do_activate(self):
            win = self.props.active_window or Window(self)
            win.present()

    return App().run([sys.argv[0]])


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(argv)
    if getattr(args, "fn", None):
        return args.fn(args)
    has_display = bool(os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY"))
    if has_display and not (sys.stdin.isatty() and sys.stdout.isatty() and argv):
        try:
            return run_gui(args.config_dir)
        except (ImportError, ValueError) as exc:
            print(f"roudix-transfer: the window is not available ({exc})", file=sys.stderr)
    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
