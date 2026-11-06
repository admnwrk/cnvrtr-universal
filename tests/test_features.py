"""Layout, Formatierung, Ausgabeformate, Stapel, Vorlage, KI-Logik. Aufruf: uv run --group bench python tests/test_features.py"""
import io
import json
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import docx
from odf import opendocument, table as odf_table, teletype, text as odf_text
from PIL import Image
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle

sys.path.insert(0, str(Path(__file__).parent.parent / "engine"))
import ai
import cnvrtr_core as core
from layout import Block, Run

FAILED = []


def check(label: str, good: bool, detail="") -> None:
    print(f"{'OK    ' if good else 'FEHLER'} {label}" + (f": {detail}" if not good else ""))
    if not good:
        FAILED.append(label)


def contract(path: Path, size=A4, footer=True) -> None:
    c = canvas.Canvas(str(path), pagesize=size)
    w, h = size
    for number in range(1, 4):
        if footer:
            c.setFont("Helvetica", 9)
            c.drawString(60, h - 40, "Muster GmbH Akte 4711")
            c.drawCentredString(w / 2, 30, f"Seite {number} von 3")
        c.setFont("Helvetica-Bold", 12)
        c.drawCentredString(w / 2, h - 100, f"§ {number}")
        c.drawCentredString(w / 2, h - 118, f"Regelung {number}")
        c.setFont("Helvetica", 11)
        c.drawString(60, h - 150, "1. Dieser erste Satz ist ganz normaler Fließtext im Vertrag")
        c.drawString(60, h - 164, "und läuft über zwei Zeilen weiter.")
        c.setFont("Helvetica-Bold", 11)
        c.drawString(60, h - 190, "Fett")
        c.setFont("Helvetica-Oblique", 11)
        c.drawString(90, h - 190, "kursiv")
        c.setFont("Helvetica", 11)
        c.drawString(130, h - 190, "normal am Ende dieser Zeile steht noch etwas")
        c.drawString(60, h - 220, "Unterstrichen")
        c.line(60, h - 222, 128, h - 222)
        c.drawString(140, h - 220, f"und hier steht weiterer Text {number} ohne Linie")
        c.showPage()
    c.save()


