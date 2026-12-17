import os

from gi.repository import Adw, Gtk


def page_with_header(title: str, content: Gtk.Widget) -> Adw.ToolbarView:
    """
    Wraps page content in its own Adw.ToolbarView + Adw.HeaderBar.
    Adw.NavigationView only draws its automatic back button when the
    *current* page owns a header bar — a single shared window-level
    header (what the first version of this app used) never gets one.
    """
    toolbar = Adw.ToolbarView()
    header = Adw.HeaderBar()
    header.set_title_widget(Adw.WindowTitle(title=title))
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
