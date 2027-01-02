#!/usr/bin/env python3
"""roudix-config drawn with the Noctalia toolkit: window rules of the active
compositor. The other pages open in the GTK app ($ROUDIX_CONFIG_GTK)."""
import os
import subprocess
import sys
from pathlib import Path

_here = Path(__file__).resolve().parent
for _p in (_here.parent / "lib" / "roudix-config", _here, _here.parent / "roudix-ui"):
    sys.path.insert(0, str(_p))

import roudix_config_core as core  # noqa: E402
import roudix_ui as ui  # noqa: E402
from roudix_config_core import tr  # noqa: E402
from roudix_config_backends import GROUPS  # noqa: E402

app = ui.App("io.roudix.config", 960, 700, icon="io.roudix.config")
state = {"app_id": "", "placement": "floating", "status": "",
         "tab": 0, "group": 0}
drafts = {}


def put(key, value):
    state[key] = value
    app.render()


def save(rules, done):
    try:
        core.save_rules(rules)
        put("status", done)
    except (OSError, ValueError) as error:
        put("status", str(error))


def delete(index):
    rules = core.load_rules()
    del rules[index]
    save(rules, tr("Saved. Rebuild to apply."))


def attempt(action, *args):
    try:
        action(*args)
        put("status", tr("Saved. Rebuild to apply."))
    except (OSError, ValueError) as error:
        put("status", str(error))


def widget(s, value):
    apply = lambda v: attempt(core.set_setting_override, s.id, v)
    if s.kind == "bool":
        return ui.toggle(value, apply)
    if s.kind == "choice":
        choices = list(s.choices)
        index = choices.index(value) if value in choices else -1
        if len(choices) <= 4:
            return ui.segmented([str(c) for c in choices], max(index, 0), lambda i: apply(choices[i]))
        # No dropdown in the toolkit: each click picks the next value.
        return ui.button(str(value), lambda: apply(choices[(index + 1) % len(choices)]))
    # Typed values are only saved by the button, never half-typed.
    shown = drafts.get(s.id, "" if value is None else str(value))
    return ui.row(ui.entry(shown, lambda v: drafts.__setitem__(s.id, v), key=s.id),
                  ui.button("OK", lambda: apply(drafts.pop(s.id, shown))))


def settings_nodes(group):
    catalog = core.settings_catalog()
    values = core.effective_settings(core.backend().load_live(),
                                     core.load_data().get("overrides", {}))
    for s in catalog:
        if s.group == group:
            yield ui.card(
                ui.row(ui.label(s.title, grow=True), widget(s, values[s.id]),
                       ui.button("", lambda i=s.id: (drafts.pop(i, None), attempt(core.reset_setting, i)),
                                 glyph="restore")),
                ui.label(s.desc, "caption"))


def rebuild():
    try:
        core.spawn_rebuild()
    except (OSError, ValueError) as error:
        put("status", str(error))


def full_app():
    gtk = os.environ.get("ROUDIX_CONFIG_GTK") or str(_here / "roudix-config-gui.py")
    subprocess.Popen([gtk])


def cycle(value, choices, on_pick):
    """Stand-in for a dropdown: each click picks the next value."""
    i = choices.index(value) if value in choices else -1
    return ui.button("—" if value in (None, "") else str(value),
                     lambda: on_pick(choices[(i + 1) % len(choices)]), enabled=bool(choices))


def field(name, text):
    return ui.entry(state.get(name, ""), lambda v: state.__setitem__(name, v),
                    placeholder=text, key=name)


def add():
    ws = state.get("workspace", "").strip()
    try:
        opacity = state.get("opacity", "").strip()
        rule = core.build_rule(
            state.get("app_id", "").strip(), state.get("title", "").strip(),
            state.get("output") or None, (int(ws) if ws.isdigit() else ws) or None,
            state["placement"] or None, {"on": True, "off": False}.get(state.get("blur")),
            float(opacity) if opacity else None, True if state.get("hidden") else None)
    except ValueError as error:
        return put("status", str(error))
    for name in ("app_id", "title", "workspace", "opacity"):
        state.pop(name, None)
    attempt(core.save_rules, core.load_rules() + [rule])


