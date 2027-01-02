#!/usr/bin/env python3
# roudix-samba drawn with the Noctalia team's toolkit (see ../roudix-ui).
# Same logic (roudix_samba_core) and translations as the GTK app.
import gettext, json, os, subprocess, sys, threading
from pathlib import Path

_here = Path(__file__).resolve().parent
for _p in (_here.parent / "lib" / "roudix-samba", _here.parent / "roudix-ui", _here):
    sys.path.insert(0, str(_p))
import roudix_samba_core as core

if sys.argv[1:] == ["--helper"]:  # run as root through pkexec
    core.helper(json.load(sys.stdin))
    sys.exit(0)

import roudix_ui as ui

tr = gettext.translation("roudix-samba", os.environ.get("ROUDIX_LOCALEDIR") or str(_here.parent / "share" / "locale"), fallback=True).gettext
SELF = "@self@" if not "@self@".startswith("@") else str(Path(__file__).resolve())
VERSIONS = ["", "3.0", "2.1", "1.0"]


class Samba:
    def __init__(self):
        self.app = ui.App("io.roudix.samba", width=680, height=640, icon="io.roudix.samba")
        self.choosing, self.picker = False, None
        self.app.view = self.view
        self.shares, self.exports = core.load()
        self.services = core.load_services()
        self.creds, self.removed, self.smb_password = {}, set(), ""
        self.saved = list(self.shares)
        self.dirty = False
        self.page = "home"
        self.form, self.original, self.error = {}, None, ""
        self.found, self.found_status, self.search_id = [], "", 0
        self.log, self.applying, self.apply_error = [], False, None

    def go(self, page):
        self.page, self.error = page, ""
        self.app.render()

    # ── Widgets ──────────────────────────────────────────────────────────
    def field(self, title, key, password=False, enabled=True, extra=()):
        return ui.column(ui.label(title, "caption"),
                         ui.row(ui.entry(self.form[key], lambda v: self.form.__setitem__(key, v),
                                         password=password, enabled=enabled, key=key), *extra))

    def switch(self, title, key, rerender=False):
        def changed(value):
            self.form[key] = value
            if rerender:
                self.app.render()
        return ui.row(ui.label(title, grow=True), ui.toggle(self.form[key], changed))

    def screen(self, title, nodes, back="home", **kwargs):
        actions = []
        if self.page in ("home", "remote", "local"):
            actions = [ui.button(tr("Apply"), self.on_apply, "primary", enabled=self.dirty)]
        return ui.page(title, nodes, name=self.page, actions=actions,
                       back=(lambda: self.go(back)) if back else None, **kwargs)

    # ── Screens ──────────────────────────────────────────────────────────
    def view(self):
        try:
            with open(os.path.join(core.host_dir(), "configuration.nix")) as f:
                if core.FILE_NAME not in f.read():
                    return ui.page(tr("Roudix Samba"), [ui.label(
                        tr("configuration.nix does not import samba.local.nix: update Roudix first."), "error")])
        except OSError:
            pass
        return getattr(self, "page_" + self.page)()

    def page_home(self):
        def service(key, title, subtitle):
            def changed(value):
                self.services[key], self.dirty = value, True
                self.app.render()
            return ui.row(ui.column(ui.label(title), ui.label(subtitle, "caption")), ui.label("", grow=True),
                          ui.toggle(self.services.get(key, False), changed))

        return self.screen(tr("Roudix Samba"), [
            ui.card(ui.label(tr("Services"), "heading"),
                    service("server", tr("Samba server"), tr("Share folders from this PC (opens the Samba ports)")),
                    service("discovery", tr("Network discovery"), tr("Find servers on the network (Avahi, opens UDP 5353)"))),
            ui.card(ui.label(tr("Remote share"), "heading"),
                    ui.label(tr("Manage your remote Samba shares"), "caption"),
                    ui.button(tr("List remote shares"), lambda: self.go("remote")),
                    ui.button(tr("Add remote share"), lambda: self.edit_share(None))),
            ui.card(ui.label(tr("Local share"), "heading"),
                    ui.label(tr("Share a local folder on your network via Samba"), "caption"),
                    ui.button(tr("List local shares"), lambda: self.go("local")),
                    ui.button(tr("Add local share"), lambda: self.edit_export(None))),
        ], back=None)

    def page_remote(self):
        with open("/proc/self/mounts") as f:
            mounted = {l.split()[1] for l in f if l.split()[2] in ("cifs", "smb3")}
        cards = []
        for s in self.shares:
            state = tr("Mounted") if s["mountpoint"] in mounted else tr("Not mounted")
            cards.append(ui.card(
                ui.label(s["name"], "heading"),
                ui.label(f"//{s['server']}/{s['share']} → {s['mountpoint']} · {state}", "caption"),
                ui.row(ui.button(tr("Open"), lambda s=s: subprocess.Popen(["xdg-open", s["mountpoint"]])),
                       ui.button(tr("Edit"), lambda s=s: self.edit_share(s)),
                       ui.button(tr("Remove"), lambda s=s: self.remove_share(s), "destructive"))))
        return self.screen(tr("Remote shares"), cards or [ui.label(tr("No share yet."), "caption")])

    def page_local(self):
        def remove(export):
            self.exports.remove(export)
            self.dirty = True
            self.app.render()

        cards = [ui.card(ui.label(e["name"], "heading"), ui.label(e["path"], "caption"),
                         ui.row(ui.button(tr("Edit"), lambda e=e: self.edit_export(e)),
                                ui.button(tr("Remove"), lambda e=e: remove(e), "destructive")))
                 for e in self.exports]
        return self.screen(tr("Local shares"), cards or [ui.label(tr("No share yet."), "caption")])

    def page_share(self):
        guest = self.form["guest"]
        nodes = [
            self.field(tr("Name"), "name"),
            self.field(tr("Server (name or IP)"), "server", extra=[ui.button(tr("Find"), self.find_servers)]),
            self.field(tr("Share name"), "share", extra=[ui.button(tr("List"), self.list_shares)]),
            self.field(tr("Mount point (empty: /mnt/name)"), "mountpoint"),
            self.switch(tr("Guest access (no password)"), "guest", rerender=True),
            self.field(tr("User name"), "username", enabled=not guest),
            self.field(tr("Password (empty: keep current)") if self.original else tr("Password"), "password",
                       password=True, enabled=not guest),
            self.field(tr("Domain (optional)"), "domain", enabled=not guest),
            self.switch(tr("Mount on first access"), "automount"),
            self.switch(tr("Read only"), "readonly"),
            ui.column(ui.label(tr("SMB version"), "caption"),
                      ui.segmented([tr("Automatic")] + VERSIONS[1:], self.form["version"],
                                   lambda i: self.form.__setitem__("version", i))),
        ]
        if self.error:
            nodes.append(ui.label(self.error, "error"))
        nodes.append(ui.button(tr("OK"), self.accept_share, "primary"))
        return self.screen(tr("Samba share"), nodes, back="home")

    def page_export(self):
        nodes = [
            self.field(tr("Share name"), "name"),
            self.field(tr("Folder"), "path", extra=[ui.button(tr("Browse"), self.browse_folder)]),
            self.switch(tr("Guest access (no password)"), "guest", rerender=True),
            self.switch(tr("Read only"), "readonly"),
            self.field(tr("Your Samba password (empty: unchanged)"), "password", password=True,
                       enabled=not self.form["guest"]),
        ]
        if self.error:
            nodes.append(ui.label(self.error, "error"))
        nodes.append(ui.button(tr("OK"), self.accept_export, "primary"))
        return self.screen(tr("Shared folder"), nodes)

    def page_pick(self):
        nodes = [ui.label(self.found_status, "caption")] if self.found_status else []
        nodes += [ui.button(label, lambda v=value: self.picked(v)) for label, value in self.found]
        return self.screen(self.pick_title, nodes, back="share")

    def page_apply(self):
        text = "".join(self.log[-200:])
        nodes = [ui.label(text, "caption")]
        if self.apply_error:
            nodes.append(ui.label(self.apply_error, "error"))
        title = tr("Applying…") if self.applying else tr("Failed") if self.apply_error else tr("Done")
        return self.screen(title, nodes, back=None if self.applying else "home", follow=True)

    # ── Actions ──────────────────────────────────────────────────────────
    def edit_share(self, share):
        s = share or {}
        self.original = share
        self.form = {k: s.get(k, "") for k in ("name", "server", "share", "mountpoint", "username", "domain")}
        self.form.update(password="", guest=s.get("guest", False), automount=s.get("automount", True),
                         readonly=s.get("readonly", False), version=VERSIONS.index(s.get("version", "")))
        self.go("share")

    def edit_export(self, export):
        e = export or {}
        self.original = export
        self.form = {"name": e.get("name", ""), "path": e.get("path", ""), "password": "",
                     "guest": e.get("guest", False), "readonly": e.get("readonly", True)}
        self.go("export")

    def pick(self, title, search, key):
        """Run search() in a thread, let the user click one of its (label, value) results."""
        self.search_id += 1
        ticket = self.search_id
        self.pick_title, self.pick_key = title, key
        self.found, self.found_status = [], tr("Searching…")

        def work():
            try:
                found, status = search(), ""
            except Exception as e:
                found, status = [], str(e)
            if ticket == self.search_id and self.page == "pick":
                self.found, self.found_status = found, status or ("" if found else tr("Nothing found."))
                self.app.render()

        self.go("pick")
        threading.Thread(target=work, daemon=True).start()

    def picked(self, value):
        self.form[self.pick_key] = value
        self.go("share")

    def browse_folder(self):
        """The desktop's file chooser; without a portal, the built-in list."""
        if self.choosing:
            return
        self.choosing = True
        form = self.form

        def chosen(path):
            form["path"] = path
            if self.form is form:
                self.go("export")

        def ask():
            try:
                path = ui.choose_file(tr("Folder"), folder=True, start=form["path"] or None)
            except Exception as e:  # noqa: BLE001 (no portal, no PyGObject)
                print(f"roudix-samba: no desktop file chooser ({e})", file=sys.stderr)
                self.picker = ui.Picker(self.app, chosen, choose=tr("OK"), start=form["path"] or None)
                self.go("browse")
            else:
                if path and self.page == "export" and self.form is form:
                    chosen(path)
            finally:
                self.choosing = False

        # Daemon: a chooser left open must not keep the app alive.
        threading.Thread(target=ask, daemon=True).start()

    def page_browse(self):
        return self.screen(tr("Folder"), self.picker.nodes(), back="export")

    def find_servers(self):
        self.pick(tr("Servers"), core.find_servers, "server")

    def list_shares(self):
        f = self.form
        args = [f["server"].strip()]
        if not f["guest"]:
            args += [f["username"].strip(), f["password"], f["domain"].strip()]
        self.pick(tr("Shares"), lambda: core.list_shares(*args), "share")

    def accept_share(self):
        f = self.form
        others = [o for o in self.shares if o is not self.original]
        name = f["name"].strip()
        old = self.original or {}
        sid = old.get("id") or core.make_id(name, {o["id"] for o in others} | self.removed)
        guest = f["guest"]
        new = dict(id=sid, name=name, server=f["server"].strip(), share=f["share"].strip().strip("/"),
                   mountpoint=f["mountpoint"].strip().rstrip("/") or f"/mnt/{sid}",
                   guest=guest, username="" if guest else f["username"].strip(),
                   domain="" if guest else f["domain"].strip(),
                   automount=f["automount"], readonly=f["readonly"], version=VERSIONS[f["version"]])
        error = core.validate(new, others)
        changed = any(new[k] != old.get(k) for k in ("username", "domain"))
        if not error and not guest:
            if not new["username"]:
                error = core.tr_noop("Enter a user name, or use guest access.")
            elif changed and not f["password"] and sid not in self.creds:
                error = core.tr_noop("Enter the password.")
        if error:
            self.error = tr(error)
            self.app.render()
            return
        if guest:
            self.creds.pop(sid, None)
        elif f["password"]:
            self.creds[sid] = dict(username=new["username"], password=f["password"], domain=new["domain"])
        if self.original:
            self.shares[self.shares.index(self.original)] = new
        else:
            self.shares.append(new)
        self.dirty = True
        self.go("remote")

    def accept_export(self):
        f = self.form
        new = dict(name=f["name"].strip(), path=f["path"].strip().rstrip("/"),
                   guest=f["guest"], readonly=f["readonly"])
        problem = core.validate_export(new, [o for o in self.exports if o is not self.original])
        if problem:
            self.error = tr(problem)
            self.app.render()
            return
        if f["password"] and not new["guest"]:
            self.smb_password = f["password"]
        if self.original:
            self.exports[self.exports.index(self.original)] = new
        else:
            self.exports.append(new)
        self.dirty = True
        self.go("local")
        if not self.services.get("server"):
            subprocess.Popen(["notify-send", tr("Roudix Samba"), tr("Turn on the Samba server to share this folder.")])

    def remove_share(self, share):
        self.shares.remove(share)
        self.removed.add(share["id"])
        self.creds.pop(share["id"], None)
        self.dirty = True
        self.app.render()

    def on_apply(self):
        if self.applying:
            return
        self.log, self.applying, self.apply_error = [], True, None

        def line(msg):
            self.log.append(msg)
            self.app.render()

        def work():
            try:
                core.apply(self.shares, self.exports, self.services, self.creds, self.removed, self.saved,
                           self.smb_password, SELF, line)
                self.saved, self.creds, self.removed, self.smb_password = list(self.shares), {}, set(), ""
                self.dirty = False
            except Exception as e:
                self.apply_error = str(e)
            self.applying = False
            self.app.render()

        self.go("apply")
        # Not a daemon thread: closing the window must not cut a rebuild (or its rollback) short.
        threading.Thread(target=work).start()


sys.exit(Samba().app.run())
