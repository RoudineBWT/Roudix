#!/usr/bin/env python3
"""Prototype: roudix-store drawn with the Noctalia toolkit (nixpkgs only),
on top of the GTK store's NixBackend."""
import subprocess
import sys
import threading
from pathlib import Path

_here = Path(__file__).resolve().parent
for _p in (_here.parent / "share" / "roudix-store", _here, _here.parent / "roudix-ui"):
    sys.path.insert(0, str(_p))

import roudix_ui as ui  # noqa: E402
from roudix_store import featured  # noqa: E402
from roudix_store.appstream_catalog import AppStreamCatalog  # noqa: E402
from roudix_store.nix_backend import NixBackend  # noqa: E402

app = ui.App("io.roudix.store", 960, 680, icon="io.roudix.store")
backend = NixBackend(lazy=True)
query, page, busy, log = "", "home", False, []
queue = {}      # package -> (action, package, scope, title)
apps = []       # every AppStream app: nixpkgs and Flathub
installed = []  # the installed ones, computed in the background
selected, offset, target = None, 0, 0
PER_PAGE = 20
PAGES = {   # key -> (title, glyph, AppStream category); same order as the GTK sidebar
    "home": ("Accueil", "home", None),
    "all": ("Toutes les apps", "apps", None),
    "installed": ("Installées", "check", None),
    "queue": ("File d’attente", "list", None),
    "office": ("Bureautique", "file-text", "Office"),
    "graphics": ("Graphisme", "photo", "Graphics"),
    "media": ("Audio et vidéo", "player-play", "AudioVideo"),
    "education": ("Éducation", "school", "Education"),
    "web": ("Internet", "world", "Network"),
    "games": ("Jeux", "device-gamepad-2", "Game"),
    "dev": ("Développement", "code", "Development"),
    "utility": ("Outils", "tool", "Utility"),
    "system": ("Système", "settings", "System"),
}


def refresh_installed():
    installed[:] = [a for a in apps if sources(a)]
    app.render()


def load_catalog():
    try:
        backend.reload_state()
        apps[:] = sorted(AppStreamCatalog().load(), key=lambda a: a.name.lower())
        refresh_installed()
    except Exception as error:
        log.append(str(error))
        app.render()


def sources(entry):
    """[(remote, "user" | "system" | "profile")] where the app is installed."""
    if entry.source == "flatpak":
        return backend.flatpak_installed_sources(entry)
    return [(r, s) for r, s in backend.nix_installed_sources(entry) if r == "nixpkgs"]


def search(text):
    global query, offset, selected
    query, offset, selected = text, 0, None
    app.render()


def show(key):
    global page, query, offset, selected
    page, query, offset, selected = key, "", 0, None
    app.render()


def open_app(entry):
    global selected, target
    selected, target = entry, 0
    app.render()


def turn(step):
    global offset
    offset += step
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
        refresh_installed()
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
    pkg = entry.primary_pkg
    if pkg in queue:
        return ui.button("En attente ✕", lambda: (queue.pop(pkg, None), app.render()), enabled=not busy)
    found = sources(entry)
    flatpak = entry.source == "flatpak"
    if not found:
        return ui.button("Installer", lambda: open_app(entry), variant="primary")
    remote, scope = found[0]
    state = (backend.flatpak_state if flatpak else lambda e, r, s: backend.nix_state(e, s, r))(entry, remote, scope)
    if state != "declared":
        return ui.label("Via la config système", "caption")
    key = (backend.flatpak_scope_key(remote, scope == "system") if flatpak
           else backend.nix_scope_key(scope, remote))
    return ui.button("Supprimer", lambda: ask(("remove", pkg, key, f"Supprimer {entry.name}")),
                     enabled=not busy)


def source_name(entry):
    return "Flathub" if entry.source == "flatpak" else "nixpkgs"


def card(entry):
    return ui.card(ui.row(
        ui.image(entry.icon_path or entry.icon_name or "application-x-executable", 40),
        ui.column(ui.button(entry.name, lambda: open_app(entry), align="start"),
                  ui.label(f"{source_name(entry)} · {entry.summary[:70]}", "caption")),
        ui.label("", grow=True), buttons(entry)))


def grid(items, make, cols=3):
    """Rows of equal columns, like the tiles of the GTK home page."""
    for i in range(0, len(items), cols):
        chunk = items[i:i + cols]
        yield ui.row(*[make(x) for x in chunk], *[ui.label("", grow=True)] * (cols - len(chunk)))


def tile(entry):
    return ui.card(
        ui.row(ui.image(entry.icon_path or entry.icon_name or "application-x-executable", 40),
               ui.column(ui.button(entry.name[:24], lambda: open_app(entry), align="start"),
                         ui.label(entry.summary[:34], "caption")),
               ui.label("", grow=True)),
        ui.row(ui.label(source_name(entry), "caption", grow=True), buttons(entry)))


