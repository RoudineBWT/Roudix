#!/usr/bin/env python3
# roudix-welcome drawn with the Noctalia team's toolkit (see ../roudix-ui).
# Same catalogue, logic and translations as the GTK app (roudix_welcome_core).
import os, subprocess, sys, threading
from pathlib import Path

_here = Path(__file__).resolve().parent
for _p in (_here.parent / "lib" / "roudix-welcome", _here.parent / "roudix-ui",
           _here.parent / "roudix-common", _here):
    sys.path.insert(0, str(_p))
import roudix_welcome_core as core
import roudix_ui as ui

tr, log = core.tr, core.log


class Welcome:
    def __init__(self):
        self.app = ui.App("io.roudix.welcome", width=680, height=760)
        self.app.view = self.view
        self.tab, self.page = 0, "main"
        self.question = None            # (heading, body, button label, callback)
        self.output, self.title, self.rc, self.running, self.after = [], "", None, False, None
        self.efi = os.path.isdir("/sys/firmware/efi")
        self.steps, self.next_step, self.eac_status, self.checking = [], "", "", False
        current = core.read_active_string_option("roudix.boot.eac.vendor", "opensuse")
        ids = [v for v, _ in core.EAC_VENDORS]
        self.vendor = ids.index(current) if current in ids else 0

    def go(self, page):
        self.page = page
        self.app.render()

    def show_tab(self, index):
        self.tab = index
        self.app.render()

    # ── Screens ──────────────────────────────────────────────────────────
    def view(self):
        return getattr(self, "page_" + self.page)()

    def item(self, title, subtitle, text, action, variant=None, enabled=True, icon=None, glyph=None):
        """One line of a list: title and subtitle on the left, a button on the right."""
        lead = [ui.image(icon, 36)] if icon else [ui.glyph(glyph)] if glyph else []
        return ui.card(ui.row(*lead, ui.column(ui.label(title, "heading"), ui.label(subtitle, "caption")),
                              ui.label("", grow=True),
                              ui.button(text, action, variant, enabled)))

    def page_main(self):
        tabs = [tr("Welcome"), tr("Tweaks")] + ([tr("EAC")] if self.efi else [])
        nodes = [ui.segmented(tabs, self.tab, self.show_tab)]
        nodes += [self.tab_welcome, self.tab_tweaks, self.tab_eac][self.tab]()
        return ui.page(tr("Welcome to Roudix"), nodes, name=f"main:{self.tab}")

    def tab_welcome(self):
        def tile(e):
            return self.item(e["title"], e["subtitle"], "→", lambda: core.launch(e["id"]), icon=e["icon"])

        nodes = [ui.card(*map(ui.centered, (ui.image("roudix-logo", 96),
                                            ui.label(tr("Welcome to Roudix"), "heading"),
                                            ui.label(tr("NixOS, made simple. Made yours.")),
                                            ui.label(core.get_pretty_name(), "caption"))))]
        nodes += [tile(e) for e in core.APPS]
        tools = [tile(e) for e in core.SYSTEM_APPS if core.shutil.which(e["id"])]
        if tools:
            nodes += [ui.label(tr("System tools"), "heading"), *tools]
        # The GTK app uses Adwaita symbolic icons; the toolkit has its own glyphs.
        glyphs = {core.DOCS_URL: "book", core.GITHUB_URL: "brand-github", core.RELEASES_URL: "star",
                  core.ISSUES_URL: "bug", core.YOUTUBE_URL: "brand-youtube", core.DISCORD_URL: "brand-discord"}
        links = [(t, u) for t, _icon, u in core.LINKS if u]
        if links:
            nodes += [ui.label(tr("Resources"), "heading"),
                      ui.row(*[ui.button(t, lambda u=u: self.open_uri(u), glyph=glyphs.get(u))
                               for t, u in links])]
        nodes.append(ui.card(ui.row(
            ui.column(ui.label(tr("Show at startup")), ui.label(tr("Show this window again on every login"), "caption")),
            ui.label("", grow=True),
            ui.toggle(not os.path.exists(core.DISABLED_MARKER), self.set_startup))))
        return nodes

    def tab_tweaks(self):
        variants = {"suggested-action": "primary", "destructive-action": "destructive"}
        nodes = [ui.label(tr("Maintenance"), "heading"),
                 ui.label(tr("Common system tasks, one click away."), "caption")]
        # Stand-ins for the symbolic icons of the GTK app.
        glyphs = {"software-update-available-symbolic": "download", "system-software-update-symbolic": "package",
                  "view-refresh-symbolic": "refresh", "user-trash-symbolic": "trash",
                  "text-x-generic-symbolic": "file-text"}
        nodes += [self.item(e["title"], e["subtitle"], tr("Run"), lambda e=e: self.tweak(e),
                            variants.get(e.get("style")), not self.running, glyph=glyphs.get(e["icon"]))
                  for e in core.TWEAKS]
        nodes += [ui.label(tr("Configuration"), "heading"),
                  self.item(tr("Open configuration folder"), core.NH_FLAKE, "→",
                            lambda: self.open_uri(core.NH_FLAKE))]
        return nodes

    def tab_eac(self):
        def vendor(index):
            self.vendor = index
            self.app.render()

        states = {sid: state for sid, state, _ in self.steps}
        blocked = "blocked" in states.values()
        locked = states.get("eac_config") == "ok" or blocked
        nodes = [ui.label(tr("Easy Anti-Cheat for Linux (v2) wants Secure Boot, a TPM 2.0 and a kernel signed by a "
                             "well-known vendor. Roudix adds a separate “NixOS EAC” boot entry for it; your normal "
                             "system is not touched. Epic has not confirmed yet that this setup is accepted."), "caption"),
                 ui.card(ui.label(tr("Kernel for the EAC entry"), "heading"),
                         ui.label(tr("Whose signed kernel the “NixOS EAC” entry boots. Pick it before enabling the entry."), "caption"),
                         ui.segmented([n for _, n in core.EAC_VENDORS], self.vendor, vendor, enabled=not locked)),
                 ui.button(tr("Check again") if self.steps else tr("Check my setup"), self.eac_refresh,
                           "primary", not self.checking)]
        if self.eac_status:
            nodes.append(ui.label(self.eac_status))
        if self.steps:
            nodes.append(ui.label(tr("Setup steps"), "heading"))
        marks = {"ok": "✓", "next": "→", "pending": "…", "blocked": "✗", "info": "i"}
        for sid, state, _text in self.steps:
            if sid == "windows":
                continue  # a note on the enroll step, not a step
            meta = core.EAC_STEPS.get(sid, {})
            is_next = sid == self.next_step
            if state == "ok":
                kind, sub = "ok", tr("Done")
            elif state in ("blocked", "info"):
                kind, sub = state, meta.get(state, "")
            elif is_next:
                kind, sub = "next", meta.get(state, "")
                if sid == "enroll" and "windows" in states:
                    sub = f"{sub}\n\n{core.EAC_WINDOWS_NOTE}"
            else:
                kind, sub = "pending", tr("Comes after the steps above.")
            parts = [ui.label(f"{marks[kind]}  {meta.get('title', sid)}", "heading"),
                     ui.label(sub, "error" if kind == "blocked" else "caption")]
            action = meta.get("action") if state == "todo" else meta.get("manual_action") if state == "manual" else None
            if is_next and action:
                parts.append(ui.button(action, lambda i=sid, s=state: self.eac_action(i, s), "primary", not self.running))
            nodes.append(ui.card(*parts))
        if self.next_step == "ready":
            nodes += [ui.label(tr("Ready"), "heading"),
                      self.item(tr("Restart into EAC"),
                                tr("Restarts once into the “NixOS EAC” entry. The next restart goes back to your normal system."),
                                tr("Restart"), self.eac_restart, "primary"),
                      self.item(tr("Check the requirements"),
                                tr("Run it while the “NixOS EAC” entry is running. It tests that boot against Epic’s published requirements."),
                                tr("Run"), lambda: self.run_command(
                                    tr("Check the EAC requirements"),
                                    ["pkexec", f"{core._SW}/env", f"PATH={core._SW}:/run/wrappers/bin", core.EAC_CHECK]),
                                enabled=not self.running)]
        return nodes

    def page_confirm(self):
        heading, body, action, callback = self.question

        def yes():
            self.page = "main"
            callback()
            self.app.render()

        return ui.page(heading, [ui.label(body), ui.row(ui.button(tr("Cancel"), lambda: self.go("main")),
                                                        ui.button(action, yes, "primary"))],
                       name="confirm", back=lambda: self.go("main"))

    def page_message(self):
        heading, body = self.question
        return ui.page(heading, [ui.label(body), ui.button(tr("Close"), lambda: self.go("main"))],
                       name="message", back=lambda: self.go("main"))

    def page_run(self):
        status = tr("Running…") if self.running else tr("✓ Done") if self.rc == 0 \
            else tr("✗ Failed (exit code {rc})").format(rc=self.rc)
        nodes = [ui.label("\n".join(self.output[-200:]), "caption"), ui.label(status, "heading")]
        actions = [] if self.running else [ui.button(tr("Close"), self.close_run)]
        return ui.page(self.title, nodes, name="run", actions=actions, follow=True,
                       back=None if self.running else self.close_run)

    # ── Actions ──────────────────────────────────────────────────────────
    def confirm(self, heading, body, action, callback):
        self.question = (heading, body, action, callback)
        self.go("confirm")

    def message(self, heading, body):
        self.question = (heading, body)
        self.go("message")

    def open_uri(self, uri):
        log.info("Opening %s", uri)
        try:
            subprocess.Popen(["xdg-open", uri], start_new_session=True)
        except OSError:
            log.exception("Could not open %s", uri)

    def set_startup(self, show):
        try:
            if not show:
                os.makedirs(os.path.dirname(core.DISABLED_MARKER), exist_ok=True)
                open(core.DISABLED_MARKER, "a").close()
            elif os.path.exists(core.DISABLED_MARKER):
                os.remove(core.DISABLED_MARKER)
        except OSError:
            log.exception("Could not update startup marker at %s", core.DISABLED_MARKER)
        self.app.render()

    def tweak(self, entry):
        def go():
            if entry.get("mode") != "terminal":
                self.run_command(entry["title"], entry["argv"])
            elif not core.run_in_terminal(entry["argv"]):
                self.message(tr("No terminal found"), tr("Open a terminal yourself and run `update`."))

        if entry.get("confirm"):
            self.confirm(entry["title"], entry["confirm"], tr("Run"), go)
        else:
            go()

    def run_command(self, title, argv, after=None):
        if self.running:
            return
        self.title, self.output, self.rc, self.running, self.after = title, ["$ " + " ".join(argv)], None, True, after
        self.go("run")
        # Not a daemon thread: closing the window must not cut a rebuild short.
        threading.Thread(target=self.stream, args=(argv,)).start()

    def stream(self, argv):
        log.info("Running: %s", " ".join(argv))
        rc = 1
        try:
            with subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                  text=True, errors="replace") as proc:
                for raw in proc.stdout:
                    line = core.ANSI_RE.sub("", raw.rstrip("\n").split("\r")[-1]).rstrip()
                    if line:
                        log.info(line)
                        self.output.append(line)
                        self.app.render()
            rc = proc.returncode
        except FileNotFoundError:
            self.output.append(tr("ERROR: '{cmd}' not found in PATH.").format(cmd=argv[0]))
            rc = 127
        except Exception as e:  # noqa: BLE001
            self.output.append(tr("ERROR: {error}").format(error=e))
        self.rc, self.running = rc, False
        self.app.render()

    def close_run(self):
        after, self.after = self.after, None
        self.go("main")
        if after:
            after()

    def spawn(self, argv):
        log.info("Running: %s", " ".join(argv))
        try:
            subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as e:
            self.message(tr("Could not run the command"), f"{argv[0]}: {e}")

    # ── EAC ──────────────────────────────────────────────────────────────
    def eac_refresh(self):
        if self.checking:
            return
        self.checking, self.eac_status = True, tr("Checking… your password is needed to read the keys.")
        self.app.render()
        threading.Thread(target=self.eac_worker, daemon=True).start()

    def eac_worker(self):
        try:
            res = subprocess.run(["pkexec", core.SB_TOOL, "steps"], capture_output=True, text=True,
                                 errors="replace", timeout=600)
        except FileNotFoundError:
            return self.eac_done(tr("ERROR: '{cmd}' not found in PATH.").format(cmd="pkexec"))
        except subprocess.TimeoutExpired:
            return self.eac_done(tr("Timed out."))
        if res.returncode in (126, 127):
            return self.eac_done(tr("Authentication cancelled."))
        steps, nxt = core.parse_eac_steps(res.stdout)
        if res.returncode != 0 or not nxt:
            err = (res.stderr or res.stdout).strip().splitlines()
            return self.eac_done(tr("Could not read the setup state: {error}").format(error=err[-1] if err else res.returncode))
        self.steps, self.next_step = steps, nxt
        if nxt == "ready":
            status = tr("Everything is in place.")
        elif any(state == "blocked" for _, state, _ in steps):
            status = tr("This PC cannot use EAC for now (see below).")
        else:
            status = tr("Next step: {step}").format(step=core.EAC_STEPS.get(nxt, {}).get("title", nxt))
        self.eac_done(status)

    def eac_done(self, status):
        self.checking, self.eac_status = False, status
        self.app.render()

    def eac_action(self, sid, state):
        if sid == "keys":
            self.run_command(tr("Create keys"), ["pkexec", core.SB_TOOL, "-y", "create-keys"], self.eac_refresh)
        elif sid == "eac_config":
            self.confirm(
                tr("Enable the EAC boot entry"),
                tr("This turns on the “NixOS EAC” boot entry in your configuration and rebuilds the system. "
                   "Your normal boot entry stays as it is. Continue?"),
                tr("Enable and rebuild"),
                lambda: self.eac_apply({"roudix.boot.eac.enable": True,
                                        "roudix.boot.eac.vendor": core.EAC_VENDORS[self.vendor][0]}))
        elif sid == "sign":
            self.confirm(
                tr("Sign the bootloader"),
                tr("This turns on Secure Boot signing in your configuration and rebuilds, so the bootloader is "
                   "signed with your keys. Secure Boot stays off in the firmware until you turn it on yourself. "
                   "Continue?"),
                tr("Enable and rebuild"),
                lambda: self.eac_apply({"roudix.boot.secureBoot.enable": True}))
        elif sid == "entry":
            self.confirm(tr("Apply configuration"), tr("Rebuild the system now? This can take a while."),
                         tr("Rebuild"), lambda: self.eac_apply({}))
        elif sid == "enroll" and state == "todo":
            self.run_command(tr("Enroll keys"), ["pkexec", core.SB_TOOL, "-y", "enroll"], self.eac_refresh)
        elif state == "manual":  # enroll / secureboot: the firmware setup
            self.confirm(tr("Restart into firmware setup"),
                         tr("Save your work first. The computer restarts straight into the firmware setup."),
                         tr("Restart"), lambda: self.spawn(["pkexec", core.SB_TOOL, "-y", "firmware"]))

    def eac_apply(self, options):
        if options:
            err = core.write_local_options(options)
            if err:
                return self.message(tr("Could not update your configuration"), f"{core.CONFIG_FILE}: {err}")
        self.run_command(tr("Apply configuration"), core.REBUILD_ARGV, self.eac_refresh)

    def eac_restart(self):
        def go():
            if not os.access(core.EAC_REBOOT, os.X_OK):
                return self.message(tr("EAC restart not available"),
                                    tr("roudix-eac-reboot was not found. Run `sudo eac-reboot` in a terminal instead."))
            self.spawn([core.EAC_REBOOT])

        self.confirm(tr("Restart into EAC"),
                     tr("Save your work first. The computer restarts once into the “NixOS EAC” entry; "
                        "the next restart goes back to your normal system."), tr("Restart"), go)


if __name__ == "__main__":
    core.setup_logging()
    sys.exit(Welcome().app.run())
