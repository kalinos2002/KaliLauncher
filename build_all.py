"""Buduje wszystko z Windowsa, bez WSL:
  1. KaliLauncher.exe (PyInstaller) + dist/KaliLauncher-windows.zip
  2. kalilauncher_1.0_all.deb (Debian/Ubuntu) - czysty Python, bez dpkg-deb
  3. kalilauncher-1.0-1-any.pkg.tar.zst (Arch) - czysty Python, wymaga: pip install zstandard

Uruchomienie (w katalogu z launcher.py):
    pip install pyinstaller pillow requests minecraft-launcher-lib==8.0 PySide6 zstandard
    python build_all.py            # wszystko
    python build_all.py --no-exe   # tylko pakiety Linuksa

Wyniki: dist/KaliLauncher-windows.zip, dist/packages/*.deb, dist/packages/*.pkg.tar.zst
Pakiet Arch i .deb nie były testowane na prawdziwej instalacji (tylko poprawność struktury).
"""
import gzip
import io
import sys
import tarfile
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LINUX = ROOT / "linux"
DIST = ROOT / "dist"
PKG_OUT = DIST / "packages"
VERSION = "1.0"
NOW = int(time.time())


def linux_files():
    """(źródło, ścieżka w pakiecie, tryb) - ten sam układ co w linux/build_deb.sh."""
    yield ROOT / "launcher.py", "usr/share/kalilauncher/launcher.py", 0o644
    for name in ("ui", "lang"):
        for f in sorted((ROOT / name).rglob("*")):
            if f.is_file():
                yield f, f"usr/share/kalilauncher/{f.relative_to(ROOT).as_posix()}", 0o644
    # config/ jako domyślny (kopiowany do Dokumentów przy pierwszym starcie)
    for f in sorted((ROOT / "config").rglob("*")):
        if f.is_file():
            rel = f.relative_to(ROOT / "config").as_posix()
            yield f, f"usr/share/kalilauncher/config_default/{rel}", 0o644
    yield LINUX / "kalilauncher.sh", "usr/bin/kalilauncher", 0o755
    yield LINUX / "kalilauncher.desktop", "usr/share/applications/kalilauncher.desktop", 0o644
    yield ROOT / "ui" / "app_icon.png", "usr/share/pixmaps/kalilauncher.png", 0o644


CONTROL = f"""Package: kalilauncher
Version: {VERSION}
Section: games
Priority: optional
Architecture: all
Maintainer: KalinosV <kalinosv@localhost>
Depends: python3, python3-venv, python3-pip, libxcb-cursor0, libxcb-image0, libxcb-render-util0, libxcb-keysyms1, libxcb-icccm4, libxcb-shape0, libxcb-xinerama0, libxcb-xkb1, libxkbcommon-x11-0, libxkbcommon0, libgl1, libegl1, libfontconfig1, libfreetype6, libdbus-1-3
Installed-Size: {{size}}
Description: KaliLauncher - launcher Minecrafta z modami
 Launcher z pobieraniem modów z CurseForge i Modrinth.
 Zależności Pythona instalują się przy pierwszym uruchomieniu.
"""


