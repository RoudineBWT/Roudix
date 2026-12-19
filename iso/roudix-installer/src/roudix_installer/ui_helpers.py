import os

from gi.repository import Adw, Gtk

from roudix_installer.i18n import tr


_existing_flow = False


def set_flow(existing: bool) -> None:
    """NixOS already installed: the wizard has no Disk step."""
    global _existing_flow
    _existing_flow = existing


def _steps() -> list[tuple[str, str]]:
    steps = [("disk", tr("Disk")), ("options", tr("Options")),
             ("summary", tr("Summary")), ("progress", tr("Installation"))]
    return [s for s in steps if not (_existing_flow and s[0] == "disk")]


def stepper(current: str) -> Gtk.Widget:
    """Compact progress trail for the header bar: done steps get a check mark, the
    current one is highlighted and named."""
    steps = _steps()
    keys = [k for k, _ in steps]
    cur = keys.index(current)
    box = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER, css_classes=["stepper"])
    for i, (_key, label) in enumerate(steps):
        state = "done" if i < cur else "current" if i == cur else "todo"
        item = Gtk.Box(spacing=6, css_classes=["step", state])
        dot = Gtk.Label(label="\u2713" if state == "done" else str(i + 1),
                        halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER, css_classes=["step-dot"])
        item.append(dot)
        if state == "current":
            item.append(Gtk.Label(label=label, css_classes=["step-label"]))
        box.append(item)
        if i < len(steps) - 1:
            box.append(Gtk.Box(valign=Gtk.Align.CENTER,
                               css_classes=["step-line"] + (["done"] if i < cur else [])))
    return box


def dry_run_env() -> bool:
    """True when started as a test (ROUDIX_INSTALLER_DRY_RUN=1 or --dry-run): the \"Simulate\"
    button only makes sense there."""
    return bool(os.environ.get("ROUDIX_INSTALLER_DRY_RUN"))


def action_bar(*buttons: Gtk.Widget) -> Gtk.Widget:
    """Bottom bar pinned under the page (does not scroll): buttons on the right, primary last."""
    bar = Gtk.Box(spacing=12, css_classes=["action-bar"], margin_top=10, margin_bottom=18,
                  margin_start=24, margin_end=24)
    bar.append(Gtk.Box(hexpand=True))
    for b in buttons:
        b.set_valign(Gtk.Align.CENTER)
        bar.append(b)
    return bar


def page_with_header(title: str, content: Gtk.Widget, step: str | None = None,
                     bottom: Gtk.Widget | None = None) -> Adw.ToolbarView:
    """
    Wraps page content in its own Adw.ToolbarView + Adw.HeaderBar.
    Adw.NavigationView only draws its automatic back button when the
    *current* page owns a header bar — a single shared window-level
    header (what the first version of this app used) never gets one.
    `step` (disk / options / summary / progress) shows the progress trail
    instead of the plain title.
    """
    toolbar = Adw.ToolbarView()
    toolbar.set_top_bar_style(Adw.ToolbarStyle.FLAT)
    header = Adw.HeaderBar()
    header.set_title_widget(stepper(step) if step else Adw.WindowTitle(title=title))
    toolbar.add_top_bar(header)
    toolbar.set_content(content)
    if bottom is not None:
        toolbar.set_bottom_bar_style(Adw.ToolbarStyle.FLAT)
        toolbar.add_bottom_bar(bottom)
    return toolbar


def dialog_start_folder() -> str:
    """Where file dialogs open. As root (sudo) the default would be /root, while the user's
    files are on a mounted USB stick or in the home of the account that ran sudo."""
    user = os.environ.get("SUDO_USER") or ""
    if not user or user == "root":
        return os.path.expanduser("~")
    media = f"/run/media/{user}"
    try:
        if os.listdir(media):
            return media
    except OSError:
        pass
    return os.path.expanduser(f"~{user}")


class SectionRouter:
    """Sidebar + one scrolling page per section. Quacks like the vertical Gtk.Box the Options
    page used to append everything to: `append()` goes to the current section, switched with
    `section(key)`. `footer()` puts the main button under the pages, always visible."""

    def __init__(self, sections: list[tuple[str, str, str]]):
        self._pages: dict[str, Gtk.Box] = {}
        self._keys = [k for k, _l, _i in sections]
        self._current = self._keys[0]
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, hexpand=True, vexpand=True)
        side = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE,
                           css_classes=["navigation-sidebar", "section-nav"])
        for key, label, icon in sections:
            line = Gtk.Box(spacing=12, margin_top=8, margin_bottom=8, margin_start=6, margin_end=6)
            line.append(Gtk.Image.new_from_icon_name(icon))
            line.append(Gtk.Label(label=label, xalign=0))
            side.append(Gtk.ListBoxRow(child=line))
            page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16,
                           margin_top=8, margin_bottom=24, margin_start=24, margin_end=24)
            self._pages[key] = page
            self.stack.add_named(Gtk.ScrolledWindow(vexpand=True, child=page), key)
        self._side = side
        side.connect("row-selected", lambda _l, row: row and
                     self.stack.set_visible_child_name(self._keys[row.get_index()]))
        side.select_row(side.get_row_at_index(0))

        nav = Gtk.Box(css_classes=["section-nav-wrap"], margin_start=16, margin_bottom=16)
        nav.set_size_request(200, -1)
        nav.append(side)
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        right.append(self.stack)
        self.widget = Gtk.Box(vexpand=True)
        self.widget.append(nav)
        self.widget.append(right)

    def section(self, key: str) -> None:
        self._current = key

    def append(self, widget: Gtk.Widget) -> None:
        self._pages[self._current].append(widget)

    def show(self, key: str) -> None:
        self._side.select_row(self._side.get_row_at_index(self._keys.index(key)))