def table_pdf(path: Path) -> None:
    style = TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("SPAN", (0, 0), (1, 0))])
    SimpleDocTemplate(str(path), pagesize=A4).build([Table([["Kopf der Tabelle", ""], ["Links eins", "Rechts eins"], ["Links zwei", "Rechts zwei"]], style=style, colWidths=[150, 150])])


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        pdf = tmp / "vertrag.pdf"
        contract(pdf)
        result = core.convert(pdf, tmp / "vertrag.docx", "deu")
        doc = docx.Document(tmp / "vertrag.docx")
        paragraphs = [p for p in doc.paragraphs if p.text]
        texts = [p.text for p in paragraphs]
        check("Laufende Kopfzeile entfernt", not any("Akte 4711" in t for t in texts), texts)
        check("Seitenzahl-Fußzeile entfernt", not any("Seite 1" in t for t in texts), texts)
        marker = next((p for p in paragraphs if p.text == "§ 1"), None)
        check("§-Marker zentriert", marker is not None and marker.alignment == 1, texts[:3])
        check("Zeilen zu einem Absatz", any("Vertrag und läuft" in t for t in texts), texts)
        line = next((p for p in paragraphs if p.text.startswith("Fett")), None)
        runs = {r.text.strip(): r for r in line.runs} if line else {}
        check("Fett und kursiv je Wort", bool(runs) and runs["Fett"].bold and runs["kursiv"].italic and not runs["kursiv"].bold, runs.keys())
        under = next((p for p in paragraphs if p.text.startswith("Unterstrichen")), None)
        check("Unterstreichung nur am Wort", under is not None and under.runs[0].underline and not under.runs[-1].underline,
              [(r.text, r.underline) for r in under.runs] if under else None)
        check("Keine Seitenumbrüche je Scanseite", 'w:br w:type="page"' not in doc.element.xml)

        for fmt in ("rtf", "odt"):
            core.convert(pdf, tmp / f"vertrag.{fmt}", "deu")
            plain = subprocess.run(["textutil", "-convert", "txt", "-stdout", tmp / f"vertrag.{fmt}"], capture_output=True, text=True)
            check(f"{fmt.upper()} lesbar mit Umlauten", plain.returncode == 0 and "Fließtext" in plain.stdout and "§ 2" in plain.stdout, plain.stderr)

        tables = tmp / "tabelle.pdf"
        table_pdf(tables)
        core.convert(tables, tmp / "tabelle.odt", "deu")
        odt = opendocument.load(tmp / "tabelle.odt")
        cells = [teletype.extractText(c).strip() for c in odt.text.getElementsByType(odf_table.TableCell)]
        spans = [c.getAttribute("numbercolumnsspanned") for c in odt.text.getElementsByType(odf_table.TableCell)]
        check("ODT-Tabelle mit verbundener Zelle", cells == ["Kopf der Tabelle", "Links eins", "Rechts eins", "Links zwei", "Rechts zwei"] and spans[0] == "2", (cells, spans))
        core.convert(tables, tmp / "tabelle.rtf", "deu")
        rtf = (tmp / "tabelle.rtf").read_text()
        check("RTF-Tabelle", rtf.count("\\row") == 3 and rtf.count("\\cell\n") == 5 and "Rechts zwei" in rtf, rtf[-300:])

        wide = tmp / "quer.pdf"
        contract(wide, landscape(A4), footer=False)
        core.convert(wide, tmp / "quer.docx", "deu")
        section = docx.Document(tmp / "quer.docx").sections[0]
        check("Querformat erkannt", section.page_width > section.page_height)
        core.convert(wide, tmp / "manuell.docx", "deu", pageMode="manual", pageFormat="letter", orientation="portrait")
        section = docx.Document(tmp / "manuell.docx").sections[0]
        check("Format manuell", round(section.page_width.inches, 1) == 8.5 and section.page_height > section.page_width)

        template = docx.Document()
        template.add_paragraph("Platzhalter der Vorlage")
        template.styles["Normal"].font.name = "Courier New"
        template.save(tmp / "vorlage.docx")
        core.convert(pdf, tmp / "mitvorlage.docx", "deu", template=str(tmp / "vorlage.docx"))
        doc = docx.Document(tmp / "mitvorlage.docx")
        check("Vorlage: Inhalt weg, Stile da", not any("Platzhalter" in p.text for p in doc.paragraphs)
              and doc.styles["Normal"].font.name == "Courier New"
              and any(p.style.name.startswith("Heading") for p in doc.paragraphs))
        (tmp / "kaputt.docx").write_bytes(b"kein zip")
        out = core.convert(pdf, tmp / "ohnevorlage.docx", "deu", template=str(tmp / "kaputt.docx"))
        check("Kaputte Vorlage nur Warnung", (tmp / "ohnevorlage.docx").exists() and bool(out["warnings"]))

        second = tmp / "zweite.pdf"
        contract(second, footer=False)
        out = core.convert_request({"inputs": [str(pdf), str(second)], "mode": "merged"})
        doc = docx.Document(out["output"])
        heads = [p.text for p in doc.paragraphs if p.text in ("vertrag.pdf", "zweite.pdf")]
        check("Stapel zusammengeführt", out["output"].endswith("vertrag-zusammengefuehrt.docx") and heads == ["vertrag.pdf", "zweite.pdf"], heads)
        check("Kein leerer Anfang", doc.paragraphs[0].text == "vertrag.pdf")
        out = core.convert_request({"inputs": [str(pdf), str(second)], "outputDir": str(tmp), "format": "odt"})
        existing = 3  # vertrag.odt gab es schon, der Stapel schrieb „vertrag 2.odt“
        again = core.convert_request({"inputs": [str(pdf)], "outputDir": str(tmp), "format": "odt"})
        check("Stapel einzeln, nichts überschrieben", len(out["outputs"]) == 2 and again["output"].endswith(f"vertrag {existing}.odt"), again["output"])

        merged = core.merge_pdfs({"inputs": [str(pdf), str(second)], "output": str(tmp / "gesamt.pdf")})
        check("PDFs zusammengeführt", merged["pages"] == 6 and len(core.pdfium.PdfDocument(tmp / "gesamt.pdf")) == 6)

        photo = Image.new("RGB", (800, 400), "white")
        exif = Image.Exif()
        exif[0x0112] = 6
        photo.save(tmp / "foto.jpg", exif=exif)
        with Image.open(tmp / "foto.jpg") as image:
            check("EXIF-Drehung", core.ImageOps.exif_transpose(image).size == (400, 800))
        try:
            core.convert(tmp / "foto.jpg", tmp / "foto.docx", "deu")
            check("Leeres Bild meldet Fehler", False)
        except core.EngineError as exc:
            check("Leeres Bild meldet Fehler", exc.code == "no_content" and not (tmp / "foto.docx").exists(), exc)

    check("Tippfehler erlaubt", ai.is_typo_fix("Gesellschaft mit besehränkter Haftung", "Gesellschaft mit beschränkter Haftung"))
    check("Umformulierung abgelehnt", not ai.is_typo_fix("Der Vertrag endet am 31.12.", "Alles wurde ganz anders vereinbart."))
    check("Antwort im Code-Zaun", ai.parse_response('Hier:\n```json\n[{"index":0}]\n```') == [{"index": 0}])
    block = Block([Run("Gesellschaf1"), Run("mit", bold=True)])
    rejected = Block([Run("Originaltext bleibt erhalten")])
    ai.apply_response([block, rejected], [{"index": 0, "text": "Gesellschaft mit", "headingLevel": 3},
                                          {"index": 1, "text": "Völlig erfundener langer neuer Inhalt hier"},
                                          {"index": 9, "text": "x"}, {"index": "0"}])
    check("KI-Antwort angewendet", block.text == "Gesellschaft mit" and block.heading_level == 3 and rejected.text == "Originaltext bleibt erhalten")

    sent = {}
    original = ai._post
    ai._post = lambda url, headers, body: sent.update(url=url, headers=headers) or {"choices": [{"message": {"content": "[]"}}]}
    warnings = ai.refine([core.layout.Page(1, [block])], {"method": "ollama", "model": "m", "baseUrl": "http://x:1"}, threading.Event())
    check("Ollama-Adresse", sent["url"] == "http://x:1/v1/chat/completions" and not warnings, sent)
    warnings = ai.refine([core.layout.Page(1, [block])], {"method": "direct", "provider": "openAI", "model": "m"}, threading.Event())
    check("Fehlender Schlüssel nur Warnung", len(warnings) == 1 and "Schlüssel" in warnings[0], warnings)
    ai._post = original

    print(f"\n{len(FAILED)} Fehler" if FAILED else "\nAlles bestanden")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