def rules_nodes():
    places = ["", *core.PLACEMENTS]
    names = ["—", *map(core.placement_label, core.PLACEMENTS)]
    form = [
        ui.row(field("app_id", "app_id (regex)"), field("title", "title (regex)")),
        ui.segmented(names, places.index(state["placement"]), lambda i: put("placement", places[i])),
        ui.row(ui.label(tr("Screen")), cycle(state.get("output", ""), ["", *core.list_outputs()],
                                             lambda v: put("output", v)),
               field("workspace", "workspace"), field("opacity", "opacity 0-1")),
        ui.row(ui.label("Blur"), cycle(state.get("blur", ""), ["", "on", "off"],
                                       lambda v: put("blur", v))),
    ]
    if core.desktop_type() == "umbriel":
        form.append(ui.row(ui.label(tr("Hidden from captures"), grow=True),
                           ui.toggle(state.get("hidden"), lambda v: put("hidden", v))))
    form.append(ui.button(tr("Add"), add, variant="primary"))
    yield ui.card(*form)
    for w in sorted({w["app_id"] for w in core.list_windows()}):
        yield ui.button(w, lambda w=w: put("app_id", core.exact_pattern(w)), align="start")
    for i, rule in enumerate(core.load_rules()):
        match = " ".join(str(v) for v in rule.get("match", {}).values())
        yield ui.card(ui.row(
            ui.label(f"{match}  ·  {core.rule_summary(rule)}", grow=True),
            ui.button("", lambda i=i: delete(i), glyph="trash")))


def binds_nodes():
    table = core.effective_binds(core.backend().load_live(), core.get_overrides())

    def save():
        attempt(core.edit_bind, state.get("key", ""), state.get("action", ""), state.get("old"))
        state.pop("old", None)

    def edit(key):
        state.update(key=key, action=core.bind_action(table[key]), old=key)
        app.render()

    yield ui.card(field("key", "Mod+Shift+X"), field("action", "action"),
                  ui.button("OK", save, variant="primary"))
    yield field_search()
    query = state.get("query", "").lower()
    for key in table:
        action = core.bind_action(table[key])
        if query in f"{key} {action}".lower():
            yield ui.row(ui.label(key, "heading"), ui.label(action, grow=True),
                         ui.button("", lambda k=key: edit(k), glyph="pencil"),
                         ui.button("", lambda k=key: attempt(core.reset_bind, k), glyph="restore"),
                         ui.button("", lambda k=key: attempt(core.delete_bind, k), glyph="trash"))


def field_search():
    return ui.entry(state.get("query", ""), lambda v: put("query", v),
                    placeholder=tr("Search"), key="query")


def screens_nodes():
    live = core.backend().load_live()
    outputs = core.effective_outputs(live, core.get_overrides())
    detected = core.list_outputs_full()
    for name in core.screen_names(outputs, detected):
        current = dict(outputs.get(name, {}))

        def change(key, value, name=name, current=current):
            attempt(core.save_output_override, name, {**current, key: value})

        yield ui.card(
            ui.label(name, "heading"),
            ui.row(ui.label("Mode", grow=True), cycle(
                current.get("mode"), detected.get(name, {}).get("modes", []),
                lambda v, c=change: c("mode", v))),
            ui.row(ui.label(tr("Scale"), grow=True), cycle(
                current.get("scale", 1), [1, 1.25, 1.5, 1.75, 2], lambda v, c=change: c("scale", v))),
            ui.row(ui.label("Rotation", grow=True), cycle(
                current.get("transform", "normal"), core.TRANSFORMS,
                lambda v, c=change: c("transform", v))),
            ui.button(tr("Reset"), lambda n=name: attempt(core.reset_override, "output", n),
                      glyph="restore"))


def file_nodes():
    path = str(core.custom_path())
    yield ui.label(path, "caption")
    yield ui.button(tr("Open"), lambda: subprocess.Popen(["xdg-open", path]), glyph="file-text")


def view():
    if core.desktop_type() not in core.SUPPORTED:
        return ui.page("Roudix Config",
                       [ui.button(tr("All settings (GTK)"), full_app, glyph="settings")])
    catalog = core.settings_catalog()
    pages = {"rules": (tr("Window rules"), "app-window", rules_nodes),
             "screens": (tr("Screens"), "device-desktop", screens_nodes),
             "binds": (tr("Shortcuts"), "keyboard", binds_nodes)}
    for g in dict.fromkeys(s.group for s in catalog):
        pages["set-" + g] = (GROUPS.get(g, g), "adjustments", lambda g=g: settings_nodes(g))
    pages["file"] = (tr("File"), "file-code", file_nodes)
    current = state.get("page", "rules")

    sidebar = [ui.button(title, lambda k=k: put("page", k), glyph=icon, align="start",
                         variant="primary" if k == current else None)
               for k, (title, icon, _) in pages.items()]
    sidebar += [ui.button(tr("Rebuild"), rebuild, glyph="refresh"),
                ui.button("GTK", full_app, glyph="external-link")]
    nodes = [ui.label(state["status"])] if state["status"] else []
    return ui.page("Roudix Config", nodes + list(pages[current][2]()), name=current, sidebar=sidebar)


if __name__ == "__main__":
    if core.desktop_type() in core.SUPPORTED:
        core.bootstrap()
    app.view = view
    app.run()
