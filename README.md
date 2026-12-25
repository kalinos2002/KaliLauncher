# KaliLauncher

An open-source Minecraft launcher for managing modded profiles across **CurseForge** and **Modrinth**.

The goal is compatibility: if a mod is blocked or missing on one platform, KaliLauncher looks for it on the other one (and on public GitHub releases), so your modpack keeps working.

> **Status: early / experimental.** Developed mainly on Windows. Linux packages are in .deb ant for arch in .zst. Tested on every os that im developing it (Virtual Machines).

## Features

- **Profiles** with mod loaders (Fabric, Forge, NeoForge, vanilla) and per-profile RAM and game settings.
- **Browse** mods and modpacks from CurseForge and Modrinth.
- **Import / export** modpacks.
- **Cross-platform mod resolution.** Automatic downloads try, in order:
  1. CurseForge
  2. Modrinth (exact version only)
  3. GitHub releases
  4. A "missing mods" list with actions
- **Missing mods screen.** For files that could not be fetched automatically you can open the official download page in a built-in browser window, look for another version, or skip.
- **Java handling.** The Java runtime required by a Minecraft version is downloaded from Mojang automatically.
- **Appearance.** Dark and light modes, custom accent colour, custom background image.
- **Languages.** English, Polish, German, Spanish, French, Japanese, Portuguese, Russian, Ukrainian and Chinese.

## Installation

### Windows

Build the executable (see below) or use a release build. Config, profiles and logs are stored in `Documents/KaliLauncher/`.

### Arch Linux / Debian / Ubuntu

Packages are built from `build_all.py` (or `linux/build_arch.sh` / `linux/build_deb.sh`). On first start the launcher creates a virtual environment in `~/.local/share/kalilauncher/venv` and installs its Python dependencies.

### Run from source

Requires **Python 3.10+**.

```
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux:   source .venv/bin/activate
pip install -r requirements.txt
python launcher.py
```

### Setting up for building

Add the build tools on top of the runtime ones:

```
pip install -r requirements-build.txt
```

`build_all.py` also installs `zstandard` on its own if it is missing.

Needs a desktop with Qt 6 system libraries (on Arch: `xcb-util-cursor`, `libxkbcommon-x11`, `xcb-util-wm`, `xcb-util-keysyms`, `mesa`, `fontconfig`, `freetype2`).

## CurseForge API key

Downloads from CurseForge require your own API key from the [CurseForge Console](https://console.curseforge.com/). Enter it in **Settings → CurseForge API key**. It is stored locally in `settings.json` and is never included in this repository.

## Command-line flags

| Flag | Effect |
|------|--------|
| `-log` | Writes `logs/latest.log` and `logs/minecraft.log` |
| `-download` | Writes `logs/downloads.log` (source and file of every download) |

## Building

| Command | Output |
|---------|--------|
| `python build_exe.py` | `dist/KaliLauncher.exe` (PyInstaller, single file) |
| `python build_all.py` | EXE, Windows zip, `.deb` and Arch `.pkg.tar.zst` in `dist/` |
| `linux/build_deb.sh` | `.deb` using `dpkg-deb` |
| `linux/build_arch.sh` | Arch package using `makepkg` |

## Legal note

KaliLauncher only downloads files that the platform API or a public GitHub release provides. When a file is blocked for automatic download, the launcher opens the official page in a browser window and you click the download yourself. The launcher does not bypass platform download restrictions.

## Contributing

Issues and pull requests are welcome. Please keep changes focused and test on the platform you changed.

## License

_TBD_ - add a `LICENSE` file before publishing.
