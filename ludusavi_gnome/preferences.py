from gi.repository import Adw, Gio, Gtk

from . import backend
from .config import STORES
from .window import tilde


class PreferencesDialog(Adw.PreferencesDialog):
    """Edits ludusavi's config.yaml directly; the window rescans on close if it changed."""

    def __init__(self, window):
        super().__init__(search_enabled=False)
        self.window = window
        self.config = window.config
        self._before = self.config.snapshot()

        page = Adw.PreferencesPage(title="General", icon_name="preferences-system-symbolic")
        self.add(page)

        # ---- locations ---------------------------------------------------
        group = Adw.PreferencesGroup(title="Locations")
        page.add(group)
        for mode, title in (("backup", "Back Up To"), ("restore", "Restore From")):
            row = Adw.ActionRow(title=title, use_markup=False, subtitle_selectable=True)
            row.set_subtitle(tilde(self.config.folder(mode)) or "Not set")
            button = Gtk.Button(icon_name="folder-open-symbolic", valign=Gtk.Align.CENTER,
                                tooltip_text="Choose Folder")
            button.add_css_class("flat")
            button.connect("clicked", self._choose_folder, mode, row)
            row.add_suffix(button)
            row.set_activatable_widget(button)
            group.add(row)

        # ---- backups -----------------------------------------------------
        group = Adw.PreferencesGroup(title="Backups")
        page.add(group)
        zip_row = Adw.SwitchRow(title="Compress Backups",
                                subtitle="Store each backup as a zip archive instead of a folder",
                                active=self.config.zip_format())
        zip_row.connect("notify::active", lambda r, _p: self.config.set_zip_format(r.get_active()))
        group.add(zip_row)

        for kind, title, subtitle, lo in (
            ("full", "Full Backups to Keep", "Older full backups are deleted", 1),
            ("differential", "Differential Backups to Keep",
             "Smaller backups of only what changed since the last full one", 0),
        ):
            spin = Adw.SpinRow.new_with_range(lo, 255, 1)
            spin.set_title(title)
            spin.set_subtitle(subtitle)
            spin.set_value(self.config.retention(kind))
            spin.connect("notify::value", lambda r, _p, k=kind: self.config.set_retention(k, r.get_value()))
            group.add(spin)

        # ---- roots -------------------------------------------------------
        self.roots_group = Adw.PreferencesGroup(
            title="Game Folders",
            description="Launcher and Wine prefix folders that are scanned for saves",
        )
        page.add(self.roots_group)
        self.root_rows = []

        self.add_row = Adw.ExpanderRow(title="Add Game Folder")
        self.add_row.add_prefix(Gtk.Image(icon_name="list-add-symbolic"))
        self.store_ids = list(STORES)
        self.store_row = Adw.ComboRow(title="Launcher",
                                      model=Gtk.StringList.new([STORES[s] for s in self.store_ids]))
        self.add_row.add_row(self.store_row)
        pick = Adw.ButtonRow(title="Choose Folder…", start_icon_name="folder-open-symbolic")
        pick.connect("activated", self._add_root)
        self.add_row.add_row(pick)
        self._fill_roots()

        # ---- advanced ----------------------------------------------------
        group = Adw.PreferencesGroup(
            title="Advanced",
            description="Cloud sync, custom games and path redirects are set up in Ludusavi itself",
        )
        page.add(group)
        row = Adw.ActionRow(title="Open Ludusavi", activatable=True)
        row.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
        row.connect("activated", lambda *_: backend.launch_original_gui())
        group.add(row)
        row = Adw.ActionRow(title="Open Configuration File", subtitle=tilde(self.config.path),
                            use_markup=False, activatable=True)
        row.add_suffix(Gtk.Image(icon_name="adw-external-link-symbolic"))
        row.connect("activated", self._open_config)
        group.add(row)

        self.connect("closed", self._on_closed)

    def _on_closed(self, *_):
        # compares the file, so changes made in Ludusavi's own window count too
        after = self.config.snapshot()
        if after is None or after != self._before:
            self.window.refresh()

    def _fill_roots(self):
        for row in self.root_rows:
            self.roots_group.remove(row)
        self.root_rows = []
        for i, root in enumerate(self.config.roots()):
            row = Adw.ActionRow(title=STORES.get(root.get("store"), root.get("store", "")),
                                subtitle=tilde(root.get("path", "")), use_markup=False)
            remove = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                                tooltip_text="Remove")
            remove.add_css_class("flat")
            remove.connect("clicked", self._remove_root, i)
            row.add_suffix(remove)
            self.roots_group.add(row)
            self.root_rows.append(row)
        # keep the "add" row last
        if self.add_row.get_parent():
            self.roots_group.remove(self.add_row)
        self.roots_group.add(self.add_row)

    def _remove_root(self, _button, index):
        self.config.remove_root(index)
        self._fill_roots()

    def _add_root(self, *_):
        store = self.store_ids[self.store_row.get_selected()]

        def picked(dialog, result):
            try:
                folder = dialog.select_folder_finish(result)
            except Exception:
                return  # cancelled
            self.config.add_root(store, folder.get_path())
            self.add_row.set_expanded(False)
            self._fill_roots()

        Gtk.FileDialog(title="Choose Game Folder").select_folder(self.window, None, picked)

    def _choose_folder(self, _button, mode, row):
        def picked(dialog, result):
            try:
                folder = dialog.select_folder_finish(result)
            except Exception:
                return
            self.config.set_folder(mode, folder.get_path())
            row.set_subtitle(tilde(folder.get_path()))

        dialog = Gtk.FileDialog(title="Choose Folder")
        current = self.config.folder(mode)
        if current:
            dialog.set_initial_folder(Gio.File.new_for_path(current))
        dialog.select_folder(self.window, None, picked)

    def _open_config(self, *_):
        Gtk.FileLauncher(file=Gio.File.new_for_path(self.config.path)).launch(self.window, None, None)
