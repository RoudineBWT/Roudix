#!/usr/bin/env python3
# roudix-firewall drawn with the Noctalia team's toolkit (see ../roudix-ui).
# Same logic (roudix_firewall_core) and translations as the GTK app.
import gettext, logging, os, re, subprocess, sys, threading, shutil
from pathlib import Path

_here = Path(__file__).resolve().parent
for _p in (_here.parent / "lib" / "roudix-firewall", _here.parent / "roudix-ui", _here):
    sys.path.insert(0, str(_p))
import roudix_firewall_core as fw
import roudix_ui as ui

tr = gettext.translation("roudix-firewall", os.environ.get("ROUDIX_LOCALEDIR") or str(_here.parent / "share" / "locale"), fallback=True).gettext
LOG_FILE = os.path.expanduser("~/.local/share/roudix-firewall/firewall.log")
ANSI_ESCAPE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")
log = logging.getLogger("roudix-firewall")


def warning_text(code):
    if code == "ALL":
        return tr("This opens every port: the firewall would no longer protect anything.")
    if code == "WIDE":
        return tr("Wide range: this opens a lot of ports at once.")
    if code.startswith("RISKY:"):
        port = int(code.split(":")[1])
        return f"{port}: " + tr(fw.RISKY_PORTS[port])
    return code


def port_error_text(exc):
    if isinstance(exc, fw.EmptyPortsError):
        return tr("Enter at least one port.")
    if isinstance(exc, fw.BadPortError):
        return tr("Not a valid port or range: {token} (ports go from 1 to 65535).").format(token=exc.token)
    return str(exc)


