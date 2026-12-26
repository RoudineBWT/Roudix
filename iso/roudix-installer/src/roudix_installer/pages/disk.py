import subprocess
import threading

from gi.repository import Adw, Gio, GLib, Gtk

from roudix_installer import swap as swap_helpers
from roudix_installer.choices import _filesystems
from roudix_installer.hardware_detect import is_bios_boot
from roudix_installer.i18n import tr
from roudix_installer.ui_helpers import action_bar, dialog_start_folder, page_with_header

from roudix_installer.disks import (  # noqa: F401 — shared with the TUI
    FORMAT_FS_ROOT, MOUNTPOINT_VALUES, disk_size_bytes, list_disks, list_partitions,
)


class DiskPage(Adw.NavigationPage):
    def __init__(self, state, on_next):
        super().__init__(title=tr("Disk"))
        self.state = state
        self.on_next = on_next
        self.selected_disk = None
        self.partition_dropdowns: dict[str, Gtk.DropDown] = {}
        self._partition_rows: list[Adw.ActionRow] = []
        self.mountpoint_choices = [
            tr("Skip"), "/", tr("/boot (EFI)"), tr("swap"),
        ]

        scroller = Gtk.ScrolledWindow(vexpand=True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                       margin_top=24, margin_bottom=24, margin_start=24, margin_end=24)
        scroller.set_child(box)

        self.warn_banner = Adw.Banner(
            title=tr("⚠ The selected disk will be completely wiped (simple mode)"),
            revealed=True,
        )
        box.append(self.warn_banner)

        # Three big selectable cards instead of a radio list.
        self.mode_group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.mode_group.append(Gtk.Label(label=tr("Partitioning mode"), xalign=0, css_classes=["heading"]))
        cards = Gtk.Box(spacing=12, homogeneous=True)
        mode_options = [
            (tr("Simple (EFI + swap + root, wipes everything)"), "simple", "drive-harddisk-symbolic"),
            (tr("Advanced (custom disko.nix file)"), "advanced", "text-x-generic-symbolic"),
            (tr("Manual (partition it yourself)"), "manual", "applications-engineering-symbolic"),
        ]
        self.mode_checks = {}
        first_check = None
        for label, value, icon in mode_options:
            # The content fills the whole card (hexpand) and is centred inside it; the label wraps
            # when the window gets narrower, so the card keeps its content centred at any width.
            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, hexpand=True,
                            halign=Gtk.Align.FILL, valign=Gtk.Align.CENTER,
                            margin_top=16, margin_bottom=16, margin_start=10, margin_end=10)
            inner.append(Gtk.Image(icon_name=icon, pixel_size=32, halign=Gtk.Align.CENTER,
                                   css_classes=["mode-icon"]))
            inner.append(Gtk.Label(label=label, wrap=True, hexpand=True, halign=Gtk.Align.CENTER,
                                   justify=Gtk.Justification.CENTER, width_chars=8))
            check = Gtk.CheckButton(child=inner, css_classes=["mode-card"], hexpand=True)
            if first_check is None:
                first_check = check
                check.set_active(True)
            else:
                check.set_group(first_check)
            check.connect("toggled", self._on_mode_toggled, value)
            cards.append(check)
            self.mode_checks[value] = check
        self.mode_group.append(cards)
        box.append(self.mode_group)

        # ── options du mode simple : filesystem, taille /boot, swap ──
        self.simple_options_group = Adw.PreferencesGroup(title=tr("Options"))

        self._filesystems = _filesystems()
        self.filesystem_row = Adw.ComboRow(
            title=tr("Filesystem"),
            model=Gtk.StringList.new([label for _value, label in self._filesystems]),
        )
        self.simple_options_group.add(self.filesystem_row)

        self.boot_size_row = Adw.SpinRow.new_with_range(2, 16, 1)
        self.boot_size_row.set_title(tr("/boot size (GB)"))
        self.boot_size_row.set_subtitle(tr("4G recommended with CachyOS + multiple Limine generations — 2G minimum"))
        self.boot_size_row.set_value(4)
        self.simple_options_group.add(self.boot_size_row)

        self.swap_row = Adw.SwitchRow(title=tr("Add a swap partition"))
        self.swap_row.set_subtitle(tr("Off by default — zram already covers this"))
        self.swap_row.set_active(False)
        self.swap_row.connect("notify::active", lambda *_: self._on_swap_toggled())
        self.simple_options_group.add(self.swap_row)

        self.swap_size_row = Adw.SpinRow.new_with_range(1, swap_helpers.HIBERNATION_MAX_GIB, 1)
        self.swap_size_row.set_title(tr("Swap size (GB)"))
        self.swap_size_row.set_value(8)
        self.swap_size_row.set_visible(False)
        self.simple_options_group.add(self.swap_size_row)

        # Suspend-to-disk. Implies a swap partition >= RAM that is not randomly encrypted;
        # zram keeps working in front of it.
        self.hibernation_row = Adw.SwitchRow(title=tr("Hibernation (suspend to disk)"))
        self.hibernation_row.set_subtitle(
            tr("Needs a swap as big as your RAM; zram stays the first swap in use. "
               "NVIDIA RTX 5000 with driver 580+ cannot resume."))
        self.hibernation_row.set_active(False)
        self.hibernation_row.connect("notify::active", lambda *_: self._on_hibernation_toggled())
        self.simple_options_group.add(self.hibernation_row)

        box.append(self.simple_options_group)

        # ── simple mode ──
        self.disk_group = Adw.PreferencesGroup(title=tr("Choose a disk"))
        box.append(self.disk_group)

        # ── advanced mode ──
        self.advanced_group = Adw.PreferencesGroup(title=tr("disko.nix file"))
        self.advanced_row = Adw.ActionRow(title=tr("No file selected"))
        pick_btn = Gtk.Button(label=tr("Browse…"), valign=Gtk.Align.CENTER)
        pick_btn.connect("clicked", self._pick_disko_file)
        self.advanced_row.add_suffix(pick_btn)
        self.advanced_group.add(self.advanced_row)
        self.advanced_group.set_visible(False)
        box.append(self.advanced_group)

        # ── mode manuel ──
        # Manual mode, Calamares-style: a bar of the disk, then one detailed row per partition.
        self.manual_group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        top = Adw.PreferencesGroup(title=tr("Manual partitioning"))
        self.manual_disk_row = Adw.ComboRow(title=tr("Disk to partition"))
        self.manual_disk_row.connect("notify::selected", self._on_manual_disk_selected)
        top.add(self.manual_disk_row)

        gparted_row = Adw.ActionRow(title=tr("Partition it"))
        gparted_btn = Gtk.Button(label=tr("Open GParted"), valign=Gtk.Align.CENTER)
        gparted_btn.connect("clicked", self._launch_gparted)
        refresh_btn = Gtk.Button(
            label=tr("Refresh"), valign=Gtk.Align.CENTER,
            tooltip_text=tr("If you already partitioned it yourself (fdisk, cfdisk…) in a terminal"),
        )
        refresh_btn.connect("clicked", self._on_refresh_clicked)
        button_box = Gtk.Box(spacing=6)
        button_box.append(gparted_btn)
        button_box.append(refresh_btn)
        gparted_row.add_suffix(button_box)
        top.add(gparted_row)
        self.manual_group.append(top)

        # The disk bar + its legend (rebuilt by _redraw_bar whenever an assignment changes).
        self.bar_holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, css_classes=["disk-bar-card"])
        self.manual_group.append(self.bar_holder)

        self.format_banner = Adw.Banner(
            title=tr("Formatted partitions will be erased. Partitions left on “Skip” are never touched."),
            revealed=True, css_classes=["format-warning"])
        self.format_banner.set_visible(False)
        self.manual_group.append(self.format_banner)

        self.partitions_group = Adw.PreferencesGroup(
            title=tr("Assign mountpoints"),
            description=tr("Once partitioning is done, assign each partition to a mountpoint."),
        )
        self.manual_group.append(self.partitions_group)

        self.manual_error = Gtk.Label(css_classes=["error", "caption"], wrap=True, xalign=0, visible=False,
                                      label=tr("No partition assigned to / — cannot continue"))
        self.manual_group.append(self.manual_error)

        # Manual mode has no swap size to choose (the partition exists already): hibernation is
        # just "use the partition I assigned to swap", and only counts when one is assigned.
        hib = Adw.PreferencesGroup()
        self.manual_hibernation_row = Adw.SwitchRow(title=tr("Hibernation (suspend to disk)"))
        self.manual_hibernation_row.set_subtitle(
            tr("Uses the partition assigned to swap: it must be at least as big as your RAM and not "
               "encrypted with a random key. zram stays the first swap in use."))
        hib.add(self.manual_hibernation_row)
        self.manual_group.append(hib)
        self._manual_disk_bytes = 0
        self._manual_parts: list[dict] = []
        self.partition_formats: dict = {}
        self.manual_group.set_visible(False)
        box.append(self.manual_group)

        # Populated last: fills both disk_group (checkboxes) and
        # manual_disk_row (dropdown) — both must already exist.
        self._populate_disk_group()

        next_btn = Gtk.Button(label=tr("Continue"), css_classes=["suggested-action", "pill"])
        next_btn.connect("clicked", self._validate)

        self.set_child(page_with_header(tr("Disk"), scroller, step="disk", bottom=action_bar(next_btn)))

    def _populate_disk_group(self):
        try:
            self.disks = list_disks()
        except Exception:
            self.disks = []

        self.disk_names = Gtk.StringList.new([f"{d['path']} — {d['model']} ({d['size']})" for d in self.disks])
        self.manual_disk_row.set_model(self.disk_names)

        first_group_check = None
        for d in self.disks:
            row = Adw.ActionRow(title=d["path"], subtitle=f"{d['model']} — {d['size']}")
            check = Gtk.CheckButton()
            if first_group_check is None:
                first_group_check = check
            else:
                check.set_group(first_group_check)
            row.add_prefix(check)
            row.set_activatable_widget(check)
            check.connect("toggled", self._on_disk_toggled, d["path"])
            self.disk_group.add(row)

    def _on_mode_toggled(self, check, value):
        if not check.get_active():
            return
        self.state.disk.mode = value
        idx = {"simple": 0, "advanced": 1, "manual": 2}[value]
        self.warn_banner.set_visible(idx == 0)
        self.simple_options_group.set_visible(idx == 0)
        self.disk_group.set_visible(idx == 0)
        self.advanced_group.set_visible(idx == 1)
        self.manual_group.set_visible(idx == 2)

    def _on_swap_toggled(self):
        """The size row follows the swap switch; no swap, no hibernation."""
        active = self.swap_row.get_active()
        self.swap_size_row.set_visible(active)
        if not active and self.hibernation_row.get_active():
            self.hibernation_row.set_active(False)

    def _on_hibernation_toggled(self):
        """Hibernation forces a swap partition at least as big as the RAM."""
        if not self.hibernation_row.get_active():
            return
        mem_kib, _swap_kib = swap_helpers.read_meminfo()
        if not self.swap_row.get_active():
            self.swap_row.set_active(True)   # also reveals the size row
        self.swap_size_row.set_value(max(self.swap_size_row.get_value(),
                                         swap_helpers.hibernation_swap_gb(mem_kib)))

    def _on_disk_toggled(self, check, path):
        if check.get_active():
            self.selected_disk = path
            self.state.disk.device = path

    def _pick_disko_file(self, _btn):
        dialog = Gtk.FileDialog(title=tr("Select a disko.nix"), accept_label=tr("Choose"))
        dialog.set_initial_folder(Gio.File.new_for_path(dialog_start_folder()))

        def on_chosen(dlg, res):
            try:
                path = dlg.open_finish(res).get_path()
            except GLib.Error:
                return   # closed without choosing
            if path:
                self.state.disk.advanced_disko_path = path
                self.advanced_row.set_title(path)

        dialog.open(self.get_root(), None, on_chosen)

    def _on_manual_disk_selected(self, row, _pspec):
        idx = row.get_selected()
        if idx != Gtk.INVALID_LIST_POSITION and self.disks:
            self._refresh_partitions(self.disks[idx]["path"])

    def _on_refresh_clicked(self, _btn):
        idx = self.manual_disk_row.get_selected()
        if idx != Gtk.INVALID_LIST_POSITION and self.disks:
            self._refresh_partitions(self.disks[idx]["path"])

    def _launch_gparted(self, _btn):
        idx = self.manual_disk_row.get_selected()
        if idx == Gtk.INVALID_LIST_POSITION or not self.disks:
            return
        disk_path = self.disks[idx]["path"]

        # GParted needs root — same sudo/NOPASSWD live-user setup used to
        # elevate roudix-installer itself. Runs blocking in a thread so the
        # UI doesn't freeze while GParted is open.
        def run():
            subprocess.run(["sudo", "-n", "gparted", disk_path])
            GLib.idle_add(self._refresh_partitions, disk_path)

        threading.Thread(target=run, daemon=True).start()

    _ROLE = {None: "seg-other", "/": "seg-root", "/boot": "seg-boot", "swap": "seg-swap"}

    def _role_of(self, path):
        return MOUNTPOINT_VALUES[self.partition_dropdowns[path].get_selected()]

    def _fs_to_format(self, path):
        """Filesystem to create on `path`, or None when the row is not to be formatted."""
        switch, combo = self.partition_formats[path]
        role = self._role_of(path)
        if role is None or not switch.get_active():
            return None
        return {"/": FORMAT_FS_ROOT[combo.get_selected()][0], "/boot": "vfat", "swap": "swap"}[role]

    def _redraw_bar(self):
        """Proportional bar of the disk: one coloured segment per partition (colour = role),
        plus what is not partitioned. A Grid with homogeneous columns gives the proportions."""
        child = self.bar_holder.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.bar_holder.remove(child)
            child = nxt
        total = max(self._manual_disk_bytes, sum(p["bytes"] for p in self._manual_parts), 1)
        cols = 200
        grid = Gtk.Grid(column_homogeneous=True, column_spacing=3, css_classes=["disk-bar"])
        grid.set_overflow(Gtk.Overflow.HIDDEN)
        used_roles, col = set(), 0
        entries = [(p["path"], p["bytes"], p) for p in self._manual_parts]
        free = total - sum(p["bytes"] for p in self._manual_parts)
        if free > total * 0.01:
            entries.append((None, free, None))
        for path, nbytes, part in entries:
            span = max(6, round(cols * nbytes / total))
            if path is None:
                seg = Gtk.Label(label=tr("Unallocated"), ellipsize=3, css_classes=["disk-seg", "seg-free"])
            else:
                role = self._role_of(path)
                used_roles.add(role)
                name = path.removeprefix("/dev/")
                seg = Gtk.Label(label=f"{name}\n{part['size']}", ellipsize=3, justify=Gtk.Justification.CENTER,
                                css_classes=["disk-seg", self._ROLE[role]],
                                tooltip_text=f"{path} — {part['fstype']} — {part['size']}")
            seg.set_size_request(1, 54)
            grid.attach(seg, col, 0, span, 1)
            col += span
        self.bar_holder.append(grid)
        legend = Gtk.Box(spacing=16, halign=Gtk.Align.START)
        names = {"/": "/", "/boot": tr("/boot (EFI)"), "swap": tr("swap"), None: tr("Skip")}
        for role in ("/", "/boot", "swap", None):
            if role in used_roles:
                item = Gtk.Box(spacing=6)
                item.append(Gtk.Box(css_classes=["legend-dot", self._ROLE[role]], valign=Gtk.Align.CENTER))
                item.append(Gtk.Label(label=names[role], css_classes=["caption", "dim-label"]))
                legend.append(item)
        self.bar_holder.append(legend)
        self.format_banner.set_visible(any(self._fs_to_format(p["path"]) for p in self._manual_parts))

    def _refresh_partitions(self, disk_path: str):
        # Adw.PreferencesGroup wraps rows added via .add() in an internal listbox:
        # remove exactly the rows we added (see git history for the stacking bug).
        for row in self._partition_rows:
            self.partitions_group.remove(row)
        self._partition_rows.clear()
        self.partition_dropdowns.clear()
        self.partition_formats.clear()

        try:
            parts = list_partitions(disk_path)
        except Exception:
            parts = []
        self._manual_parts = parts
        self._manual_disk_bytes = disk_size_bytes(disk_path)

        for p in parts:
            detail = " · ".join(filter(None, [p["label"], p["fstype"], p["size"],
                                              f"{p['used']} " + tr("used") if p["used"] else ""]))
            row = Adw.ActionRow(title=p["path"], subtitle=detail)
            dot = Gtk.Box(css_classes=["legend-dot", "seg-other"], valign=Gtk.Align.CENTER)
            row.add_prefix(dot)

            fs_combo = Gtk.DropDown.new_from_strings([label for _v, label in FORMAT_FS_ROOT])
            fs_combo.set_valign(Gtk.Align.CENTER)
            switch = Gtk.Switch(valign=Gtk.Align.CENTER, tooltip_text=tr("Format"))
            fmt_label = Gtk.Label(label=tr("Format"), css_classes=["caption", "dim-label"])
            dropdown = Gtk.DropDown.new_from_strings(self.mountpoint_choices)
            dropdown.set_valign(Gtk.Align.CENTER)
            for w in (fs_combo, fmt_label, switch, dropdown):
                row.add_suffix(w)
            self.partitions_group.add(row)
            self._partition_rows.append(row)
            self.partition_dropdowns[p["path"]] = dropdown
            self.partition_formats[p["path"]] = (switch, fs_combo)

            def sync(*_a, path=p["path"], dot=dot, switch=switch, fmt_label=fmt_label, fs_combo=fs_combo):
                role = self._role_of(path)
                for css in self._ROLE.values():
                    dot.remove_css_class(css)
                dot.add_css_class(self._ROLE[role])
                switch.set_sensitive(role is not None)
                fmt_label.set_sensitive(role is not None)
                if role is None:
                    switch.set_active(False)
                fs_combo.set_visible(role == "/" and switch.get_active())
                self.manual_error.set_visible(False)
                self._redraw_bar()
            dropdown.connect("notify::selected", sync)
            switch.connect("notify::active", sync)
            fs_combo.set_visible(False)
            switch.set_sensitive(False)
            fmt_label.set_sensitive(False)
        self._redraw_bar()

    def _validate(self, _btn):
        # Whatever the partitioning mode: BIOS vs UEFI is a property of this boot,
        # and manual/advanced installs need it too (biosDevice, Limine target).
        self.state.disk.bios = is_bios_boot()
        if self.state.disk.mode == "simple":
            self.state.disk.filesystem = self._filesystems[self.filesystem_row.get_selected()][0]
            self.state.disk.boot_size_gb = int(self.boot_size_row.get_value())
            self.state.disk.hibernation = self.hibernation_row.get_active()
            self.state.disk.enable_swap = self.swap_row.get_active() or self.state.disk.hibernation
            self.state.disk.swap_size_gb = int(self.swap_size_row.get_value())
        elif self.state.disk.mode == "manual":
            mapping = {}
            for path, dropdown in self.partition_dropdowns.items():
                value = MOUNTPOINT_VALUES[dropdown.get_selected()]
                if value is not None:
                    mapping[path] = value
            if "/" not in mapping.values():
                self.manual_error.set_visible(True)
                return
            self.state.disk.manual_partitions = mapping
            self.state.disk.manual_format = {path: fs for path in mapping
                                             if (fs := self._fs_to_format(path))}
            # config_gen._hibernation() ignores it when no partition is assigned to swap.
            self.state.disk.hibernation = (self.manual_hibernation_row.get_active()
                                           and "swap" in mapping.values())
        else:
            self.state.disk.hibernation = False   # advanced: the user's own disko.nix, no switch here
        # Real app: block "Continuer"/"Continue" + toast if nothing usable
        # was chosen (no disk / no file / no "/" mountpoint assigned).
        self.on_next()
