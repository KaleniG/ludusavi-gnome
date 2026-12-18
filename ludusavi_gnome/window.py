import os

from gi.repository import Adw, Gio, GLib, GObject, Gtk, Pango

from . import backend
from .config import Config

HOME = os.path.expanduser("~")
FILES_SHOWN = 200  # rows rendered per expanded game; saves can have thousands

# ludusavi ScanChange -> (label, css class), per mode.
# For a restore, the change describes the backup compared to what's on disk.
STATUS = {
    "backup": {
        "New": ("New", "new"),
        "Different": ("Changed", "changed"),
        "Removed": ("Removed", "removed"),
        "Same": ("Backed Up", "same"),
    },
    "restore": {
        "New": ("Missing", "new"),
        "Different": ("Differs", "changed"),
        "Removed": ("Removed", "removed"),
        "Same": ("Up to Date", "same"),
    },
}
SORT_ORDER = {"New": 0, "Different": 0, "Removed": 1, "Same": 2}

TEXT = {
    "backup": {
        "title": "Back Up",
        "icon": "document-save-symbolic",
        "all": "Back Up All",
        "one": "Back Up This Game",
        "toggle": "Include in “Back Up All”",
        "empty_icon": "system-search-symbolic",
        "empty_title": "No Saves Found",
        "empty_body": "No saves were found for your installed games. "
                      "Add more game folders in Preferences.",
        "done": "Backed up",
    },
    "restore": {
        "title": "Restore",
        "icon": "document-revert-symbolic",
        "all": "Restore All",
        "one": "Restore This Game",
        "toggle": "Include in “Restore All”",
        "empty_icon": "folder-symbolic",
        "empty_title": "No Backups Yet",
        "empty_body": "Back up your saves first and they will show up here.",
        "done": "Restored",
    },
}


def tilde(path):
    return "~" + path[len(HOME):] if path == HOME or path.startswith(HOME + "/") else path


def size(n):
    return GLib.format_size(n or 0)


def plural(n, one, many):
    return f"{n} {one if n == 1 else many}"


def badge(text, kind):
    label = Gtk.Label(label=text, valign=Gtk.Align.CENTER)
    label.add_css_class("status-badge")
    if kind:
        label.add_css_class(kind)
    return label


def format_when(iso):
    dt = GLib.DateTime.new_from_iso8601(iso, None) if iso else None
    return dt.to_local().format("%x  %H:%M") if dt else (iso or "")


