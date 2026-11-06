"""OCR-Vergleich gegen Solltexte: Zeichen- und Wortfehlerrate, Zeit, Positionsdaten.

Eigene Dokumente: Bild + gleichnamige .txt nach spike/private/ legen (nicht versioniert);
werden mit --private zusätzlich ausgewertet. Es verlässt nichts den Rechner.
"""
import argparse
import csv
import json
import re
import subprocess
import tempfile
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from rapidfuzz.distance import Levenshtein
from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR

ROOT = Path(__file__).parent
CORPUS = ROOT / "out" / "corpus"
VISION_LANG = {"deu": "de-DE", "eng": "en-US", "fra": "fr-FR", "spa": "es-ES", "ita": "it-IT"}


def ordered(lines: list[dict]) -> str:
    """Einfache Lesereihenfolge aus den Boxen, für alle Engines gleich."""
    if not lines:
        return ""
    med = sorted(l["h"] for l in lines)[len(lines) // 2]
    rows: list[list[dict]] = []
    for l in sorted(lines, key=lambda l: l["y"]):
        if rows and abs(rows[-1][0]["y"] - l["y"]) < med * 0.6:
            rows[-1].append(l)
        else:
            rows.append([l])
    return "\n".join(" ".join(l["text"] for l in sorted(r, key=lambda l: l["x"])) for r in rows)


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def tesseract(path: Path, lang: str) -> list[dict]:
    w, h = Image.open(path).size
    out = subprocess.run(["tesseract", str(path), "stdout", "-l", lang, "--psm", "6", "tsv"],
                         capture_output=True, text=True, check=True).stdout
    grouped: dict[tuple, list[dict]] = defaultdict(list)
    for r in csv.DictReader(out.splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE):
        if r["level"] == "5" and r["text"].strip():
            grouped[(r["block_num"], r["par_num"], r["line_num"])].append(r)
    lines = []
    for words in grouped.values():
        x0 = min(int(a["left"]) for a in words)
        y0 = min(int(a["top"]) for a in words)
        x1 = max(int(a["left"]) + int(a["width"]) for a in words)
        y1 = max(int(a["top"]) + int(a["height"]) for a in words)
        lines.append({"text": " ".join(a["text"] for a in words), "x": x0 / w, "y": y0 / h,
                      "w": (x1 - x0) / w, "h": (y1 - y0) / h})
    return lines


def rapid_engine(version, lang_rec):
    return RapidOCR(params={"Rec.ocr_version": version, "Rec.lang_type": lang_rec, "Rec.model_type": ModelType.MOBILE,
                            "Global.log_level": "error"})


def flatten_light(path: Path) -> Path:
    """Vorverarbeitung für Tesseract: Hintergrund ausgleichen und Kontrast strecken."""
    gray = Image.open(path).convert("L")
    bg = np.asarray(gray.filter(ImageFilter.GaussianBlur(40)), dtype=np.float32) + 1
    flat = np.asarray(gray, dtype=np.float32) / bg
    lo, hi = np.percentile(flat, [1, 60])
    arr = ((flat - lo) / max(hi - lo, 1e-3)).clip(0, 1) * 255
    out = Path(tempfile.gettempdir()) / f"prep_{path.name}"
    Image.fromarray(arr.astype("uint8")).save(out)
    return out


def rapid(engine, path: Path) -> list[dict]:
    w, h = Image.open(path).size
    res = engine(str(path))
    if res.boxes is None:
        return []
    lines = []
    for box, text in zip(res.boxes, res.txts):
        xs, ys = [p[0] for p in box], [p[1] for p in box]
        lines.append({"text": text, "x": min(xs) / w, "y": min(ys) / h,
                      "w": (max(xs) - min(xs)) / w, "h": (max(ys) - min(ys)) / h})
    return lines


def build_vision() -> Path:
    exe = Path(tempfile.gettempdir()) / "cnvrtr_vision_ocr"
    subprocess.run(["swiftc", "-O", str(ROOT / "vision_ocr.swift"), "-o", str(exe)], check=True)
    return exe


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--private", action="store_true")
    args = ap.parse_args()

    vision = build_vision()
    latin = rapid_engine(OCRVersion.PPOCRV5, LangRec.LATIN)
    engines = {
        "tesseract": lambda p, l: tesseract(p, l),
        "tesseract+prep": lambda p, l: tesseract(flatten_light(p), l),
        "rapidocr-latin": lambda p, l: rapid(latin, p),
        "apple-vision": lambda p, l: json.loads(subprocess.run(
            [str(vision), str(p), VISION_LANG[l]], capture_output=True, text=True, check=True).stdout),
    }
    samples = []
    for img in sorted(CORPUS.glob("*_*.png")):
        lang, variant = img.stem.split("_", 1)
        samples.append((img, lang, variant, (CORPUS / f"{lang}.txt").read_text(encoding="utf-8"), False))
    if args.private:
        for img in sorted((ROOT / "private").glob("*.png")):
            samples.append((img, "deu", "privat", img.with_suffix(".txt").read_text(encoding="utf-8"), True))

    rows, reports = [], []
    for name, fn in engines.items():
        for img, lang, variant, truth, is_private in samples:
            t0 = time.perf_counter()
            lines = fn(img, lang)
            secs = time.perf_counter() - t0
            got, want = norm(ordered(lines)), norm(truth)
            cer = Levenshtein.distance(got, want) / len(want)
            wer = Levenshtein.distance(got.split(), want.split()) / len(want.split())
            special = re.findall(r"[^\x00-\x7f]", want)
            miss = sum(max(0, want.count(c) - got.count(c)) for c in set(special))
            rows.append({"engine": name, "lang": lang, "variant": variant, "cer": round(cer, 4), "wer": round(wer, 4),
                         "secs": round(secs, 2), "special_total": len(special), "special_missing": miss})
            if not is_private:
                reports.append(f"--- {name} {lang} {variant}\n{ordered(lines)}\n")
            print(f"{name:16}{lang} {variant:9} CER {cer:6.2%} WER {wer:6.2%} {secs:5.2f}s Sonderz. fehlen {miss}/{len(special)}")

    out = ROOT / "out"
    (out / "ocr_results.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    (out / "ocr_transcripts.txt").write_text("\n".join(reports), encoding="utf-8")

    print("\nMittel je Engine und Variante")
    agg = defaultdict(list)
    for r in rows:
        agg[(r["engine"], r["variant"])].append(r)
    for (e, v), rs in sorted(agg.items()):
        n = len(rs)
        print(f"{e:16}{v:9} CER {sum(r['cer'] for r in rs)/n:6.2%} WER {sum(r['wer'] for r in rs)/n:6.2%} "
              f"{sum(r['secs'] for r in rs)/n:5.2f}s Sonderz. fehlen {sum(r['special_missing'] for r in rs)}/{sum(r['special_total'] for r in rs)}")


if __name__ == "__main__":
    main()
