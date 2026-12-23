# Prüfbuch – Cnvrtr Universal

Das Prüfbuch hält jede Sicherheits- und Update-Prüfung dieses Projekts fest: was geprüft wurde, womit, was gefunden und was behoben wurde. **Jede neue Prüfung liest es zuerst** und schreibt danach einen neuen Eintrag oben dazu. So wird nichts doppelt untersucht, und offene Punkte gehen nicht verloren.

Wer hier einträgt: Claude-Sessions, der Agent `codesight`, der Skill `rundumcheck` und alle weiteren Prüfwerkzeuge. Jeder Eintrag nennt Datum, Stand (Commit), Prüfer und Werkzeuge.

## Regeln für die nächste Prüfung

1. Erst den Abschnitt **Offen** lesen und jeden Punkt neu bewerten: behoben, weiter offen oder nicht mehr relevant.
2. Jeden Punkt aus **Behoben** stichprobenartig gegen den aktuellen Code prüfen (Regression).
3. Immer auch die **mitgelieferten nativen Bibliotheken** prüfen (Tesseract, Leptonica, libtiff, libpng, jpeg-turbo, openjpeg, webp, giflib, libarchive, zstd, xz, lz4), nicht nur `uv.lock` und `Cargo.lock`. Die Prüfsummen stehen nach jedem Build in `build/stage/BUNDLED_SHA256.txt`.
4. Neue Befunde mit Nummer `JJJJ-MM-TT-NN` eintragen, Schwere, Ort, Angriffsszenario, Fix, Status.

## Offen

| Nr. | Schwere | Befund | Warum offen | Nächster Schritt |
|---|---|---|---|---|
| 2026-12-23-02 | Mittel | Windows-Installer ohne Authenticode-Signatur | Braucht ein Code-Signing-Zertifikat, z. B. Azure Trusted Signing | Chris entscheidet über das Zertifikat; dann `bundle.windows.signCommand` |
| 2026-12-23-03b | Mittel | Tesseract und seine Bibliotheken kommen aus brew, choco und einem PPA, ohne feste Version und Prüfsumme | Fest gebaute Binaries brauchen einen eigenen Build-Schritt je System | Tesseract aus dem Quelltext mit fester Version bauen oder feste Pakete mit SHA-256 laden |
| 2026-12-23-10 | Info | Pillow 13.0.0: CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9), ImageMath-Division | Kein Fix veröffentlicht; die Engine nutzt `ImageMath` nicht, also nicht erreichbar | Bei jeder Prüfung nach Pillow > 13.0.0 sehen und anheben |
| 2026-12-23-13 | Info | Transitive Rust-Crates nicht mehr gepflegt: zbus_names, zvariant, zvariant_derive (RUSTSEC-2026-0370/0371/0372); chrono (RUSTSEC-2026-0543) | Kommen über Tauri, kein Ersatz verfügbar | Mit Tauri-Updates prüfen |

## 2026-12-23 – Erste vollständige Prüfung

- **Stand:** Commit 1b19271 (Prüfung), Fixes im Commit danach
- **Prüfer:** Claude-Session cnvrtr (Opus 5.5) und Agent `codesight` (claude-opus-5-5), unabhängig voneinander, danach verglichen
- **Werkzeuge:** `cargo audit`, `cargo update --dry-run`, `uv lock --upgrade --dry-run`, `pip-audit`, OSV-API, `brew outdated`, `codesign -dv`, `otool`, Code-Lektüre (Rust, Python, JS, NSIS, WiX, GitHub Actions)

### Befunde und Status

