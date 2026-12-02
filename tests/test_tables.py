"""Tabellen mit bekanntem Inhalt: Textebene, sauberer Scan, schiefer Scan. Aufruf: uv run --group bench python tests/test_tables.py"""
import difflib
import io
import sys
import tempfile
from pathlib import Path

import docx
import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageFilter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

sys.path.insert(0, str(Path(__file__).parent.parent / "engine"))
from cnvrtr_core import convert

DATA = [["Punkt", "Festlegung", "Betrag"],
        ["Stammkapital", "Einlage sofort fällig", "25.000,00"],
        ["Geschäftsführung", "Vertretung gemäß Satzung", "12.500,00"],
        ["Rücklage", "Über drei Jahre aufbauen", "1.750,50"]]
MERGED = [["Gesamtübersicht", "", ""], ["Alpha", "Beta", "Gamma"], ["Eins", "Zwei", "Drei"]]


def make_pdf() -> bytes:
    style = getSampleStyleSheet()["BodyText"]
    buf = io.BytesIO()
    plain = TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("FONTSIZE", (0, 0), (-1, -1), 11)])
    merged = TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("SPAN", (0, 0), (2, 0)), ("FONTSIZE", (0, 0), (-1, -1), 11)])
    SimpleDocTemplate(buf, pagesize=A4).build([
        Paragraph("Einleitung vor der Tabelle", style), Spacer(1, 12), Table(DATA, style=plain), Spacer(1, 12),
        Paragraph("Text zwischen den Tabellen", style), Spacer(1, 12), Table(MERGED, style=merged), Spacer(1, 12),
        Paragraph("Abschluss nach der Tabelle", style)])
    return buf.getvalue()


def same(got: list, want: list, tolerant: bool) -> bool:
    """Gleiche Struktur; bei verrauschten Scans darf eine Zelle um ein Zeichen abweichen.

    Tesseract liest dort je nach Version und Bibliotheken einzelne Zeichen anders (etwa g als q).
    """
    if len(got) != len(want) or any(len(a) != len(b) for a, b in zip(got, want)):
        return False
    cells = [(a, b) for row_a, row_b in zip(got, want) for a, b in zip(row_a, row_b)]
    if not tolerant:
        return all(a == b for a, b in cells)
    return all(difflib.SequenceMatcher(None, a, b).ratio() >= 0.9 for a, b in cells)


def check(path: Path, label: str, tolerant: bool = False) -> bool:
    out = path.with_suffix(".docx")
    convert(path, out, "deu")
    doc = docx.Document(out)
    good = len(doc.tables) == 2
    got = [[c.text for c in r.cells] for r in doc.tables[0].rows] if doc.tables else []
    good = good and same(got, DATA, tolerant)
    second = [[c.text for c in r.cells] for r in doc.tables[1].rows] if len(doc.tables) > 1 else []
    merged_ok = bool(second) and second[0][0] == second[0][2] == "Gesamtübersicht" and same(second[1:], MERGED[1:], tolerant)
    text = [p.text for p in doc.paragraphs if p.text]
    order = text == ["Einleitung vor der Tabelle", "Text zwischen den Tabellen", "Abschluss nach der Tabelle"]
    print(f"{'OK    ' if good and merged_ok and order else 'FEHLER'} {label}: Tabellen {len(doc.tables)}, Inhalt {good}, verbunden {merged_ok}, Reihenfolge {order}")
    if not (good and merged_ok and order):
        print("   ", got, second, text)
    return good and merged_ok and order


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        pdf = make_pdf()
        (tmp / "text.pdf").write_bytes(pdf)
        img = pdfium.PdfDocument(pdf)[0].render(scale=300 / 72).to_pil().convert("RGB")
        img.save(tmp / "clean.png")
        skew = img.rotate(1.5, resample=Image.BICUBIC, fillcolor="white").filter(ImageFilter.GaussianBlur(0.8))
        noise = np.random.default_rng(1).normal(0, 9, (skew.height, skew.width, 1))
        Image.fromarray((np.asarray(skew, dtype=np.float32) * 0.93 + noise).clip(0, 255).astype("uint8")).save(tmp / "scan.png")
        results = [check(tmp / "text.pdf", "Textebene"), check(tmp / "clean.png", "Scan sauber"), check(tmp / "scan.png", "Scan schief, verrauscht", tolerant=True)]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
