"""
"Previous Roudix" block, at the top of the Options page.

It sits BEFORE the questions on purpose: an imported local.nix already answers most of them (desktop,
apps, locale, bootloader…), so once the files are chosen the page hides those groups. What stays
asked is what describes THIS machine (GPU, CPU, laptop…): the files may come from another PC.

Three kinds of source, all ending as a plain directory that import_local.collect() reads:

    a folder found on a mounted disk / USB stick, or picked by hand
    a Git repository  — the user's own, cloned over https (a token for a private one)
    an archive        — the .tar.gz made by roudix-transfer, or a GitHub "Download ZIP"

The installer booted from a USB stick cannot rely on putting files on it, hence the Git source:
the network is there anyway (the installer clones Roudix itself).
"""
import atexit
import shutil
import threading
from pathlib import Path

from gi.repository import Adw, Gio, GLib, Gtk

from roudix_installer import existing_nixos, import_local
from roudix_installer.i18n import tr, tr_noop
from roudix_installer.ui_helpers import dialog_start_folder

# Messages of import_local (English, GTK-free): marked here so they are translated where shown.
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
)

KIND_DIR, KIND_GIT, KIND_FILE = "dir", "git", "file"


class ImportGroup(Gtk.Box):
    def __init__(self, state, on_changed):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.state = state
        self.on_changed = on_changed
        self._entries: list = []          # (kind, Source | None, label) — index = combo position
        self._resolved = None             # Source of the fetched / picked git / archive / folder
        self._busy = False

        self.group = Adw.PreferencesGroup(
            title=tr("Previous Roudix"),
            description=tr("Bring back the local.nix and *-custom.nix files of an earlier Roudix — from a "
                           "disk or USB stick, from your Git repository, or from a backup archive. They "
                           "answer the questions below: only the hardware of this PC is still asked."))
        self.append(self.group)

        self.switch = Adw.SwitchRow(title=tr("Import my local.nix / *-custom.nix"))
        self.switch.connect("notify::active", lambda *_: self._changed())
        self.group.add(self.switch)

        self.source_row = Adw.ComboRow(title=tr("Source"))
        self.source_row.connect("notify::selected", lambda *_: self._on_source_selected())
        self.group.add(self.source_row)

        # ── Git repository
        self.url_row = Adw.EntryRow(title=tr("Repository (github.com/you/your-roudix-files)"))
        self.branch_row = Adw.EntryRow(title=tr("Branch (empty = default)"))
        self.token_row = Adw.PasswordEntryRow(title=tr("Access token — private repository only"))
        self.fetch_btn = Gtk.Button(label=tr("Fetch"), valign=Gtk.Align.CENTER, css_classes=["suggested-action"])
        self.fetch_btn.connect("clicked", lambda *_: self._fetch_git())
        self.url_row.connect("entry-activated", lambda *_: self._fetch_git())
        self.url_row.add_suffix(self.fetch_btn)
        for row in (self.url_row, self.branch_row, self.token_row):
            self.group.add(row)

        # ── Folder / archive picked by hand
        self.file_row = Adw.ActionRow(title=tr("Folder or archive"), subtitle=tr("Nothing chosen yet"))
        folder_btn = Gtk.Button(label=tr("Folder…"), valign=Gtk.Align.CENTER)
        folder_btn.connect("clicked", lambda *_: self._pick(folder=True))
        archive_btn = Gtk.Button(label=tr("Archive…"), valign=Gtk.Align.CENTER)
        archive_btn.connect("clicked", lambda *_: self._pick(folder=False))
        self.file_row.add_suffix(folder_btn)
        self.file_row.add_suffix(archive_btn)
        self.group.add(self.file_row)

        # ── Another PC?
        self.keep_hw_row = Adw.SwitchRow(
            title=tr("Keep the hardware of this PC"),
            subtitle=tr("GPU, CPU, laptop, RGB… are asked below and replace the ones of the old files "
                        "(leave on if these files come from another PC)."))
        self.keep_hw_row.set_active(state.import_keep_hardware)
        self.keep_hw_row.connect("notify::active", lambda *_: self._changed())
        self.group.add(self.keep_hw_row)

        self.status = Gtk.Label(xalign=0, wrap=True, css_classes=["caption"], margin_start=12, margin_end=12,
                                visible=False)
        self.append(self.status)

        atexit.register(self._cleanup_temp)
        self.refresh()

    # ── public ────────────────────────────────────────────────────────────

    @property
    def active(self) -> bool:
        return self.switch.get_active()

    @property
    def keep_hardware(self) -> bool:
        return self.keep_hw_row.get_active()

    def refresh(self):
        """Look for a previous Roudix on this system / on mounted disks (done once, the page is built once)."""
        s = self.state
        existing = s.mode == existing_nixos.MODE_EXISTING
        found = import_local.find_sources(s.hostname, existing_nixos.config_dir_for(s.username) if existing else None)
        self._entries = [(KIND_DIR, src, f"{src.path} — {', '.join(f.rsplit('/', 1)[-1] for f in src.files)}")
                         for src in found]
        self._entries += [(KIND_GIT, None, tr("A Git repository (GitHub, GitLab…)")),
                          (KIND_FILE, None, tr("A folder or an archive…"))]
        self.source_row.set_model(Gtk.StringList.new([label for _k, _s, label in self._entries]))
        self.source_row.set_selected(0)
        # Converting a NixOS moves the old checkout aside, so yes is the safe default there; a mounted
        # old disk is only offered on a fresh install (unless --import-from named one).
        self.switch.set_active(bool(found) and (existing or bool(import_local.forced_source())))
        self._on_source_selected()

    def validate(self):
        """None when the page may continue, else the message to show."""
        if self.active and not (self._current_source() and self._current_source().files):
            return tr("Fetch or choose the files to import first, or turn the import off.")
        return None

    # ── internals ─────────────────────────────────────────────────────────

    def _kind(self) -> str:
        idx = self.source_row.get_selected()
        return self._entries[idx][0] if 0 <= idx < len(self._entries) else KIND_FILE

    def _current_source(self):
        idx = self.source_row.get_selected()
        if not 0 <= idx < len(self._entries):
            return None
        kind, src, _label = self._entries[idx]
        return src if kind == KIND_DIR else self._resolved

    def _on_source_selected(self):
        self._changed()

    def _changed(self):
        """Mirror the widgets into the wizard state, then let the page re-filter its questions."""
        s = self.state
        on = self.active
        kind = self._kind()
        src = self._current_source() if on else None
        for row in (self.url_row, self.branch_row, self.token_row):
            row.set_visible(on and kind == KIND_GIT)
        self.file_row.set_visible(on and kind == KIND_FILE)
        self.source_row.set_visible(on)
        self.keep_hw_row.set_visible(on)

        ok = bool(on and src is not None and src.files)
        s.import_local = ok
        s.import_keep_hardware = self.keep_hardware
        if ok:
            s.import_source = str(src.path)
            s.import_kind = src.kind
            if kind == KIND_DIR:
                s.import_label = str(src.path)
            s.import_cleanup = str(src.path) if src.kind in ("git", "archive") else ""
        else:
            s.import_source, s.import_kind, s.import_cleanup = "", "dir", ""
        self._show_status(src)
        self.on_changed()

    def _show_status(self, src):
        self.status.remove_css_class("error")
        self.status.remove_css_class("success")
        if self._busy:
            return
        if src is None:
            self.status.set_label("")
            self.status.set_visible(False)
            return
        names = ", ".join(f.rsplit("/", 1)[-1] for f in src.files)
        if src.files:
            text = tr("✓ {count} file(s) will be imported: {names}").format(count=len(src.files), names=names)
            if src.other_hosts:
                text += "\n" + tr("Also found for another profile (not imported): {hosts}").format(
                    hosts=", ".join(src.other_hosts))
            self.status.add_css_class("success")
        else:
            text = tr("No local.nix / *-custom.nix for “{host}” found there.").format(host=self.state.hostname)
            if src.other_hosts:
                text += " " + tr("Found for: {hosts}").format(hosts=", ".join(src.other_hosts))
            self.status.add_css_class("error")
        self.status.set_label(text)
        self.status.set_visible(True)

    def _error(self, message: str):
        self.status.remove_css_class("success")
        self.status.add_css_class("error")
        self.status.set_label(tr(message))
        self.status.set_visible(True)

    # ── git ───────────────────────────────────────────────────────────────

    def _fetch_git(self):
        if self._busy:
            return
        url, branch, token = self.url_row.get_text(), self.branch_row.get_text(), self.token_row.get_text()
        try:
            import_local.normalize_git_url(url)
        except import_local.ImportSourceError as exc:
            self._error(str(exc))
            return
        self._busy = True
        self.fetch_btn.set_sensitive(False)
        self.status.remove_css_class("error")
        self.status.set_label(tr("Fetching the repository…"))
        self.status.set_visible(True)
        host = self.state.hostname

        def work():
            try:
                path = import_local.git_clone(url, branch=branch, token=token)
                result = (import_local.inspect(path, host, kind="git"), "")
            except import_local.ImportSourceError as exc:
                result = (None, str(exc))
            GLib.idle_add(self._git_done, result[0], result[1], url.strip())

        threading.Thread(target=work, daemon=True).start()

    def _git_done(self, source, error, url):
        self._busy = False
        self.fetch_btn.set_sensitive(True)
        if source is None:
            self._error(error)
            return False
        self._replace_resolved(source, url)
        return False

    # ── folder / archive ──────────────────────────────────────────────────

    def _pick(self, folder: bool):
        dialog = Gtk.FileDialog(title=tr("Choose the folder") if folder else tr("Choose the archive"))
        if not folder:
            flt = Gtk.FileFilter()
            flt.set_name(tr("Roudix backup (.tar.gz, .zip)"))
            for pat in ("*.tar.gz", "*.tgz", "*.tar.xz", "*.tar.bz2", "*.tar", "*.zip"):
                flt.add_pattern(pat)
            filters = Gio.ListStore.new(Gtk.FileFilter)
            filters.append(flt)
            dialog.set_filters(filters)
        dialog.set_initial_folder(Gio.File.new_for_path(dialog_start_folder()))
        parent = self.get_root()
        done = (lambda d, res: self._picked(d.select_folder_finish(res))) if folder \
            else (lambda d, res: self._picked(d.open_finish(res)))

        def cb(d, res):
            try:
                done(d, res)
            except GLib.Error as exc:
                if not (exc.matches(Gtk.DialogError.quark(), Gtk.DialogError.DISMISSED)
                        or exc.matches(Gtk.DialogError.quark(), Gtk.DialogError.CANCELLED)):
                    self._error(exc.message)

        (dialog.select_folder if folder else dialog.open)(parent, None, cb)

    def _picked(self, gfile):
        path = gfile.get_path() if gfile else None
        if not path:
            return
        host = self.state.hostname
        try:
            if import_local.is_archive(path):
                source = import_local.inspect(import_local.extract_archive(path), host, kind="archive")
            else:
                source = import_local.resolve_folder(path, host) or import_local.inspect(path, host)
        except import_local.ImportSourceError as exc:
            self._error(str(exc))
            return
        self.file_row.set_subtitle(path)
        self._replace_resolved(source, Path(path).name if source.kind == "archive" else str(source.path))

    # ── shared ────────────────────────────────────────────────────────────

    def _replace_resolved(self, source, label):
        self._cleanup_temp()
        self._resolved = source
        self.state.import_label = label
        self._changed()

    def _cleanup_temp(self):
        """Remove the clone / extracted archive made by this page (never a folder of the user's)."""
        old = self._resolved
        if old is not None and old.kind in ("git", "archive"):
            shutil.rmtree(old.path, ignore_errors=True)
        self._resolved = None
        if self.state.import_cleanup and old is not None and str(old.path) == self.state.import_cleanup:
            self.state.import_cleanup = ""
