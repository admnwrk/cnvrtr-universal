# Cnvrtr Universal

🇬🇧 [English version](README.md)

Wandelt PDFs und Bilder, auch Scans ohne Textebene, in bearbeitbare Dokumente um (DOCX, RTF, ODT). Läuft unter Windows, macOS und Linux. Die Umwandlung läuft vollständig auf deinem Rechner; nur das Laden weiterer Texterkennungs-Sprachen nutzt das Netz. Eine KI-Anbindung gibt es bewusst nicht.

**Status: Vorabversion.** Was sich in jeder Version geändert hat, steht im [Changelog](CHANGELOG.md), ausführlich in [docs/releases/](docs/releases/).

- **Webseite:** [adminwerk.com/programme/cnvrtr](https://adminwerk.com/programme/cnvrtr/)
- **Selbst bauen:** [docs/BUILD.md](docs/BUILD.md)
- **Technik-Spike und Messwerte:** [spike/ERGEBNISSE.md](spike/ERGEBNISSE.md), Abhängigkeiten mit `uv sync --group bench`

## Download

Die Links zeigen immer auf die neueste Version.

| System | Installer |
|---|---|
| Windows 10/11 (x64) | [Setup (.exe)](https://github.com/admnwrk/cnvrtr-universal/releases/latest/download/Cnvrtr-Universal-Windows-x64-Setup.exe) · [MSI](https://github.com/admnwrk/cnvrtr-universal/releases/latest/download/Cnvrtr-Universal-Windows-x64.msi) |
| Linux (x86_64) | [Debian/Ubuntu (.deb)](https://github.com/admnwrk/cnvrtr-universal/releases/latest/download/Cnvrtr-Universal-Linux-amd64.deb) · [AppImage](https://github.com/admnwrk/cnvrtr-universal/releases/latest/download/Cnvrtr-Universal-Linux-x86_64.AppImage) |
| macOS (Apple Silicon) | [DMG](https://github.com/admnwrk/cnvrtr-universal/releases/latest/download/Cnvrtr-Universal-macOS-arm64.dmg), mit Developer ID signiert und von Apple notarisiert |

Prüfsummen: [SHA256SUMS](https://github.com/admnwrk/cnvrtr-universal/releases/latest/download/SHA256SUMS) · ältere Versionen: [alle Releases](https://github.com/admnwrk/cnvrtr-universal/releases)

**Auf dem Mac ist die native App die bessere Wahl:** [Cnvrtr für macOS](https://adminwerk.com/programme/cnvrtr/macos/) nutzt Apples eigene Texterkennung (Vision), ist kleiner und fügt sich besser in macOS ein. Der macOS-Build hier ist für alle gedacht, die Cnvrtr Universal schon von Windows oder Linux kennen und dieselbe App auf dem Mac nutzen wollen. Unterstützer-Codes gelten in beiden.

## Funktionen

- PDFs mit Textebene werden direkt gelesen, Scans und Bilder (PNG, JPEG, TIFF, BMP) per Texterkennung mit Tesseract
- Ausgabe als DOCX, RTF oder ODT, mit Überschriften sowie fett, kursiv und unterstrichen je Wort
- Tabellen mit sichtbaren Linien werden zu echten Tabellen, auch mit verbundenen Zellen
- Laufende Kopfzeilen und Seitenzahlen werden entfernt, Zeilen zu Absätzen zusammengefügt
- Stapelverarbeitung, mehrere Dateien zu einem Dokument, PDFs zusammenführen
- Seitenformat automatisch erkannt oder von Hand gewählt, Word-Vorlagen (.docx/.dotx) für Formatvorlagen
- Oberfläche auf Deutsch, Englisch, Französisch, Spanisch und Italienisch

## Sprachen der Texterkennung

| | Sprachen |
|---|---|
| **Mitgeliefert** (funktionieren ohne Internet) | Deutsch, Englisch, Französisch, Spanisch, Italienisch |
| **Nachladbar** unter Einstellungen → Text | Portugiesisch, Niederländisch, Polnisch, Türkisch, Russisch, Japanisch, Chinesisch (vereinfacht) |

Nachgeladene Sprachdateien kommen aus dem Repository [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) (Tag 4.1.0). Jede Datei wird vor der Nutzung gegen eine feste SHA-256-Prüfsumme geprüft; passt sie nicht, wird sie verworfen.

## Aufbau

| Ordner | Inhalt |
|---|---|
| `engine/` | Python-Engine, auch einzeln per Kommandozeile nutzbar |
| `app/` | Tauri-Oberfläche |
| `setup/` | Einrichtung der Build-Tools je System |
| `scripts/` | Build und Release |
| `tests/` | Tests für Layout, Tabellen, Umlaute und Härtung |

## Lizenz

MIT-Lizenz mit ausdrücklichem Haftungsausschluss, siehe [LICENSE](LICENSE). Die Nutzung erfolgt auf eigenes Risiko. In der App steht der Text unter Hilfe → Über Cnvrtr → Lizenz.

Die Lizenzen der Bestandteile stehen im Installer in `THIRD_PARTY_LICENSES.txt`.
