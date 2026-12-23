"""Cnvrtr-Engine: PDF oder Bild zu DOCX, RTF oder ODT.

Einfacher Aufruf: cnvrtr_core EINGABE AUSGABE [--lang deu+eng]
Für die App:      cnvrtr_core --request   (erste stdin-Zeile: JSON-Auftrag)

Auf stdout steht je Zeile ein JSON-Objekt: Fortschritt mit "event", zuletzt das Ergebnis mit "ok".
"""
import argparse
import csv
import ctypes
import hashlib
import io
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import time
import urllib.request
import warnings
from collections import defaultdict
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as raw
import truststore
from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError

import layout
import writers
from tessdata_sums import SHA256 as TESSDATA_SHA256, URL as TESSDATA_URL
from tables import Word, deskew, detect_tables, detect_vector_tables, erase_lines, place_words

IS_WINDOWS = os.name == "nt"
MIN_TEXT_CHARS = 20
IMAGE_TYPES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}
DOWNLOADABLE = {
    "por", "nld", "pol", "tur", "rus", "jpn", "chi_sim",
    "ces", "slk", "dan", "swe", "nor", "fin", "hun", "ron", "hrv", "slv", "cat", "ukr", "bul", "ell", "lit", "lav", "est", "vie", "kor", "chi_tra",
}
LANG_RE = re.compile(r"[a-z_]{3,8}(\+[a-z_]{3,8}){0,5}")
# Grenzen gegen präparierte Dateien, die Speicher oder Rechenzeit sprengen sollen
MAX_PIXELS = 120_000_000      # je Seite bzw. Bild, etwa A0 bei 300 dpi
MAX_PAGES = 1000              # je Datei
DPI_RANGE = (72, 600)
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
warnings.simplefilter("error", Image.DecompressionBombWarning)


class EngineError(Exception):
    def __init__(self, message: str, code: str = ""):
        super().__init__(message)
        self.code = code


def emit(**event) -> None:
    print(json.dumps(event, ensure_ascii=False), flush=True)


def user_tessdata() -> Path:
    base = os.environ.get("CNVRTR_DATA_DIR") or str(Path.home() / ".cnvrtr")
    return Path(base) / "tessdata"


def bundled_tesseract() -> Path | None:
    base = Path(sys.executable).resolve().parent.parent / "tesseract"
    return base if (base / "tessdata").is_dir() else None


def find_tesseract(lang: str = "") -> tuple[str, dict]:
    """Bevorzugt die mitgelieferte Kopie, sonst die Installation im PATH (Entwicklung)."""
    exe = "tesseract.exe" if IS_WINDOWS else "tesseract"
    env = dict(os.environ)
    base = bundled_tesseract()
    extra = user_tessdata()
    codes = [code for code in lang.split("+") if code]
    if base and (base / "bin" / exe).exists():
        bundled = base / "tessdata"
        if all((bundled / f"{code}.traineddata").exists() for code in codes):
            env["TESSDATA_PREFIX"] = str(bundled)
        else:
            # Tesseract kennt nur einen Datenordner: fehlende Standardsprachen dorthin kopieren.
            extra.mkdir(parents=True, exist_ok=True)
            for code in codes:
                source = bundled / f"{code}.traineddata"
                if source.exists() and not (extra / source.name).exists():
                    shutil.copy2(source, extra / source.name)
            env["TESSDATA_PREFIX"] = str(extra)
        return str(base / "bin" / exe), env
    # Im fertigen Build nur die mitgelieferte Kopie: Ein fremdes tesseract im PATH darf nicht starten.
    found = None if getattr(sys, "frozen", False) else shutil.which("tesseract")
    if not found:
        raise EngineError("Tesseract nicht gefunden")
    if codes and all((extra / f"{code}.traineddata").exists() for code in codes):
        env["TESSDATA_PREFIX"] = str(extra)
    return found, env


def fix_paragraph_signs(text: str) -> str:
    """Tesseract liest § oft als 8, $ oder &. Korrigiert nur eindeutige Stellen."""
    text = re.sub(r"(?<=\s)[$&](\s?\d)", r"§\1", text)
    return re.sub(r"(?m)^(\s*)[8$&S](\s*\d+[a-z]?\b)", r"\1§\2", text)


def fix_line_signs(words: list[Word]) -> list[Word]:
    fixed = fix_paragraph_signs(" ".join(w.text for w in words)).split(" ")
    if len(fixed) == len(words):
        for word, text in zip(words, fixed):
            word.text = text
    return words


