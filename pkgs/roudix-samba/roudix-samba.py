#!/usr/bin/env python3
# roudix-samba: GTK4/Adwaita app to mount SMB/CIFS shares on Roudix.
import gettext, json, os, pwd, subprocess, sys, threading
from pathlib import Path

_here = Path(__file__).resolve().parent
for _p in (_here.parent / "lib" / "roudix-samba", _here):
    sys.path.insert(0, str(_p))
import roudix_samba_core as core

if sys.argv[1:] == ["--helper"]:  # run as root through pkexec, before any GTK import
    core.helper(json.load(sys.stdin))
    sys.exit(0)

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, GLib, Gtk

tr = gettext.translation("roudix-samba", os.environ.get("ROUDIX_LOCALEDIR") or str(_here.parent / "share" / "locale"), fallback=True).gettext
SELF = "@self@" if not "@self@".startswith("@") else str(Path(__file__).resolve())
VERSIONS = ["", "3.0", "2.1", "1.0"]


def button(label, cb, css=None):
    b = Gtk.Button(label=label, valign=Gtk.Align.CENTER)
    if css:
        b.add_css_class(css)
    b.connect("clicked", lambda _b: cb())
    return b


def pick(parent, title, search, chosen):
    """Run search() in a thread, let the user click one of its (label, value) results."""
    group = Adw.PreferencesGroup(description=tr("Searching…"))
    page = Adw.PreferencesPage()
    page.add(group)
    view = Adw.ToolbarView(content=page)
    view.add_top_bar(Adw.HeaderBar())
    dialog = Adw.Dialog(title=title, content_width=420, content_height=380, child=view)
    dialog.present(parent)

    def show(results, error):
        group.set_description(error or ("" if results else tr("Nothing found.")))
        for label, value in results:
            row = Adw.ActionRow(title=label, use_markup=False, activatable=True)
            row.connect("activated", lambda _r, v=value: (chosen(v), dialog.close()))
            group.add(row)

    def work():
        try:
            GLib.idle_add(show, search(), None)
        except Exception as e:
            GLib.idle_add(show, [], GLib.markup_escape_text(str(e)))

    threading.Thread(target=work, daemon=True).start()


class ExportDialog(Adw.Dialog):
    def __init__(self, win, export):
        super().__init__(title=tr("Shared folder"), content_width=480)
        e = export or {}
        group = Adw.PreferencesGroup(margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)
        name = Adw.EntryRow(title=tr("Share name"), text=e.get("name", ""))
        path = Adw.EntryRow(title=tr("Folder"), text=e.get("path", ""))

        def chosen(chooser, result):
            try:
                path.set_text(chooser.select_folder_finish(result).get_path())
            except GLib.Error:
                pass  # cancelled

        path.add_suffix(button(tr("Browse"), lambda: Gtk.FileDialog().select_folder(win, None, chosen)))
        guest = Adw.SwitchRow(title=tr("Guest access (no password)"), active=e.get("guest", False))
        readonly = Adw.SwitchRow(title=tr("Read only"), active=e.get("readonly", True))
        password = Adw.PasswordEntryRow(title=tr("Your Samba password (empty: unchanged)"))
        guest.bind_property("active", password, "sensitive", 2 | 4)
        for row in (name, path, guest, readonly, password):
            group.add(row)
        error = Gtk.Label(wrap=True, css_classes=["error"])

        def accept():
            new = dict(name=name.get_text().strip(), path=path.get_text().strip().rstrip("/"),
                       guest=guest.get_active(), readonly=readonly.get_active())
            problem = core.validate_export(new, [o for o in win.exports if o is not export])
            if problem:
                error.set_label(tr(problem))
                return
            if password.get_text() and not new["guest"]:
                win.smb_password = password.get_text()
            if export:
                win.exports[win.exports.index(export)] = new
            else:
                win.exports.append(new)
            self.close()
            win.refresh(dirty=True)
            if not win.services.get("server"):
                win.toast(tr("Turn on the Samba server to share this folder."))

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_bottom=12)
        for w in (group, error, button(tr("OK"), accept, "suggested-action")):
            box.append(w)
        view = Adw.ToolbarView(content=box)
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)