class GameRow(Adw.ExpanderRow):
    def __init__(self, page, name, info, ignored):
        super().__init__()
        self.set_use_markup(False)
        self.set_title(name)
        self.page, self.name, self.info = page, name, info
        mode = page.mode
        files = info.get("files") or {}
        self.bytes = sum(f.get("bytes", 0) for f in files.values())
        self.change = info.get("change", "Unknown")
        self.failed = any(f.get("failed") for f in files.values())
        self._populated = False
        self._versions = []

        parts = [size(self.bytes), plural(len(files), "file", "files")]
        if info.get("registry"):
            parts.append(plural(len(info["registry"]), "registry key", "registry keys"))
        self.set_subtitle(" · ".join(parts))

        self.check = Gtk.CheckButton(active=not ignored, valign=Gtk.Align.CENTER,
                                     tooltip_text=TEXT[mode]["toggle"])
        self.check.update_property([Gtk.AccessibleProperty.LABEL], [TEXT[mode]["toggle"]])
        self.check.connect("toggled", self._on_toggled)
        self.add_prefix(self.check)

        # ExpanderRow prepends suffixes: the last one added sits leftmost
        self.badge = None
        if self.failed:
            self.badge = badge("Failed", "failed")
        elif self.change in STATUS[mode]:
            self.badge = badge(*STATUS[mode][self.change])

        self.button = Gtk.Button(icon_name=TEXT[mode]["icon"], valign=Gtk.Align.CENTER,
                                 tooltip_text=TEXT[mode]["one"])
        self.button.add_css_class("flat")
        self.button.connect("clicked", lambda *_: page.run(
            [self.name], backup_id=self._selected_backup(), confirm_name=self.name))
        self.add_suffix(self.button)
        if self.badge:
            self.add_suffix(self.badge)

        self._update_ignored_style()
        self.connect("notify::expanded", self._on_expanded)

    @property
    def included(self):
        return self.check.get_active()

    def sort_key(self):
        return (not self.included, SORT_ORDER.get(self.change, 3), self.name.casefold())

    def _update_ignored_style(self):
        if self.included:
            self.remove_css_class("ignored")
        else:
            self.add_css_class("ignored")

    def _on_toggled(self, check):
        self.page.set_ignored(self.name, not check.get_active())
        self._update_ignored_style()

    def _selected_backup(self):
        if not self._versions or not self._populated:
            return None
        return self._versions[self.versions_row.get_selected()]["name"]

    def _on_expanded(self, *_):
        if self._populated or not self.get_expanded():
            return
        self._populated = True

        backups = self.page.backups.get(self.name, [])
        if len(backups) > 1:
            # newest first; restoring a game without a choice uses the newest
            self._versions = sorted(backups, key=lambda b: b.get("when", ""), reverse=True)
            labels = []
            for b in self._versions:
                text = format_when(b.get("when"))
                if b.get("comment"):
                    text += f" — {b['comment']}"
                if b.get("locked"):
                    text += " (locked)"
                labels.append(text)
            self.versions_row = Adw.ComboRow(title="Version", use_markup=False,
                                             model=Gtk.StringList.new(labels))
            self.add_row(self.versions_row)

        files = sorted(((f.get("originalPath") or path), f)
                       for path, f in (self.info.get("files") or {}).items())
        # show the folder all saves share once, and file paths relative to it
        root = os.path.commonpath([os.path.dirname(p) for p, _ in files]) if files else ""
        if root and root != "/":
            folder = Adw.ActionRow(title="Save Folder", subtitle=tilde(root), use_markup=False,
                                   subtitle_selectable=True)
            folder.add_css_class("property")
            if os.path.isdir(root):
                button = Gtk.Button(icon_name="folder-open-symbolic", valign=Gtk.Align.CENTER,
                                    tooltip_text="Open Folder")
                button.add_css_class("flat")
                button.connect("clicked", lambda *_: Gtk.FileLauncher(
                    file=Gio.File.new_for_path(root)).launch(self.get_root(), None, None))
                folder.add_suffix(button)
            self.add_row(folder)
        else:
            root = ""
        for path, f in files[:FILES_SHOWN]:
            self.add_row(self._file_row(path, f, root))
        if len(files) > FILES_SHOWN:
            more = Adw.ActionRow(title=f"{len(files) - FILES_SHOWN} more files", use_markup=False)
            more.add_css_class("dim-label")
            self.add_row(more)

    def _file_row(self, shown, f, root):
        directory, base = os.path.split(shown)
        sub = os.path.relpath(directory, root) if root else tilde(directory)
        row = Adw.ActionRow(title=base, subtitle="" if sub == "." else sub, use_markup=False,
                            title_lines=1, subtitle_lines=1, tooltip_text=shown)
        if f.get("failed"):
            row.add_suffix(badge("Failed", "failed"))
            if f.get("error"):
                row.set_tooltip_text(f"{shown}\n{f['error'].get('message', '')}")
        elif f.get("ignored"):
            row.add_suffix(badge("Skipped", "same"))
        elif f.get("change") in ("New", "Different", "Removed"):
            row.add_suffix(badge(*STATUS[self.page.mode][f["change"]]))
        size_label = Gtk.Label(label=size(f.get("bytes")), valign=Gtk.Align.CENTER)
        size_label.add_css_class("dim-label")
        size_label.add_css_class("numeric")
        row.add_suffix(size_label)
        return row