class Firewall:
    def __init__(self):
        self.app = ui.App("io.roudix.firewall", width=680, height=760, icon="io.roudix.firewall")
        self.app.view = self.view
        self.load()
        self.page = "home"
        self.form, self.editing, self.error = {}, None, ""
        self.iface, self.category = "", 0
        self.query = self.searched = ""
        self.listeners, self.deleted = [], None
        self.message = ""
        self.log, self.applying, self.result = [], False, None

    def load(self):
        self.cfg = fw.load()
        self.saved = self.cfg.snapshot()
        self.saved_enabled = self.cfg.enabled
        self.file_exists = os.path.exists(fw.firewall_file())

    @property
    def dirty(self):
        return self.cfg.snapshot() != self.saved

    def go(self, page):
        self.page, self.error, self.message = page, "", ""
        self.app.render()

    def keys(self, skip=None):
        return {r.key() for r in self.cfg.rules if r is not skip}

    # ── Screens ──────────────────────────────────────────────────────────
    def view(self):
        return getattr(self, "page_" + self.page)()

    def screen(self, title, nodes, back="home", **kwargs):
        return ui.page(title, nodes, name=self.page,
                       back=(lambda: self.go(back)) if back else None, **kwargs)

    def banners(self):
        out = []
        if not os.path.isdir(fw.host_dir()):
            out.append(ui.label(tr("Host directory not found: {path}. Set ROUDIX_HOST to the name of your hosts/ directory.").format(path=fw.host_dir()), "error"))
        if not fw.host_imports_firewall_file():
            out.append(ui.label(tr("This host's configuration.nix does not import firewall.local.nix yet: nothing saved here will apply. Update Roudix first."), "error"))
        if self.file_exists and self.cfg.origin == "nix" and not self.dirty:
            out.append(ui.label(tr("This file was edited by hand and has been read back from its Nix. Saving will regenerate it."), "caption"))
        lines = fw.local_nix_firewall_lines()
        if lines:
            out.append(ui.label(tr("local.nix also sets networking.firewall options ({n} line(s)). They keep working and add up "
                                   "to the ones below, but cannot be edited here.").format(n=len(lines)), "caption"))
        return out

    def rule_card(self, rule):
        sub = f"{fw.PROTO_LABEL[rule.proto]} · {rule.ports_text()}"
        if not rule.enabled:
            sub += " · " + tr("disabled")
        else:
            twin = fw.covered_by(rule, self.cfg.rules)
            if twin:
                sub += " · " + tr("already covered by {name}").format(name=twin.name)
        warns = [warning_text(c) for c in fw.rule_warnings(rule.proto, rule.spec)] if rule.enabled else []

        def toggled(value):
            rule.enabled = value
            self.app.render()

        return ui.card(
            ui.row(ui.label(rule.name, "heading", grow=True), ui.toggle(rule.enabled, toggled)),
            ui.label(sub, "caption"),
            *[ui.label(w, "error") for w in warns],
            ui.row(ui.button(tr("Edit"), lambda: self.edit_rule(rule)),
                   ui.button(tr("Delete"), lambda: self.delete_rule(rule), "destructive")))

    def page_home(self):
        on = self.cfg.enabled
        if on:
            ports, ifaces = fw.summary(self.cfg)
            state = tr("Active · Open ports: {ports} · Trusted interfaces: {ifaces}").format(ports=ports, ifaces=ifaces)
        else:
            state = tr("Off · Every port is reachable from the network")

        def enable(value):
            self.cfg.enabled = value
            self.app.render()

        nodes = self.banners()
        nodes.append(ui.card(
            ui.row(ui.label(tr("Firewall"), "heading", grow=True), ui.toggle(on, enable)),
            ui.label(state, "caption" if on else "error"),
            ui.label(tr("Saved in {path}, which git ignores: git pull and the auto-update never overwrite it.")
                     .format(path=fw.firewall_file()), "caption")))

        nodes.append(ui.row(ui.label(tr("Allowed ports"), "heading", grow=True),
                            ui.button(tr("Presets"), lambda: self.go("presets")),
                            ui.button(tr("Add rule"), lambda: self.edit_rule(None), "primary")))
        nodes.append(ui.label(tr("Incoming connections on these ports are allowed.") if on
                              else tr("The firewall is off: these rules are kept but not enforced."), "caption"))
        if self.deleted:
            nodes.append(ui.row(ui.label(tr("Deleted {name}").format(name=self.deleted[1].name), grow=True),
                                ui.button(tr("Undo"), self.undo_delete)))
        nodes += [self.rule_card(r) for r in self.cfg.rules] or [
            ui.card(ui.label(tr("No rules yet")), ui.label(tr("Add a rule or pick a preset."), "caption"))]

        nodes.append(ui.button(tr("Trusted interfaces"), lambda: self.go("ifaces")))
        nodes.append(ui.button(tr("Services listening now…"), self.open_listening))
        nodes.append(ui.row(ui.button(tr("Preview the Nix file"), self.open_preview),
                            ui.button(tr("Open the log file"), lambda: subprocess.Popen(["xdg-open", LOG_FILE]))))
        if self.message:
            nodes.append(ui.label(self.message, "caption"))

        actions = [ui.button(tr("Save"), lambda: self.on_save(False), enabled=self.dirty and not self.applying),
                   ui.button(tr("Save & apply"), lambda: self.on_save(True), "primary", enabled=not self.applying)]
        if self.dirty:
            actions.insert(0, ui.button(tr("Discard"), self.discard))
        return ui.page(tr("Roudix Firewall"), nodes, name="home", actions=actions)

    def page_rule(self):
        def field(title, key):
            return ui.column(ui.label(title, "caption"),
                             ui.row(ui.entry(self.form[key], lambda v: self.form.__setitem__(key, v), key=key)))

        def protocol(index):
            self.form["proto"] = index
            self.app.render()

        nodes = [field(tr("Name"), "name"),
                 ui.column(ui.label(tr("Protocol"), "caption"),
                           ui.segmented([fw.PROTO_LABEL[p] for p in fw.PROTOS], self.form["proto"], protocol)),
                 field(tr("Ports (e.g. 80, 443, 8000-8010)"), "ports")]
        if self.error:
            nodes.append(ui.label(self.error, "error"))
        nodes.append(ui.row(ui.button(tr("Cancel"), lambda: self.go("home")),
                            ui.button(tr("Save"), self.accept_rule, "primary")))
        return self.screen(tr("Edit rule") if self.editing else tr("New rule"), nodes)

    def page_presets(self):
        categories = list(dict.fromkeys(p[0] for p in fw.PRESETS))

        def pick(index):
            self.category = index
            self.app.render()

        def search():
            self.searched = self.query.strip().lower()
            self.app.render()

        nodes = [ui.row(ui.entry(self.query, lambda v: setattr(self, "query", v),
                                 placeholder=tr("Search presets"), key="preset-search"),
                        ui.button("", search, glyph="search"))]
        if not self.searched:
            nodes.append(ui.segmented([tr(c) for c in categories], self.category, pick))
        for cat, name, proto, ports in fw.PRESETS:
            if self.searched:   # every category, as the search of the GTK dialog
                text = f"{tr(name)} {name} {fw.PROTO_LABEL[proto]} {ports} {tr(cat)}".lower()
                if self.searched not in text:
                    continue
            elif cat != categories[self.category]:
                continue
            spec = fw.parse_port_spec(ports)
            added = (proto, tuple(spec)) in self.keys()
            rule = fw.Rule(tr(name), proto, spec)
            nodes.append(ui.card(ui.row(
                ui.column(ui.label(tr(name)), ui.label(f"{fw.PROTO_LABEL[proto]} · {fw.format_port_spec(spec)}", "caption")),
                ui.label("", grow=True),
                ui.button(tr("Added") if added else tr("Add"), lambda r=rule: self.add_rule(r), enabled=not added))))
        return self.screen(tr("Presets"), nodes)

    def page_ifaces(self):
        labels = dict(fw.INTERFACE_PRESETS)
        trusted = self.cfg.trusted_interfaces

        def row(name, text, button, action, variant=None):
            return ui.card(ui.row(ui.column(ui.label(name), ui.label(text, "caption")),
                                  ui.label("", grow=True), ui.button(button, action, variant)))

        def add_typed():
            if self.add_iface(self.iface.strip()):
                self.iface = ""
                self.app.render()

        nodes = [ui.label(tr("All traffic coming in on these interfaces is allowed (containers, VMs, VPN…)."), "caption")]
        nodes += [row(n, tr(labels[n]) if n in labels else "", tr("Remove"), lambda n=n: self.remove_iface(n), "destructive")
                  for n in trusted]
        nodes.append(ui.column(ui.label(tr("Add an interface (e.g. docker0)"), "caption"),
                               ui.row(ui.entry(self.iface, lambda v: setattr(self, "iface", v), key="iface"),
                                      ui.button(tr("Add"), add_typed))))
        if self.error:
            nodes.append(ui.label(self.error, "error"))
        candidates = {n: tr(labels[n]) if n in labels else tr("Detected on this machine") for n in fw.network_interfaces()}
        for n, text in fw.INTERFACE_PRESETS:
            candidates.setdefault(n, tr(text))
        nodes.append(ui.label(tr("Suggestions"), "heading"))
        nodes += [row(n, text, tr("Add"), lambda n=n: self.add_iface(n))
                  for n, text in candidates.items() if n not in trusted]
        return self.screen(tr("Trusted interfaces"), nodes)

    def page_listening(self):
        nodes = [ui.label(tr("Programs waiting for connections from the network. Add the ones other devices must reach."), "caption")]
        if not self.listeners:
            nodes.append(ui.label(tr("Nothing is listening for outside connections right now.")))
        for l in self.listeners:
            title = l.process or fw.service_name(l.port, l.proto) or tr("Port {port}").format(port=l.port)
            added = fw.is_allowed(self.cfg, l.proto, l.port)
            rule = fw.Rule(fw.clean_name(title), l.proto, [(l.port, l.port)])
            nodes.append(ui.card(ui.row(
                ui.column(ui.label(title), ui.label(f"{fw.PROTO_LABEL[l.proto]} · {l.port} · {l.address}", "caption")),
                ui.label("", grow=True),
                ui.button(tr("Added") if added else tr("Add"), lambda r=rule: self.add_rule(r), enabled=not added))))
        return self.screen(tr("Services listening now"), nodes)

    def page_preview(self):
        return self.screen(tr("Generated file"), [ui.label(self.preview, "caption")])

    def page_confirm_off(self):
        return self.screen(tr("Turn the firewall off?"), [
            ui.label(tr("With the firewall off, every port of this machine is reachable from the network.")),
            ui.row(ui.button(tr("Cancel"), lambda: self.go("home")),
                   ui.button(tr("Turn off"), lambda: self.do_save(self.apply_after), "destructive"))])

    def page_apply(self):
        nodes = [ui.label("\n".join(self.log[-200:]), "caption")]
        if self.applying:
            title = tr("Applying the firewall")
            nodes.insert(0, ui.label(tr("Rebuilding… this can take a few minutes.")))
        elif self.result == 0:
            title = tr("✓ Firewall applied.")
        else:
            title = tr("Applying the firewall")
            nodes.append(ui.label(tr("✗ The rebuild failed (exit {rc}). Your previous firewall file was restored.").format(rc=self.result), "error"))
        return self.screen(title, nodes, back=None if self.applying else "home", follow=True,
                           actions=[ui.button(tr("Copy log"), self.copy_log, glyph="copy")])

    # ── Actions ──────────────────────────────────────────────────────────
    def copy_log(self):
        if shutil.which("wl-copy"):
            subprocess.run(["wl-copy"], input="\n".join(self.log), text=True, check=False)

    def edit_rule(self, rule):
        self.editing = rule
        self.form = {"name": rule.name if rule else "",
                     "proto": fw.PROTOS.index(rule.proto) if rule else 0,
                     "ports": rule.ports_text() if rule else ""}
        self.go("rule")

    def accept_rule(self):
        try:
            name = fw.clean_name(self.form["name"])
        except fw.FirewallError:
            self.error = tr("Give the rule a name.")
            return self.app.render()
        try:
            spec = fw.parse_port_spec(self.form["ports"])
        except fw.FirewallError as e:
            self.error = port_error_text(e)
            return self.app.render()
        old = self.editing
        rule = fw.Rule(name, fw.PROTOS[self.form["proto"]], spec, old.enabled if old else True)
        if rule.key() in self.keys(skip=old):
            self.error = tr("Another rule already uses this protocol and these ports.")
            return self.app.render()
        if old:
            self.cfg.rules[next(i for i, r in enumerate(self.cfg.rules) if r is old)] = rule
        else:
            self.cfg.rules.append(rule)
        self.go("home")

    def add_rule(self, rule):
        if rule.key() not in self.keys():
            self.cfg.rules.append(rule)
            self.app.render()

    def delete_rule(self, rule):
        index = next(i for i, r in enumerate(self.cfg.rules) if r is rule)
        self.deleted = (index, self.cfg.rules.pop(index))
        self.app.render()

    def undo_delete(self):
        index, rule = self.deleted
        self.deleted = None
        if rule.key() not in self.keys():
            self.cfg.rules.insert(index, rule)
        self.app.render()

    def add_iface(self, name):
        if not fw.valid_interface(name):
            self.error = tr("Invalid interface name: {name}").format(name=name)
            self.app.render()
            return False
        self.error = ""
        if name not in self.cfg.trusted_interfaces:
            self.cfg.trusted_interfaces.append(name)
        self.app.render()
        return True

    def remove_iface(self, name):
        self.cfg.trusted_interfaces.remove(name)
        self.app.render()

    def open_listening(self):
        self.listeners = fw.listening_ports()
        self.go("listening")

    def open_preview(self):
        try:
            self.preview = fw.nix_preview(self.cfg)
        except fw.FirewallError as e:
            self.message = tr("Could not save: {error}").format(error=e)
            return self.app.render()
        self.go("preview")

    def discard(self):
        self.load()
        self.deleted = None
        self.go("home")

    def on_save(self, apply):
        if not self.cfg.enabled and self.saved_enabled:
            self.apply_after = apply
            return self.go("confirm_off")
        self.do_save(apply)

    def do_save(self, apply):
        previous = fw.read_previous()
        try:
            fw.save(self.cfg)
        except (fw.FirewallError, OSError) as e:
            log.error("save failed: %s", e)
            self.go("home")
            self.message = tr("Could not save: {error}").format(error=e)
            return self.app.render()
        log.info("saved %s (apply=%s)", fw.firewall_file(), apply)
        self.saved, self.saved_enabled, self.file_exists = self.cfg.snapshot(), self.cfg.enabled, True
        self.deleted = None
        if not apply:
            self.go("home")
            self.message = tr("Saved. It takes effect at the next rebuild (or use Save & apply).")
            return self.app.render()
        self.log, self.applying, self.result = [], True, None
        self.go("apply")
        # Not a daemon thread: closing the window must not cut a rebuild (or its rollback) short.
        threading.Thread(target=self.rebuild, args=(previous,)).start()

    def line(self, text):
        log.info(text)
        self.log.append(text)
        self.app.render()

    def rebuild(self, previous):
        cmd = fw.rebuild_command()
        rc = 1
        try:
            self.line("$ " + " ".join(cmd))
            with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, errors="replace") as proc:
                for raw in proc.stdout:
                    text = ANSI_ESCAPE.sub("", raw).rstrip()
                    if text:
                        self.line(text)
            rc = proc.returncode
        except FileNotFoundError:
            self.line(tr("ERROR: 'nh' not found in PATH."))
            rc = 127
        except Exception as e:  # noqa: BLE001 — shown to the user, then reported as a failure
            self.line(tr("ERROR: {error}").format(error=e))
        if rc != 0:
            # A file that breaks the build would also break the auto-update: put it back.
            try:
                fw.restore(previous)
                restored = fw.load()
                self.saved, self.saved_enabled = restored.snapshot(), restored.enabled
                self.file_exists = os.path.exists(fw.firewall_file())
            except OSError as e:
                self.line(tr("Could not restore the previous file: {error}").format(error=e))
        self.result, self.applying = rc, False
        self.app.render()

    def run(self):
        status = self.app.run()
        # The host cannot hold the window open to ask: at least say what was lost.
        if self.dirty and not self.applying:
            subprocess.Popen(["notify-send", tr("Roudix Firewall"), tr("Your changes have not been saved.")])
        return status


if __name__ == "__main__":
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s",
                        handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8"), logging.StreamHandler()])
    sys.exit(Firewall().run())
