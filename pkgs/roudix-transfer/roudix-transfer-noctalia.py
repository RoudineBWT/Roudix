#!/usr/bin/env python3
# roudix-transfer drawn with the Noctalia team's toolkit (see ../roudix-ui).
# The command line, the operations and the translations are those of roudix-transfer.py.
import importlib.util, os, sys, threading
from pathlib import Path

_here = Path(__file__).resolve().parent
_lib = _here.parent / "lib" / "roudix-transfer"
if _lib.is_dir():
    sys.path.insert(0, str(_lib))
    import roudix_transfer as core
else:  # run from a checkout
    sys.path[:0] = [str(_here.parent / "roudix-ui"),
                    str(_here.parent.parent / "iso" / "roudix-installer" / "src" / "roudix_installer")]
    _spec = importlib.util.spec_from_file_location("roudix_transfer", _here / "roudix-transfer.py")
    core = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(core)
import roudix_ui as ui

tr, il = core.tr, core.il
ARCHIVES = ("*.tar.gz", "*.tgz", "*.tar.xz", "*.tar.bz2", "*.tar", "*.zip")


class Transfer:
    def __init__(self, config_arg=None):
        self.app = ui.App("io.roudix.Transfer", width=680, height=760, icon="io.roudix.transfer")
        self.app.view = self.view
        self.cfg = core.config_dir(config_arg)
        saved = core.load_settings()
        self.remote, self.branch = saved.get("remote", ""), saved.get("branch", "main")
        self.url = self.remote
        self.page, self.picker, self.title = "home", None, ""
        self.message, self.error = "", False
        self.worker, self.source, self.rels, self.closed = None, None, [], False
        self.choosing = False

    def go(self, page):
        self.page = page
        self.app.render()

    def say(self, message, error=False):
        self.message, self.error = message, error
        self.go("home")

    @property
    def busy(self):
        return self.worker is not None or self.choosing

    # ── Screens ──────────────────────────────────────────────────────────
    def view(self):
        return getattr(self, "page_" + self.page)()

    def page_home(self):
        def card(title, text, *nodes):
            return ui.card(ui.label(title, "heading"), ui.label(text, "caption"), *nodes)

        def choose(text, action):
            return ui.row(ui.label(text, grow=True), ui.button(tr("Choose…"), action, enabled=not self.busy))

        def field(title, attr, *extra):
            return ui.column(ui.label(title, "caption"),
                             ui.row(ui.entry(getattr(self, attr), lambda v: setattr(self, attr, v), key=attr), *extra))

        nodes = []
        if self.worker:
            nodes.append(ui.label("…", "heading"))
        elif self.message:
            nodes.append(ui.label(self.message, "error" if self.error else "heading"))

        rels = il.collect(self.cfg, "*", core.user_dir())
        nodes.append(card(tr("Your personal files"), tr("Gitignored, so a fresh install or a new PC would not have them."),
                          *[ui.label(r) for r in rels] or [ui.label(tr("Nothing found in {path}").format(path=self.cfg))]))
        nodes.append(card(tr("Save"), tr("The Roudix installer reads all of these (Options → Previous Roudix)."),
                          choose(tr("To an archive"), self.save_archive),
                          choose(tr("To a folder or a USB stick"), self.save_folder)))
        nodes.append(card(tr("To your Git repository"),
                          tr("Works from any PC with network: the installer can clone it, no USB stick needed. "
                             "Keep the repository private — it describes your machine and your choices. "
                             "Your usual git / SSH setup is used."),
                          field(tr("Repository ({address})").format(address="git@github.com:you/roudix-files.git"), "remote"),
                          field(tr("Branch"), "branch",
                                ui.button(tr("Push"), self.push, "primary", enabled=not self.busy))))
        nodes.append(card(tr("Restore on this system"),
                          tr("Puts the files back into your Roudix folder; yours are kept as .pre-restore.bak. "
                             "For a brand-new PC use the installer instead: it keeps this PC's hardware."),
                          choose(tr("From an archive"), self.restore_archive),
                          choose(tr("From a folder"), self.restore_folder),
                          field(tr("From a Git repository"), "url",
                                ui.button(tr("Fetch"), self.restore_git, enabled=not self.busy))))
        return ui.page("Roudix Transfer", nodes, name="home")

    def page_pick(self):
        return ui.page(self.title, self.picker.nodes(), name="pick:" + self.picker.path,
                       back=lambda: self.go("home"))

    def page_confirm(self):
        nodes = [ui.label(tr("Into {path}:").format(path=self.cfg))]
        nodes += [ui.label("• " + r + ("  (" + tr("replaces yours") + ")" if core.replaces(self.cfg, self.source, r) else ""))
                  for r in self.rels]
        nodes.append(ui.row(ui.button(tr("Cancel"), self.cancel_restore),
                            ui.button(tr("Restore"), self.restore, "destructive")))
        return ui.page(tr("Restore these files?"), nodes, name="confirm", back=self.cancel_restore)

    # ── Actions ──────────────────────────────────────────────────────────
    def pick(self, title, on_pick, **kwargs):
        """Ask the desktop's file chooser; without a portal, the built-in list."""
        if self.busy:
            return
        self.choosing, self.message = True, ""
        self.app.render()

        def ask():
            try:
                path = ui.choose_file(title, folder="choose" in kwargs and "filename" not in kwargs,
                                      save_name=kwargs.get("filename"), filter_name=tr("Roudix backup (.tar.gz, .zip)"),
                                      patterns=ARCHIVES if "accept" in kwargs else ())
            except Exception as exc:  # noqa: BLE001 — no portal, no PyGObject...
                print(f"roudix-transfer: no desktop file chooser ({exc})", file=sys.stderr)
                self.choosing = False
                return self.browse(title, on_pick, **kwargs)
            self.choosing = False
            if self.closed:
                return
            if path:
                on_pick(path)
            else:
                self.app.render()

        # Daemon: a chooser left open must not keep the app alive once its window is closed.
        threading.Thread(target=ask, daemon=True).start()

    def browse(self, title, on_pick, **kwargs):
        self.title = title
        self.picker = ui.Picker(self.app, on_pick, **kwargs)
        self.go("pick")

    def run_bg(self, work, done):
        """work() in a thread -> done(result). Not a daemon: closing the window must not cut a save short."""
        if self.busy:
            return

        def target():
            result, error = None, ""
            try:
                result = work()
            except il.ImportSourceError as exc:
                error = core._msg(exc)
            except Exception as exc:  # noqa: BLE001 — shown in the window
                error = str(exc)
            self.worker = None
            if error:
                self.say(error, error=True)
            else:
                done(result)

        self.worker = threading.Thread(target=target)
        self.message = ""
        self.go("home")
        self.worker.start()

    def save_archive(self):
        def picked(path):
            self._save(path if il.is_archive(path) else path + ".tar.gz")

        self.pick(tr("Save the archive"), picked, choose=tr("Save"), filename=core.default_archive().name)

    def save_folder(self):
        self.pick(tr("Choose the folder or the USB stick"), self._save, choose=tr("Save"))

    def _save(self, target):
        def done(result):
            dest, rels = result
            self.say(tr("✓ {count} file(s) saved: {dest}").format(count=len(rels), dest=dest))

        self.run_bg(lambda: core.op_save(self.cfg, target), done)

    def push(self):
        remote, branch = self.remote.strip(), self.branch.strip() or "main"
        if not remote:
            return self.say(tr("Type the repository first."), error=True)

        def done(result):
            self.say(tr("✓ nothing changed since the last backup.") if result == "unchanged" else tr("✓ saved and pushed."))

        self.run_bg(lambda: core.op_push(self.cfg, remote, branch), done)

    def restore_archive(self):
        self.pick(tr("Choose the archive"), self._restore_from, accept=il.is_archive)

    def restore_folder(self):
        self.pick(tr("Choose the folder"), self._restore_from, choose=tr("Restore"))

    def restore_git(self):
        if self.url.strip():
            self._restore_from(self.url.strip())

    def _restore_from(self, source):
        def done(src):
            self.source = src
            if self.closed:
                return
            rels = core.op_restore_plan(self.cfg, src)
            note = tr(core.NO_USER_DIR_NOTE).format(path=core.user_dir()) if core.skipped_user_files(src) else ""
            if not rels:
                self.drop_source()
                return self.say(note or tr("Nothing to restore from there for the profiles of this system."), error=True)
            self.rels, self.message, self.error = rels, note, bool(note)
            self.go("confirm")

        self.run_bg(lambda: core.open_source(source), done)

    def drop_source(self):
        core.cleanup(self.source)
        self.source = None

    def cancel_restore(self):
        self.drop_source()
        self.go("home")

    def restore(self):
        try:
            done = core.op_restore(self.cfg, self.source, self.rels)
        except (il.ImportSourceError, OSError) as exc:
            return self.say(str(exc), error=True)
        finally:
            self.drop_source()
        self.say(" ".join(filter(None, [tr("✓ {count} file(s) restored.").format(count=len(done)),
                                        tr(core.RESTART_NOTE), self.message])))

    def run(self):
        status = self.app.run()
        self.closed = True
        worker = self.worker
        if worker:
            worker.join()
        self.drop_source()  # temp clone / extraction left by an unanswered restore
        return status


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    args = core.build_parser().parse_args(argv)
    if getattr(args, "fn", None):
        return args.fn(args)
    return Transfer(args.config_dir).run()


if __name__ == "__main__":
    sys.exit(main())
