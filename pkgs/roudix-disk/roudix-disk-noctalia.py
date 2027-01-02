#!/usr/bin/env python3
# roudix-disk drawn with the Noctalia team's toolkit (see ../roudix-ui).
# The logic (lsblk, Nix editing, root helper) is the part of roudix-disk.py above
# its GUI marker, extracted by noctalia.nix into roudix_disk_core.py.
import os, shutil, subprocess, sys, threading
from pathlib import Path

_here = Path(__file__).resolve().parent
for _p in (_here.parent / "lib" / "roudix-disk", _here.parent / "roudix-ui", _here):
    sys.path.insert(0, str(_p))
import roudix_disk_core as core

tr = core.tr
# pkexec has to run the wrapper (it sets PATH for parted/mkfs/...): baked in by Nix.
SELF = "@self@"


def as_terminal(raw):
    """A line as a terminal shows it: mkfs rewrites its progress with backspaces."""
    out, pos = [], 0
    for char in core.re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw.rstrip("\n").split("\r")[-1]):
        if char == "\b":
            pos = max(pos - 1, 0)
        else:
            out[pos:pos + 1] = char
            pos += 1
    return "".join(out).rstrip()


class Disks:
    def __init__(self):
        import roudix_ui as ui  # not needed by the root helper
        self.ui = ui
        self.app = ui.App(core.APP_ID, width=760, height=720, icon=core.APP_ID)
        self.app.view = self.view
        self.page = "main"
        self.hw_text, self.saved, self.entries, self.prot, self.disks = "", [], [], [], []
        self.fatal = self.error = self.info = ""
        self.running, self.rc, self.title, self.output, self.after = False, None, "", [], None
        self.edit = None    # (disk, part, entry) on the mount point page
        self.target, self.affected = None, []
        self.mp = self.label = self.typed = ""
        self.fs = 0
        self.reload()

    # ── state ────────────────────────────────────────────────────────────
    def reload(self):
        """(Re)read hardware-configuration.nix, dropping unsaved edits."""
        self.fatal = ""
        if not core.HW_FILE.exists():
            self.fatal = tr("Could not find {file}. Set ROUDIX_HOST or NH_FLAKE if your configuration lives elsewhere.").format(file=core.HW_FILE)
            return
        try:
            self.hw_text = core.HW_FILE.read_text()
            self.saved = core.load_entries(self.hw_text)
            self.prot = core.protected_devices(self.hw_text)
        except (core.ConfigError, OSError) as e:
            self.fatal = str(e)
            return
        self.entries = [core.MountEntry(e.mountpoint, e.device, e.fstype, list(e.options)) for e in self.saved]
        self.scan()

    def scan(self):
        try:
            self.disks = core.list_disks(self.prot)
        except Exception as e:  # noqa: BLE001 (lsblk missing / bad output)
            self.disks, self.error = [], tr("Could not list disks: {err}").format(err=e)

    @property
    def dirty(self):
        return self.entries != self.saved

    def go(self, page):
        self.page = page
        self.app.render()

    def back(self):
        self.error = ""
        self.go("main")

    # ── screens ──────────────────────────────────────────────────────────
    def view(self):
        return getattr(self, "page_" + self.page)()

    def form(self, title, nodes, action, on_action, variant="primary"):
        ui = self.ui
        if self.error:
            nodes = nodes + [ui.label(self.error, "error")]
        buttons = ui.row(ui.label("", grow=True), ui.button(tr("Cancel"), self.back),
                         ui.button(action, on_action, variant))
        return ui.page(title, nodes + [buttons], name=self.page, back=self.back)

    def page_main(self):
        ui = self.ui
        if self.fatal:
            return ui.page(tr("Roudix Disks"), [ui.label(self.fatal, "error")], name="fatal")
        nodes = [ui.label(text, style) for text, style in ((self.error, "error"), (self.info, "body")) if text]
        if self.dirty:
            nodes.append(ui.card(ui.row(ui.label(tr("Changes not applied yet"), grow=True),
                                        ui.button(tr("Apply…"), lambda: self.go("apply"), "primary"))))
        missing = [e for e in self.entries if not os.path.exists(e.device)]
        if missing:
            text = core.ngettext("{n} configured disk is not connected", "{n} configured disks are not connected",
                                 len(missing)).format(n=len(missing))
            nodes.append(ui.card(ui.row(ui.label(text, "error", grow=True),
                                        ui.button(tr("Remove"), lambda: self.remove(missing)))))
        if not self.disks:
            nodes.append(ui.label(tr("No disks found")))
        nodes += [self.disk_card(d) for d in self.disks]
        return ui.page(tr("Roudix Disks"), nodes, actions=[ui.button(tr("Rescan disks"), self.rescan, glyph="refresh")])

    def disk_card(self, disk):
        ui = self.ui
        facts = [disk.path, core.human_size(disk.size), "HDD" if disk.rotational else "SSD"]
        if disk.removable:
            facts.append(tr("removable"))
        head = [ui.glyph("usb" if disk.removable else "server", 28),
                ui.column(ui.label(disk.model or tr("Unknown disk"), "heading"), ui.label(" · ".join(facts), "caption")),
                ui.label("", grow=True)]
        if not disk.system:
            head.append(ui.button(tr("Format…"), lambda: self.ask_format(disk), "destructive", not disk.in_use))
        nodes = [ui.row(*head)]
        if not disk.system and disk.in_use:
            nodes.append(ui.label(tr("Mounted — unmount it first"), "caption"))
        if not disk.partitions:
            nodes.append(ui.label(tr("No partition table or filesystem. Use Format… to prepare it."), "caption"))
        nodes += [self.part_row(disk, p) for p in disk.partitions]
        return ui.card(*nodes)

    def part_row(self, disk, part):
        ui = self.ui
        entry = next((e for e in self.entries if core.device_matches(part, e.device)), None)
        bits = [part.path, part.fstype or tr("unknown filesystem"), core.human_size(part.size)]
        live = [m for m in part.mountpoints if m != "[SWAP]"]
        if live and not part.system and not (entry and entry.mountpoint in live):
            bits.append(tr("mounted at {mp}").format(mp=live[0]))
        glyph, tail = "folder", []
        if part.system:
            glyph, tail = "lock", [ui.label(tr("System"), "caption")]
        elif part.fstype == "swap" or "[SWAP]" in part.mountpoints:
            tail = [ui.label("swap", "caption")]
        elif entry:
            tail = [ui.label(entry.mountpoint, "heading"),
                    ui.button(tr("Change mount point"), lambda: self.ask_mount(disk, part, entry), glyph="pencil"),
                    ui.button(tr("Remove"), lambda: self.remove([entry]), glyph="trash")]
        elif part.manageable:
            tail = [ui.button(tr("Mount…"), lambda: self.ask_mount(disk, part, entry), glyph="plus")]
        else:
            tail = [ui.label(tr("Not supported"), "caption")]
        return ui.row(ui.glyph(glyph, 18),
                      ui.column(ui.label(part.label or part.name), ui.label(" · ".join(bits), "caption")),
                      ui.label("", grow=True), *tail)

    def page_mount(self):
        ui = self.ui
        _disk, part, _entry = self.edit
        return self.form(tr("Mount point"), [
            ui.label(tr("Where should {device} be mounted?").format(device=part.path)),
            ui.row(ui.entry(self.mp, lambda v: setattr(self, "mp", v), key="mountpoint"))],
            tr("Save"), self.save_mount)

    def page_format(self):
        ui, disk = self.ui, self.target

        def filesystem(index):
            self.fs = index
            self.app.render()

        return self.form(tr("Format {device}?").format(device=disk.path), [
            ui.label(tr("All data on {device} ({model}, {size}) will be permanently erased and replaced by a single GPT partition.").format(
                device=disk.path, model=disk.model or tr("Unknown disk"), size=core.human_size(disk.size)), "error"),
            ui.label(tr("Filesystem"), "heading"), ui.segmented(core.FORMAT_FS, self.fs, filesystem),
            ui.label(tr("Label"), "heading"),
            ui.row(ui.entry(self.label, lambda v: setattr(self, "label", v), key="label")),
            ui.label(tr("Type {device} to confirm").format(device=disk.path), "heading"),
            ui.row(ui.entry(self.typed, lambda v: setattr(self, "typed", v), key="confirm"))],
            tr("Erase and format"), self.run_format, "destructive")

    def page_apply(self):
        ui = self.ui
        body = tr("{file} will be updated and Roudix rebuilt. The current file is backed up first, and restored if the rebuild fails.").format(file=core.HW_FILE)
        buttons = ui.row(ui.label("", grow=True), ui.button(tr("Cancel"), self.back),
                         ui.button(tr("At next boot"), lambda: self.apply("boot")),
                         ui.button(tr("Apply now"), lambda: self.apply("switch"), "primary"))
        return ui.page(tr("Apply changes?"), [ui.label(body), buttons], name="apply", back=self.back)

    def page_run(self):
        ui = self.ui
        nodes = [ui.label("\n".join(self.output[-200:]), "caption")]
        if not self.running:
            nodes.append(ui.label(tr("Done.") if self.rc == 0 else tr("Failed (exit code {rc}).").format(rc=self.rc), "heading"))
        actions = [] if self.running else [ui.button(tr("Close"), self.close_run)]
        return ui.page(self.title, nodes, name="run", actions=actions, follow=True)

    # ── actions ──────────────────────────────────────────────────────────
    def rescan(self):
        self.error = self.info = ""
        self.scan()
        self.app.render()

    def remove(self, entries):
        gone = {id(e) for e in entries}
        self.entries = [e for e in self.entries if id(e) not in gone]
        self.app.render()

    def taken(self):
        return [e.mountpoint for e in self.entries if e is not self.edit[2]]

    def ask_mount(self, disk, part, entry):
        self.edit, self.error = (disk, part, entry), ""
        self.mp = entry.mountpoint if entry else core.suggest_mountpoint(part, self.taken())
        self.go("mount")

    def save_mount(self):
        disk, part, entry = self.edit
        mp = self.mp.strip()
        self.error = core.validate_mountpoint(mp, self.taken()) or ""
        if self.error:
            return self.app.render()
        if entry:
            entry.mountpoint = mp
        else:
            fs = core.nix_fstype(part.fstype)
            self.entries.append(core.MountEntry(mp, part.uuid_path, fs,
                                                core.default_options(fs, disk.rotational, os.getuid(), os.getgid())))
        self.back()

    def find_free(self, wanted):
        """Rescan; the disk only if it is still the same one and may be formatted."""
        self.scan()
        return next((d for d in self.disks if (d.path, d.size, d.model) == (wanted.path, wanted.size, wanted.model)
                     and not d.system and not d.in_use), None)

    def ask_format(self, disk):
        self.error = self.info = ""
        disk = self.find_free(disk)
        if disk is None:
            self.error = tr("This disk is in use and can't be formatted.")
            return self.app.render()
        self.target, self.fs, self.label, self.typed = disk, 0, "Data", ""
        self.affected = [e for e in self.entries if any(core.device_matches(p, e.device) for p in disk.partitions)]
        self.go("format")

    def run_format(self):
        disk, label = self.target, self.label.strip()
        if not core._LABEL_RE.match(label):
            self.error = tr("Label: 1–16 characters, letters, digits . _ - only.")
        elif self.typed.strip() != disk.path:
            self.error = tr("Type {device} to confirm").format(device=disk.path)
        elif self.find_free(disk) is None:
            self.error = tr("This disk is in use and can't be formatted.")
        else:
            self.error = ""
            self.run(tr("Formatting {device}…").format(device=disk.path),
                     ["pkexec", SELF, "--helper-format", disk.path, core.FORMAT_FS[self.fs], label], self.formatted)
            return
        self.app.render()

    def formatted(self, rc, lines):
        if rc != 0:
            self.error = tr("Authentication cancelled.") if rc in (126, 127) else tr("Formatting failed — see the log.")
            self.scan()
            return
        uuid = next((l.split("uuid=", 1)[1].strip() for l in lines if l.startswith("RESULT uuid=")), "")
        # the old UUIDs are gone: drop their now-dangling entries
        self.entries = [e for e in self.entries if e not in self.affected]
        self.scan()
        self.info = tr("{device} formatted.").format(device=self.target.path)
        for d in self.disks:
            for p in d.partitions:
                if uuid and p.uuid == uuid and p.manageable:
                    self.edit = (d, p, None)
                    self.mp = core.suggest_mountpoint(p, self.taken())
                    self.after = "mount"

    def apply(self, mode):
        self.error = self.info = ""
        old = self.hw_text
        try:
            backup = core.write_config(core.HW_FILE, core.build_config(old, self.entries))
        except (core.ConfigError, OSError) as e:
            self.error = str(e)
            return self.go("main")

        def done(rc, _lines):
            if rc == 0:
                self.info = tr("Changes applied.")
                self.reload()
                return
            try:
                core.restore_backup(core.HW_FILE, backup)
            except OSError as e:
                self.error = tr("Rebuild failed and the backup could not be restored: {err}").format(err=e)
            else:
                self.hw_text = old
                self.error = tr("Authentication cancelled — nothing was changed.") if rc in (126, 127) \
                    else tr("Rebuild failed — the previous configuration was restored. Your edits are still here.")
            self.notify(self.error)

        self.run(tr("Rebuilding Roudix…"), core.rebuild_cmd(mode), done)

    def run(self, title, cmd, done):
        if self.running:
            return
        self.title, self.output, self.rc, self.running, self.after = title, [], None, True, None
        self.go("run")
        # Not a daemon thread: closing the window must not cut a format or a
        # rebuild short, and a failed rebuild must still restore the backup.
        threading.Thread(target=self.worker, args=(cmd, done)).start()

    def worker(self, cmd, done):
        rc = -1
        try:
            with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, errors="replace") as proc:
                for raw in proc.stdout:
                    self.output.append(as_terminal(raw))
                    self.app.render()
            rc = proc.returncode
        except OSError as e:
            self.output.append(f"{cmd[0]}: {e}")
        self.rc = rc
        try:
            done(rc, self.output)
        finally:
            self.running = False
            self.app.render()

    def close_run(self):
        page, self.after = self.after or "main", None
        self.go(page)

    def notify(self, text):
        if shutil.which("notify-send"):
            subprocess.run(["notify-send", "-a", tr("Roudix Disks"), "-i", core.APP_ID,
                            tr("Roudix Disks"), text], check=False)


def main():
    if sys.argv[1:2] == ["--helper-format"]:
        return core.helper_format(sys.argv[2:])
    disks = Disks()
    rc = disks.app.run()
    if disks.dirty and not disks.running:  # the window cannot refuse to close
        disks.notify(tr("Changes not applied yet"))
    return rc


if __name__ == "__main__":
    sys.exit(main())
