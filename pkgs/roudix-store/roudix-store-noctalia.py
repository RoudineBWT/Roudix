#!/usr/bin/env python3
"""Prototype: roudix-store drawn with the Noctalia toolkit (nixpkgs only),
on top of the GTK store's NixBackend."""
import sys
import threading
from pathlib import Path

_here = Path(__file__).resolve().parent
for _p in (_here.parent / "share" / "roudix-store", _here, _here.parent / "roudix-ui"):
    sys.path.insert(0, str(_p))

import roudix_ui as ui  # noqa: E402
from roudix_store.nix_backend import NixBackend  # noqa: E402

app = ui.App("io.roudix.store", 760, 700, icon="io.roudix.store")
backend = NixBackend(lazy=True)
query, pending, busy, log = "", None, False, []


def search(text):
    global query, pending
    query, pending = text, None
    app.render()


def ask(change):
    global pending
    pending = change
    app.render()


def work():
    global busy
    try:
        ok, message = backend.apply_changes([pending[:3]], on_event)
        log.append(message)
        backend.reload_state()
    except Exception as error:   # shown in the window instead of a silent thread
        log.append(str(error))
    busy = False
    ask(None)


def on_event(event):
    if event.get("message"):
        log.append(event["message"])
        app.render()


def confirm():
    global busy
    if busy:
        return
    busy = True
    log.clear()
    app.render()
    threading.Thread(target=work, daemon=True).start()


def buttons(entry):
    sources = [(r, s) for r, s in backend.nix_installed_sources(entry) if r == "nixpkgs"]
    if not sources:
        change = ("install", entry.primary_pkg, "profile", f"Install {entry.name}?")
        return ui.button("Install", lambda: ask(change), variant="primary", enabled=not busy)
    remote, scope = sources[0]
    if backend.nix_state(entry, scope, remote) != "declared":
        return ui.label("From system config", "caption")
    change = ("remove", entry.primary_pkg, backend.nix_scope_key(scope, remote),
              f"Remove {entry.name}?" + ("" if scope == "profile" else " (rebuild)"))
    return ui.button("Remove", lambda: ask(change), enabled=not busy)


def view():
    nodes = [ui.entry(query, search, placeholder="Search nixpkgs (2 letters or more)", key="query")]
    if pending:
        nodes.append(ui.card(ui.row(
            ui.label(pending[3], "heading", grow=True),
            ui.button("Cancel", lambda: ask(None), enabled=not busy),
            ui.button("Working…" if busy else "Confirm", confirm, variant="primary",
                      enabled=not busy))))
    if log:
        nodes.append(ui.card(*[ui.label(line, "caption") for line in log[-6:]]))
    results = backend.search_packages(query, limit=25)
    if len(query.strip()) >= 2 and not results:
        nodes.append(ui.label("No result (the index may still be loading).", "caption"))
    for entry in results:
        nodes.append(ui.card(ui.row(
            ui.column(ui.label(entry.name, "heading"), ui.label(entry.summary[:90], "caption")),
            ui.label("", grow=True), buttons(entry))))
    return ui.page("Roudix Store", nodes)


if __name__ == "__main__":
    app.view = view
    backend.when_index_ready(app.render)
    threading.Thread(target=lambda: (backend.reload_state(), app.render()), daemon=True).start()
    app.run()
