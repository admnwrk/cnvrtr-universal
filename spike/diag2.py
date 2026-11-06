"""Verschmelzen dicht stehende Zeilen in der Detektion? Boxhöhen und Wirkung von unclip_ratio."""
import sys
from collections import Counter
from pathlib import Path
from PIL import Image
sys.path.insert(0, str(Path(__file__).parent))
import ocr_bench as b
from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
C=b.CORPUS
def mk(**k): return RapidOCR(params={"Rec.ocr_version":OCRVersion.PPOCRV5,"Rec.lang_type":LangRec.LATIN,"Rec.model_type":ModelType.MOBILE,"Global.log_level":"error",**k})
def rec(ls,l):
    g,w=Counter(b.norm(" ".join(x["text"] for x in ls)).split()),Counter(b.norm((C/f"{l}.txt").read_text()).split());return sum((g&w).values())/sum(w.values())
d=mk(); ls=b.rapid(d,C/"eng_clean300.png"); im=Image.open(C/"eng_clean300.png")
print("eng clean300:",[(round(x["h"]*im.height),x["text"][:34]) for x in sorted(ls,key=lambda x:x["y"])])
vs=[f"{l}_{v}.png" for l in b.VISION_LANG for v in("clean300","scan")]
for u in (1.6,1.4,1.2,1.0):
  e=mk(**{"Det.unclip_ratio":u}); r=[rec(b.rapid(e,C/n),n[:3]) for n in vs]
  print(f"unclip {u}: mittel {sum(r)/len(r):.1%} min {min(r):.1%}",flush=True)