def tar_gz_bytes(entries):
    """entries: lista (nazwa w archiwum, bajty, tryb)."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", format=tarfile.GNU_FORMAT) as tar:
        for name, data, mode in entries:
            info = tarfile.TarInfo(name)
            info.mode, info.mtime = mode, NOW
            info.uid = info.gid = 0
            info.uname = info.gname = "root"
            if name.endswith("/"):  # wpis katalogu - dpkg wymaga katalogów nadrzędnych w archiwum
                info.type = tarfile.DIRTYPE
                tar.addfile(info)
            else:
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def ar_bytes(members):
    """Format GNU ar, w którym zapisany jest plik .deb."""
    out = bytearray(b"!<arch>\n")
    for name, data, _mode in members:
        header = f"{name + '/':<16}{NOW:<12}{0:<6}{0:<6}{'100644':<8}{len(data):<10}`\n"
        out += header.encode("ascii") + data
        if len(data) % 2:
            out += b"\n"
    return bytes(out)


def build_deb():
    print("\n== .deb (czysty Python)")
    files = list(linux_files())
    data_entries = []
    dirs = set()
    for src, arc, mode in files:
        parts = arc.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            dirs.add("/".join(parts[:i]))
    for d in sorted(dirs):
        data_entries.append(("./" + d + "/", b"", 0o755))
    data_entries += [("./" + arc, src.read_bytes(), mode) for src, arc, mode in files]
    installed = sum(len(d) for _, d, _ in data_entries) // 1024
    control = CONTROL.format(size=installed).encode("utf-8")
    data_tgz = tar_gz_bytes(data_entries)
    control_tgz = tar_gz_bytes([("./control", control, 0o644)])
    deb = ar_bytes([("debian-binary", b"2.0\n", 0o644),
                    ("control.tar.gz", control_tgz, 0o644),
                    ("data.tar.gz", data_tgz, 0o644)])
    PKG_OUT.mkdir(parents=True, exist_ok=True)
    out = PKG_OUT / f"kalilauncher_{VERSION}_all.deb"
    out.write_bytes(deb)
    print("  ", out)
    return out


def build_arch():
    print("\n== Arch .pkg.tar.zst (czysty Python, niesprawdzony w pacman)")
    try:
        import zstandard
    except ImportError:
        import subprocess
        print("   brak zstandard - instaluję przez pip")
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "zstandard"], check=False)
        try:
            import zstandard
        except ImportError:
            print("   NIE ZBUDOWANO Arch: nie udało się zainstalować zstandard (pip install zstandard)")
            return None
    files = list(linux_files())
    size = sum(src.stat().st_size for src, _, _ in files)
    pkginfo = (
        "pkgname = kalilauncher\n"
        f"pkgbase = kalilauncher\n"
        f"pkgver = {VERSION}-1\n"
        "pkgdesc = KaliLauncher - launcher Minecrafta z modami\n"
        f"builddate = {NOW}\n"
        "packager = KalinosV\n"
        f"size = {size}\n"
        "arch = any\n"
        "license = custom\n"
        "depend = python\n"
        "depend = python-pip\n"
        "depend = xcb-util-cursor\n"
        "depend = xcb-util-image\n"
        "depend = xcb-util-renderutil\n"
        "depend = xcb-util-wm\n"
        "depend = xcb-util-keysyms\n"
        "depend = libxkbcommon-x11\n"
        "depend = mesa\n"
        "depend = fontconfig\n"
        "depend = freetype2\n"
        "depend = dbus\n"
    ).encode("utf-8")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.PAX_FORMAT) as tar:
        info = tarfile.TarInfo(".PKGINFO")
        info.size, info.mode, info.mtime = len(pkginfo), 0o644, NOW
        tar.addfile(info, io.BytesIO(pkginfo))
        for src, arc, mode in files:
            data = src.read_bytes()
            info = tarfile.TarInfo(arc)
            info.size, info.mode, info.mtime = len(data), mode, NOW
            tar.addfile(info, io.BytesIO(data))
    compressed = zstandard.ZstdCompressor(level=10).compress(buf.getvalue())
    PKG_OUT.mkdir(parents=True, exist_ok=True)
    out = PKG_OUT / f"kalilauncher-{VERSION}-1-any.pkg.tar.zst"
    out.write_bytes(compressed)
    print("  ", out)
    return out


def build_windows_zip():
    print("\n== Paczka Windows (zip z EXE)")
    src = DIST / "KaliLauncher"
    out = DIST / "KaliLauncher-windows.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(src.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(DIST).as_posix())
    print("  ", out)


def main():
    if "--no-exe" not in sys.argv:
        from build_exe import main as build_exe_main
        build_exe_main()
        build_windows_zip()
    build_deb()
    build_arch()
    print("\nGotowe.")


if __name__ == "__main__":
    main()
