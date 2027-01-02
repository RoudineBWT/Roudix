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

app = ui.App("io.roudix.config", 720, 640, icon="io.roudix.config")
state = {"app_id": "", "placement": "floating", "status": ""}


def put(key, value):
    state[key] = value
    app.render()


def save(rules, done):
    try:
        core.save_rules(rules)
        put("status", done)
    except (OSError, ValueError) as error:
        put("status", str(error))


def add():
    try:
        rule = core.build_rule(state["app_id"].strip(), placement=state["placement"])
    except ValueError as error:
        return put("status", str(error))
    state["app_id"] = ""
    save(core.load_rules() + [rule], tr("Saved. Rebuild to apply."))


def delete(index):
    rules = core.load_rules()
    del rules[index]
    save(rules, tr("Saved. Rebuild to apply."))


def full_app():
    gtk = os.environ.get("ROUDIX_CONFIG_GTK") or str(_here / "roudix-config-gui.py")
    subprocess.Popen([gtk])


def view():
    nodes = [ui.button(tr("All settings (GTK)"), full_app, glyph="settings")]
    if core.desktop_type() not in core.SUPPORTED:
        return ui.page("Roudix Config", nodes)
    if state["status"]:
        nodes.append(ui.label(state["status"]))
    places = list(core.PLACEMENTS)
    labels = [core.placement_label(p) for p in places]
    windows = sorted({w["app_id"] for w in core.list_windows()})
    nodes.append(ui.card(
        ui.row(ui.entry(state["app_id"], lambda v: put("app_id", v),
                        placeholder="app_id (regex)", key="app_id")),
        ui.segmented(labels, core.placement_label(state["placement"]),
                     lambda v: put("placement", places[labels.index(v)])),
        ui.button(tr("Add"), add, variant="primary"),
        *[ui.button(w, lambda w=w: put("app_id", core.exact_pattern(w)), align="start")
          for w in windows],
    ))
    for i, rule in enumerate(core.load_rules()):
        match = " ".join(str(v) for v in rule.get("match", {}).values())
        nodes.append(ui.card(ui.row(
            ui.label(f"{match}  ·  {core.rule_summary(rule)}", grow=True),
            ui.button(tr("Delete"), lambda i=i: delete(i), glyph="trash"))))
    return ui.page("Roudix Config", nodes)


if __name__ == "__main__":
    if core.desktop_type() in core.SUPPORTED:
        core.bootstrap()
    app.view = view
    app.run()
