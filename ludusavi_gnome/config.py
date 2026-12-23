"""Reads and edits ludusavi's own config.yaml, so both apps share one setup.

Only the keys this app exposes are touched; everything else round-trips as-is.
The file is re-read before every change in case ludusavi rewrote it meanwhile.
"""

import os

import yaml

from . import backend

# store id -> label, in the order ludusavi's own GUI shows them
STORES = {
    "steam": "Steam",
    "heroic": "Heroic",
    "lutris": "Lutris",
    "legendary": "Legendary",
    "gog": "GOG",
    "gogGalaxy": "GOG Galaxy",
    "epic": "Epic",
    "ea": "EA",
    "origin": "Origin",
    "uplay": "Ubisoft Connect",
    "prime": "Prime Gaming",
    "microsoft": "Microsoft",
    "otherWine": "Other Wine prefix",
    "otherLinux": "Other (Linux)",
    "otherHome": "Other home folder",
    "otherWindows": "Other (Windows)",
    "otherMac": "Other (Mac)",
    "other": "Other",
}


class Config:
    def __init__(self):
        self.path = backend.config_path_sync()

    def _load(self):
        try:
            with open(self.path, encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        except FileNotFoundError:
            return {}

    def snapshot(self):
        """The whole config, to compare with a later one; None if it can't be read."""
        try:
            return self._load()
        except (OSError, yaml.YAMLError):
            return None

    def _save(self, data):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("---\n")
            yaml.safe_dump(data, f, sort_keys=False, allow_unicode=True)
        os.replace(tmp, self.path)

    def _edit(self, fn):
        data = self._load()
        fn(data)
        self._save(data)

    def _get(self, *keys, default=None):
        node = self._load()
        for k in keys:
            if not isinstance(node, dict) or k not in node:
                return default
            node = node[k]
        return default if node is None else node

    def _set(self, value, *keys):
        def fn(data):
            node = data
            for k in keys[:-1]:
                if not isinstance(node.get(k), dict):
                    node[k] = {}
                node = node[k]
            node[keys[-1]] = value
        self._edit(fn)

    # ---- locations -------------------------------------------------------
    def folder(self, mode):
        return self._get(mode, "path", default="")

    def set_folder(self, mode, path):
        self._set(path, mode, "path")

    # ---- per-game toggles ------------------------------------------------
    def ignored(self, mode):
        return set(self._get(mode, "ignoredGames", default=[]))

    def set_ignored(self, mode, game, ignored):
        current = self.ignored(mode)
        current.add(game) if ignored else current.discard(game)
        self._set(sorted(current), mode, "ignoredGames")

    # ---- backup format / retention -------------------------------------
    def zip_format(self):
        return self._get("backup", "format", "chosen", default="simple") == "zip"

    def set_zip_format(self, enabled):
        self._set("zip" if enabled else "simple", "backup", "format", "chosen")

    def retention(self, kind):
        return int(self._get("backup", "retention", kind, default=1 if kind == "full" else 0))

    def set_retention(self, kind, value):
        self._set(int(value), "backup", "retention", kind)

    # ---- roots -------------------------------------------------------
    def roots(self):
        return [r for r in self._get("roots", default=[]) if isinstance(r, dict)]

    def add_root(self, store, path):
        def fn(data):
            roots = data.get("roots") or []
            if not any(r.get("path") == path and r.get("store") == store for r in roots):
                roots.append({"store": store, "path": path})
            data["roots"] = roots
        self._edit(fn)

    def remove_root(self, index):
        def fn(data):
            roots = data.get("roots") or []
            if 0 <= index < len(roots):
                roots.pop(index)
            data["roots"] = roots
        self._edit(fn)
