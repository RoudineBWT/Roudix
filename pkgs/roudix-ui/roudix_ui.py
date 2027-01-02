"""Small declarative UI for Roudix apps, drawn by the Noctalia team's toolkit.

An app builds its window as a list of widgets and re-renders when its state
changes. roudix-ui-host (host/main.cpp) does the drawing.

    import roudix_ui as ui
    app = ui.App("io.roudix.demo")
    app.view = lambda: ui.page("Demo", [ui.button("Quit", app.quit)])
    app.run()
"""
import json
import os
import re
import secrets
import subprocess
import threading

HOST = os.environ.get("ROUDIX_UI_HOST", "roudix-ui-host")


def _node(kind, handler=None, **props):
    node = {"type": kind, **{k: v for k, v in props.items() if v is not None}}
    if handler:
        node["_handler"] = handler
    return node


def page(title, nodes, *, name=None, actions=(), back=None, follow=False, sidebar=()):
    """One screen. `back` is a callback: it adds a back button to the header.
    `sidebar` widgets go in a column on the left, which scrolls on its own."""
    return {"title": title, "page": name or title, "nodes": list(nodes), "actions": list(actions),
            "follow": follow, "sidebar": list(sidebar), "_back": back}


def row(*nodes, wrap=False): return _node("row", nodes=list(nodes), wrap=wrap)
def column(*nodes, width=0): return _node("column", nodes=list(nodes), width=width)
def card(*nodes, width=0): return _node("card", nodes=list(nodes), width=width)
def label(text, style="body", grow=False): return _node("label", text=text, style=style, grow=grow)
def image(source, size=32, height=None):
    """An icon name (e.g. "io.roudix.store") or a file path, drawn in a size x size square,
    or fitted in size x height."""
    return _node("image", source=source, size=size, height=height)
def glyph(name, size=20):
    """A Tabler icon in the theme's color."""
    return _node("glyph", name=name, size=size)
def centered(node):
    return row(label("", grow=True), node, label("", grow=True))
def button(text, on_click, variant=None, enabled=True, glyph=None, align=None):
    """`glyph` is a Tabler icon name, drawn next to the text. `align="start"` for menu entries."""
    return _node("button", on_click, text=text, variant=variant, enabled=enabled, glyph=glyph, align=align)
def toggle(value, on_change, enabled=True):
    return _node("toggle", on_change, value=bool(value), enabled=enabled)
def entry(value, on_change, *, placeholder=None, password=False, enabled=True, grow=True, key=None):
    """Text field. `key` keeps the focus on it across renders."""
    return _node("input", on_change, value=value, placeholder=placeholder, password=password,
                 enabled=enabled, grow=grow, key=key)
def segmented(options, value, on_change, enabled=True):
    return _node("segmented", on_change, options=list(options), value=value, enabled=enabled)


def icon_theme_name():
    """The icon theme of the session, or "" (the host then only has hicolor and Adwaita)."""
    try:   # dconf wins, as in GTK apps; empty when never set there
        value = subprocess.run(["dconf", "read", "/org/gnome/desktop/interface/icon-theme"],
                               capture_output=True, text=True, timeout=2).stdout.strip().strip("'")
        if value:
            return value
    except (OSError, subprocess.SubprocessError):
        pass
    config = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    for version in ("gtk-4.0", "gtk-3.0"):
        try:
            with open(os.path.join(config, version, "settings.ini"), encoding="utf-8") as f:
                found = re.search(r"(?m)^[ \t]*gtk-icon-theme-name[ \t]*=[ \t]*(.+?)[ \t]*$", f.read())
        except (OSError, UnicodeDecodeError):
            continue
        if found:
            return found.group(1).strip("\"'")
    return ""


def terminal_line(raw):
    """A line of command output as a terminal would show it (colors, \\r, backspaces)."""
    out, pos = [], 0
    for char in re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw.rstrip("\r\n").split("\r")[-1]):
        if char == "\b":
            pos = max(pos - 1, 0)
        else:
            out[pos:pos + 1] = char
            pos += 1
    return "".join(out).rstrip()


class App:
    def __init__(self, app_id, width=720, height=640, icon=None):
        self.app_id, self.width, self.height = app_id, width, height
        self.icon = icon                # shown in the header
        self.view = None
        self.icon_theme = icon_theme_name()   # read once, at start
        self._handlers = {}
        self._generation = 0
        self._proc = None
        self._lock = threading.RLock()

    def _compile(self, spec):
        """Swap callbacks for ids. Returns the JSON-ready spec and the id -> callback map."""
        handlers = {}
        # A click still in flight from a previous render must not hit another widget.
        self._generation += 1

        def walk(node):
            out = {k: v for k, v in node.items() if not k.startswith("_") and k not in ("nodes", "key")}
            handler = node.get("_handler")
            if handler:
                out["id"] = node.get("key") or f"{self._generation}.{len(handlers)}"
                handlers[out["id"]] = handler
            if "nodes" in node:
                out["nodes"] = [walk(child) for child in node["nodes"]]
            return out

        result = {k: v for k, v in spec.items() if k not in ("nodes", "actions", "sidebar", "_back")}
        result.update(type="render", icon=self.icon or "", iconTheme=self.icon_theme, width=self.width, height=self.height,
                      actions=[walk(n) for n in spec["actions"]], nodes=[walk(n) for n in spec["nodes"]],
                      sidebar=[walk(n) for n in spec.get("sidebar", ())])
        if spec["_back"]:
            handlers["back"] = spec["_back"]
            result["back"] = "back"
        return result, handlers

    def _send(self, message):
        try:
            self._proc.stdin.write(json.dumps(message) + "\n")
            self._proc.stdin.flush()
        except (BrokenPipeError, ValueError):
            pass  # window already closed

    def render(self):
        """Redraw from self.view(). Safe to call from a worker thread."""
        with self._lock:
            if self._proc:
                spec, self._handlers = self._compile(self.view())
                self._send(spec)

    def quit(self):
        with self._lock:
            self._send({"type": "quit"})

    def dispatch(self, event):
        with self._lock:
            handler = self._handlers.get(event.get("id"))
        if not handler or event.get("type") == "submit":
            return
        if "value" in event:
            handler(event["value"])
        else:
            handler()

    def run(self):
        """Blocks until the window is closed. Returns the host's exit status."""
        with subprocess.Popen([HOST, self.app_id], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True, encoding="utf-8") as proc:
            self._proc = proc
            self.render()
            for line in proc.stdout:
                event = json.loads(line)
                if event.get("type") == "closed":
                    break
                self.dispatch(event)
            self._proc = None
        return proc.returncode


