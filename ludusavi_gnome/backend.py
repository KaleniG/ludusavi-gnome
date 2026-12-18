"""Talks to the `ludusavi` CLI through its machine-readable `--api` mode.

Every call is asynchronous (Gio.Subprocess) so the UI never blocks, and every
callback receives `(data, error)` where exactly one of them is set.
"""

import json
import os

from gi.repository import Gio, GLib

# The Nix package puts the matching ludusavi on PATH; LUDUSAVI overrides it.
LUDUSAVI = os.environ.get("LUDUSAVI", "ludusavi")


class LudusaviError(Exception):
    pass


def _run(args, callback, parse_json=True):
    argv = [LUDUSAVI, *args]
    try:
        proc = Gio.Subprocess.new(
            argv,
            Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_PIPE,
        )
    except GLib.Error as e:
        err = LudusaviError(f"Could not start Ludusavi: {e.message}")
        GLib.idle_add(lambda: callback(None, err) and False)
        return

    def finished(p, result):
        try:
            _ok, out, err = p.communicate_utf8_finish(result)
        except GLib.Error as e:
            callback(None, LudusaviError(e.message))
            return
        if not parse_json:
            if p.get_successful():
                callback(out.strip(), None)
            else:
                callback(None, LudusaviError(_last_lines(err)))
            return
        # A partial failure (some games failed) still exits non-zero but prints
        # valid JSON, so prefer the JSON whenever there is some.
        try:
            callback(json.loads(out), None)
        except (json.JSONDecodeError, TypeError):
            callback(None, LudusaviError(_last_lines(err) or _last_lines(out) or "Ludusavi failed"))

    proc.communicate_utf8_async(None, None, finished)


def _last_lines(text, n=6):
    lines = [l for l in (text or "").strip().splitlines() if l.strip()]
    return "\n".join(lines[-n:])


def _games(games):
    # `--` so a title starting with "-" is never read as an option.
    return ["--", *games] if games else []


def scan(mode, callback):
    """Preview what a backup / restore would do. mode: "backup" | "restore"."""
    _run([mode, "--preview", "--api"], callback)


def backup(games, callback):
    _run(["backup", "--force", "--api", *_games(games)], callback)


def restore(games, callback, backup_id=None):
    args = ["restore", "--force", "--api"]
    if backup_id is not None:
        args += ["--backup", backup_id]
    _run(args + _games(games), callback)


def list_backups(callback):
    _run(["backups", "--api"], callback)


def config_path_sync():
    """Path of ludusavi's config.yaml (fast, so called synchronously)."""
    try:
        ok, out, err, status = GLib.spawn_sync(
            None, [LUDUSAVI, "config", "path"], None,
            GLib.SpawnFlags.SEARCH_PATH, None,
        )
        if ok and status == 0:
            return out.decode().strip()
    except GLib.Error:
        pass
    return os.path.join(GLib.get_user_config_dir(), "ludusavi", "config.yaml")


def launch_original_gui():
    Gio.Subprocess.new([LUDUSAVI, "gui"], Gio.SubprocessFlags.NONE)
