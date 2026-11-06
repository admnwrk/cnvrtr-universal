"""Prüft, welche Inline-Formatierung sich mit PDFium aus einer Textebene zurückgewinnen lässt.

Fett/Kursiv: Fontname, Gewicht, Flags. Hoch-/Tiefstellung: Größe und Grundlinie je Zeile.
Unter-/Durchstreichung: dünne waagerechte Pfade relativ zur Textbox (Grafik, kein Textattribut).
"""
import ctypes
import json
from pathlib import Path

import pypdfium2 as pdfium
import pypdfium2.raw as raw

CORPUS = Path(__file__).parent / "out" / "corpus"


def font_info(tp, i: int) -> tuple[str, int, float, int]:
    flags = ctypes.c_int()
    buf = ctypes.create_string_buffer(256)
    raw.FPDFText_GetFontInfo(tp, i, buf, 256, flags)
    return (buf.value.decode(errors="replace"), raw.FPDFText_GetFontWeight(tp, i),
            raw.FPDFText_GetFontSize(tp, i), flags.value)


def char_box(tp, i: int) -> tuple[float, float, float, float]:
    l, r, b, t = (ctypes.c_double() for _ in range(4))
    raw.FPDFText_GetCharBox(tp, i, l, r, b, t)
    return l.value, r.value, b.value, t.value


def h_rules(page) -> list[tuple[float, float, float]]:
    rules = []
    for obj in page.get_objects(filter=[raw.FPDF_PAGEOBJ_PATH]):
        l, b, r, t = obj.get_bounds()
        if r - l > 5 and t - b < 2.5:
            rules.append((l, r, (t + b) / 2))
    return rules


def spans(page) -> list[dict]:
    textpage = page.get_textpage()  # Referenz halten, sonst schließt der GC die Textseite
    tp = textpage.raw
    n = raw.FPDFText_CountChars(tp)
    out, cur = [], None
    for i in range(n):
        ch = chr(raw.FPDFText_GetUnicode(tp, i))
        if ch in "\r\n\x00":
            cur = None
            continue
        name, weight, size, flags = font_info(tp, i)
        l, r, b, t = char_box(tp, i)
        key = (name, size)
        if cur is None or cur["key"] != key:
            cur = {"key": key, "text": "", "font": name, "weight": weight, "size": size, "flags": flags,
                   "l": l, "r": r, "b": b, "t": t}
            out.append(cur)
        cur["text"] += ch
        if ch != " ":
            cur.update(l=min(cur["l"], l), r=max(cur["r"], r), b=min(cur["b"], b), t=max(cur["t"], t))
    return out


def classify(page) -> list[dict]:
    items = spans(page)
    rules = h_rules(page)
    sizes = sorted(s["size"] for s in items)
    body = sizes[len(sizes) // 2]
    result = []
    for s in items:
        name = s["font"].lower()
        attrs = {"text": s["text"].strip()}
        if "bold" in name or s["weight"] >= 600 or s["flags"] & (1 << 18):
            attrs["bold"] = True
        if "italic" in name or "oblique" in name or s["flags"] & (1 << 6):
            attrs["italic"] = True
        h = s["t"] - s["b"]
        for rl, rr, ry in rules:
            overlap = min(rr, s["r"]) - max(rl, s["l"])
            if overlap < 0.8 * (s["r"] - s["l"]):
                continue
            if s["b"] - 3.5 <= ry <= s["b"] + 0.2 * h:
                attrs["underline"] = True
            elif s["b"] + 0.25 * h < ry < s["t"] - 0.1 * h:
                attrs["strike"] = True
        if s["size"] < body * 0.8:
            # Grundlinie gegenüber dem Text davor in derselben Zeile (Basis-Span)
            prev = next((p for p in reversed(result) if p.get("_b") and abs(p["_b"] - s["b"]) < 12), None)
            if prev is not None:
                attrs["superscript" if s["b"] > prev["_b"] else "subscript"] = True
        attrs["_b"] = s["b"]
        result.append(attrs)
    return result


def main() -> None:
    truth = json.loads((CORPUS / "format_truth.json").read_text(encoding="utf-8"))
    page = pdfium.PdfDocument(CORPUS / "format.pdf")[0]
    found = classify(page)
    ok = 0
    for want in truth:
        got = next((f for f in found if f["text"] == want["text"]), None)
        attrs_got = {k: v for k, v in (got or {}).items() if k not in ("text", "_b")}
        attrs_want = {k: v for k, v in want.items() if k != "text"}
        good = got is not None and attrs_got == attrs_want
        ok += good
        print(f"{'OK ' if good else 'FEHLER'} {want['text']:26} soll {attrs_want} ist {attrs_got}")
    print(f"{ok}/{len(truth)} korrekt")


if __name__ == "__main__":
    main()
