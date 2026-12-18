#!/usr/bin/env python3
"""
Roudix Installer — GTK front-end (the entry point, with the TUI choice, is main.py).

A small GTK4 / libadwaita wizard that replaces Calamares for Roudix.
The install steps (runner.py), the option lists (choices.py) and the Nix config
generation are shared with the terminal wizard (tui.py); partitioning goes
through disko instead of KPMCore.

Flow:
    Welcome -> Disk -> Options -> Summary -> Progress      (live ISO)
    Welcome -> Options -> Summary -> Progress               (already on NixOS:
                                                              no disk page, see existing_nixos.py)
"""
import os
import sys

# Started with sudo on the live ISO: the desktop portal refuses (or cannot reach) a root
# process, so GTK's file dialogs never open. Make GTK draw them itself. Must be set
# before GTK is loaded.
if os.geteuid() == 0:
    os.environ["GDK_DEBUG"] = ",".join(filter(None, [os.environ.get("GDK_DEBUG"), "no-portals"]))

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, Gtk  # noqa: E402

from roudix_installer import existing_nixos
from roudix_installer.pages.disk import DiskPage
from roudix_installer.pages.options import OptionsPage
from roudix_installer.pages.progress import ProgressPage
from roudix_installer.pages.summary import SummaryPage
from roudix_installer.pages.welcome import WelcomePage
from roudix_installer.state import InstallState
from roudix_installer.ui_helpers import set_flow


class RoudixInstallerWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Roudix Installer")
        self.set_default_size(960, 680)

        self.state = InstallState()
        self.state.mode = existing_nixos.detect_mode()
        if self.state.mode == existing_nixos.MODE_EXISTING:
            # The wizard converts the account that is running it: the user
            # must already exist, and keeps its own password.
            self.state.username = existing_nixos.current_user()

        set_flow(self.state.mode == existing_nixos.MODE_EXISTING)

        # NavigationView *is* the window content — each page brings its own
        # Adw.ToolbarView/HeaderBar (see ui_helpers.page_with_header), which
        # is what makes the automatic back button appear per page.
        self.stack = Adw.NavigationView()
        self.set_content(self.stack)

        self.pages = {}
        self._built_for = {}  # page name -> hostname it was built for
        self.page_factories = {
            "disk": lambda: DiskPage(self.state, on_next=lambda: self.goto("options")),
            "options": lambda: OptionsPage(self.state, on_next=lambda: self.goto("summary")),
            "summary": lambda: SummaryPage(self.state, on_next=lambda: self.goto("progress")),
            "progress": lambda: ProgressPage(self.state),
        }

        # Already-installed NixOS: nothing to partition, go straight to Options.
        first = "options" if self.state.mode == existing_nixos.MODE_EXISTING else "disk"
        welcome = WelcomePage(self.state, on_next=lambda: self.goto(first))
        self.stack.push(welcome)

    def goto(self, name: str):
        # Built on first visit (after language has been chosen on Welcome),
        # then reused — Adw.NavigationView keeps popped pages alive anyway.
        # Options and Summary depend on the profile picked on Welcome: if the
        # user went back and chose another one, build them again.
        if name in ("options", "summary") and self._built_for.get(name) != self.state.hostname:
            self.pages.pop(name, None)
        # Progress is rebuilt on every visit: "Simulate" runs it once, then
        # comes back to Summary, and the real run must start from a clean log.
        if name == "progress":
            self.pages.pop(name, None)
        if name not in self.pages:
            self.pages[name] = self.page_factories[name]()
            self._built_for[name] = self.state.hostname
        self.stack.push(self.pages[name])


class RoudixInstallerApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id="dev.roudix.Installer",
                          flags=Gio.ApplicationFlags.FLAGS_NONE)

    def do_activate(self):
        win = self.props.active_window
        if not win:
            win = RoudixInstallerWindow(self)
        win.present()


def main(argv=None):
    import importlib.resources

    from gi.repository import Gdk

    if existing_nixos.detect_mode() == existing_nixos.MODE_EXISTING:
        # hosts/<n>/local.nix.example must be readable before the first page
        # (profile list, per-profile questions); on the ISO it is embedded.
        existing_nixos.prepare_catalog(log=lambda m: print(m, file=sys.stderr))

    app = RoudixInstallerApp()

    def on_startup(*_):
        # Roudix branding is a dark theme (Catppuccin Mocha) — force dark
        # so libadwaita's own widgets (popovers, switches...) match instead
        # of following the live ISO's system light/dark setting.
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)

        provider = Gtk.CssProvider()
        css_path = importlib.resources.files("roudix_installer") / "style.css"
        provider.load_from_path(str(css_path))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(),
            provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
        )

    app.connect("startup", on_startup)
    return app.run(argv if argv is not None else sys.argv)


if __name__ == "__main__":
    sys.exit(main())
