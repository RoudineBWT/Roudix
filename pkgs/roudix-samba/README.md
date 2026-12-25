<p align="center"><img src="io.roudix.samba.svg" width="96" alt="Roudix Samba"></p>

# roudix-samba

GTK4/libadwaita app to mount Samba shares and share local folders on Roudix.

![Preview](../../assets/screenshot/roudix-samba.png)

<details>
<summary>More screenshots</summary>

![Remote shares](../../assets/screenshot/roudix-samba-remote.png)
![Local shares](../../assets/screenshot/roudix-samba-local.png)
![Add a share](../../assets/screenshot/roudix-samba-add.png)

</details>

## How it works

- Settings go to `hosts/<hostname>/samba.local.nix` (gitignored), then `nh os switch`.
- Mount passwords are stored in `/etc/roudix-samba/` (root only), never in the Nix store. `roudix-transfer` does not carry them.
- Two switches, off by default: **Samba server** (`services.samba` + `samba-wsdd`, needed to share folders) and **Network discovery** (Avahi, needed by “Find”). Both open their firewall ports.
- Shared folders are accessed with your own rights (`force user`): a writable guest share lets anyone on the network change its files.
