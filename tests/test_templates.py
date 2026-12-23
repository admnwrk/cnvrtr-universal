"""Word-Vorlage (.dotx/.docx) und Schriftangaben.

Aufruf: uv run python tests/test_templates.py
Prüft, dass eine Firmenvorlage Seitenränder, Kopf- und Fußzeile mit Logo und Formatvorlagen
weitergibt, ihr Beispieltext verschwindet und Schriftnamen aus der Oberfläche RTF nicht aufbrechen.
"""
import io
import sys
import tempfile
import zipfile
from pathlib import Path

import docx
from docx.shared import Cm, Pt, RGBColor
from PIL import Image
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).parent.parent / "engine"))
from cnvrtr_core import _clean_typography, convert  # noqa: E402

DOTX_TYPE = b"wordprocessingml.template.main+xml"
DOCX_TYPE = b"wordprocessingml.document.main+xml"


def make_template(folder: Path) -> Path:
    logo = folder / "logo.png"
    Image.new("RGB", (200, 50), (200, 30, 40)).save(logo)
    doc = docx.Document()
    doc.styles["Normal"].font.name = "Georgia"
    heading = doc.styles["Heading 1"]
    heading.font.name, heading.font.size, heading.font.color.rgb = "Verdana", Pt(20), RGBColor(200, 30, 40)
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)  # A4
    section.left_margin = section.right_margin = section.top_margin = section.bottom_margin = Cm(3)
    section.header.paragraphs[0].add_run().add_picture(str(logo), width=Cm(3))
    section.header.add_paragraph("ACME GmbH")
    section.footer.paragraphs[0].text = "ACME vertraulich"
    doc.add_paragraph("Beispieltext der Vorlage")
    source = folder / "acme.docx"
    doc.save(source)
    target = folder / "acme.dotx"
    with zipfile.ZipFile(source) as a, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as b:
        for item in a.infolist():
            data = a.read(item.filename)
            if item.filename == "[Content_Types].xml":
                data = data.replace(DOCX_TYPE, DOTX_TYPE)
            b.writestr(item, data)
    return target


def make_pdf(path: Path) -> None:
    page = canvas.Canvas(str(path), pagesize=(612, 792))  # US Letter, Vorlage ist A4
    page.setFont("Helvetica-Bold", 22)
    page.drawString(72, 760, "Überschrift des Briefes")
    page.setFont("Helvetica", 11)
    for i, line in enumerate(["Sehr geehrte Damen und Herren,", "hier steht der Fließtext.", "Mit freundlichen Grüßen"]):
        page.drawString(72, 720 - i * 16, line)
    page.save()


def main() -> int:
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        template = make_template(folder)
        source = folder / "brief.pdf"
        make_pdf(source)
        out = folder / "brief.docx"
        convert(source, out, "deu+eng", template=str(template))
        doc = docx.Document(out)
        section = doc.sections[0]
        checks = {
            "Ränder aus der Vorlage": round(section.left_margin.cm, 1) == 3.0,
            "Seitenformat aus der Vorlage": (round(section.page_width.cm, 1), round(section.page_height.cm, 1)) == (21.0, 29.7),
            "Kopfzeile aus der Vorlage": "ACME GmbH" in [p.text for p in section.header.paragraphs],
            "Logo in der Kopfzeile": bool(section.header.part.related_parts),
            "Fußzeile aus der Vorlage": section.footer.paragraphs[0].text == "ACME vertraulich",
            "Beispieltext entfernt": all("Beispieltext" not in p.text for p in doc.paragraphs),
            "Text übernommen": any("Fließtext" in p.text for p in doc.paragraphs),
            "Überschrift nutzt Vorlagenstil": any(p.style.name.startswith("Heading") for p in doc.paragraphs),
            "Keine direkte Schrift am Text": all(r.font.name is None for p in doc.paragraphs for r in p.runs),
            "Stil der Vorlage erhalten": doc.styles["Heading 1"].font.name == "Verdana",
        }
        failures += [name for name, ok in checks.items() if not ok]

        typography = _clean_typography({"body": {"fontName": "Evil;}{\\rtf Font", "fontSize": 999, "bold": "ja"}})
        body = typography["body"]
        if body != {"fontName": "Evilrtf Font", "fontSize": 48.0, "bold": False}:
            failures.append(f"Schriftangabe nicht bereinigt: {body}")
        rtf = folder / "brief.rtf"
        convert(source, rtf, "deu+eng", typography=typography)
        plain = folder / "ohne.docx"
        convert(source, plain, "deu+eng")
        if round(docx.Document(plain).sections[0].page_width.cm, 1) != 21.6:
            failures.append("Ohne Vorlage: Seitenformat nicht aus der Quelle")
        text = rtf.read_text(encoding="ascii")
        if "Evilrtf Font;" not in text:
            failures.append("Schriftname fehlt in der RTF-Schrifttabelle")

        # Zip-Bombe als Vorlage: wird vor dem Entpacken abgelehnt
        import zipfile
        import writers
        bomb = Path(tmp) / "bomb.dotx"
        with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("word/document.xml", b"\0" * (60 * 1024 * 1024))
        try:
            writers.check_template_archive(str(bomb))
            failures.append("Zip-Bombe als Vorlage nicht erkannt")
        except ValueError:
            pass
        writers.check_template_archive(str(template))  # echte Vorlage geht durch

    for failure in failures:
        print("FEHLER:", failure)
    print("OK" if not failures else f"{len(failures)} Fehler")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