def choose_file(title, *, folder=False, save_name=None, patterns=(), filter_name="", start=None):
    """The desktop's own file chooser (XDG portal): the one of your file manager.

    Blocks until it is closed, so call it from a thread. Returns the path, or None when cancelled.
    Raises when there is no usable portal (fall back to Picker)."""
    from gi.repository import Gio, GLib

    context = GLib.MainContext.new()
    context.push_thread_default()
    subscription = bus = None
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        token = "roudix" + secrets.token_hex(8)
        sender = bus.get_unique_name()[1:].replace(".", "_")
        loop, answer = GLib.MainLoop.new(context, False), []

        def response(*args):
            answer.append(args[5].unpack())
            loop.quit()

        # Subscribed before the call, so that a quick answer is not missed.
        subscription = bus.signal_subscribe(
            "org.freedesktop.portal.Desktop", "org.freedesktop.portal.Request", "Response",
            f"/org/freedesktop/portal/desktop/request/{sender}/{token}", None, Gio.DBusSignalFlags.NONE, response)
        options = {"handle_token": GLib.Variant("s", token),
                   "current_folder": GLib.Variant("ay", os.fsencode(start or os.path.expanduser("~")) + b"\0")}
        if folder:
            options["directory"] = GLib.Variant("b", True)
        if save_name:
            options["current_name"] = GLib.Variant("s", save_name)
        if patterns:
            options["filters"] = GLib.Variant("a(sa(us))", [(filter_name, [(0, p) for p in patterns])])
        bus.call_sync("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop",
                      "org.freedesktop.portal.FileChooser", "SaveFile" if save_name else "OpenFile",
                      GLib.Variant("(ssa{sv})", ("", title, options)), GLib.VariantType("(o)"),
                      Gio.DBusCallFlags.NONE, -1, None)
        loop.run()
    finally:
        if subscription is not None:
            bus.signal_unsubscribe(subscription)
        context.pop_thread_default()
    code, results = answer[0]
    if code == 1:
        return None
    if code != 0 or not results.get("uris"):
        raise RuntimeError("the file chooser failed")
    return Gio.File.new_for_uri(results["uris"][0]).get_path()


class Picker:
    """File or folder chooser built from the widgets above, for when choose_file() cannot be used.

    `on_pick` receives a path. With `accept` (a filter on file names), a click on a file picks it;
    without, the button `choose` picks the current folder. `filename` adds a name field: the
    result is then <folder>/<name>."""

    def __init__(self, app, on_pick, *, choose=None, accept=None, filename=None, start=None):
        self.app, self.on_pick, self.choose, self.accept = app, on_pick, choose, accept
        self.filename = filename
        self.path = os.path.abspath(start or os.path.expanduser("~"))

    def open(self, path):
        self.path = path
        self.app.render()

    def nodes(self):
        places = [os.path.expanduser("~"), os.path.join("/run/media", os.environ.get("USER", "")), "/mnt"]
        out = [row(*[button(p, lambda p=p: self.open(p)) for p in places if os.path.isdir(p)]),
               row(button("↑", lambda: self.open(os.path.dirname(self.path))), label(self.path, "heading"))]
        if self.filename is not None:
            out.append(row(entry(self.filename, lambda v: setattr(self, "filename", v), key="picker-name")))
        if self.choose:
            def chosen():
                name = (self.filename or "").strip()
                if self.filename is None or name:
                    self.on_pick(os.path.join(self.path, name) if name else self.path)
            out.append(button(self.choose, chosen, "primary"))
        try:
            with os.scandir(self.path) as found:
                items = sorted((not e.is_dir(), e.name.lower(), e.name, e.path) for e in found
                               if not e.name.startswith(".") and (e.is_dir() or (self.accept and self.accept(e.name))))
        except OSError as exc:
            return out + [label(str(exc), "error")]
        for is_file, _, name, path in items[:200]:
            action = (lambda p=path: self.on_pick(p)) if is_file else (lambda p=path: self.open(p))
            out.append(button(name if is_file else name + "/", action))
        if len(items) > 200:
            out.append(label("…", "caption"))
        return out
