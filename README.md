# Cnvrtr Universal

Wandelt PDFs und Bilder, auch Scans ohne Textebene, in bearbeitbare Word-Dokumente um. Läuft unter Windows, macOS und Linux und arbeitet lokal.

**Status: Vorabversion.** Der Funktionsumfang der Mac-App Cnvrtr ist noch nicht erreicht, siehe [docs/releases/v0.2.0.md](docs/releases/v0.1.1.md).

- **Installer laden:** [Releases](https://github.com/admnwrk/cnvrtr-universal/releases)
- **Selbst bauen:** [docs/BUILD.md](docs/BUILD.md)
- **Release veröffentlichen:** [docs/RELEASE.md](docs/RELEASE.md)
- **Technik-Spike und Messwerte:** [spike/ERGEBNISSE.md](spike/ERGEBNISSE.md), Abhängigkeiten mit `uv sync --group bench`

## Aufbau

| Ordner | Inhalt |
|---|---|
| `engine/` | Python-Engine, auch einzeln per CLI nutzbar |
| `app/` | Tauri-Oberfläche |
| `setup/` | Einrichtung der Build-Tools je System |
| `scripts/` | Build und Release |

## Lizenz

Noch nicht festgelegt. Die Lizenzen der Bestandteile stehen im Installer in `THIRD_PARTY_LICENSES.txt`.