def ocr_words(image: Image.Image, lang: str, dpi: int = 300) -> list[list[Word]]:
    exe, env = find_tesseract(lang)
    flags = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0
    # Über stdin statt Temp-Datei: Seiteninhalte landen nicht auf der Platte,
    # und der Pfad bleibt für Leptonica unter allen Systemen unproblematisch.
    buffer = io.BytesIO()
    image.save(buffer, "PNG", dpi=(dpi, dpi))
    done = subprocess.run([exe, "stdin", "stdout", "-l", lang, "--psm", "6", "-c", "tessedit_create_tsv=1"],
                          input=buffer.getvalue(), env=env, capture_output=True, creationflags=flags)
    if done.returncode != 0:
        raise EngineError(done.stderr.decode("utf-8", "replace").strip() or "Tesseract-Fehler")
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


def _font_style(textpage, index: int, cache: dict) -> tuple[bool, bool, float]:
    """Fett und kursiv aus Fontname, Gewicht und Flags, dazu die Größe."""
    flags = ctypes.c_int()
    buffer = ctypes.create_string_buffer(256)
    raw.FPDFText_GetFontInfo(textpage, index, buffer, 256, flags)
    weight = raw.FPDFText_GetFontWeight(textpage, index)
    size = raw.FPDFText_GetFontSize(textpage, index)
    key = (buffer.value, weight, flags.value)
    if key not in cache:
        name = buffer.value.decode("utf-8", "replace").lower()
        cache[key] = (any(part in name for part in ("bold", "black", "heavy", "semibold", "demi"))
                      or weight >= 600 or bool(flags.value & (1 << 18)),
                      "italic" in name or "oblique" in name or bool(flags.value & (1 << 6)))
    return (*cache[key], size)


def _rules(page) -> list[tuple[float, float, float]]:
    """Dünne waagerechte Linien als (links, rechts, y), relativ zur Seite mit Ursprung oben."""
    width, height = page.get_size()
    rules = []
    for obj in page.get_objects(filter=[raw.FPDF_PAGEOBJ_PATH]):
        left, bottom, right, top = obj.get_bounds()
        if right - left > 5 and top - bottom < 2.5:
            rules.append((left / width, right / width, 1 - (top + bottom) / 2 / height))
    return rules


