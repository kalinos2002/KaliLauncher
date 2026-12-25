"""Buduje KaliLauncher.exe (PyInstaller, tryb onefile) - jeden plik, bez folderów obok.

Uruchomienie (w katalogu z launcher.py):
    pip install pyinstaller pillow requests minecraft-launcher-lib==8.0 PySide6
    python build_exe.py

Wynik: dist/KaliLauncher.exe (ui/ i lang/ wewnątrz pliku).
Cały folder config/ (w tym klucz CurseForge i ustawienia) jest wbudowany w EXE jako
domyślny i kopiowany przy pierwszym uruchomieniu do Dokumentów/KaliLauncher/config.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
DIST = ROOT / "dist"  # tu powstaje KaliLauncher.exe
DEFAULTS = BUILD / "config_default"


def step(text):
    print(f"\n== {text}")


def make_icon():
    step("Ikona .ico z ui/app_icon.png")
    BUILD.mkdir(parents=True, exist_ok=True)
    img = Image.open(ROOT / "ui" / "app_icon.png").convert("RGBA")
    ico = BUILD / "app.ico"
    img.save(ico, sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    return ico


def make_defaults():
    """Cały config/ (klucz CF, ustawienia, cache, ikonki) trafia do EXE jako domyślny.
    Przy pierwszym uruchomieniu kopiuje się do Dokumentów/KaliLauncher/config."""
    step("Domyślne pliki config (cały folder config/)")
    shutil.rmtree(DEFAULTS, ignore_errors=True)
    src = ROOT / "config"
    if src.is_dir():
        shutil.copytree(src, DEFAULTS)
        print("  pliki:", ", ".join(sorted(p.name for p in src.iterdir())))


def run_pyinstaller(ico):
    step("PyInstaller (onedir)")
    sep = os.pathsep  # ';' na Windows
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--noconsole",
        "--name", "KaliLauncher",
        "--icon", str(ico),
        "--distpath", str(ROOT / "dist"),
        "--workpath", str(BUILD / "work"),
        "--specpath", str(BUILD),
        "--add-data", f"{DEFAULTS}{sep}config_default",
        "--add-data", f"{ROOT / 'ui'}{sep}ui",
        "--add-data", f"{ROOT / 'lang'}{sep}lang",
        "--collect-all", "PySide6",
        str(ROOT / "launcher.py"),
    ]
    subprocess.run(cmd, check=True, cwd=ROOT)


def main():
    if not (ROOT / "launcher.py").is_file():
        sys.exit("Brak launcher.py obok build_exe.py")
    shutil.rmtree(DIST / "KaliLauncher", ignore_errors=True)
    (DIST / "KaliLauncher.exe").unlink(missing_ok=True)
    ico = make_icon()
    make_defaults()
    run_pyinstaller(ico)
    print(f"\nGotowe: {DIST / 'KaliLauncher.exe'}")
    print("Konfiguracja EXE trafi do Dokumentów/KaliLauncher/config przy pierwszym uruchomieniu.")
    print("Uwaga: w EXE jest klucz CurseForge, nie udostępniaj pliku dalej.")


if __name__ == "__main__":
    main()
