# Cnvrtr Universal

Wandelt PDFs und Bilder, auch Scans ohne Textebene, in bearbeitbare Dokumente um (DOCX, RTF, ODT). Gebaut für Windows, macOS und Linux. Die Umwandlung läuft lokal; nur das Laden weiterer Sprachen nutzt das Netz. Eine KI-Anbindung gibt es bewusst nicht.

**Status: Vorabversion.** Unterschiede zur Mac-App und offene Prüfungen stehen in [docs/releases/v0.4.1.md](docs/releases/v0.4.1.md).

- **Installer laden:** [Releases](https://github.com/admnwrk/cnvrtr-universal/releases)
- **Selbst bauen:** [docs/BUILD.md](docs/BUILD.md)
- **Release veröffentlichen:** [docs/RELEASE.md](docs/RELEASE.md)
- **Installer für alle Systeme über GitHub bauen:** [docs/GITHUB.md](docs/GITHUB.md)
- **Technik-Spike und Messwerte:** [spike/ERGEBNISSE.md](spike/ERGEBNISSE.md), Abhängigkeiten mit `uv sync --group bench`

## Aufbau

| Ordner | Inhalt |
|---|---|
| `engine/` | Python-Engine, auch einzeln per CLI nutzbar |
| `app/` | Tauri-Oberfläche |
| `setup/` | Einrichtung der Build-Tools je System |
| `scripts/` | Build und Release |

## Lizenz

MIT-Lizenz mit ausdrücklichem Haftungsausschluss, siehe [LICENSE](LICENSE). Die Nutzung erfolgt auf eigenes Risiko. In der App steht der Text unter Hilfe → Über Cnvrtr → Lizenz.

Die Lizenzen der Bestandteile stehen im Installer in `THIRD_PARTY_LICENSES.txt`.
