# Game Saves — a GNOME front end for Ludusavi

A GTK4 + libadwaita app for backing up and restoring PC game saves. All the real
work is done by [Ludusavi](https://github.com/mtkennerly/ludusavi), which this app
drives through its JSON CLI (`ludusavi backup|restore|backups --api`). It is not
a fork: Ludusavi updates come straight from nixpkgs, and this app only replaces
the window you look at.

Because the UI is built only from stock libadwaita widgets and its CSS variables,
it follows your accent colour, light/dark style, fonts, text scaling and display
scaling, and adapts to narrow windows.

## Features

- **Back Up** and **Restore** tabs: every game Ludusavi finds, with size, file
  count and status (New / Changed / Backed Up, Missing / Differs / Up to Date)
- Expand a game to see its save folder and files, and on the Restore tab to pick
  which backup version to restore
- A checkbox per game decides whether "Back Up All" / "Restore All" includes it
  (stored as `ignoredGames` in Ludusavi's own config)
- Back up or restore a single game from its row
- Search (just start typing), F5 to rescan
- Preferences: backup/restore folders, zip compression, how many backups to
  keep, game folders (Steam, Heroic, Lutris, Wine prefixes…)
- Cloud sync, custom games and redirects: "Open Ludusavi" in the menu opens
  Ludusavi's own window for the settings this app does not cover

Settings live in Ludusavi's `config.yaml`, so both apps and the `ludusavi` CLI
always agree.

## Run / develop

    nix run                      # build and run
    nix develop                  # shell with GTK, libadwaita, PyGObject, ludusavi
    python -m ludusavi_gnome.main

Set `LUDUSAVI=/path/to/ludusavi` to use a different Ludusavi binary.

## Use on NixOS

    inputs.ludusavi-gnome.url = "git+file:///home/kalenig/Projects/ludusavi-gnome";
    # then
    environment.systemPackages = [ inputs.ludusavi-gnome.packages.${pkgs.stdenv.hostPlatform.system}.default ];

After committing a change here, run `nix flake update ludusavi-gnome` in the
system config and rebuild.

## License

MIT
