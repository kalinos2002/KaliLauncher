#!/bin/sh
# KaliLauncher - uruchamianie z pakietu (Arch / Debian).
# Przy pierwszym uruchomieniu tworzy venv w ~/.local/share/kalilauncher/venv
# i instaluje zależności (PySide6 itd.). Dane użytkownika: ~/Documents/KaliLauncher
# (tak samo jak w wersji EXE; folder profili można zmienić w ustawieniach).
APP=/usr/share/kalilauncher
VENV="${XDG_DATA_HOME:-$HOME/.local/share}/kalilauncher/venv"

if [ ! -x "$VENV/bin/python" ]; then
    echo "Pierwsze uruchomienie: instaluję zależności w $VENV (to może chwilę potrwać)" >&2
    python3 -m venv "$VENV" || exit 1
    "$VENV/bin/pip" install --upgrade pip >/dev/null || exit 1
    "$VENV/bin/pip" install PySide6 requests pillow minecraft-launcher-lib==8.0 || exit 1
fi

KALI_INSTALLED=1 exec "$VENV/bin/python" "$APP/launcher.py" "$@"
