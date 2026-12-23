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
- **Direkt ins Firmen-CI:** Word-Vorlage (.dotx/.docx) der Firma laden, und jede Umwandlung kommt mit deren Schriften, Farben, Überschriften, Rändern, Briefkopf und Fußzeile heraus (siehe unten)
- Seitenformat automatisch erkannt oder von Hand gewählt; jede auf dem Rechner installierte Schrift ist wählbar
- Oberfläche auf Deutsch, Englisch, Französisch, Spanisch und Italienisch

## Word-Vorlagen: direkt ins Firmen-CI

Unter **Einstellungen → Text → Word-Vorlage** wählst Du eine `.dotx` oder `.docx`, etwa die Briefvorlage Deiner Firma. Ab dann kommt jede DOCX in diesem Aussehen heraus:

- **Aus der Vorlage übernommen:** die Formatvorlagen *Standard* und *Überschrift 1–6* (Schrift, Größe, Farbe, Abstände), Seitenformat, Seitenränder, Kopf- und Fußzeile samt Logo sowie die Tabellenformatvorlage *Tabellenraster*, falls vorhanden
- **Entfernt:** Beispieltext im Textbereich der Vorlage
- **Weiter aus der Quelle:** fett, kursiv und unterstrichen je Wort
- **Ausgegraut, solange eine Vorlage aktiv ist:** die Schriftangaben (Einstellungen → Text) und das Seitenformat (Einstellungen → Ausgabe), jeweils mit einem Hinweis

Die Vorlage gilt nur für DOCX; RTF und ODT nutzen die Schriftangaben darunter.

## Schriften

Unter **Einstellungen → Text → Schriften** legst Du Schrift, Größe und Fettdruck je Ebene fest (Überschrift 1–6, Fließtext, kleiner Text). Die Liste bietet alle auf Deinem Rechner installierten Schriften an, Du kannst aber auch jeden anderen Namen eintippen.

- Ein Dokument speichert nur den **Namen** einer Schrift, nicht die Schrift selbst. Wer es öffnet, sieht sie nur, wenn sie auch bei ihm installiert ist; sonst setzt Word oder LibreOffice eine ähnliche ein.
- Ist eine Word-Vorlage aktiv, sind diese Angaben ausgegraut: Dann bestimmen die Formatvorlagen der Vorlage. Sie gelten wieder für RTF und ODT oder sobald die Vorlage entfernt ist.

## Verteilen mit Lizenz (Administratoren)

Ausführliche Anleitung für Administratoren: [adminwerk.com/programme/cnvrtr/deployment](https://adminwerk.com/programme/cnvrtr/deployment/)

Cnvrtr Universal lässt sich still verteilen, mit der Lizenz gleich dabei. Das geht mit der **Deploy-Version**: Käufer einer Company oder Unlimited License bekommen sie über den Link in der Bestellbestätigung oder auf [adminwerk.com/lizenz](https://adminwerk.com/lizenz/) nach Eingabe von E-Mail und Lizenzcode. Die Installer auf GitHub haben diese Schalter nicht. Du brauchst die E-Mail-Adresse des Kaufs und den Lizenzcode. Die Lizenz gilt dann für alle Benutzer des Rechners.

| System | Befehl |
|---|---|
| Windows (Setup) | `Cnvrtr-Universal-Deploy-Windows-x64-Setup.exe /S /ALLUSERS /EMAIL=kaeufer@example.com /CODE=CNV1.…` |
| Windows (MSI) | `msiexec /i Cnvrtr-Universal-Deploy-Windows-x64.msi /qn EMAIL=kaeufer@example.com CODE=CNV1.…` |
| macOS (als root, nach Installation der App) | `"/Applications/Cnvrtr Universal.app/Contents/MacOS/cnvrtr-universal" --install-license --email kaeufer@example.com --code CNV1.…` |
| Linux (als root, nach Installation des Pakets) | `cnvrtr-universal --install-license --email kaeufer@example.com --code CNV1.…` |

- Die App prüft Code und E-Mail-Adresse, bevor etwas geschrieben wird. Passen sie nicht, wird nichts gespeichert: Das Setup endet mit Exit-Code 10, die MSI-Installation schlägt fehl, und `--install-license` liefert 3 (Code ungültig), 4 (E-Mail passt nicht), 5 (Code für ein anderes Programm), 6 (Schreiben nicht möglich, Administratorrechte fehlen), 7 (Single License, Spendencode oder Code ohne Mail-Bindung: lässt sich nicht für alle Benutzer installieren) oder 2 (Aufruf falsch).
- Die Lizenz liegt in `%ProgramData%\Cnvrtr\license` (Windows), `/Library/Application Support/Cnvrtr/license` (macOS) bzw. `/etc/cnvrtr/license` (Linux). Werkzeuge wie Intune, Jamf oder Ansible können diese Datei auch direkt ablegen: erste Zeile die E-Mail-Adresse, zweite Zeile der Code.
- Statt `/CODE=` geht auch eine Datei mit dem Code: `/CODEFILE=\\server\share\code.txt` (Setup), `CODEFILE=…` (MSI) bzw. `--code-file …`. Dann steht der Code weder in der Prozessliste noch in Verteilungs-Logs.
- `--remove-license` entfernt sie wieder. Benutzer sehen „Vom Administrator für diesen Rechner installiert“ und können sie nicht entfernen; ein selbst eingegebener Code hat Vorrang.
- Der Code wird offline geprüft. Cnvrtr Universal zählt keine Plätze und sendet nichts.
- Lizenzstufen: Single License (1 Person, nicht zum Verteilen), Company License (2–49), Unlimited License (ab 50). Für den ganzen Rechner installieren lassen sich nur Company und Unlimited.

## Sprachen der Texterkennung

| | Sprachen |
|---|---|
| **Mitgeliefert** (funktionieren ohne Internet) | Deutsch, Englisch, Französisch, Spanisch, Italienisch |
| **Nachladbar** unter Einstellungen → Text | Portugiesisch, Niederländisch, Polnisch, Tschechisch, Slowakisch, Ungarisch, Rumänisch, Kroatisch, Slowenisch, Bulgarisch, Ukrainisch, Russisch, Griechisch, Dänisch, Schwedisch, Norwegisch, Finnisch, Estnisch, Lettisch, Litauisch, Katalanisch, Türkisch, Vietnamesisch, Japanisch, Koreanisch, Chinesisch (vereinfacht und traditionell) |

Nachgeladene Sprachdateien kommen aus dem Repository [tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast) (Tag 4.1.0). Jede Datei wird vor der Nutzung gegen eine feste SHA-256-Prüfsumme geprüft; passt sie nicht, wird sie verworfen.

## Aufbau

| Ordner | Inhalt |
|---|---|
| `engine/` | Python-Engine, auch einzeln per Kommandozeile nutzbar |
| `app/` | Tauri-Oberfläche |
| `setup/` | Einrichtung der Build-Tools je System |
| `scripts/` | Build und Release |
| `tests/` | Tests für Layout, Tabellen, Umlaute, Vorlagen und Härtung |

## Lizenz

MIT-Lizenz mit ausdrücklichem Haftungsausschluss, siehe [LICENSE](LICENSE). Die Nutzung erfolgt auf eigenes Risiko. In der App steht der Text unter Hilfe → Über Cnvrtr → Lizenz.

Die Lizenzen der Bestandteile stehen im Installer in `THIRD_PARTY_LICENSES.txt`.
