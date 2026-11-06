# Spike-Ergebnisse (6. November 2026)

Getestet auf macOS arm64. Windows und Linux sind noch nicht gebaut, der Workflow liegt in
`.github/workflows/spike.yml`, wurde aber noch nie ausgeführt. Kamera ist aus dem Umfang gestrichen.

## OCR

Korpus: 5 synthetische Seiten (de, en, fr, es, it) in je 5 Varianten. Es sind keine echten Scans.
Maß: Wort-Recall, also wie viele Sollwörter unabhängig von der Reihenfolge erkannt wurden.

| Engine | sauber 300 dpi | sauber 150 dpi | Scan | Foto | Kopie einer Kopie |
|---|---|---|---|---|---|
| Apple Vision | 99,5 % | 100 % | 99,6 % | 98,9 % | 94,9 % |
| Tesseract 5.5 | 98,6 % | 98,5 % | 99,1 % | 24,0 % | 96,4 % |
| RapidOCR PP-OCRv5 Latin | 92,7 % | 100 % | 91,0 % | 100 % | 97,6 % |

Befunde:

- **RapidOCR verliert still ganze Zeilen.** Im Scan-Test blieben im schlechtesten Fall 65,9 % der Wörter.
  Ursache laut Test: Die Zeilenerkennung kommt mit dicht stehenden Zeilen nicht klar.
  `Det.unclip_ratio=1.0` hebt den Mittelwert über sauber 300 dpi und Scan von 91,9 % auf 98,1 %,
  das Minimum liegt aber weiter bei 84,1 %. Bei Verträgen ist das das schwerste Fehlerbild.
- **Tesseract liest `§` falsch** (`8`, `$`, `&`), und zwar in allen vier Standardvarianten.
  Das fällt in juristischen Texten auf, lässt sich aber vermutlich per Regel korrigieren (nicht getestet).
- **Tesseract versagt bei ungleichmäßigem Licht.** Hintergrundausgleich rettet die Fotos (Zeichenfehler 0,18 %),
  zerstört aber die Kopie einer Kopie (Zeichenfehler 51 %). Er darf also nur bedingt laufen.
- **Reihenfolge:** Vision und RapidOCR verloren im Stresstest wenig Text, die einfache Sortierung der
  Boxen versagt dort aber bei Schräglage. Eine Entzerrung vor `LayoutAnalyzer` ist nötig.

Vorläufige Empfehlung: Tesseract als mitgelieferter Standard, mit bedingter Vorverarbeitung und `§`-Korrektur.
RapidOCR erst nach Lösung des Zeilenverlusts. Vision bleibt Standard auf dem Mac.
Diese Entscheidung muss an echten Scans bestätigt werden.

### Echter Scan

Ein Vertrag, 14 Seiten, keine Textebene, 300 dpi; Auswertung mit `spike/private_bench.py`.
Der Solltext ist eine DOCX aus `python-docx`, also wohl eine frühere Cnvrtr-Ausgabe und nicht unabhängig
von Hand geprüft. Sie begünstigt vermutlich Vision.

| Engine | Wort-Recall | Zeichenfehler | Zeilen | `§` (Soll 35) | s/Seite |
|---|---|---|---|---|---|
| Apple Vision | 99,33 % | 1,49 % | 405 | 32 | 0,50 |
| Tesseract | 98,14 % | 1,72 % | 396 | 0 | 1,21 |
| Tesseract + `§`-Regel | 98,68 % | 1,59 % | 396 | 31 | 1,21 |
| RapidOCR | 89,44 % | 11,04 % | 372 | 33 | 1,49 |
| RapidOCR `unclip_ratio=1.0` | 88,19 % | 12,38 % | 367 | 34 | 1,76 |

Tesseract weicht nur 0,36 % von Vision ab, RapidOCR 9,85 %. Der Scan bestätigt damit Tesseract als Standard.
`unclip_ratio=1.0` half hier nicht. Die `§`-Regel ist nur an diesem einen Dokument erprobt.
Ohne Vorverarbeitung ist Tesseract hier minimal besser; für Scans dieser Art bleibt sie also aus.

## PDFium-Formatierung

9 von 9 Testfällen korrekt: fett, kursiv, unterstrichen, durchgestrichen, hoch- und tiefgestellt.
Unterstreichung und Durchstreichung werden aus dünnen Linien erkannt. Das Test-PDF ist selbst erzeugt und
damit der leichte Fall; PDFs aus Word oder von Scannern sind noch ungeprüft.

## Tauri und gepackte Engine

Durchstich läuft: Das gebaute `.app` startet die gepackte Engine ohne installiertes Python und schreibt
eine DOCX-Datei (14 Zeilen in 1,4 s, Gesamtlauf 3 s). Eine fehlende Eingabedatei kommt sauber als Fehler zurück.
Getestet über den Selbsttest `CNVRTR_SMOKE`; die Oberfläche wurde nicht angeklickt. Nicht signiert.

| Größe | |
|---|---|
| `.app` | 385 MiB |
| `.dmg` | 167 MiB |
| Tauri-Programm | 5,6 MB |
| Engine | 296 MB, davon OpenCV 116, ONNX Runtime 75, RapidOCR 39 |

Die Mac-App liegt bei 58 MB. Ohne OpenCV, ONNX Runtime und RapidOCR blieben rechnerisch rund 66 MB Engine
plus Tesseract mit Sprachdaten. Der Tesseract-Standard würde also auch das Größenproblem weitgehend lösen.

## Lizenzen

Laut Paket-Metadaten (`pip-licenses`), keine Rechtsprüfung:

- MIT, BSD oder Apache: python-docx, pypdf, pypdfium2, rapidocr, onnxruntime, numpy, pillow, lxml, requests u. a.
- odfpy: Mehrfachlizenz mit Apache-Option; die Wahl muss dokumentiert werden.
- tqdm: MPL-2.0 und MIT, fällt mit RapidOCR weg.
- Offen: Lizenz der gebündelten Bibliotheken in den OpenCV-Wheels, `tessdata`-Dateien, PP-OCR-Modellgewichte.

## Offen

1. Weitere echte Scans mit unabhängig geprüftem Solltext testen, etwa schlechte Kopien und Fotos.
2. Windows- und Linux-Bau über den Workflow; dafür ist ein GitHub-Repository nötig.
3. Tesseract-Binärdateien für Windows beschaffen und mitliefern. Das ist ungeklärt; der Durchstich nutzt noch RapidOCR.

## Reproduzieren

```bash
uv sync --python 3.13
uv run python spike/make_corpus.py
uv run python spike/ocr_bench.py
uv run python spike/pdfium_format.py
uv run python spike/diag.py
spike/build.sh
```
