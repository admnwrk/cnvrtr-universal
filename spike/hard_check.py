"""Ursache der fehlenden Zeilen bei RapidOCR und Stresstest mit stark verschlechterten Scans."""
import io, re, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
from rapidfuzz.distance import Levenshtein
sys.path.insert(0, str(Path(__file__).parent))
import ocr_bench as b
from rapidocr import LangRec, OCRVersion

C = b.CORPUS
def hard(img, seed):
    """Kopie einer Kopie, 150 dpi: starke Unschärfe, Rauschen, grobes JPEG, 2,5 Grad schief."""
    img = img.resize((img.width // 2, img.height // 2), Image.LANCZOS).rotate(2.5, resample=Image.BICUBIC, fillcolor="white").filter(ImageFilter.GaussianBlur(1.0))
    r = np.random.default_rng(seed)
    a = np.asarray(img, dtype=np.float32) * .85 + r.normal(0, 18, (img.height, img.width, 1))
    buf = io.BytesIO(); Image.fromarray(a.clip(0, 255).astype("uint8")).save(buf, "JPEG", quality=25)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")
def down(p, long_side=1754):
    im = Image.open(p); f = long_side / max(im.size)
    if f >= 1: return p
    o = Path(tempfile.gettempdir()) / f"d_{p.name}"; im.resize((round(im.width*f), round(im.height*f)), Image.LANCZOS).save(o); return o

latin = b.rapid_engine(OCRVersion.PPOCRV5, LangRec.LATIN)
print("Ursache: Zeichenfehler RapidOCR je Eingangsgröße")
for v in ("clean300", "scan"):
    for l in b.VISION_LANG:
        p = C / f"{l}_{v}.png"; want = b.norm((C / f"{l}.txt").read_text())
        e = lambda q: Levenshtein.distance(b.norm(b.ordered(b.rapid(latin, q))), want) / len(want)
        print(f" {l} {v:9} original {e(p):6.2%} | auf 1754px {e(down(p)):6.2%}")
vision = Path(tempfile.gettempdir()) / "cnvrtr_vision_ocr"
eng = {"tesseract": lambda p, l: b.tesseract(p, l), "tesseract+prep": lambda p, l: b.tesseract(b.flatten_light(p), l),
       "rapidocr": lambda p, l: b.rapid(latin, down(p)),
       "apple-vision": lambda p, l: __import__("json").loads(subprocess.run([str(vision), str(p), b.VISION_LANG[l]], capture_output=True, text=True, check=True).stdout)}
print("Stresstest (Kopie einer Kopie)")
for n, f in eng.items():
    cs, sp, tot, par = [], 0, 0, 0
    for i, l in enumerate(b.VISION_LANG):
        p = C / f"{l}_hard.png"; hard(Image.open(C / f"{l}_clean300.png").convert("RGB"), i).save(p)
        want = b.norm((C / f"{l}.txt").read_text()); got = b.norm(b.ordered(f(p, l)))
        cs.append(Levenshtein.distance(got, want) / len(want))
        s = re.findall(r"[^\x00-\x7f]", want); tot += len(s); sp += sum(max(0, want.count(c) - got.count(c)) for c in set(s))
        par += want.count("§") and max(0, want.count("§") - got.count("§"))
    print(f" {n:15} CER {sum(cs)/5:6.2%} max {max(cs):6.2%} Sonderz. fehlen {sp}/{tot} davon § {par}/{5}")
