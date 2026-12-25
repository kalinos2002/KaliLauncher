# KaliLauncher

Launcher Minecrafta z modami (PySide6 / Qt Quick). Pobiera mody z CurseForge i Modrinth.

## Uruchamianie ze źródeł

    pip install PySide6 requests pillow minecraft-launcher-lib==8.0
    python launcher.py

Flagi: `-log` (log do logs/latest.log i logs/minecraft.log), `-download` (log pobierania do logs/downloads.log).

## Budowanie

- `python build_exe.py` - KaliLauncher.exe (PyInstaller, jeden plik)
- `python build_all.py` - EXE, zip Windows, .deb i pakiet Arch (.pkg.tar.zst)
- `linux/build_deb.sh`, `linux/build_arch.sh` - wersje z narzędziami systemowymi

## Klucz CurseForge

Ustawiany w Ustawieniach launchera (zapisywany w settings.json, pole `cf_key`). W repo jest pusty.