class GamePage(Gtk.Box):
    def __init__(self, window, mode):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.window, self.mode = window, mode
        self.rows = []
        self.backups = {}
        self.filter_text = ""
        t = TEXT[mode]

        self.stack = Gtk.Stack(vexpand=True, transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.append(self.stack)

        loading = Adw.StatusPage(title="Scanning for Saves")
        loading.set_paintable(Adw.SpinnerPaintable.new(loading))
        self.stack.add_named(loading, "loading")

        self.empty = Adw.StatusPage(icon_name=t["empty_icon"], title=t["empty_title"],
                                    description=t["empty_body"])
        if mode == "backup":
            empty_button = Gtk.Button(label="Open Preferences", action_name="app.preferences")
        else:
            empty_button = Gtk.Button(label="Go to Back Up")
            empty_button.connect("clicked", lambda *_: window.stack.set_visible_child_name("backup"))
        empty_button.set_halign(Gtk.Align.CENTER)
        empty_button.add_css_class("pill")
        self.empty.set_child(empty_button)
        self.stack.add_named(self.empty, "empty")

        self.error = Adw.StatusPage(icon_name="dialog-error-symbolic", title="Scan Failed")
        retry = Gtk.Button(label="Try Again", halign=Gtk.Align.CENTER, action_name="win.refresh")
        retry.add_css_class("pill")
        self.error.set_child(retry)
        self.stack.add_named(self.error, "error")

        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, valign=Gtk.Align.START)
        self.list.add_css_class("boxed-list")
        self.list.set_filter_func(self._filter)
        self.list.set_sort_func(lambda a, b: (a.sort_key() > b.sort_key()) - (a.sort_key() < b.sort_key()))
        no_match = Adw.StatusPage(icon_name="edit-find-symbolic", title="No Matching Games")
        no_match.add_css_class("compact")
        self.list.set_placeholder(no_match)
        clamp = Adw.Clamp(maximum_size=860, child=self.list,
                          margin_top=12, margin_bottom=24, margin_start=12, margin_end=12)
        scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=clamp)
        self.stack.add_named(scroller, "list")

        self.bar = Gtk.ActionBar(revealed=False)
        self.summary = Gtk.Label(ellipsize=Pango.EllipsizeMode.END, margin_start=6)
        self.summary.add_css_class("dim-label")
        self.bar.pack_start(self.summary)
        self.main_button = Gtk.Button(label=t["all"])
        self.main_button.add_css_class("suggested-action" if mode == "backup" else "destructive-action")
        self.main_button.connect("clicked", lambda *_: self.run([], confirm_name=None))
        self.bar.pack_end(self.main_button)
        self.spinner = Adw.Spinner(visible=False)
        self.bar.pack_end(self.spinner)
        self.append(self.bar)

    # ---- scanning -------------------------------------------------------
    def scan(self):
        self.stack.set_visible_child_name("loading")
        self.bar.set_revealed(False)
        pending = {"scan": None, "backups": None}

        def maybe_done():
            if all(v is not None for v in pending.values()):
                self._show(*pending["scan"], backups=pending["backups"])

        def on_scan(data, err):
            pending["scan"] = (data, err)
            maybe_done()

        def on_backups(data, err):
            games = (data or {}).get("games") or {}
            pending["backups"] = {k: v.get("backups", []) for k, v in games.items()}
            maybe_done()

        backend.scan(self.mode, on_scan)
        if self.mode == "restore":
            backend.list_backups(on_backups)
        else:
            pending["backups"] = {}

    def _show(self, data, err, backups):
        for row in self.rows:
            self.list.remove(row)
        self.rows = []
        self.backups = backups
        if err:
            self.error.set_description(GLib.markup_escape_text(str(err)))
            self.stack.set_visible_child_name("error")
            return
        games = data.get("games") or {}
        if not games:
            self.stack.set_visible_child_name("empty")
            return
        ignored = self.window.config.ignored(self.mode)
        for name, info in games.items():
            row = GameRow(self, name, info, name in ignored)
            self.rows.append(row)
            self.list.append(row)
        self.stack.set_visible_child_name("list")
        self.bar.set_revealed(True)
        self.update_summary()

    # ---- filtering / toggles --------------------------------------------
    def set_filter(self, text):
        self.filter_text = text.casefold()
        self.list.invalidate_filter()

    def _filter(self, row):
        return self.filter_text in row.name.casefold()

    def set_ignored(self, name, ignored):
        try:
            self.window.config.set_ignored(self.mode, name, ignored)
        except OSError as e:
            self.window.toast(f"Could not save the setting: {e}")
        self.list.invalidate_sort()
        self.update_summary()

    def update_summary(self):
        included = [r for r in self.rows if r.included]
        total = sum(r.bytes for r in included)
        self.summary.set_label(f"{plural(len(included), 'game', 'games')} · {size(total)}")
        self.main_button.set_sensitive(bool(included) and not self.window.busy)

    def set_busy(self, busy):
        self.spinner.set_visible(busy and self._running)
        self.main_button.set_sensitive(not busy and any(r.included for r in self.rows))
        for row in self.rows:
            row.button.set_sensitive(not busy)

    # ---- running --------------------------------------------------------
    _running = False

    def run(self, games, backup_id=None, confirm_name=None):
        if self.window.busy:
            return
        if self.mode == "restore":
            if confirm_name:
                heading = f"Restore {confirm_name}?"
            else:
                n = sum(1 for r in self.rows if r.included)
                heading = f"Restore {plural(n, 'Game', 'Games')}?"
            dialog = Adw.AlertDialog(
                heading=heading,
                body="The saves on this computer will be replaced with the ones from the backup. "
                     "This cannot be undone unless you back them up first.",
            )
            dialog.add_response("cancel", "_Cancel")
            dialog.add_response("restore", "_Restore")
            dialog.set_response_appearance("restore", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.set_default_response("cancel")
            dialog.set_close_response("cancel")
            dialog.connect("response", lambda _d, r: r == "restore" and self._start(games, backup_id))
            dialog.present(self.window)
        else:
            self._start(games, backup_id)

    def _start(self, games, backup_id):
        self._running = True
        self.window.set_busy(True)
        self.summary.set_label("Backing up…" if self.mode == "backup" else "Restoring…")
        if self.mode == "backup":
            backend.backup(games, self._finished)
        else:
            backend.restore(games, self._finished, backup_id=backup_id)

    def _finished(self, data, err):
        self._running = False
        self.window.set_busy(False)
        if err:
            self.window.toast(f"{TEXT[self.mode]['title']} failed: {err}", error=str(err))
        else:
            overall = data.get("overall") or {}
            done = overall.get("processedGames", 0)
            failed = [n for n, g in (data.get("games") or {}).items()
                      if any(f.get("failed") for f in (g.get("files") or {}).values())]
            msg = f"{TEXT[self.mode]['done']} {plural(done, 'game', 'games')} · {size(overall.get('processedBytes'))}"
            if failed:
                msg += f" — {len(failed)} failed"
            self.window.toast(msg, error="\n".join(failed) if failed else None)
        # a backup changes what can be restored and vice versa
        self.window.refresh()


class Window(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Game Saves", default_width=760, default_height=820)
        self.set_size_request(360, 360)
        self.config = Config()
        self.busy = False

        self.stack = Adw.ViewStack()
        self.pages = {}
        for mode in ("backup", "restore"):
            page = GamePage(self, mode)
            self.pages[mode] = page
            self.stack.add_titled_with_icon(page, mode, TEXT[mode]["title"], TEXT[mode]["icon"])

        header = Adw.HeaderBar()
        switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(switcher)

        self.refresh_button = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Rescan",
                                         action_name="win.refresh")
        header.pack_start(self.refresh_button)

        menu = Gio.Menu()
        section = Gio.Menu()
        section.append("_Preferences", "app.preferences")
        section.append("Open _Ludusavi", "app.ludusavi")
        menu.append_section(None, section)
        section = Gio.Menu()
        section.append("_Keyboard Shortcuts", "app.shortcuts")
        section.append("_About Game Saves", "app.about")
        menu.append_section(None, section)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu,
                                       primary=True, tooltip_text="Main Menu"))

        search_button = Gtk.ToggleButton(icon_name="system-search-symbolic", tooltip_text="Search")
        header.pack_end(search_button)

        self.search_entry = Gtk.SearchEntry(placeholder_text="Search games")
        self.search_entry.connect("search-changed", self._on_search)
        self.search_bar = Gtk.SearchBar(child=Adw.Clamp(maximum_size=400, child=self.search_entry))
        self.search_bar.connect_entry(self.search_entry)
        self.search_bar.set_key_capture_widget(self)
        self.search_bar.bind_property("search-mode-enabled", search_button, "active",
                                      GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE)

        switcher_bar = Adw.ViewSwitcherBar(stack=self.stack)

        view = Adw.ToolbarView(content=self.stack)
        view.add_top_bar(header)
        view.add_top_bar(self.search_bar)
        view.add_bottom_bar(switcher_bar)

        self.toasts = Adw.ToastOverlay(child=view)
        self.set_content(self.toasts)

        # narrow windows: move the Back Up / Restore switcher to the bottom
        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 550sp"))
        bp.add_setter(switcher_bar, "reveal", True)
        bp.add_setter(header, "title-widget", Adw.WindowTitle(title="Game Saves"))
        self.add_breakpoint(bp)

        for name, cb in (("refresh", lambda *_: self.refresh()),
                         ("search", lambda *_: self.search_bar.set_search_mode(
                             not self.search_bar.get_search_mode()))):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", cb)
            self.add_action(action)

        self.refresh()

    def refresh(self):
        if self.busy:
            return
        for page in self.pages.values():
            page.scan()

    def _on_search(self, entry):
        for page in self.pages.values():
            page.set_filter(entry.get_text())

    def set_busy(self, busy):
        self.busy = busy
        self.lookup_action("refresh").set_enabled(not busy)
        for page in self.pages.values():
            page.set_busy(busy)

    def toast(self, message, error=None):
        toast = Adw.Toast(title=GLib.markup_escape_text(message), timeout=5)
        if error:
            toast.set_button_label("Details")
            toast.connect("button-clicked", lambda *_: self._show_details(error))
        self.toasts.add_toast(toast)

    def _show_details(self, text):
        dialog = Adw.AlertDialog(heading="Details", body=text)
        dialog.add_response("close", "_Close")
        dialog.present(self)
