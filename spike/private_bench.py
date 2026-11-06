"""Echter Scan gegen DOCX-Solltext. Gibt nur Kennzahlen aus; Texte bleiben in spike/private/."""
import json, re, subprocess, sys, tempfile, time
from collections import Counter
from pathlib import Path
import docx, pypdfium2 as pdfium
from rapidfuzz.distance import Levenshtein
sys.path.insert(0, str(Path(__file__).parent))
import ocr_bench as b
from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
P = Path(__file__).parent / "private"
pdf = pdfium.PdfDocument(P / "vertrag.pdf")
print("Seiten", len(pdf), "Textebene Zeichen", sum(len(p.get_textpage().get_text_bounded()) for p in pdf))
sollen = {}
for f in sorted(P.glob("soll*.docx")):
    d = docx.Document(f); c = d.core_properties
    sollen[f.stem] = "\n".join(x.text for x in d.paragraphs)
    print(f.stem, "Autor?", bool(c.author), "| Erzeuger:", c.author if c.author in ("python-docx",) else "-", "| geändert", c.modified, "| letzte Bearb. vorhanden", bool(c.last_modified_by), "| Zeichen", len(sollen[f.stem]), "| §", sollen[f.stem].count("§"))
if len(sollen) == 2:
    a, b2 = [b.norm(x) for x in sollen.values()]; print("Soll1/Soll2 Abstand", f"{Levenshtein.distance(a, b2)/max(len(a),1):.2%}")
imgs = []
for i, p in enumerate(pdf):
    o = P / f"seite{i+1}.png"; p.render(scale=300/72).to_pil().convert("RGB").save(o); imgs.append(o)
def mk(**k): return RapidOCR(params={"Rec.ocr_version":OCRVersion.PPOCRV5,"Rec.lang_type":LangRec.LATIN,"Rec.model_type":ModelType.MOBILE,"Global.log_level":"error",**k})
vision = Path(tempfile.gettempdir()) / "cnvrtr_vision_ocr"
r1, r2 = mk(), mk(**{"Det.unclip_ratio":1.0})
def fix(t):
    return re.sub(r"(?m)^(\s*)[8$&S](\s*\d+[a-z]?\b)", r"\1§\2", re.sub(r"(?<=\s)[$&](\s?\d)", r"§\1", t))
E_ = {"apple-vision": lambda p: json.loads(subprocess.run([str(vision), str(p), "de-DE"], capture_output=True, text=True, check=True).stdout),
 "tesseract": lambda p: b.tesseract(p, "deu"), "tesseract+prep": lambda p: b.tesseract(b.flatten_light(p), "deu"),
 "rapidocr": lambda p: b.rapid(r1, p), "rapidocr-unclip1": lambda p: b.rapid(r2, p)}
out = {}
for n, f in E_.items():
    t0 = time.perf_counter(); pages = [f(p) for p in imgs]; s = (time.perf_counter() - t0) / len(imgs)
    out[n] = "\n".join(b.ordered(l) for l in pages); (P / f"ocr_{n}.txt").write_text(out[n], encoding="utf-8")
    out_lines = [len(l) for l in pages]
    print(f"\n{n}: {s:.2f}s/Seite, Zeilen {sum(out_lines)}, §={out[n].count('§')}")
    for sn, want in sollen.items():
        for label, got in ((("roh", out[n]),) + ((("§-Regel", fix(out[n])),) if n.startswith("tess") else ())):
            g, w = b.norm(got), b.norm(want); ws, gs = Counter(w.split()), Counter(g.split())
            print(f"  {sn} {label:8} Recall {sum((ws&gs).values())/sum(ws.values()):6.2%} CER {Levenshtein.distance(g,w)/len(w):6.2%} §={got.count('§')}")
print("\nEngine-Übereinstimmung (CER gegen Vision)")
v = b.norm(out["apple-vision"])
for n, t in out.items():
    if n != "apple-vision": print(f"  {n:18}{Levenshtein.distance(b.norm(t), v)/len(v):6.2%}")