def _mark_lines(line: list[Word], rules: list, page_height: float) -> None:
    """Unter- und Durchstreichung sind im PDF Grafik, kein Textattribut."""
    extent = max(w.x1 for w in line) - min(w.x0 for w in line)
    sizes = sorted(w.size for w in line)
    body = sizes[len(sizes) // 2]
    for word in line:
        high = word.y1 - word.y0
        for left, right, y in rules:
            if right - left > extent + 0.02:  # Trennlinie über die Seite, keine Hervorhebung
                continue
            if min(right, word.x1) - max(left, word.x0) < 0.8 * (word.x1 - word.x0):
                continue
            if word.y1 - 0.2 * high <= y <= word.y1 + 3.5 / page_height:
                word.underline = True
            elif word.y0 + 0.1 * high < y < word.y1 - 0.25 * high:
                word.strike = True
        if word.size and body and word.size < body * 0.8:
            base = [w for w in line if w.size >= body * 0.8]
            if base:
                baseline = sum(w.y1 for w in base) / len(base)
                word.superscript = word.y1 < baseline - 0.1 * high
                word.subscript = word.y1 > baseline + 0.1 * high


def text_layer_words(page) -> list[list[Word]]:
    """Wörter mit Position und Formatierung aus der Textebene, in der Reihenfolge des PDFs."""
    textpage = page.get_textpage()
    width, height = page.get_size()
    lines: list[list[Word]] = []
    line: list[Word] = []
    chars: list[str] = []
    box = None
    votes = [0, 0, 0]
    sizes: list[float] = []
    cache: dict = {}

    def flush_word():
        nonlocal chars, box, votes, sizes
        if chars and box:
            line.append(Word("".join(chars), box[0] / width, 1 - box[3] / height, box[1] / width, 1 - box[2] / height,
                             bold=votes[0] * 2 > votes[2], italic=votes[1] * 2 > votes[2],
                             size=sorted(sizes)[len(sizes) // 2]))
        chars, box, votes, sizes = [], None, [0, 0, 0], []

    def flush_line():
        nonlocal line
        flush_word()
        if line:
            lines.append(line)
            line = []

    for i in range(textpage.count_chars()):
        ch = chr(raw.FPDFText_GetUnicode(textpage.raw, i))
        if ch in "\r\n":
            flush_line()
        elif ch.isspace():
            flush_word()
        else:
            left, bottom, right, top = textpage.get_charbox(i)
            if box is not None and top < box[2]:
                # Trennstrich am Zeilenende ohne Umbruchzeichen: neue Zeile.
                flush_line()
            box = (left, right, bottom, top) if box is None else (
                min(box[0], left), max(box[1], right), min(box[2], bottom), max(box[3], top))
            chars.append("-" if ch == "\x02" else ch)
            bold, italic, size = _font_style(textpage.raw, i, cache)
            votes = [votes[0] + bold, votes[1] + italic, votes[2] + 1]
            sizes.append(size)
    flush_line()
    rules = _rules(page)
    for words in lines:
        _mark_lines(words, rules, height)
    return lines


def scan_items(image: Image.Image, lang: str, dpi: int = 300) -> list:
    """Absätze und Tabellen einer Seite ohne Textebene."""
    image = deskew(image)
    tables = detect_tables(image)
    placed = place_words(ocr_words(erase_lines(image, tables), lang, dpi), tables)
    fixed = [fix_line_signs(i) if isinstance(i, list) else (i[0], {k: fix_paragraph_signs(v) for k, v in i[1].items()})
             for i in placed]
    return layout.page_items(fixed)


def detect_format(width_pt: float, height_pt: float) -> tuple[str, str]:
    """Passt die Quellseite an das nächste Standardformat an."""
    short, long = sorted((width_pt, height_pt))
    best = min(writers.PAGE_DXA, key=lambda k: abs(writers.PAGE_DXA[k][0] / 20 - short) + abs(writers.PAGE_DXA[k][1] / 20 - long))
    return best, "landscape" if width_pt > height_pt else "portrait"


def extract(src: Path, lang: str, dpi: int, progress=lambda *a: None) -> tuple[list[layout.Page], tuple[str, str]]:
    suffix = src.suffix.lower()
    pages: list[layout.Page] = []
    if suffix == ".pdf":
        document = pdfium.PdfDocument(src)
        total = len(document)
        detected = None
        if total > MAX_PAGES:
            raise EngineError(f"Zu viele Seiten: {src.name} ({total}, höchstens {MAX_PAGES})", "too_large")
        for number, page in enumerate(document, 1):
            if detected is None:
                detected = detect_format(*page.get_size())
            has_text = len(page.get_textpage().get_text_bounded().strip()) >= MIN_TEXT_CHARS
            # Gedrehte Seiten: Textkoordinaten passen nicht zur Seite, deshalb über OCR.
            if has_text and page.get_rotation() == 0:
                progress("text", number, total)
                raw_items = place_words(text_layer_words(page), detect_vector_tables(page))
                pages.append(layout.Page(number, layout.page_items(raw_items, keep_order=True), False))
            else:
                progress("ocr", number, total)
                width, height = page.get_size()
                # Riesige Seitenmaße werden heruntergerechnet statt den Speicher zu füllen
                scale = min(dpi / 72, (MAX_PIXELS / max(width * height, 1)) ** 0.5)
                image = page.render(scale=scale).to_pil().convert("RGB")
                pages.append(layout.Page(number, scan_items(image, lang, dpi), True))
    elif suffix in IMAGE_TYPES:
        try:
            with Image.open(src) as image:
                count = getattr(image, "n_frames", 1)
                if count > MAX_PAGES:
                    raise EngineError(f"Zu viele Seiten: {src.name} ({count}, höchstens {MAX_PAGES})", "too_large")
                detected = None
                # Seite für Seite, damit nie alle Seiten gleichzeitig im Speicher liegen
                for number, raw_frame in enumerate(ImageSequence.Iterator(image), 1):
                    if raw_frame.width * raw_frame.height > MAX_PIXELS:
                        raise EngineError(f"Bild zu groß: {src.name}", "too_large")
                    frame = ImageOps.exif_transpose(raw_frame).convert("RGB")
                    if detected is None:
                        detected = detect_format(frame.width / 150 * 72, frame.height / 150 * 72)
                    progress("ocr", number, count)
                    pages.append(layout.Page(number, scan_items(frame, lang), True))
        except (UnidentifiedImageError, Image.DecompressionBombError, Image.DecompressionBombWarning):
            raise EngineError(f"Bild nicht lesbar oder zu groß: {src.name}", "unsupported") from None
    else:
        raise EngineError(f"Dateityp nicht unterstützt: {src.name}", "unsupported")
    layout.reconcile_section_markers(pages)
    layout.strip_running_headers(pages)
    layout.merge_across_pages(pages)
    return pages, detected


def unique_path(path: Path) -> Path:
    """Vorhandene Dateien, etwa schon bearbeitete Dokumente, werden nie still überschrieben."""
    if not path.exists():
        return path
    number = 2
    while (candidate := path.with_name(f"{path.stem} {number}{path.suffix}")).exists():
        number += 1
    return candidate


def _resolve_size(request: dict, detected: tuple[str, str]) -> tuple[int, int]:
    if request.get("pageMode") == "manual":
        return writers.page_dxa(request.get("pageFormat", "a4"), request.get("orientation", "portrait"))
    return writers.page_dxa(*detected)


def convert_request(request: dict, notify=lambda **e: None) -> dict:
    started = time.perf_counter()
    inputs = [Path(p) for p in request["inputs"]]
    fmt = request.get("format", "docx")
    if fmt not in ("docx", "rtf", "odt"):
        raise EngineError(f"Ausgabeformat nicht unterstützt: {fmt}")
    lang = request.get("lang") or "deu+eng"
    if not LANG_RE.fullmatch(lang):
        raise EngineError(f"Ungültige Sprachangabe: {lang}")
    dpi = min(max(int(request.get("dpi") or 300), DPI_RANGE[0]), DPI_RANGE[1])
    merged = request.get("mode") == "merged"
    output = Path(request["output"]) if request.get("output") else None
    folder = Path(request["outputDir"]) if request.get("outputDir") else None
    if len(inputs) > 1 and output and not merged:
        raise EngineError("Mehrere Dateien einzeln brauchen einen Ausgabeordner")
    template = request.get("template") if fmt == "docx" else None
    if template and Path(template).suffix.lower() not in (".docx", ".dotx"):
        raise EngineError("Vorlage muss .docx oder .dotx sein")
    warnings: list[str] = []
    outputs: list[str] = []
    stats = {"pages": 0, "ocrPages": 0, "lines": 0, "tables": 0}
    collected: list[layout.Page] = []
    first_format = None

    def process(src: Path, index: int) -> tuple[list[layout.Page], tuple[str, str]]:
        if not src.is_file():
            raise EngineError(f"Datei nicht gefunden: {src}")

        def progress(stage, page, total):
            notify(event="progress", stage=stage, page=page, total=total, file=src.name,
                   fileIndex=index + 1, fileCount=len(inputs))

        pages, detected = extract(src, lang, dpi, progress)
        for page in pages:
            stats["pages"] += 1
            stats["ocrPages"] += page.used_ocr
            for item in page.items:
                stats["tables" if isinstance(item, layout.TableItem) else "lines"] += 1
        return pages, detected

    def finish(pages: list[layout.Page], dst: Path, detected: tuple[str, str]) -> None:
        if not any(page.items for page in pages):
            raise EngineError("Kein Text erkannt", "no_content")
        notify(event="progress", stage="build", page=1, total=1, file=dst.name, fileIndex=1, fileCount=1)
        warnings.extend(writers.write(pages, dst, fmt, _resolve_size(request, detected), _clean_typography(request.get("typography")), template))
        outputs.append(str(dst))

    for index, src in enumerate(inputs):
        pages, detected = process(src, index)
        if merged:
            first_format = first_format or detected
            for page in pages:
                page.source = src.name
            collected += pages
        else:
            dst = output or unique_path((folder or src.parent) / f"{src.stem}.{fmt}")
            finish(pages, dst, detected)
    if merged:
        dst = output or unique_path((folder or inputs[0].parent) / f"{inputs[0].stem}-zusammengefuehrt.{fmt}")
        finish(collected, dst, first_format)
    return {"ok": True, "outputs": outputs, "output": outputs[0], "warnings": warnings, **stats,
            "secs": round(time.perf_counter() - started, 2)}


def convert(src: Path, dst: Path, lang: str, **options) -> dict:
    return convert_request({"inputs": [str(src)], "output": str(dst), "lang": lang,
                            "format": dst.suffix.lstrip(".").lower() or "docx", **options})


MAX_MERGE_INPUTS = 200


def merge_pdfs(request: dict) -> dict:
    inputs = request["inputs"]
    if len(inputs) > MAX_MERGE_INPUTS:
        raise EngineError(f"Zu viele Dateien zum Zusammenführen (höchstens {MAX_MERGE_INPUTS})", "too_large")
    target = pdfium.PdfDocument.new()
    pages = 0
    for path in inputs:
        if Path(path).suffix.lower() != ".pdf":
            raise EngineError("Zusammenführen geht nur mit PDFs", "merge_only_pdf")
        source = pdfium.PdfDocument(path)
        if pages + len(source) > MAX_PAGES:
            raise EngineError(f"Zu viele Seiten zum Zusammenführen (höchstens {MAX_PAGES})", "too_large")
        target.import_pages(source, index=pages)
        pages += len(source)
    output = Path(request["output"])
    if output.suffix.lower() != ".pdf":
        raise EngineError("Ziel muss eine PDF-Datei sein")
    part = output.with_name(output.name + ".part")
    try:
        target.save(part)
        part.replace(output)
    finally:
        part.unlink(missing_ok=True)
    return {"ok": True, "output": str(output), "outputs": [str(output)], "pages": pages, "warnings": []}


FONT_NAME_BAD = re.compile(r"[\x00-\x1f\x7f;{}\\]")


def _clean_typography(raw) -> dict:
    """Schriftangaben aus der Oberfläche prüfen: Name ohne Steuerzeichen und ohne Zeichen,
    die RTF-Schrifttabellen aufbrechen; Größe 6–48 pt; fett nur als Wahrheitswert."""
    base = writers.preset("sans")
    if not isinstance(raw, dict):
        return base
    for key, default in base.items():
        style = raw.get(key)
        if not isinstance(style, dict):
            continue
        name = FONT_NAME_BAD.sub("", str(style.get("fontName") or "")).strip()[:100]
        try:
            size = min(max(float(style.get("fontSize")), 6.0), 48.0)
        except (TypeError, ValueError):
            size = default["fontSize"]
        base[key] = {"fontName": name or default["fontName"], "fontSize": size,
                     "bold": style.get("bold") is True}
    return base


MAX_LANGUAGE_BYTES = 40 * 1024 * 1024   # größte tessdata_fast-Datei liegt deutlich darunter


class _HttpsOnlyRedirect(urllib.request.HTTPRedirectHandler):
    """Weiterleitungen nur auf HTTPS (urllib folgt sonst auch auf http://)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith("https://"):
            raise EngineError("Unsichere Weiterleitung beim Download", "checksum")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download_language(request: dict) -> dict:
    code = request.get("code")
    if code not in DOWNLOADABLE:
        raise EngineError(f"Unbekannte Sprache: {code}")
    target = user_tessdata() / f"{code}.traineddata"
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_suffix(".part")
    context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=context), _HttpsOnlyRedirect())
    digest = hashlib.sha256()
    try:
        with opener.open(TESSDATA_URL + target.name, timeout=300) as response, part.open("wb") as handle:
            size = 0
            while chunk := response.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_LANGUAGE_BYTES:
                    raise EngineError("Download größer als erwartet", "checksum")
                digest.update(chunk)
                handle.write(chunk)
        digest = digest.hexdigest()
        if digest != TESSDATA_SHA256.get(target.name):
            raise EngineError("Download beschädigt oder verändert (Prüfsumme falsch)", "checksum")
        part.replace(target)
    finally:
        part.unlink(missing_ok=True)
    return {"ok": True, "code": code}


def languages() -> dict:
    return {"ok": True, "installed": sorted(p.stem for p in user_tessdata().glob("*.traineddata"))} if user_tessdata().is_dir() else {"ok": True, "installed": []}


def handle_request() -> dict:
    request = json.loads(sys.stdin.readline())
    action = request.get("action", "convert")
    if action == "merge":
        return merge_pdfs(request)
    if action == "download_language":
        return download_language(request)
    if action == "languages":
        return languages()
    if action != "convert":
        raise EngineError(f"Unbekannte Aktion: {action}")
    return convert_request(request, emit)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.stdin.reconfigure(encoding="utf-8") if hasattr(sys.stdin, "reconfigure") else None
    try:
        if "--request" in sys.argv[1:]:
            result = handle_request()
        else:
            parser = argparse.ArgumentParser()
            parser.add_argument("input", type=Path)
            parser.add_argument("output", type=Path)
            parser.add_argument("--lang", default="deu+eng")
            args = parser.parse_args()
            result = convert(args.input, args.output, args.lang)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc), "code": getattr(exc, "code", "")}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    code = main()
    sys.exit(code)