| Nr. | Schwere | Befund | Ort | Fix | Status |
|---|---|---|---|---|---|
| 2026-12-23-01 | Hoch | Rechnerweite Lizenz unter Windows: Benutzer kann `%ProgramData%\Cnvrtr` vorab anlegen und `license.new` als Link setzen, SYSTEM schreibt dann in eine beliebige Datei | `app/src/main.rs` `write_atomic`, `license.wxs` (Impersonate="no") | Ordner wird entfernt, neu angelegt und per `icacls` auf Admins/SYSTEM (voll) und Benutzer (lesen) beschränkt; Reparse-Point-Prüfung; Temp-Datei mit Zufallsnamen und `create_new` (Unix zusätzlich `O_NOFOLLOW`) | Behoben, Test `atomic_write_refuses_existing_link` (Unix); Windows nur in Code-Lektüre geprüft |
| 2026-12-23-02 | Mittel | Keine Authenticode-Signatur; SHA256SUMS liegt neben den Installern | `tauri.conf.json`, CI | Zusätzlich Build-Provenance-Attestations (`actions/attest-build-provenance`) für Release und Deploy-Variante; prüfbar mit `gh attestation verify` | Teilweise, siehe Offen |
| 2026-12-23-03 | Mittel | Lieferkette: Rust-Toolchain `stable`, Tesseract-Binaries ungeprüft | `build.yml`, `scripts/build.py` | Rust fest auf 1.100.1 (`rust-toolchain.toml`, CI); Tesseract-Version wird geprüft (nur 5.x); SHA-256 aller mitgelieferten Binaries in `BUNDLED_SHA256.txt` und im Build-Log; Attestations | Teilweise, siehe Offen 03b |
| 2026-12-23-04 | Mittel | Veraltete Komponenten: pypdfium2 5.15.2, Tesseract 5.5.5, jpeg-turbo 3.2.1, libarchive 3.8.11, kleinere Python- und Rust-Updates | `uv.lock`, `Cargo.lock`, brew | pypdfium2 5.16.0, Tesseract 5.5.6, jpeg-turbo 3.2.2, 34 Rust-Crates, protobuf/urllib3/reportlab u. a.; CI holt brew/choco/PPA beim Build frisch | Behoben |
| 2026-12-23-05 | Niedrig | Zip-Bombe als Word-Vorlage füllt den Speicher | `engine/writers.py` `_load_template` | `check_template_archive`: höchstens 50 MB entpackt, 2000 Teile, Packrate 200 | Behoben, Test in `tests/test_templates.py` |
| 2026-12-23-06 | Niedrig | Sprach-Download ohne Größengrenze, Hash über die ganze Datei im RAM, Weiterleitung auf http möglich | `engine/cnvrtr_core.py` `download_language` | Höchstens 40 MB, Prüfsumme blockweise, Weiterleitungen nur auf https | Behoben, Download `pol` getestet |
| 2026-12-23-07 | Niedrig | PDF-Zusammenführen ohne Grenzen | `merge_pdfs` | Höchstens 200 Dateien und 1000 Seiten | Behoben |
| 2026-12-23-08 | Niedrig | `CNVRTR_SMOKE` im Release aktiv, umgeht die Auftragsprüfung | `main.rs` | Nur noch mit Cargo-Feature `smoke` | Behoben |
| 2026-12-23-09 | Niedrig | Argument-Injection über `/EMAIL`/`/CODE`; Code in Prozessliste | `hooks.nsh`, `license.wxs` | Setup übergibt per Umgebungsvariable (`--from-env`); neu `/CODEFILE=` bzw. MSI `CODEFILE` und `--code-file`; strikte Argumentprüfung bleibt | Behoben (MSI mit `CODE=` zeigt den Code weiter in der Kommandozeile, dafür gibt es `CODEFILE`) |
| 2026-12-23-11 | Info | Alte Codes ohne Mail-Bindung gelten rechnerweit mit jeder Mail; Benutzer-Lizenzdateien 0644 | `main.rs` | Rechnerweit nur mit Mail-Bindung (Feld 7); Benutzerdateien 0600 | Behoben |
| 2026-12-23-12 | Info | Toter Code: `spike/`, alter lokaler Build `CnvrtrSpike.app` | Repo, `app/target` | `spike/` wird nicht ausgeliefert (geprüft in `build.py`); lokaler Altbuild gelöscht | Behoben |

### Ohne Befund

IPC-Grenze UI ↔ Rust ↔ Engine (Aktions-Allowlist, absolute lokale Pfade, keine Netzwerkpfade, Endungen), XSS/DOM (kein innerHTML/eval), CSP und Tauri-Capabilities, Ed25519 mit `verify_strict`, TLS über truststore, SHA-256 der Sprachdaten, Command-Injection in der Engine (Argumentliste, Sprach-Regex), XXE (python-docx ohne Entitäten), CI-Script-Injection, CI-Rechte, gepinnte Actions, kein `unsafe` im eigenen Rust-Code, Bildgrenzen (`MAX_IMAGE_PIXELS`, `MAX_PAGES`).

### Vergleich der Prüfer

- `codesight` fand mehr am Code: Authenticode (02), Smoke-Schalter (08), Argument-Injection und Prozessliste (09), Zusammenführen ohne Grenze (07), Mail-Bindung und Dateirechte (11).
- Die Session fand mehr bei Versionen: veraltete native Bibliotheken und pypdfium2 (04), unsichere http-Weiterleitung (06). `codesight` hatte die mitgelieferten Bibliotheken ausdrücklich nicht geprüft.
- Ergebnis: kein Modellwechsel für `codesight`; Regel 3 oben ergänzt die Lücke.

### Nicht geprüft

Windows- und Linux-Binaries (ASLR/DEP/RELRO), ProgramData-ACLs live auf Windows, Fuzzing der PDF- und Bild-Parser, die Server-Seite des Deploy-Endpunkts (Centerstage).
