"""Cnvrtr-Engine: PDF oder Bild zu DOCX. Ausgabe: eine JSON-Zeile auf stdout.

Aufruf: cnvrtr_core EINGABE AUSGABE.docx [--lang deu+eng]
PDFs mit Textebene werden direkt gelesen, alles andere läuft durch Tesseract.
"""
import argparse
import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as raw
from docx import Document
from PIL import Image

from tables import Word, deskew, detect_tables, detect_vector_tables, erase_lines, place_words

IS_WINDOWS = os.name == "nt"
MIN_TEXT_CHARS = 20


def clean_text(text: str) -> str:
    """Macht Text XML-tauglich. PDFium liefert manche Bindestriche als U+0002."""
    text = text.replace("\x02", "-")
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]", "", text)


def find_tesseract() -> tuple[str, dict]:
    """Bevorzugt die mitgelieferte Kopie, sonst die Installation im PATH (Entwicklung)."""
    exe = "tesseract.exe" if IS_WINDOWS else "tesseract"
    base = Path(sys.executable).resolve().parent.parent / "tesseract"
    env = dict(os.environ)
    if (base / "bin" / exe).exists():
        env["TESSDATA_PREFIX"] = str(base / "tessdata")
        return str(base / "bin" / exe), env
    found = shutil.which("tesseract")
    if not found:
        raise RuntimeError("Tesseract nicht gefunden")
    return found, env


def fix_paragraph_signs(text: str) -> str:
    """Tesseract liest § oft als 8, $ oder &. Korrigiert nur eindeutige Stellen."""
    text = re.sub(r"(?<=\s)[$&](\s?\d)", r"§\1", text)
    return re.sub(r"(?m)^(\s*)[8$&S](\s*\d+[a-z]?\b)", r"\1§\2", text)


def ocr_words(image: Image.Image, lang: str) -> list[list[Word]]:
    exe, env = find_tesseract()
    flags = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0
    # Über stdin statt Temp-Datei: Seiteninhalte landen nicht auf der Platte,
    # und der Pfad bleibt für Leptonica unter allen Systemen unproblematisch.
    buffer = io.BytesIO()
    image.save(buffer, "PNG", dpi=(300, 300))
    done = subprocess.run([exe, "stdin", "stdout", "-l", lang, "--psm", "6", "-c", "tessedit_create_tsv=1"],
                          input=buffer.getvalue(), env=env, capture_output=True, creationflags=flags)
    if done.returncode != 0:
        raise RuntimeError(done.stderr.decode("utf-8", "replace").strip() or "Tesseract-Fehler")
    table = done.stdout.decode("utf-8", "replace")
    grouped = defaultdict(list)
    w, h = image.size
    for row in csv.DictReader(table.splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE):
        text = row["text"].strip()
        if row["level"] != "5" or not text or re.fullmatch(r"[|_\u2014\u2013]+", text):
            continue
        x, y, bw, bh = (int(row[k]) for k in ("left", "top", "width", "height"))
        grouped[(int(row["block_num"]), int(row["par_num"]), int(row["line_num"]))].append(
            Word(text, x / w, y / h, (x + bw) / w, (y + bh) / h))
    return [grouped[key] for key in sorted(grouped)]


def text_layer_words(page) -> list[list[Word]]:
    """Wörter mit Position aus der Textebene, in der Reihenfolge des PDFs."""
    textpage = page.get_textpage()
    width, height = page.get_size()
    lines: list[list[Word]] = []
    line: list[Word] = []
    chars: list[str] = []
    box = None

    def flush_word():
        nonlocal chars, box
        if chars and box:
            line.append(Word("".join(chars), box[0] / width, 1 - box[3] / height, box[1] / width, 1 - box[2] / height))
        chars, box = [], None

    for i in range(textpage.count_chars()):
        ch = chr(raw.FPDFText_GetUnicode(textpage.raw, i))
        if ch in "\r\n":
            flush_word()
            if line:
                lines.append(line)
                line = []
        elif ch.isspace():
            flush_word()
        else:
            left, bottom, right, top = textpage.get_charbox(i)
            if box is not None:
                if top < box[2]:
                    # Trennstrich am Zeilenende ohne Umbruchzeichen: neue Zeile.
                    flush_word()
                    if line:
                        lines.append(line)
                        line = []
            box = (left, right, bottom, top) if box is None else (
                min(box[0], left), max(box[1], right), min(box[2], bottom), max(box[3], top))
            chars.append("-" if ch == "\x02" else ch)
    flush_word()
    if line:
        lines.append(line)
    return lines


def scan_items(image: Image.Image, lang: str) -> list:
    """Absätze und Tabellen einer Seite ohne Textebene."""
    image = deskew(image)
    tables = detect_tables(image)
    items = place_words(ocr_words(erase_lines(image, tables), lang), tables)
    return [fix_paragraph_signs(i) if isinstance(i, str) else (i[0], {k: fix_paragraph_signs(v) for k, v in i[1].items()})
            for i in items]


def add_table(doc: Document, table, texts: dict) -> None:
    grid = doc.add_table(rows=table.rows, cols=table.cols)
    grid.style = "Table Grid"
    grid.autofit = False
    section = doc.sections[-1]
    usable = section.page_width - section.left_margin - section.right_margin
    span = table.xs[-1] - table.xs[0]
    merged = set()
    for column in range(table.cols):
        share = (table.xs[column + 1] - table.xs[column]) / span
        grid.columns[column].width = int(usable * share)
        for cell in grid.columns[column].cells:
            cell.width = int(usable * share)
    for r0, c0, r1, c1 in set(table.spans.values()):
        if (r1, c1) != (r0, c0) and (r0, c0) not in merged:
            grid.cell(r0, c0).merge(grid.cell(r1, c1))
            merged.add((r0, c0))
    for (row, column), text in texts.items():
        grid.cell(row, column).text = clean_text(text)
    doc.add_paragraph()


def convert(src: Path, dst: Path, lang: str) -> dict:
    if not src.is_file():
        raise FileNotFoundError(f"Datei nicht gefunden: {src}")
    started = time.perf_counter()
    doc = Document()
    pages = lines_total = ocr_pages = table_count = 0
    def results():
        if src.suffix.lower() != ".pdf":
            yield scan_items(Image.open(src).convert("RGB"), lang), True
            return
        for page in pdfium.PdfDocument(src):
            has_text = len(page.get_textpage().get_text_bounded().strip()) >= MIN_TEXT_CHARS
            # Gedrehte Seiten: Textkoordinaten passen nicht zur Seite, deshalb über OCR.
            if has_text and page.get_rotation() == 0:
                yield place_words(text_layer_words(page), detect_vector_tables(page)), False
            else:
                yield scan_items(page.render(scale=300 / 72).to_pil().convert("RGB"), lang), True

    for items, used_ocr in results():
        if pages:
            doc.add_page_break()
        for item in items:
            if isinstance(item, str):
                doc.add_paragraph(clean_text(item))
                lines_total += 1
            else:
                add_table(doc, *item)
                table_count += 1
        pages += 1
        ocr_pages += used_ocr
    doc.save(dst)
    return {"ok": True, "pages": pages, "ocrPages": ocr_pages, "lines": lines_total, "tables": table_count,
            "output": str(dst), "secs": round(time.perf_counter() - started, 2)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--lang", default="deu+eng")
    args = parser.parse_args()
    try:
        print(json.dumps(convert(args.input, args.output, args.lang), ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    sys.exit(main())
