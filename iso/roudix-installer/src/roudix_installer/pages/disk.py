import subprocess
import threading

from gi.repository import Adw, Gio, GLib, Gtk

from roudix_installer import swap as swap_helpers
from roudix_installer.choices import _filesystems
from roudix_installer.hardware_detect import is_bios_boot
from roudix_installer.i18n import tr
from roudix_installer.ui_helpers import dialog_start_folder, page_with_header

from roudix_installer.disks import MOUNTPOINT_VALUES, list_disks, list_partitions  # noqa: F401 — shared with the TUI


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

        self.mode_group = Adw.PreferencesGroup(title=tr("Partitioning mode"))
        mode_options = [
            (tr("Simple (EFI + swap + root, wipes everything)"), "simple"),
            (tr("Advanced (custom disko.nix file)"), "advanced"),
            (tr("Manual (partition it yourself)"), "manual"),
        ]
        self.mode_checks = {}
        first_check = None
        for label, value in mode_options:
            row = Adw.ActionRow(title=label)
            check = Gtk.CheckButton()
            if first_check is None:
                first_check = check
                check.set_active(True)
            else:
                check.set_group(first_check)
            row.add_prefix(check)
            row.set_activatable_widget(check)
            check.connect("toggled", self._on_mode_toggled, value)
            self.mode_group.add(row)
            self.mode_checks[value] = check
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
        self.manual_group = Adw.PreferencesGroup(title=tr("Manual partitioning"))
        self.manual_disk_row = Adw.ComboRow(title=tr("Disk to partition"))
        self.manual_disk_row.connect("notify::selected", self._on_manual_disk_selected)
        self.manual_group.add(self.manual_disk_row)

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
        self.manual_group.add(gparted_row)

        self.partitions_group = Adw.PreferencesGroup(
            title=tr("Assign mountpoints"),
            description=tr("Once partitioning is done, assign each partition to a mountpoint."),
        )
        self.manual_group.add(self.partitions_group)

        # Manual mode has no swap size to choose (the partition exists already): hibernation is
        # just "use the partition I assigned to swap", and only counts when one is assigned.
        self.manual_hibernation_row = Adw.SwitchRow(title=tr("Hibernation (suspend to disk)"))
        self.manual_hibernation_row.set_subtitle(
            tr("Uses the partition assigned to swap: it must be at least as big as your RAM and not "
               "encrypted with a random key. zram stays the first swap in use."))
        self.manual_group.add(self.manual_hibernation_row)
        self.manual_group.set_visible(False)
        box.append(self.manual_group)

        # Populated last: fills both disk_group (checkboxes) and
        # manual_disk_row (dropdown) — both must already exist.
        self._populate_disk_group()

        next_btn = Gtk.Button(label=tr("Continue"), css_classes=["suggested-action", "pill"],
                               halign=Gtk.Align.END, margin_top=12)
        next_btn.connect("clicked", self._validate)
        box.append(next_btn)

        self.set_child(page_with_header(tr("Disk"), scroller, step="disk"))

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

    def _refresh_partitions(self, disk_path: str):
        # Adw.PreferencesGroup wraps rows added via .add() in an internal
        # listbox — get_first_child()/get_next_sibling() on the group
        # itself walks its *structural* children (title box, etc.), not
        # the rows, so that pattern silently fails to remove anything here
        # and every refresh was stacking new rows on top of the old ones.
        # Tracking exactly what we added and removing those specific
        # widgets is the reliable way to clear an Adw.PreferencesGroup.
        for row in self._partition_rows:
            self.partitions_group.remove(row)
        self._partition_rows.clear()
        self.partition_dropdowns.clear()

        try:
            parts = list_partitions(disk_path)
        except Exception:
            parts = []

        for p in parts:
            row = Adw.ActionRow(title=p["path"], subtitle=f"{p['fstype']} — {p['size']}")
            dropdown = Gtk.DropDown.new_from_strings(self.mountpoint_choices)
            dropdown.set_valign(Gtk.Align.CENTER)
            row.add_suffix(dropdown)
            self.partitions_group.add(row)
            self._partition_rows.append(row)
            self.partition_dropdowns[p["path"]] = dropdown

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
            self.state.disk.manual_partitions = mapping
            # config_gen._hibernation() ignores it when no partition is assigned to swap.
            self.state.disk.hibernation = (self.manual_hibernation_row.get_active()
                                           and "swap" in mapping.values())
        else:
            self.state.disk.hibernation = False   # advanced: the user's own disko.nix, no switch here
        # Real app: block "Continuer"/"Continue" + toast if nothing usable
        # was chosen (no disk / no file / no "/" mountpoint assigned).
        self.on_next()
