# Cnvrtr Universal

🇬🇧 [English version](README.md)

Wandelt PDFs und Bilder, auch Scans ohne Textebene, in bearbeitbare Dokumente um (DOCX, RTF, ODT). Läuft unter Windows, macOS und Linux. Die Umwandlung läuft vollständig auf deinem Rechner; nur das Laden weiterer Texterkennungs-Sprachen nutzt das Netz. Eine KI-Anbindung gibt es bewusst nicht.

**Status: Vorabversion.** Was sich in jeder Version geändert hat, steht im [Changelog](CHANGELOG.md), ausführlich in [docs/releases/](docs/releases/).

- **Installer laden:** [Releases](https://github.com/admnwrk/cnvrtr-universal/releases)
- **Selbst bauen:** [docs/BUILD.md](docs/BUILD.md)
- **Technik-Spike und Messwerte:** [spike/ERGEBNISSE.md](spike/ERGEBNISSE.md), Abhängigkeiten mit `uv sync --group bench`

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