def home():
    nix = {a.primary_pkg: a for a in apps if a.source == "nix"}
    picks = [nix[k] for k in featured.select("nix", nix.__contains__)]
    count = len(nix)
    yield ui.card(ui.label("Bienvenue dans Roudix Store", "heading"),
                  ui.label("Choisis une app en vedette, une catégorie, ou utilise la recherche.", "caption"),
                  ui.label(f"{count} apps Nix · {len(apps) - count} apps Flatpak" if apps
                           else "Chargement du catalogue…", "caption"))
    yield ui.label("En vedette", "heading")
    yield from grid(picks, tile)
    yield ui.label("Catégories", "heading")
    yield from grid([(k, v) for k, v in PAGES.items() if v[2]],
                    lambda item: ui.button(item[1][0], lambda: show(item[0]), glyph=item[1][1]))


def details():
    entry = selected
    nodes = [ui.card(ui.row(
        ui.image(entry.icon_path or entry.icon_name or "application-x-executable", 72),
        ui.column(ui.label(entry.name, "heading"), ui.label(entry.summary, "caption"),
                  ui.label(f"{source_name(entry)} · {entry.primary_pkg}", "caption"))))]
    if not sources(entry) and entry.primary_pkg not in queue:
        if entry.source == "flatpak":
            remote = entry.repo_ids[0]
            choices = [("Utilisateur", backend.flatpak_scope_key(remote, False)),
                       ("Système", backend.flatpak_scope_key(remote, True))]
        else:
            choices = [("Rapide", "profile"), ("Utilisateur", "home"), ("Système", "system")]
        index = min(target, len(choices) - 1)

        def pick(i):
            global target
            target = i
            app.render()

        change = ("install", entry.primary_pkg, choices[index][1], f"Installer {entry.name}")
        nodes.append(ui.row(ui.segmented([c[0] for c in choices], index, pick),
                            ui.button("Installer", lambda: ask(change), variant="primary")))
    else:
        nodes.append(buttons(entry))
    text = entry.description or ""
    nodes += [ui.card(*[ui.label(p, "body") for p in text.split("\n") if p.strip()])] if text else []
    if entry.homepage_url:
        nodes.append(ui.button("Site web", lambda: subprocess.Popen(["xdg-open", entry.homepage_url]),
                               glyph="external-link"))
    return nodes


def listing():
    needle = query.strip().lower()
    if len(needle) >= 2:
        found = [a for a in apps if needle in a.name.lower() or needle in a.summary.lower()]
        found.sort(key=lambda a: not a.name.lower().startswith(needle))
        known = {a.primary_pkg for a in found}
        found += [e for e in backend.search_packages(query, limit=25) if e.primary_pkg not in known]
    elif page == "queue":
        found = [a for a in apps if a.primary_pkg in queue]
    elif page == "installed":
        found = installed
    else:
        category = PAGES[page][2]
        found = [a for a in apps if not category or category in a.categories]
    nodes = [card(e) for e in found[offset:offset + PER_PAGE]]
    if not apps:
        nodes.insert(0, ui.label("Chargement du catalogue…", "caption"))
    nodes.append(ui.row(
        ui.button("Précédent", lambda: turn(-PER_PAGE), enabled=offset > 0),
        ui.label(f"{len(found)} application(s)", "caption", grow=True),
        ui.button("Suivant", lambda: turn(PER_PAGE), enabled=offset + PER_PAGE < len(found))))
    return nodes


def view():
    sidebar = [ui.button(title, lambda k=k: show(k), glyph=icon, align="start",
                         variant="primary" if k == page else None)
               for k, (title, icon, _) in PAGES.items()]
    nodes = [ui.entry(query, search, placeholder="Rechercher une application…", key="query")]
    # The pending bar stays at the top, so it is visible without scrolling.
    if queue:
        nodes.append(ui.card(ui.row(
            ui.column(ui.label(f"{len(queue)} changement(s) en attente", "heading"),
                      ui.label(", ".join(c[3] for c in queue.values()), "caption")),
            ui.label("", grow=True),
            ui.button("Annuler", clear, enabled=not busy),
            ui.button("En cours…" if busy else "Appliquer", confirm, variant="primary",
                      enabled=not busy))))
    if log:
        nodes.append(ui.card(*[ui.label(line, "caption") for line in log[-6:]]))
    if selected:
        return ui.page(selected.name, nodes + details(), name="details",
                       back=lambda: open_app(None), sidebar=sidebar)
    if page == "home" and len(query.strip()) < 2:
        return ui.page("Roudix Store", nodes + list(home()), name="home", sidebar=sidebar)
    nodes.append(ui.label(PAGES[page][0], "heading"))
    return ui.page("Roudix Store", nodes + listing(), name=f"{page}-{offset}", sidebar=sidebar)


if __name__ == "__main__":
    app.view = view
    backend.when_index_ready(app.render)
    threading.Thread(target=load_catalog, daemon=True).start()
    app.run()
