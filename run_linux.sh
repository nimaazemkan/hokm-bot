#!/usr/bin/env bash
# Hokm Club Bot launcher (Linux / macOS / Termux)
set -e
cd "$(dirname "$0")"

echo "=========================================================="
echo "   HOKM CLUB BOT  -  Miyaneh"
echo "=========================================================="

if ! command -v python3 >/dev/null 2>&1; then
    echo "[ERROR] python3 not found."
    echo "  Ubuntu/Debian:   sudo apt install python3 python3-pip"
    echo "  macOS:           brew install python"
    echo "  Android(Termux): pkg install python"
    exit 1
fi

echo "[1/2] Installing requirements..."
python3 -m pip install --quiet --upgrade pip || true
if ! python3 -m pip install --quiet -r requirements.txt; then
    echo "[warn] retrying with --break-system-packages ..."
    python3 -m pip install --quiet --break-system-packages -r requirements.txt
fi
echo "      Done."

if command -v termux-wake-lock >/dev/null 2>&1; then
    termux-wake-lock || true
    echo "      Termux: wake lock enabled."
fi

echo
echo "[2/2] Starting the bot - press Ctrl+C to stop"
echo "=========================================================="
exec python3 -u bot.py
