# roudix-ui

Roudix apps in Python, drawn by `pollen-toolkit`, the Noctalia team's own UI
toolkit (the one behind Pollen and Luciole), instead of GTK.

| File | Role |
| --- | --- |
| `roudix_ui.py` | what an app imports: `page`, `card`, `row`, `label`, `button`, `toggle`, `entry`, `segmented` |
| `host/main.cpp` | `roudix-ui-host`, the window; talks JSON with Python over stdin/stdout |
| `default.nix` | builds the host against the `pollen` flake input |
| `roudix-ui.toml` | Noctalia user template for the colors |

## Try it

    nix run .#roudix-samba-noctalia

The GTK `roudix-samba` stays installed and unchanged in the menu.

## Limits

- **Wayland only.** Xfce and Cinnamon (X11) must keep the GTK apps. GNOME and KDE are untested.
- The toolkit is **private, with no stable ABI**: a `nix flake update pollen` can
  break `host/main.cpp`. It is the only file to fix.
- No folder picker or dropdown yet; no window icon or `.desktop` entry.
- It is compiled locally (no binary cache).

## Porting another app

Keep its `*_core.py`, replace the GTK part with a `view()` function returning
`ui.page(...)`, and call `app.render()` after changing state. See
`../roudix-samba/roudix-samba-noctalia.py`.
