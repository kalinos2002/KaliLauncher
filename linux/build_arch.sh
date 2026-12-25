#!/bin/sh
# Buduje pakiet Arch: kalilauncher-1.0-1-any.pkg.tar.zst (obok tego skryptu)
# Wymaga: base-devel (makepkg). Opcja -s instaluje brakujące zależności.
set -e
cd "$(dirname "$0")"
export KALI_HERE="$(pwd)"
export KALI_ROOT="$(cd .. && pwd)"
makepkg -f -s --noconfirm
ls -1 kalilauncher-*.pkg.tar.zst
echo "Instalacja: sudo pacman -U kalilauncher-*.pkg.tar.zst"
