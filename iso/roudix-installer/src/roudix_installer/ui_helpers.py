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


def page_with_header(title: str, content: Gtk.Widget, step: str | None = None) -> Adw.ToolbarView:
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
