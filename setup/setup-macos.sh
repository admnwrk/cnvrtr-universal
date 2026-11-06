#!/usr/bin/env bash
# Richtet macOS zum Bauen ein. Fragt vor jeder Installation nach. Optionen: --check, --yes
set -u
source "$(dirname "$0")/common.sh"
refresh_path
echo "Cnvrtr Universal: Einrichtung für macOS ($(uname -m))"
echo "Es wird nichts ohne deine Zustimmung installiert."
[ "$(id -u)" = 0 ] && { echo "Bitte nicht mit sudo starten; das Skript fragt selbst, wenn nötig." >&2; exit 2; }

if xcode-select -p >/dev/null 2>&1; then ok "Xcode Command Line Tools"
else offer "Xcode Command Line Tools" "Compiler und Linker von Apple; öffnet einen Systemdialog, danach das Skript erneut starten" \
  "Apple" "Apple-Lizenz (proprietär, nur Werkzeug, nicht im Produkt)" ja "xcode-select --install"; fi

if have brew; then ok "Homebrew"
else offer "Homebrew" "Paketmanager, liefert Tesseract" "https://brew.sh" "BSD-2-Clause" ja \
  '/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'; fi

if have tesseract; then ok "Tesseract"
elif have brew || [ "$CHECK_ONLY" = 1 ]; then offer "Tesseract" "OCR-Engine, wird in die App kopiert" "Homebrew" "Apache-2.0" nein "brew install tesseract"
else SKIPPED+=("Tesseract (braucht Homebrew)"); fi

common_tools
summary
