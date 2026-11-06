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
from docx import Document
from PIL import Image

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


def ocr_lines(image: Image.Image, lang: str) -> list[str]:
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
    for row in csv.DictReader(table.splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row["level"] == "5" and row["text"].strip():
            grouped[(int(row["block_num"]), int(row["par_num"]), int(row["line_num"]))].append(row["text"])
    return [fix_paragraph_signs(" ".join(grouped[key])) for key in sorted(grouped)]


def pdf_page_lines(page, lang: str) -> tuple[list[str], bool]:
    textpage = page.get_textpage()
    text = textpage.get_text_bounded()
    if len(text.strip()) >= MIN_TEXT_CHARS:
        return [line.strip() for line in text.splitlines() if line.strip()], False
    return ocr_lines(page.render(scale=300 / 72).to_pil().convert("RGB"), lang), True


def convert(src: Path, dst: Path, lang: str) -> dict:
    if not src.is_file():
        raise FileNotFoundError(f"Datei nicht gefunden: {src}")
    started = time.perf_counter()
    doc, pages, lines, ocr_pages = Document(), 0, 0, 0
    if src.suffix.lower() == ".pdf":
        pdf = pdfium.PdfDocument(src)
        results = (pdf_page_lines(page, lang) for page in pdf)
    else:
        results = iter([(ocr_lines(Image.open(src).convert("RGB"), lang), True)])
    for page_lines, used_ocr in results:
        if pages:
            doc.add_page_break()
        for line in page_lines:
            doc.add_paragraph(clean_text(line))
        pages += 1
        lines += len(page_lines)
        ocr_pages += used_ocr
    doc.save(dst)
    return {"ok": True, "pages": pages, "ocrPages": ocr_pages, "lines": lines, "output": str(dst),
            "secs": round(time.perf_counter() - started, 2)}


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
