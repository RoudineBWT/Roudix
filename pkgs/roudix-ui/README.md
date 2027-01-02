# roudix-ui

Roudix apps in Python, drawn by `pollen-toolkit`, the Noctalia team's own UI
toolkit (the one behind Pollen and Luciole), instead of GTK.

| File | Role |
| --- | --- |
| `roudix_ui.py` | what an app imports: `page`, `card`, `row`, `label`, `button`, `toggle`, `entry`, `segmented`, `image`, `glyph`, `centered` |
| `host/main.cpp` | `roudix-ui-host`, the window; talks JSON with Python over stdin/stdout |
| `default.nix` | builds the host against the `pollen` flake input |
| `roudix-ui.toml` | Noctalia and Pollen user template for the colors |

## Try it

    nix run .#roudix-samba-noctalia
    nix run .#roudix-firewall-noctalia
    nix run .#roudix-transfer-noctalia
    nix run .#roudix-welcome-noctalia
    nix run .#roudix-disk-noctalia
    nix run .#roudix-hardware-noctalia
    nix run .#roudix-switcher-noctalia
    nix run .#roudix-config-noctalia     # window rules only, rest via the GTK app

With `roudix.desktop.appStyle = "noctalia"` and the `"noctalia"` or `"pollen"` shell,
the installed `roudix-samba`, `roudix-firewall`, `roudix-transfer`, `roudix-disk`, `roudix-hardware`, `roudix-switcher` and `roudix-welcome` (command and menu entry) open
these versions; elsewhere, and on X11, the GTK ones (`modules/home/theming/with-toolkit-ui.nix`). The default is `"gtk"`. The choice is offered by the
installer and roudix-switcher.

## Limits

- **Wayland only.** Xfce and Cinnamon (X11) must keep the GTK apps. GNOME and KDE are untested.
- The toolkit is **private, with no stable ABI**: a `nix flake update pollen` can
  break `host/main.cpp`. It is the only file to fix.
- No dropdown; no window icon. Files and folders are chosen with `ui.choose_file`
  (the XDG portal's chooser, not attached to the window), or `ui.Picker` without one.
- The window cannot refuse to close: roudix-firewall only sends a notification
  when unsaved changes are lost.
- It is compiled locally (no binary cache).

## Porting another app

Keep its `*_core.py`, replace the GTK part with a `view()` function returning
`ui.page(...)`, and call `app.render()` after changing state. See
`../roudix-samba/roudix-samba-noctalia.py`.
