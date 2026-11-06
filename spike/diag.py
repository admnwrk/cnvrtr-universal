"""Trennt echten Textverlust von Reihenfolgefehlern (Wort-Recall ist reihenfolgeunabhängig)."""
import json, subprocess, sys, tempfile
from collections import Counter
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
import ocr_bench as b, hard_helpers as hh
from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
C=b.CORPUS
def recall(got,want):
    g,w=Counter(b.norm(got).split()),Counter(b.norm(want).split()); return sum((g&w).values())/sum(w.values())
def mk(**k): return RapidOCR(params={"Rec.ocr_version":OCRVersion.PPOCRV5,"Rec.lang_type":LangRec.LATIN,"Rec.model_type":ModelType.MOBILE,"Global.log_level":"error",**k})
cfgs={"default":mk(),"text_score=0":mk(**{"Global.text_score":0.0}),
"+box_thresh.3":mk(**{"Global.text_score":0.0,"Det.box_thresh":0.3}),
"+limit2000":mk(**{"Global.text_score":0.0,"Det.box_thresh":0.3,"Det.limit_type":"max","Det.limit_side_len":2000})}
vision=Path(tempfile.gettempdir())/"cnvrtr_vision_ocr"
samples=[(C/f"{l}_{v}.png",l) for l in b.VISION_LANG for v in("clean300","scan","photo","clean150")]
for i,l in enumerate(b.VISION_LANG):
    p=C/f"{l}_hard.png"; hh.hard(Image.open(C/f"{l}_clean300.png").convert("RGB"),i).save(p); samples.append((p,l))
def report(n,f):
    tot={}
    for p,l in samples:
        v=p.stem.split("_")[1]; want=(C/f"{l}.txt").read_text(); ls=f(p,l)
        tot.setdefault(v,[]).append(recall(" ".join(x["text"] for x in ls),want))
    print(f"{n:16}"+" ".join(f"{v} {sum(r)/len(r):6.1%}(min {min(r):5.1%})" for v,r in tot.items()),flush=True)
for n,e in cfgs.items():
    try: report(n,lambda p,l,e=e:b.rapid(e,p))
    except Exception as x: print(n,"ERR",x)
report("tesseract",lambda p,l:b.tesseract(p,l))
report("apple-vision",lambda p,l:json.loads(subprocess.run([str(vision),str(p),b.VISION_LANG[l]],capture_output=True,text=True,check=True).stdout))
