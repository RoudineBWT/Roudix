#!/usr/bin/env python3
# roudix-hardware drawn with the Noctalia team's toolkit (see ../roudix-ui).
# Logic and translations come from pages/*.py, extracted by extract_core.py.
import gettext, re, shutil, subprocess, sys, threading
from pathlib import Path

_here = Path(__file__).resolve().parent
for _p in (_here.parent / "lib" / "roudix-hardware", _here.parent / "roudix-ui"):
    sys.path.insert(0, str(_p))
import hw_kernel_core as kc
import hw_scheduler_core as sc
import hw_hwsync_core as hw
import roudix_ui as ui

APP_ID = "io.roudix.hardware"
side_tr = gettext.translation("roudix-hardware", _here.parent / "share" / "locale", fallback=True).gettext


def plain(text):
    """The GTK strings carry Pango markup; labels here are plain text."""
    return re.sub(r"</?(b|tt)>", "", text)


def choice(title, caption, selected, action, enabled=True):
    """A radio-like line."""
    return ui.card(ui.row(ui.button("", action, "primary" if selected else None, enabled,
                                    glyph="circle-check" if selected else "circle"),
                          ui.column(ui.label(title, "heading"), ui.label(caption, "caption"))))


class Hardware:
    def __init__(self, page=None):
        self.app = ui.App(APP_ID, width=760, height=780, icon=APP_ID)
        self.app.view = self.view
        self.tabs = ["kernel"] + (["scheduler"] if shutil.which("scx-switch") else []) + ["hardware"]
        self.tab = page if page in self.tabs else "kernel"
        self.screen = "main"            # main | confirm | run | pick_sched | pick_gpu
        self.question, self.running = None, False
        self.title, self.output, self.rc = "", [], None
        self.init_kernel()
        self.init_scheduler()
        self.hw_loaded = False          # detection runs when the tab is first shown

    # ── window ───────────────────────────────────────────────────────────
    def go(self, screen="main"):
        self.screen = screen
        self.app.render()

    def show_tab(self, index):
        self.tab = self.tabs[index]
        self.app.render()

    def view(self):
        if self.screen != "main":
            return getattr(self, "page_" + self.screen)()
        titles = {"kernel": side_tr("Kernel"), "scheduler": side_tr("Scheduler"), "hardware": side_tr("Hardware")}
        nodes = [ui.segmented([titles[t] for t in self.tabs], self.tabs.index(self.tab), self.show_tab)]
        nodes += getattr(self, "tab_" + self.tab)()
        return ui.page("Roudix Hardware", nodes, name=self.tab)

    def confirm(self, heading, body, action, callback):
        self.question = (heading, body, action, callback)
        self.go("confirm")

    def page_confirm(self):
        heading, body, action, callback = self.question
        return ui.page(heading, [ui.label(body), ui.row(ui.label("", grow=True), ui.button(kc.tr("Cancel"), self.go),
                                                        ui.button(action, callback, "primary"))],
                       name="confirm", back=self.go)

    # ── rebuild log ──────────────────────────────────────────────────────
    def run(self, title, cmd, done):
        if self.running:
            return
        self.title, self.output, self.rc, self.running = title, [kc.tr("Running: {cmd}").format(cmd=" ".join(cmd))], None, True
        self.go("run")
        # Not a daemon thread: closing the window must not cut a rebuild short.
        threading.Thread(target=self.worker, args=(cmd, done)).start()

    def worker(self, cmd, done):
        rc = 1
        try:
            with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as proc:
                for raw in proc.stdout:
                    line = ui.terminal_line(raw.decode(errors="replace"))
                    if line:
                        kc.log.info(line)
                        self.output.append(line)
                        self.app.render()
            rc = proc.returncode
        except OSError as e:
            self.output.append(kc.tr("ERROR: {error}").format(error=e))
        self.rc, self.running = rc, False
        self.title = done(rc)
        self.app.render()
        if shutil.which("notify-send"):
            subprocess.run(["notify-send", "-a", "Roudix Hardware", "-i", APP_ID, "Roudix Hardware", self.title],
                           check=False)

    def page_run(self):
        nodes = [ui.label("\n".join(self.output[-200:]), "caption")]
        actions = [] if self.running else [ui.button(kc.tr("Done") if self.rc == 0 else kc.tr("Back"), self.go)]
        return ui.page(self.title, nodes, name="run", actions=actions, follow=True)

    # ── kernel ───────────────────────────────────────────────────────────
    def init_kernel(self):
        self.gpu_nvidia = kc.detect_current_gpu() == "nvidia"
        self.source = kc.detect_nvidia_source() if self.gpu_nvidia else "xddxdd"
        self.beta = kc.detect_nvidia_beta() if self.gpu_nvidia else False
        self.orig_source, self.orig_beta = self.source, self.beta
        self.active = kc.detect_current_kernel(self.is_chaotic)
        self.selected, self.group, self.kernel_error = self.active, 0, ""
        self.query = self.searched = ""
        for i, entries in enumerate(self.catalogue.values()):
            if self.active in dict(entries):
                self.group = i

    @property
    def is_chaotic(self):
        return self.gpu_nvidia and self.source == "chaotic"

    @property
    def catalogue(self):
        return kc.KERNELS_CHAOTIC if self.is_chaotic else kc.KERNELS

    @property
    def current(self):
        # the active kernel only means something for the source in the config
        return self.active if self.source == self.orig_source else None

    def set_source(self, index):
        self.source = ["chaotic", "xddxdd"][index]
        self.selected, self.group = self.current, 0
        self.app.render()

    def set_beta(self, value):
        self.beta = value
        self.app.render()

    def set_group(self, index):
        self.group = index
        self.app.render()

    def search_kernels(self):
        self.searched = self.query.strip().lower()
        self.app.render()

    def pick_kernel(self, variant):
        self.selected = variant
        self.app.render()

    def tab_kernel(self):
        tr = kc.tr
        changed = self.gpu_nvidia and (self.source != self.orig_source or self.beta != self.orig_beta)
        nodes = [ui.label(self.kernel_error, "error")] if self.kernel_error else []
        nodes.append(ui.label(f"{tr('Active kernel')} : {self.current or '—'}", "heading"))
        if self.selected and self.selected != self.current:
            message = tr("Will switch to: {variant}").format(variant=self.selected)
        elif self.gpu_nvidia and self.source != self.orig_source and not self.selected:
            message = tr("Select a kernel variant above.")
        else:
            message = tr("Nvidia options changed.") if changed else ""
        if message:
            ready = bool(self.selected) and (self.selected != self.current or changed) \
                or (changed and self.source == self.orig_source)
            nodes.append(ui.card(ui.row(ui.label(message, grow=True),
                                        ui.button(tr("Apply & Rebuild"), self.ask_kernel, "primary", ready))))
        if not self.gpu_nvidia:
            nodes.append(ui.label(f"{tr('Kernel source')} : xddxdd", "caption"))
        if self.gpu_nvidia:
            note = tr("Nvidia GPU detected — only Chaotic-Nyx variants are shown, "
                      "so nvidia_cachyos (precompiled driver) stays matched to your kernel.") if self.is_chaotic \
                else tr("Nvidia GPU detected — these kernels build the Nvidia module locally, "
                        "so rebuilds take longer.")
            nodes.append(ui.card(
                ui.label(tr("Nvidia options"), "heading"),
                ui.label(note, "caption"),
                ui.label(tr("Chaotic-Nyx: precompiled Nvidia module. xddxdd: more kernels, Nvidia module built locally."), "caption"),
                ui.segmented(["Chaotic-Nyx", "xddxdd"], 0 if self.source == "chaotic" else 1, self.set_source),
                ui.row(ui.column(ui.label(tr("Beta driver")), ui.label(tr("Test the beta Nvidia driver. Always built locally, so rebuilds take longer."), "caption")),
                       ui.label("", grow=True), ui.toggle(self.beta, self.set_beta))))
        nodes.append(ui.row(ui.entry(self.query, lambda v: setattr(self, "query", v),
                                     placeholder=tr("Search kernels"), key="kernel-search"),
                            ui.button("", self.search_kernels, glyph="search")))
        groups = list(self.catalogue)
        if self.searched:   # every group at once
            entries = [(v, d) for g in groups for v, d in self.catalogue[g]
                       if self.searched in f"{v} {d}".lower()]
            if not entries:
                nodes += [ui.label(tr("No results"), "heading"),
                          ui.label(tr("No kernel matches your search."), "caption")]
        else:
            nodes.append(ui.segmented([kc.GROUP_TITLES.get(g, g) for g in groups], self.group, self.set_group))
            entries = self.catalogue[groups[self.group]]
        for variant, desc in entries:
            title = f"{variant}  ·  {tr('Active')}" if variant == self.current else variant
            nodes.append(choice(title, desc, variant == self.selected, lambda v=variant: self.pick_kernel(v)))
        return nodes

    def ask_kernel(self):
        tr = kc.tr
        body = plain(tr("Kernel: <b>{current}</b> → <b>{selected}</b>").format(
            current=self.active or "?", selected=self.selected or self.active or "?"))
        if self.gpu_nvidia and (self.source != self.orig_source or self.beta != self.orig_beta):
            body += "\n" + tr("Nvidia options: {source}, beta driver: {beta}").format(
                source=self.source, beta="✓" if self.beta else "✗")
        body += "\n\n" + tr("Your NixOS configuration will be rebuilt. This may take a few minutes.")
        self.confirm(tr("Apply changes?"), body, tr("Apply & Rebuild"), self.apply_kernel)

    def apply_kernel(self):
        result = kc.write_config(self.selected, self.is_chaotic, self.gpu_nvidia, self.source, self.beta)
        if result is not True:
            self.kernel_error = kc.tr("✗ Error writing config: {error}").format(error=result)
            return self.go()
        self.kernel_error = ""
        kernel, source, beta = self.selected, self.source, self.beta
        kc.reset_log()

        def done(rc):
            if rc != 0:
                return kc.tr("Build failed")
            self.active, self.orig_source, self.orig_beta = kernel or self.active, source, beta
            self.output.append(kc.tr("Reboot to start using {kernel}.").format(kernel=self.active or "?"))
            return kc.tr("Kernel switched")

        self.run(kc.tr("Building…"), ["nh", "os", "boot", "--elevation-strategy", "pkexec",
                                      "--accept-flake-config", f"path:{kc.NH_FLAKE}"], done)

    # ── scheduler ────────────────────────────────────────────────────────
    def init_scheduler(self):
        state = sc.load_state()
        self.sched_ids = sc.available_sched_ids()
        self.sched = state["scheduler"] if state["scheduler"] in self.sched_ids else "none"
        self.profile, self.extra = state["profile"], state["extra"]
        self.sched_status, self.applying = "", False
        self.refresh_scheduler()

    def refresh_scheduler(self):
        sched, profile = sc.get_current_scx()
        self.running_sched = sc.tr("None — CFS/EEVDF") if sched == "none" \
            else f"{sc.SCX_SCHEDULERS[sched][0]} · {sc.profile_label(profile)}"
        if not sc.is_ananicy_enabled():
            self.ananicy = sc.tr("Disabled — your scheduler choice will persist after reboot")
        elif sc.is_ananicy_active():
            self.ananicy = sc.tr("Running — will be stopped automatically when a scheduler is applied")
        else:
            self.ananicy = sc.tr("Stopped — will be restarted automatically when switching back to None")

    def rescan_scheduler(self):
        self.refresh_scheduler()
        self.app.render()

    def scheduler_changed(self):
        if len(sc.SCX_SCHEDULERS[self.sched][2]) <= 1:
            self.profile = "Auto"
        flags = sc.default_flags_for(self.sched, self.profile)
        if flags is not None:
            self.extra = flags
        sc.save_state(self.sched, self.profile, self.extra)
        self.sched_status = ""
        self.go()

    def set_sched(self, sched):
        self.sched = sched
        self.scheduler_changed()

    def set_profile(self, index):
        self.profile = sc.SCX_PROFILES[index]
        self.scheduler_changed()

    def set_extra(self, value):
        self.extra = value
        sc.save_state(self.sched, self.profile, self.extra)

    def page_pick_sched(self):
        nodes = [choice(*sc.SCX_SCHEDULERS[s][:2], s == self.sched, lambda s=s: self.set_sched(s))
                 for s in self.sched_ids]
        return ui.page(sc.tr("Select scheduler"), nodes, name="pick_sched", back=self.go)

    def tab_scheduler(self):
        tr = sc.tr
        name, desc, profiles = sc.SCX_SCHEDULERS[self.sched]
        free = not self.applying
        nodes = [ui.card(ui.row(ui.column(ui.label(tr("Running scheduler"), "heading"), ui.label(self.running_sched, "caption")),
                                ui.label("", grow=True), ui.button("", self.rescan_scheduler, glyph="refresh"))),
                 ui.card(ui.row(ui.label(tr("Select scheduler"), "heading", True),
                                ui.button(name, lambda: self.go("pick_sched"), None, free, glyph="chevron-right")),
                         ui.label(desc, "caption"),
                         ui.label(tr("Select profile"), "heading"),
                         ui.segmented([sc.profile_label(p) for p in sc.SCX_PROFILES], sc.SCX_PROFILES.index(self.profile),
                                      self.set_profile, free and len(profiles) > 1),
                         ui.label(tr("Extra scheduler flags"), "heading"),
                         ui.row(ui.entry(self.extra, self.set_extra, key="extra", enabled=free))),
                 ui.card(ui.label("ananicy-cpp", "heading"), ui.label(self.ananicy, "caption"))]
        if self.sched_status:
            nodes.append(ui.label(self.sched_status))
        usable = sc.has_scx_switch() and free
        nodes.append(ui.row(ui.label("", grow=True),
                            ui.button(tr("Disable"), lambda: self.apply_sched("none", "Auto", ""), "destructive", usable),
                            ui.button(tr("Apply"), lambda: self.apply_sched(self.sched, self.profile, self.extra), "primary", usable)))
        return nodes

    def apply_sched(self, sched, profile, extra):
        if self.applying:
            return
        self.applying = True
        self.sched_status = sc.tr("Disabling...") if sched == "none" else sc.tr("Applying...")
        self.app.render()

        def work():
            try:
                ok, message = sc.apply_scx(sched, profile, extra)
                self.sched_status = f"{'✓' if ok else '✗'} {message}"
                self.refresh_scheduler()
            finally:
                self.applying = False
                self.app.render()

        threading.Thread(target=work).start()

    # ── hardware ─────────────────────────────────────────────────────────
    def load_hardware(self):
        """(Re)detect the hardware and fill the fields."""
        self.hw_loaded, self.hw_error, self.diff, self.changes, self.hw_note = True, "", "", 0, ""
        found, error = hw.detect()
        if found is None:
            self.hw_error, self.hw_status = error, hw.tr("Could not detect your hardware")
            return
        self.cpu = found.get("cpu") if found.get("cpu") in dict(hw.CPUS) else hw.CPUS[0][0]
        self.gpu = found.get("gpu") if found.get("gpu") in dict(hw.GPUS) else hw.GPUS[0][0]
        self.laptop = found.get("laptop") == "true"
        self.legacy = found.get("nvidia_legacy") == "true"
        branch = found.get("nvidia_branch") or found.get("current_nvidia_branch")
        self.branch = branch if branch in dict(hw.NV_BRANCHES) else "580"
        self.gpu_ids, self.nvidia_ids = found.get("gpu_ids", "").strip(), found.get("nvidia_ids", "").strip()
        self.preview()

    def redetect(self):
        self.load_hardware()
        self.app.render()

    def selection(self):
        laptop = "true" if self.gpu in ("nvidia", "nouveau") and self.laptop else "false"
        legacy = "true" if self.gpu == "nvidia" and self.legacy else "false"
        return self.cpu, self.gpu, laptop, legacy

    def core_args(self):
        cpu, gpu, laptop, legacy = self.selection()
        args = ["--cpu", cpu, "--gpu", gpu, "--laptop", laptop, "--nvidia-legacy", legacy]
        return args + (["--nvidia-branch", self.branch] if legacy == "true" else [])

    def preview(self):
        rc, out, err = hw.run_core("-n", *self.core_args())
        if rc != 0:
            self.hw_error, self.hw_status, self.diff, self.changes = err or out, hw.tr("Something went wrong"), "", 0
            return
        lines = out.splitlines()
        start = next((i for i, l in enumerate(lines) if l.startswith("---")), len(lines))
        diff = [l for l in lines[start:] if not l.startswith("(")]
        self.changes = sum(1 for l in diff if l.startswith("+") and not l.startswith("+++"))
        self.diff, self.hw_error, self.hw_note = "\n".join(diff), "", err
        self.hw_status = hw.ngettext("%d line will be updated in local.nix", "%d lines will be updated in local.nix",
                                     self.changes) % self.changes if self.changes \
            else hw.tr("Your configuration already matches this hardware")

    def set_hw(self, field, value):
        setattr(self, field, value)
        self.preview()
        self.go()

    def page_pick_gpu(self):
        nodes = [choice(label, "", g == self.gpu, lambda g=g: self.set_hw("gpu", g)) for g, label in hw.GPUS]
        return ui.page(hw.tr("Graphics card (GPU)"), nodes, name="pick_gpu", back=self.go)

    def tab_hardware(self):
        tr = hw.tr
        if not self.hw_loaded:
            self.load_hardware()
        nodes = [ui.label(tr("New PC, new graphics card or new processor? Roudix looks at your hardware and updates your configuration to match. Nothing is changed until you press a button below."), "caption")]
        broken = bool(self.hw_error)
        if hasattr(self, "gpu"):
            cpus = [c for c, _ in hw.CPUS]
            fields = [ui.label(tr("Processor (CPU)"), "heading"),
                      ui.segmented([l for _, l in hw.CPUS], cpus.index(self.cpu), lambda i: self.set_hw("cpu", cpus[i])),
                      ui.label(tr("Graphics card (GPU)"), "heading"),
                      ui.row(ui.button(dict(hw.GPUS)[self.gpu], lambda: self.go("pick_gpu"), glyph="chevron-right"))]
            if self.gpu_ids:
                fields.append(ui.label(tr("Detected: {ids}").format(ids=self.gpu_ids), "caption"))

            def switch(title, field):
                return ui.row(ui.label(title, grow=True),
                              ui.toggle(getattr(self, field), lambda v: self.set_hw(field, v)))

            if self.gpu in ("nvidia", "nouveau"):
                fields.append(switch(tr("Laptop with an NVIDIA graphics card"), "laptop"))
                fields.append(ui.label(tr("Hybrid graphics (Optimus): Intel/AMD chip + NVIDIA card"), "caption"))
            if self.gpu == "nvidia":
                fields.append(switch(tr("Older NVIDIA card (GTX 4xx - 10xx)"), "legacy"))
                fields.append(ui.label(tr("Needed for GTX 750 Ti, 9xx, 10xx, Titan V and the older Kepler / Fermi cards: uses a legacy driver."), "caption"))
                if self.nvidia_ids:
                    fields.append(ui.label(tr("Detected: {ids}").format(ids=self.nvidia_ids), "caption"))
                if self.legacy:
                    branches = [b for b, _ in hw.NV_BRANCHES]
                    fields += [ui.label(tr("Legacy driver branch"), "heading"),
                               ui.segmented(branches, branches.index(self.branch), lambda i: self.set_hw("branch", branches[i])),
                               ui.label(dict(hw.NV_BRANCHES)[self.branch], "caption")]
            nodes.append(ui.card(*fields))
        nodes.append(ui.label(self.hw_status, "heading"))
        note = self.hw_error or self.hw_note
        if note:
            nodes.append(ui.label(note, "error" if broken else "caption"))
        if self.diff:
            nodes.append(ui.card(ui.label(tr("Preview of the changes"), "heading"), ui.label(self.diff, "caption")))
        nodes.append(ui.row(ui.button(tr("Re-detect"), self.redetect), ui.label("", grow=True),
                            ui.button(tr("Apply"), lambda: self.ask_hardware(False), None, not broken and self.changes > 0),
                            ui.button(tr("Apply & Rebuild"), lambda: self.ask_hardware(True), "primary", not broken)))
        return nodes

    def ask_hardware(self, rebuild):
        tr = hw.tr
        cpu, gpu, laptop, legacy = self.selection()
        body = [tr("CPU: <b>{cpu}</b>").format(cpu=cpu), tr("GPU: <b>{gpu}</b>").format(gpu=gpu)]
        if gpu in ("nvidia", "nouveau"):
            body.append(tr("Hybrid laptop: <b>{answer}</b>").format(answer=tr("yes") if laptop == "true" else tr("no")))
        if gpu == "nvidia":
            answer = f"{tr('yes')} ({self.branch})" if legacy == "true" else tr("no")
            body.append(tr("Legacy NVIDIA driver: <b>{answer}</b>").format(answer=answer))
        body += ["", tr("A backup of your settings is kept as <tt>local.nix.bak</tt>.")]
        if rebuild:
            body.append(tr("Your system will then be rebuilt, this can take a few minutes."))
        self.confirm(tr("Apply changes?"), plain("\n".join(body)), tr("Apply & Rebuild") if rebuild else tr("Apply"),
                     lambda: self.apply_hardware(rebuild))

    def apply_hardware(self, rebuild):
        tr = hw.tr
        if self.changes > 0:
            rc, out, err = hw.run_core(*self.core_args())
            if rc != 0:
                self.hw_status, self.hw_error = tr("✗ Could not write local.nix"), err or out
                return self.go()
        if not rebuild:
            self.preview()
            self.hw_status, self.hw_note = tr("✓ local.nix updated — rebuild to apply"), tr("Backup saved as local.nix.bak")
            return self.go()

        def done(rc):
            self.preview()
            if rc == 0:
                return tr("✓ Done — reboot to use your new hardware settings")
            self.output.append(tr("See the log below. Your local.nix was already updated."))
            return tr("✗ Rebuild failed (exit {rc})").format(rc=rc)

        # "boot", not "switch": a GPU/driver change takes effect after a reboot.
        self.run(tr("Rebuilding…"), ["nh", "os", "boot", "--elevation-strategy", "pkexec",
                                     "--accept-flake-config", f"path:{hw.NH_FLAKE}"], done)


def main(argv):
    kc.setup_logging()
    page = argv[1] if len(argv) == 2 and argv[0] == "--page" else None
    return Hardware(page).app.run()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