class ShareDialog(Adw.Dialog):
    def __init__(self, win, share):
        super().__init__(title=tr("Samba share"), content_width=480)
        self.win, self.share = win, share
        s = share or {}
        group = Adw.PreferencesGroup(margin_top=12, margin_bottom=12, margin_start=12, margin_end=12)

        def entry(title, value, cls=Adw.EntryRow):
            row = cls(title=title, text=value)
            group.add(row)
            return row

        def switch(title, value):
            row = Adw.SwitchRow(title=title, active=value)
            group.add(row)
            return row

        self.name = entry(tr("Name"), s.get("name", ""))
        self.server = entry(tr("Server (name or IP)"), s.get("server", ""))
        self.folder = entry(tr("Share name"), s.get("share", ""))
        self.mount = entry(tr("Mount point (empty: /mnt/name)"), s.get("mountpoint", ""))
        self.guest = switch(tr("Guest access (no password)"), s.get("guest", False))
        self.user = entry(tr("User name"), s.get("username", ""))
        self.password = entry(tr("Password (empty: keep current)") if share else tr("Password"), "", Adw.PasswordEntryRow)
        self.domain = entry(tr("Domain (optional)"), s.get("domain", ""))
        self.automount = switch(tr("Mount on first access"), s.get("automount", True))
        self.readonly = switch(tr("Read only"), s.get("readonly", False))
        self.version = Adw.ComboRow(title=tr("SMB version"), model=Gtk.StringList.new([tr("Automatic")] + VERSIONS[1:]),
                                    selected=VERSIONS.index(s.get("version", "")))
        group.add(self.version)
        self.server.add_suffix(button(tr("Find"), lambda: pick(self, tr("Servers"), core.find_servers, self.server.set_text)))

        def browse():
            args = [self.server.get_text().strip()]
            if not self.guest.get_active():
                args += [self.user.get_text().strip(), self.password.get_text(), self.domain.get_text().strip()]
            pick(self, tr("Shares"), lambda: core.list_shares(*args), self.folder.set_text)

        self.folder.add_suffix(button(tr("List"), browse))
        for row in (self.user, self.password, self.domain):
            self.guest.bind_property("active", row, "sensitive", 2 | 4)  # sync, inverted

        self.error = Gtk.Label(wrap=True, css_classes=["error"])
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_bottom=12)
        for w in (group, self.error, button(tr("OK"), self.accept, "suggested-action")):
            box.append(w)
        view = Adw.ToolbarView(content=Gtk.ScrolledWindow(child=box, propagate_natural_height=True))
        view.add_top_bar(Adw.HeaderBar())
        self.set_child(view)

    def accept(self):
        others = [o for o in self.win.shares if o is not self.share]
        name = self.name.get_text().strip()
        old = self.share or {}
        sid = old.get("id") or core.make_id(name, {o["id"] for o in others} | self.win.removed)
        guest = self.guest.get_active()
        new = dict(id=sid, name=name, server=self.server.get_text().strip(),
                   share=self.folder.get_text().strip().strip("/"),
                   mountpoint=self.mount.get_text().strip().rstrip("/") or f"/mnt/{sid}",
                   guest=guest, username="" if guest else self.user.get_text().strip(),
                   domain="" if guest else self.domain.get_text().strip(),
                   automount=self.automount.get_active(), readonly=self.readonly.get_active(),
                   version=VERSIONS[self.version.get_selected()])
        password = self.password.get_text()
        error = core.validate(new, others)
        changed = any(new[k] != old.get(k) for k in ("username", "domain"))
        if not error and not guest:
            if not new["username"]:
                error = core.tr_noop("Enter a user name, or use guest access.")
            elif changed and not password and sid not in self.win.creds:
                error = core.tr_noop("Enter the password.")
        if error:
            self.error.set_label(tr(error))
            return
        if guest:
            self.win.creds.pop(sid, None)
        elif password:
            self.win.creds[sid] = dict(username=new["username"], password=password, domain=new["domain"])
        if self.share:
            self.win.shares[self.win.shares.index(self.share)] = new
        else:
            self.win.shares.append(new)
        self.close()
        self.win.refresh(dirty=True)


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=tr("Roudix Samba"), default_width=680, default_height=560)
        self.shares, self.exports = core.load()
        self.services = core.load_services()
        self.creds, self.removed, self.rows, self.smb_password = {}, set(), [], ""
        self.saved = list(self.shares)
        self.applies = []
        self.group = Adw.PreferencesGroup()
        self.local = Adw.PreferencesGroup()
        nav = Adw.NavigationView()

        def make_page(title, groups, subtitle=""):
            content = Adw.PreferencesPage()
            for g in groups:
                content.add(g)
            header = Adw.HeaderBar(title_widget=Adw.WindowTitle(title=title, subtitle=subtitle))
            apply = button(tr("Apply"), self.on_apply, "suggested-action")
            header.pack_end(apply)
            self.applies.append(apply)
            view = Adw.ToolbarView(content=content)
            view.add_top_bar(header)
            return Adw.NavigationPage(title=title, child=view)

        remote_list = make_page(tr("Remote shares"), [self.group])
        local_list = make_page(tr("Local shares"), [self.local])

        def menu(title, description, rows):
            group = Adw.PreferencesGroup(title=title, description=description)
            for label, icon, action in rows:
                row = Adw.ButtonRow(title=label, start_icon_name=icon)
                row.connect("activated", lambda _r, action=action: action())
                group.add(row)
            return group

        services = Adw.PreferencesGroup(title=tr("Services"))
        for key, title, subtitle in (
                ("server", tr("Samba server"), tr("Share folders from this PC (opens the Samba ports)")),
                ("discovery", tr("Network discovery"), tr("Find servers on the network (Avahi, opens UDP 5353)"))):
            row = Adw.SwitchRow(title=title, subtitle=subtitle, active=self.services.get(key, False))

            def toggled(row, _p, key=key):
                self.services[key] = row.get_active()
                self.refresh(dirty=True)

            row.connect("notify::active", toggled)
            services.add(row)

        nav.add(make_page(tr("Roudix Samba"), [
            services,
            menu(tr("Remote share"), tr("Manage your remote Samba shares"), [
                (tr("List remote shares"), "view-list-symbolic", lambda: nav.push(remote_list)),
                (tr("Add remote share"), "list-add-symbolic", lambda: ShareDialog(self, None).present(self))]),
            menu(tr("Local share"), tr("Share a local folder on your network via Samba"), [
                (tr("List local shares"), "view-list-symbolic", lambda: nav.push(local_list)),
                (tr("Add local share"), "list-add-symbolic", lambda: ExportDialog(self, None).present(self))]),
        ], "Version 1.1.0"))
        self.toasts = Adw.ToastOverlay(child=nav)
        self.set_content(self.toasts)
        self.refresh(dirty=False)
        try:
            with open(os.path.join(core.host_dir(), "configuration.nix")) as f:
                if core.FILE_NAME not in f.read():
                    self.toast(tr("configuration.nix does not import samba.local.nix: update Roudix first."))
                    nav.set_sensitive(False)
        except OSError:
            pass

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=text, timeout=8, use_markup=False))

    def refresh(self, dirty):
        for b in self.applies:
            b.set_sensitive(dirty)
        for group, row in self.rows:
            group.remove(row)
        self.rows = []
        mounted = set()
        with open("/proc/self/mounts") as f:
            mounted = {l.split()[1] for l in f if l.split()[2] in ("cifs", "smb3")}
        for s in self.shares:
            state = tr("Mounted") if s["mountpoint"] in mounted else tr("Not mounted")
            row = Adw.ActionRow(use_markup=False, title=s["name"],
                                subtitle=f"//{s['server']}/{s['share']} → {s['mountpoint']} · {state}")
            row.add_suffix(button(tr("Open"), lambda s=s: subprocess.Popen(["xdg-open", s["mountpoint"]])))
            row.add_suffix(button(tr("Edit"), lambda s=s: ShareDialog(self, s).present(self)))
            row.add_suffix(button(tr("Remove"), lambda s=s: self.remove(s), "destructive-action"))
            self.group.add(row)
            self.rows.append((self.group, row))
        for e in self.exports:
            row = Adw.ActionRow(use_markup=False, title=e["name"], subtitle=e["path"])
            row.add_suffix(button(tr("Edit"), lambda e=e: ExportDialog(self, e).present(self)))
            row.add_suffix(button(tr("Remove"), lambda e=e: (self.exports.remove(e), self.refresh(dirty=True)), "destructive-action"))
            self.local.add(row)
            self.rows.append((self.local, row))
        self.group.set_description(None if self.shares else tr("No share yet."))
        self.local.set_description(None if self.exports else tr("No share yet."))

    def remove(self, share):
        self.shares.remove(share)
        self.removed.add(share["id"])
        self.creds.pop(share["id"], None)
        self.refresh(dirty=True)

    def on_apply(self):
        text = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.CHAR)
        scroll = Gtk.ScrolledWindow(child=text, vexpand=True)
        view = Adw.ToolbarView(content=scroll)
        view.add_top_bar(Adw.HeaderBar())
        dialog = Adw.Dialog(title=tr("Applying…"), content_width=640, content_height=440, child=view, can_close=False)
        dialog.present(self)

        def line(msg):
            buf = text.get_buffer()
            buf.insert(buf.get_end_iter(), msg)
            text.scroll_to_iter(buf.get_end_iter(), 0, False, 0, 0)

        def done(error):
            dialog.set_can_close(True)
            dialog.set_title(tr("Failed") if error else tr("Done"))
            if error:
                line("\n" + error)
            else:
                self.saved, self.creds, self.removed, self.smb_password = list(self.shares), {}, set(), ""
                self.refresh(dirty=False)

        def helper(data):
            subprocess.run(["pkexec", SELF, "--helper"], input=json.dumps(data), text=True, check=True)

        def work():
            previous, written = core.read_file(), False
            try:
                content = core.generate(self.shares, self.exports, services=self.services)
                if self.creds:
                    helper({"write": self.creds})
                core.write_file(content)
                written = True
                env = dict(os.environ, NO_COLOR="1")
                with subprocess.Popen(core.rebuild_command(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      text=True, errors="replace", env=env) as proc:
                    for out in proc.stdout:
                        GLib.idle_add(line, out)
                if proc.returncode:
                    raise RuntimeError(f"nh: exit {proc.returncode}")
                gone = [i for i in self.removed if i not in {s["id"] for s in self.shares}]
                gone += [s["id"] for s in self.shares if s["guest"] and any(o["id"] == s["id"] and not o["guest"] for o in self.saved)]
                if gone:
                    helper({"delete": gone})
                if self.smb_password and self.services.get("server"):  # smbpasswd exists only once the server is installed
                    helper({"smbpasswd": {pwd.getpwuid(os.getuid()).pw_name: self.smb_password}})
                GLib.idle_add(done, None)
            except Exception as e:
                if written and not (isinstance(e, subprocess.CalledProcessError)):
                    core.write_file(previous)
                GLib.idle_add(done, str(e))

        for b in self.applies:
            b.set_sensitive(False)
        threading.Thread(target=work, daemon=True).start()


app = Adw.Application(application_id="io.roudix.samba")
app.connect("activate", lambda a: (a.get_active_window() or Window(a)).present())
sys.exit(app.run(sys.argv))
