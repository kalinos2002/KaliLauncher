#!/bin/sh
# Buduje pakiet Debian/Ubuntu: kalilauncher_1.0_all.deb (obok tego skryptu)
# Wymaga: dpkg-deb (pakiet dpkg). Instalacja: sudo apt install ./kalilauncher_1.0_all.deb
set -e
VERSION=1.0
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$HERE/.."
STAGE="$(mktemp -d)"
PKG="$STAGE/kalilauncher_${VERSION}_all"

install -dm755 "$PKG/DEBIAN" "$PKG/usr/share/kalilauncher" "$PKG/usr/bin" \
    "$PKG/usr/share/applications" "$PKG/usr/share/pixmaps"
cp -r "$ROOT/launcher.py" "$ROOT/ui" "$ROOT/lang" "$PKG/usr/share/kalilauncher/"
cp -r "$ROOT/config" "$PKG/usr/share/kalilauncher/config_default"
install -m755 "$HERE/kalilauncher.sh" "$PKG/usr/bin/kalilauncher"
install -m644 "$HERE/kalilauncher.desktop" "$PKG/usr/share/applications/kalilauncher.desktop"
install -m644 "$ROOT/ui/app_icon.png" "$PKG/usr/share/pixmaps/kalilauncher.png"

cat > "$PKG/DEBIAN/control" <<EOF
Package: kalilauncher
Version: $VERSION
Section: games
Priority: optional
Architecture: all
Maintainer: KalinosV <kalinosv@localhost>
Depends: python3, python3-venv, python3-pip, libxcb-cursor0, libxcb-image0, libxcb-render-util0, libxcb-keysyms1, libxcb-icccm4, libxcb-shape0, libxcb-xinerama0, libxcb-xkb1, libxkbcommon-x11-0, libxkbcommon0, libgl1, libegl1, libfontconfig1, libfreetype6, libdbus-1-3
Description: KaliLauncher - launcher Minecrafta z modami
 Launcher z pobieraniem modów z CurseForge i Modrinth.
 Zależności Pythona instalują się przy pierwszym uruchomieniu.
EOF

dpkg-deb --root-owner-group --build "$PKG" "$HERE/kalilauncher_${VERSION}_all.deb"
rm -rf "$STAGE"
echo "Gotowe: $HERE/kalilauncher_${VERSION}_all.deb"
