# Cnvrtr Universal selbst bauen

Diese Anleitung führt dich von einem frischen Rechner bis zum fertigen Installer. Gebaut wird immer für das System, auf dem du gerade arbeitest: den Windows-Installer also unter Windows.

| | Windows 10/11 | macOS | Linux |
|---|---|---|---|
| **Ergebnis** | `.exe`, `.msi` | `.dmg` | `.deb`, `.AppImage` |
| **Freier Speicher** | ca. 15 GB | ca. 10 GB | ca. 8 GB |
| **Administratorrechte** | ja, für einzelne Tools | ja, für Homebrew und Xcode-Tools, falls sie fehlen | ja, für Systempakete |
| **Testweise gebaut** | noch nicht | ja, Apple Silicon | noch nicht |

Du brauchst außerdem Git und Internetzugang. Der Zugriff auf das Repo auf `git.example.org` muss eingerichtet sein.

## Was installiert wird

Die Setup-Skripte zeigen vor jedem fehlenden Tool Zweck, Quelle, Lizenz, nötige Rechte und den genauen Befehl. Installiert wird nur nach deinem **Ja**. Ohne Zustimmung bleibt das System unverändert.

| Tool | Wofür | Lizenz | Kommt in den Installer? |
|---|---|---|---|
| uv | Python und Abhängigkeiten | MIT/Apache-2.0 | nein, aber das Python, das es bereitstellt |
| Rust, Tauri CLI | App-Hülle, Installer | MIT/Apache-2.0 | nur kompilierte Teile |
| Tesseract | OCR | Apache-2.0 | ja |
| Windows: VS Build Tools | C++-Compiler | Microsoft, proprietär | nein |
| Windows: WebView2 | Anzeige der Oberfläche | Microsoft, proprietär | nein, Bestandteil von Windows |
| macOS: Xcode Command Line Tools | Compiler | Apple, proprietär | nein |
| macOS: Homebrew | liefert Tesseract | BSD-2-Clause | nein |
| Linux: Systempakete | Compiler, WebKitGTK | je Paket | nein, außer Tesseract und seine Bibliotheken |

## Windows

Alle Befehle laufen in einer **normalen PowerShell**, nicht „Als Administrator“. Für Schritte mit erhöhten Rechten erscheint ein Windows-Dialog (UAC), den du bestätigen musst.

**1. Git installieren und das Projekt holen.**

```powershell
winget install --id Git.Git -e
```

Schließe danach die PowerShell, öffne eine neue und führe aus:

```powershell
git clone https://github.com/admnwrk/cnvrtr-universal.git
cd cnvrtr-universal
```

Falls `winget` fehlt: Installiere „App Installer“ aus dem Microsoft Store.

**2. Tools einrichten.**

```powershell
powershell -ExecutionPolicy Bypass -File setup\setup-windows.ps1
```

`-ExecutionPolicy Bypass` gilt nur für diesen Aufruf und ändert keine Einstellung dauerhaft. Die Visual Studio Build Tools belegen rund 4 GB und brauchen bis zu 30 Minuten.

**3. Neue PowerShell öffnen und bauen.** Beim ersten Mal dauert das 10 bis 20 Minuten.

```powershell
uv sync
uv run python scripts\build.py
```

**4. Ergebnis:** Die Installer liegen in `dist\`.

**Von Hand statt per Skript:** Installiere die Build Tools mit dem Workload „Desktop development with C++“, dann per `winget` die Pakete `astral-sh.uv`, `Rustlang.Rustup` und `UB-Mannheim.TesseractOCR`. Anschließend: `cargo install tauri-cli --version "^2" --locked`.

## macOS

**1. Projekt holen.** Fehlt Git, bietet macOS beim ersten Aufruf die Xcode-Tools an.

```bash
git clone https://github.com/admnwrk/cnvrtr-universal.git
```

```bash
cd cnvrtr-universal
```

**2. Tools einrichten.** Nicht mit `sudo` starten.

```bash
./setup/setup-macos.sh
```

Die Xcode-Tools öffnen einen eigenen Dialog. Starte das Skript danach noch einmal. Homebrew fragt nach deinem Passwort.

**3. Neues Terminal öffnen und bauen.**

```bash
uv sync && uv run python scripts/build.py
```

**4. Ergebnis:** Der Installer liegt in `dist/`.

**Von Hand statt per Skript:** `xcode-select --install`, Homebrew von [brew.sh](https://brew.sh), `brew install tesseract`, dann uv und Rust wie unter Linux, zuletzt `cargo install tauri-cli --version "^2" --locked`.

## Linux

Unterstützt werden Paketmanager `apt`, `dnf` und `pacman`. Empfohlen ist **Ubuntu 22.04** oder neuer: Ein auf einem älteren System gebauter Installer läuft in der Regel auch auf neueren, umgekehrt oft nicht.

**1. Git installieren und das Projekt holen.** Beispiel für Ubuntu und Debian:

```bash
sudo apt-get install -y git
```

```bash
git clone https://github.com/admnwrk/cnvrtr-universal.git
```

```bash
cd cnvrtr-universal
```

**2. Tools einrichten.** Nicht mit `sudo` starten; das Skript nutzt `sudo` nur für die Systempakete und zeigt den Befehl vorher an.

```bash
./setup/setup-linux.sh
```

**3. Neues Terminal öffnen und bauen.**

```bash
uv sync && uv run python scripts/build.py
```

**4. Ergebnis:** Die Installer liegen in `dist/`.

**Von Hand statt per Skript:** Die Paketliste steht am Anfang von `setup/setup-linux.sh`. Danach uv (`curl -LsSf https://astral.sh/uv/install.sh | sh`), Rust ([rustup.rs](https://rustup.rs)) und `cargo install tauri-cli --version "^2" --locked`.

## Optionen der Setup-Skripte

| | macOS, Linux | Windows |
|---|---|---|
| Nur prüfen, nichts installieren | `--check` | `-Check` |
| Alle Rückfragen mit Ja beantworten | `--yes` | `-Yes` |

Die Skripte lassen sich beliebig oft starten. Vorhandene Tools werden nicht erneut installiert oder aktualisiert.

## Häufige Probleme

| Meldung | Lösung |
|---|---|
| `uv`, `cargo` oder `tauri` wird nicht gefunden | Neues Terminal öffnen, damit der aktualisierte Pfad gilt |
| uv: `Permission denied` unter `~/.cache/uv` | Der Cache gehört `root`, weil uv einmal mit `sudo` lief. Beheben mit `sudo chown -R "$(id -un)" ~/.cache/uv` |
| `Tesseract fehlt` | Setup-Skript erneut ausführen |
| Windows: `link.exe not found` | Build Tools mit C++-Workload fehlen, Setup-Skript erneut ausführen |
| Linux: `webkit2gtk-4.1` nicht gefunden | Distribution ist zu alt; Ubuntu 22.04 oder neuer verwenden |
| Linux: AppImage-Schritt scheitert | Paket `libfuse2` installieren |
| Windows SmartScreen oder macOS Gatekeeper warnt | Der Installer ist nicht signiert, siehe [RELEASE.md](RELEASE.md) |

Nicht signierte Installer: Unter Windows „Weitere Informationen“ und „Trotzdem ausführen“. Unter macOS Rechtsklick auf die App und „Öffnen“, bei neueren Versionen unter Systemeinstellungen, „Datenschutz & Sicherheit“, „Dennoch öffnen“.
