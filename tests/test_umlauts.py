"""Umlaute und ß bei der Standardsprache deu+eng, Englisch als Gegenprobe.

Aufruf: uv run --group bench python tests/test_umlauts.py [-v]
Echte Wörter mit Umlauten und ß erkennt deu+eng zuverlässig. Nur einzelne Umlaute ohne Wort
(etwa „äöü“) gehen verloren, auch mit deu allein. Ein zweiter OCR-Lauf mit deu zum Zurückholen
der Umlaute wurde gemessen und verworfen: kaum Gewinn bei doppelter Rechenlast.
"""
import difflib
import io
import sys
import tempfile
import time
from pathlib import Path

import docx
import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageFilter
from reportlab.pdfgen import canvas

sys.path.insert(0, str(Path(__file__).parent.parent / "engine"))
from cnvrtr_core import convert

GERMAN = [
    "Öl über Äste, süß und groß",
    "Die Größe der Übergabe ist für Käufer wichtig.",
    "Müller, Schröder und Weiß prüfen die Bürgschaft.",
    "äußerst, Grüße, Straße, öffentlich, Ärger, Übung",
    "Kündigungsfrist gemäß Absatz 3 beträgt drei Monate.",
    "Fuß, Maß, Spaß, Öfen, Tür, Bär, für, Höhe",
]
ENGLISH = [
    "The quick brown fox jumps over the lazy dog.",
    "It's the contractor's responsibility; they'll invoice quarterly.",
    "Payment is due within thirty days of the invoice date.",
    "Whereas the parties wish to amend Schedule B accordingly.",
]
SPECIAL = "äöüÄÖÜß"


def scan(path: Path, font: str, noisy: bool) -> None:
    buf = io.BytesIO()
    page = canvas.Canvas(buf)
    page.setFont(font, 11)
    for number, line in enumerate(GERMAN + ENGLISH):
        page.drawString(60, 790 - number * 22, line)
    page.save()
    image = pdfium.PdfDocument(buf.getvalue())[0].render(scale=300 / 72).to_pil().convert("RGB")
    if noisy:
        image = image.rotate(1.0, resample=Image.BICUBIC, fillcolor="white").filter(ImageFilter.GaussianBlur(0.7))
        noise = np.random.default_rng(2).normal(0, 8, (image.height, image.width, 1))
        image = Image.fromarray((np.asarray(image, dtype=np.float32) * 0.94 + noise).clip(0, 255).astype("uint8"))
    image.save(path)


def missing(got: str, want: str) -> int:
    """Wie viele Umlaute und ß des Solltexts fehlen im Ergebnis."""
    return sum(max(want.count(c) - got.count(c), 0) for c in SPECIAL)


def main() -> int:
    failed = 0
    total_special = sum("\n".join(GERMAN).count(c) for c in SPECIAL)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for font in ("Helvetica", "Times-Roman"):
            for noisy in (False, True):
                image = tmp / f"{font}-{noisy}.png"
                scan(image, font, noisy)
                started = time.perf_counter()
                convert(image, image.with_suffix(".docx"), "deu+eng")
                secs = time.perf_counter() - started
                text = [p.text for p in docx.Document(image.with_suffix(".docx")).paragraphs if p.text]
                german, english = "\n".join(text[: len(GERMAN)]), "\n".join(text[len(GERMAN):])
                lost = missing(german, "\n".join(GERMAN))
                ratio = difflib.SequenceMatcher(None, english, "\n".join(ENGLISH)).ratio()
                # Höchstens ein verlorenes Sonderzeichen je Seite; Englisch darf nicht schlechter werden
                good = lost <= 1 and ratio >= 0.98
                failed += not good
                label = f"{font}, {'verrauscht' if noisy else 'sauber'}"
                print(f"{'OK    ' if good else 'FEHLER'} {label}: Umlaute/ß fehlen {lost} von {total_special}, "
                      f"Englisch {ratio:.1%}, {secs:.1f} s")
                if not good or "-v" in sys.argv:
                    for line in text:
                        print("      ", line)
    print(f"\n{failed} Fehler" if failed else "\nAlles bestanden")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
