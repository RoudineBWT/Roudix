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
from roudix_store.appstream_catalog import AppStreamCatalog  # noqa: E402
from roudix_store.nix_backend import NixBackend  # noqa: E402

app = ui.App("io.roudix.store", 960, 680, icon="io.roudix.store")
backend = NixBackend(lazy=True)
query, page, busy, log = "", "home", False, []
queue = {}   # package -> (action, package, scope, title)
catalog = {}   # package -> AppStream entry: real name, icon and translated summary


def load_catalog():
    try:
        for entry in AppStreamCatalog().load():
            if entry.primary_pkg:
                catalog.setdefault(entry.primary_pkg, entry)
    except Exception as error:   # without it: package names and generic icons
        log.append(str(error))
    app.render()
PAGES = {
    "home": ("Découvrir", "star", ["firefox", "steam", "obs-studio", "gimp", "blender", "heroic"]),
    "games": ("Jeux", "device-gamepad-2", ["steam", "heroic", "lutris", "prismlauncher", "bottles"]),
    "web": ("Internet", "world", ["firefox", "chromium", "thunderbird", "vesktop", "telegram-desktop"]),
    "media": ("Multimédia", "player-play", ["obs-studio", "vlc", "mpv", "kdePackages.kdenlive", "audacity"]),
    "office": ("Bureautique", "file-text", ["libreoffice-fresh", "onlyoffice-desktopeditors", "obsidian"]),
    "dev": ("Développement", "code", ["vscode", "zed-editor", "git", "neovim"]),
}


def search(text):
    global query
    query = text
    app.render()


def show(key):
    global page, query
    page, query = key, ""
    app.render()


def ask(change):
    if not busy:
        queue[change[1]] = change
        app.render()


def clear():
    queue.clear()
    app.render()


def work():
    global busy
    try:
        ok, message = backend.apply_changes([c[:3] for c in queue.values()], on_event)
        log.append(message)
        if ok:
            queue.clear()
        backend.reload_state()
    except Exception as error:   # shown in the window instead of a silent thread
        log.append(str(error))
    busy = False
    app.render()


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
    if entry.primary_pkg in queue:
        return ui.button("En attente ✕", lambda: (queue.pop(entry.primary_pkg, None), app.render()),
                         enabled=not busy)
    sources = [(r, s) for r, s in backend.nix_installed_sources(entry) if r == "nixpkgs"]
    if not sources:
        change = ("install", entry.primary_pkg, "profile", f"Installer {entry.name}")
        return ui.button("Installer", lambda: ask(change), variant="primary", enabled=not busy)
    remote, scope = sources[0]
    if backend.nix_state(entry, scope, remote) != "declared":
        return ui.label("Via la config système", "caption")
    change = ("remove", entry.primary_pkg, backend.nix_scope_key(scope, remote),
              f"Supprimer {entry.name}" + ("" if scope == "profile" else " (rebuild)"))
    return ui.button("Supprimer", lambda: ask(change), enabled=not busy)


def lookup(attrs):
    for attr in attrs:
        yield from (e for e in backend.search_packages(attr, limit=1) if e.primary_pkg == attr)


def view():
    sidebar = [ui.button(title, lambda k=k: show(k), glyph=icon, align="start",
                         variant="primary" if k == page else None)
               for k, (title, icon, _) in PAGES.items()]
    searching = len(query.strip()) >= 2
    entries = backend.search_packages(query, limit=25) if searching else list(lookup(PAGES[page][2]))
    nodes = [ui.entry(query, search, placeholder="Rechercher une application…", key="query"),
             ui.label(f"Résultats" if searching else PAGES[page][0], "heading")]
    if not entries:
        nodes.append(ui.label("Rien à afficher (l’index charge peut-être encore).", "caption"))
    for entry in entries:
        entry = catalog.get(entry.primary_pkg, entry)
        nodes.append(ui.card(ui.row(
            ui.image(entry.icon_path or entry.icon_name or "application-x-executable", 40),
            ui.column(ui.label(entry.name, "heading"), ui.label(entry.summary[:70], "caption")),
            ui.label("", grow=True), buttons(entry))))
    if log:
        nodes.append(ui.card(*[ui.label(line, "caption") for line in log[-6:]]))
    if queue:
        nodes.append(ui.card(ui.row(
            ui.column(ui.label(f"{len(queue)} changement(s) en attente", "heading"),
                      ui.label(", ".join(c[3] for c in queue.values()), "caption")),
            ui.label("", grow=True),
            ui.button("Annuler", clear, enabled=not busy),
            ui.button("En cours…" if busy else "Appliquer", confirm, variant="primary",
                      enabled=not busy))))
    return ui.page("Roudix Store", nodes, name=page, sidebar=sidebar)


if __name__ == "__main__":
    app.view = view
    backend.when_index_ready(app.render)
    threading.Thread(target=lambda: (backend.reload_state(), app.render()), daemon=True).start()
    threading.Thread(target=load_catalog, daemon=True).start()
    app.run()
