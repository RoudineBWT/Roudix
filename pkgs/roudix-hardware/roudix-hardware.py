#!/usr/bin/env python3
# roudix-hardware: kernel, SCX scheduler and hardware sync in one window.
import gettext, importlib.util, shutil, sys
from pathlib import Path
import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, Gtk

HERE = Path(__file__).resolve().parent
tr = gettext.translation("roudix-hardware", HERE.parent / "share" / "locale", fallback=True).gettext

def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.setup_logging() if hasattr(mod, "setup_logging") else None
    return mod

kernel, scheduler, hwsync = map(load, ("_kernel", "_scheduler", "_hwsync"))

class App(Adw.Application):
    def __init__(self):
        super().__init__(application_id="io.roudix.hardware",
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.win = None

    def do_startup(self):
        Adw.Application.do_startup(self)
        for mod in (kernel, scheduler, hwsync):
            if hasattr(mod, "APP_CSS"):
                css = Gtk.CssProvider()
                css.load_from_string(mod.APP_CSS)
                Gtk.StyleContext.add_provider_for_display(
                    Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        for name, cb in (("about", lambda *a: kernel.App._on_about(self)),
                         ("quit", lambda *a: self.quit())):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", cb)
            self.add_action(action)
        self.set_accels_for_action("app.quit", ["<primary>q"])

    def build(self):
        self.win = Adw.ApplicationWindow(application=self, title="Roudix Hardware",
                                         default_width=820, default_height=780)
        self.stack = Gtk.Stack(hexpand=True, transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.nav = Gtk.ListBox(css_classes=["navigation-sidebar"])
        self.names = []
        pages = [("kernel", tr("Kernel"), tr("CachyOS variant"), "system-run-symbolic",
                  lambda: kernel.KernelPage(self.win))]
        if shutil.which("scx-switch"):
            pages.append(("scheduler", tr("Scheduler"), tr("SCX, applied live"),
                          "power-profile-performance-symbolic", scheduler.SchedulerPage))
        pages.append(("hardware", tr("Hardware"), tr("After a CPU or GPU change"),
                      "computer-symbolic", hwsync.HwSyncPage))
        for name, title, subtitle, icon, make in pages:
            self.stack.add_named(make(), name)
            row = Adw.ActionRow(title=title, subtitle=subtitle)
            row.add_prefix(Gtk.Image(icon_name=icon))
            self.nav.append(row)
            self.names.append(name)

        side = Adw.ToolbarView(content=self.nav)
        side.add_top_bar(Adw.HeaderBar())
        self.split = Adw.NavigationSplitView(min_sidebar_width=230, max_sidebar_width=270)
        self.split.set_sidebar(Adw.NavigationPage(title="Roudix Hardware", child=side))
        self.split.set_content(Adw.NavigationPage(title=tr("Settings"), child=self.stack))

        def selected(_list, row):
            if row:
                self.stack.set_visible_child_name(self.names[row.get_index()])
        self.nav.connect("row-selected", selected)
        self.nav.connect("row-activated", lambda *_: self.split.set_show_content(True))
        self.nav.select_row(self.nav.get_row_at_index(0))
        self.win.set_content(self.split)
        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 640sp"))
        narrow.add_setter(self.split, "collapsed", True)
        self.win.add_breakpoint(narrow)
        self.win.set_size_request(360, 500)

    def do_command_line(self, cmd):
        args = cmd.get_arguments()[1:]
        if not self.win:
            self.build()
        if len(args) == 2 and args[0] == "--page" and args[1] in self.names:
            self.nav.select_row(self.nav.get_row_at_index(self.names.index(args[1])))
            self.split.set_show_content(True)
        self.win.present()
        return 0

if __name__ == "__main__":
    App().run(sys.argv)
