import sys

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")

from gi.repository import Adw, Gdk, Gio, Gtk  # noqa: E402

from . import __version__, backend  # noqa: E402
from .preferences import PreferencesDialog  # noqa: E402
from .window import Window  # noqa: E402

APP_ID = "io.github.kalenig.GameSaves"

# Only libadwaita's colour variables, so the badges follow the accent colour,
# light/dark style and any theme that redefines them.
CSS = """
.status-badge {
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 0.8em;
  font-weight: 700;
}
.status-badge.new {
  color: var(--success-color);
  background-color: color-mix(in srgb, var(--success-bg-color) 18%, transparent);
}
.status-badge.changed {
  color: var(--warning-color);
  background-color: color-mix(in srgb, var(--warning-bg-color) 18%, transparent);
}
.status-badge.removed {
  color: var(--accent-color);
  background-color: color-mix(in srgb, var(--accent-bg-color) 18%, transparent);
}
.status-badge.failed {
  color: var(--error-color);
  background-color: color-mix(in srgb, var(--error-bg-color) 18%, transparent);
}
.status-badge.same {
  background-color: color-mix(in srgb, currentColor 8%, transparent);
  opacity: var(--dim-opacity);
}
row.ignored row.header .title,
row.ignored .status-badge {
  opacity: var(--dim-opacity);
}
"""

SHORTCUTS = [
    ("General", [
        ("Rescan", "F5 <Control>r"),
        ("Search", "<Control>f"),
        ("Preferences", "<Control>comma"),
        ("Keyboard Shortcuts", "<Control>question"),
        ("Close Window", "<Control>w"),
        ("Quit", "<Control>q"),
    ]),
]


class Application(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def do_startup(self):
        Adw.Application.do_startup(self)
        provider = Gtk.CssProvider()
        provider.load_from_string(CSS)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), provider,
            Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        for name, cb, accels in (
            ("preferences", self._preferences, ["<Control>comma"]),
            ("about", self._about, []),
            ("shortcuts", self._shortcuts, ["<Control>question"]),
            ("ludusavi", lambda *_: backend.launch_original_gui(), []),
            ("quit", lambda *_: self.quit(), ["<Control>q"]),
        ):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", cb)
            self.add_action(action)
            if accels:
                self.set_accels_for_action(f"app.{name}", accels)
        self.set_accels_for_action("win.refresh", ["F5", "<Control>r"])
        self.set_accels_for_action("win.search", ["<Control>f"])
        self.set_accels_for_action("window.close", ["<Control>w"])

    def do_activate(self):
        window = self.get_active_window() or Window(self)
        window.present()

    def _preferences(self, *_):
        PreferencesDialog(self.get_active_window()).present(self.get_active_window())

    def _shortcuts(self, *_):
        dialog = Adw.ShortcutsDialog()
        for title, items in SHORTCUTS:
            section = Adw.ShortcutsSection(title=title)
            for item_title, accel in items:
                section.add(Adw.ShortcutsItem(title=item_title, accelerator=accel))
            dialog.add(section)
        dialog.present(self.get_active_window())

    def _about(self, *_):
        about = Adw.AboutDialog(
            application_name="Game Saves",
            application_icon=APP_ID,
            version=__version__,
            developer_name="KaleniG",
            comments="Back up and restore your PC game saves.\n"
                     "A GNOME front end for Ludusavi.",
            website="https://github.com/mtkennerly/ludusavi",
            license_type=Gtk.License.MIT_X11,
            developers=["KaleniG"],
        )
        about.add_credit_section("Built On", ["Ludusavi by Matthew T. Kennerly https://github.com/mtkennerly/ludusavi"])
        about.present(self.get_active_window())


def main():
    return Application().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
