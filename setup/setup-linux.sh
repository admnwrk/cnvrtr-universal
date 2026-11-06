#!/usr/bin/env bash
# Richtet Linux zum Bauen ein (apt, dnf, pacman). Fragt vor jeder Installation nach. Optionen: --check, --yes
set -u
source "$(dirname "$0")/common.sh"
refresh_path
echo "Cnvrtr Universal: Einrichtung für Linux ($(uname -m))"
echo "Es wird nichts ohne deine Zustimmung installiert."
[ "$(id -u)" = 0 ] && { echo "Bitte nicht mit sudo starten; das Skript fragt selbst, wenn nötig." >&2; exit 2; }

if have apt-get; then
  PM=apt; PKGS="build-essential curl wget file pkg-config patchelf libssl-dev libdbus-1-dev libxdo-dev libgtk-3-dev libwebkit2gtk-4.1-dev librsvg2-dev libayatana-appindicator3-dev tesseract-ocr"
  CHECK() { dpkg -s "$1" >/dev/null 2>&1; }
  INSTALL="sudo apt-get update && sudo apt-get install -y"
elif have dnf; then
  PM=dnf; PKGS="gcc gcc-c++ make curl wget file pkgconf-pkg-config patchelf openssl-devel dbus-devel libxdo-devel gtk3-devel webkit2gtk4.1-devel librsvg2-devel libappindicator-gtk3-devel tesseract"
  CHECK() { rpm -q "$1" >/dev/null 2>&1; }
  INSTALL="sudo dnf install -y"
elif have pacman; then
  PM=pacman; PKGS="base-devel curl wget file patchelf openssl dbus xdotool gtk3 webkit2gtk-4.1 librsvg libappindicator-gtk3 tesseract tesseract-data-eng"
  CHECK() { pacman -Qi "$1" >/dev/null 2>&1 || pacman -Qg "$1" >/dev/null 2>&1; }
  INSTALL="sudo pacman -S --needed --noconfirm"
else
  echo "Kein unterstützter Paketmanager gefunden (apt, dnf, pacman). Siehe docs/BUILD.md." >&2; exit 2
fi

ABSENT=""
for pkg in $PKGS; do CHECK "$pkg" || ABSENT="$ABSENT $pkg"; done
if [ -z "$ABSENT" ]; then ok "Systempakete ($PM)"
else offer "Systempakete ($PM):$ABSENT" "Compiler, WebView-Bibliotheken für die Oberfläche und Tesseract" \
  "Paketquellen deiner Distribution" "je Paket verschieden, nur Tesseract und seine Bibliotheken kommen ins Produkt" ja "$INSTALL$ABSENT"; fi

common_tools
summary
