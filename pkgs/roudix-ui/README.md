# roudix-ui

Roudix apps in Python, drawn by `pollen-toolkit`, the Noctalia team's own UI
toolkit (the one behind Pollen and Luciole), instead of GTK.

| File | Role |
| --- | --- |
| `roudix_ui.py` | what an app imports: `page`, `card`, `row`, `label`, `button`, `toggle`, `entry`, `segmented` |
| `host/main.cpp` | `roudix-ui-host`, the window; talks JSON with Python over stdin/stdout |
| `default.nix` | builds the host against the `pollen` flake input |
| `roudix-ui.toml` | Noctalia and Pollen user template for the colors |

## Try it

    nix run .#roudix-samba-noctalia

With `roudix.desktop.shell = "noctalia"` or `"pollen"`, the installed `roudix-samba`
(command and menu entry) opens this version; elsewhere, and on X11, the GTK one
(`withToolkitUi` in `modules/home/common.nix`).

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
