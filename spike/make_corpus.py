"""Erzeugt den synthetischen Testkorpus: Seiten mit bekanntem Solltext und Scan-Varianten.

Ausgabe in spike/out/corpus: <sprache>_<variante>.png + <sprache>.txt, format.pdf + format_truth.json
"""
import io
import json
import random
from pathlib import Path

import numpy as np
import pypdfium2 as pdfium
from PIL import Image, ImageFilter
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

OUT = Path(__file__).parent / "out" / "corpus"
FONTS = Path("/System/Library/Fonts/Supplemental")
for name, file in {
    "TNR": "Times New Roman.ttf", "TNR-B": "Times New Roman Bold.ttf", "TNR-I": "Times New Roman Italic.ttf",
    "Arial": "Arial.ttf", "Arial-B": "Arial Bold.ttf",
}.items():
    pdfmetrics.registerFont(TTFont(name, str(FONTS / file)))

TEXTS = {
    "deu": """§ 1 Firma und Sitz der Gesellschaft
(1) Die Gesellschaft führt die Firma Müller & Söhne Grundstücksverwaltung GmbH.
(2) Der Sitz der Gesellschaft ist Würzburg; Änderungen bedürfen eines Beschlusses.
§ 2 Gegenstand des Unternehmens
(1) Gegenstand ist die Verwaltung eigenen Vermögens, insbesondere von Grundstücken
und grundstücksgleichen Rechten, außer Geschäften nach § 34c Gewerbeordnung.
(2) Die Gesellschaft darf Zweigniederlassungen im In- und Ausland errichten.
§ 3 Stammkapital und Geschäftsanteile
(1) Das Stammkapital beträgt 25.000,00 EUR (in Worten: fünfundzwanzigtausend Euro).
(2) Hiervon übernimmt Frau Jörg-Weiß 12.500,00 EUR und Herr Größer 12.500,00 EUR.
(3) Die Einlagen sind zu 50 % sofort und im Übrigen auf Anforderung fällig.
§ 4 Geschäftsführung, Vertretung und Haftung
Die Geschäftsführer vertreten die Gesellschaft gemäß § 35 GmbHG; Näheres regelt
ein Beschluss vom 14.03.2021 (Az. 7 HRB 1389/21), abrufbar unter info@example.de.""",
    "eng": """Article 1. Name and registered office
The company's name is Harbour & Finch Holdings Ltd., registered in Bristol.
Article 2. Purpose of the company
The purpose is to hold and manage its own assets, including real property,
and to perform any act that is necessary or useful for achieving that purpose.
Article 3. Share capital
The share capital amounts to GBP 25,000.00, divided into 2,500 shares of GBP 10.00.
Each shareholder must pay 50% of the amount within 14 days of 03/14/2021.""",
    "fra": """Article 1. Dénomination et siège social
La société a pour dénomination « Lefèvre & Frères », dont le siège est à Besançon.
Article 2. Objet de la société
L'objet est la gestion de son propre patrimoine, notamment des immeubles, ainsi
que toutes opérations nécessaires à la réalisation de cet objet, à l'étranger aussi.
Article 3. Capital social
Le capital s'élève à 25 000,00 euros ; chaque associé reçoit des parts égales.""",
    "spa": """Artículo 1. Denominación y domicilio social
La sociedad se denomina Núñez y Peña, S.L., con domicilio en La Coruña, España.
Artículo 2. Objeto de la sociedad
El objeto es la gestión de su propio patrimonio, ¿incluidos los inmuebles? Sí, también
las operaciones necesarias para la consecución de dicho objeto en el año próximo.
Artículo 3. Capital social
El capital asciende a 25.000,00 euros, dividido en participaciones iguales.""",
    "ita": """Articolo 1. Denominazione e sede legale
La società si denomina Bellò & Figli S.r.l., con sede a Forlì, in città.
Articolo 2. Oggetto della società
L'oggetto è la gestione del proprio patrimonio, più le attività necessarie affinché
tale scopo possa essere perseguito; perciò può operare anche all'estero.
Articolo 3. Capitale sociale
Il capitale è pari a 25.000,00 euro, suddiviso in quote di pari entità.""",
}


def text_pdf(text: str, font: str, size: float) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    y = 770
    for line in text.splitlines():
        is_heading = line.startswith(("§", "Art"))
        c.setFont((font + "-B") if is_heading else font, size + (1 if is_heading else 0))
        y -= 10 if is_heading else 0
        c.drawString(60, y, line)
        y -= size * 1.5
    c.save()
    return buf.getvalue()


def render(pdf: bytes, dpi: int) -> Image.Image:
    return pdfium.PdfDocument(pdf)[0].render(scale=dpi / 72).to_pil().convert("RGB")


def degraded(img: Image.Image, seed: int) -> Image.Image:
    """Kopierer-Scan: Schräglage, Unschärfe, Rauschen, JPEG-Artefakte."""
    rng = np.random.default_rng(seed)
    out = img.rotate(1.2, resample=Image.BICUBIC, fillcolor="white").filter(ImageFilter.GaussianBlur(0.9))
    arr = np.asarray(out, dtype=np.float32) * 0.92 + rng.normal(0, 11, (out.height, out.width, 1))
    out = Image.fromarray(arr.clip(0, 255).astype("uint8"))
    buf = io.BytesIO()
    out.save(buf, "JPEG", quality=45)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def photo(img: Image.Image, seed: int) -> Image.Image:
    """Abfotografiert: ungleichmäßiges Licht, wenig Kontrast, leichte Perspektive."""
    w, h = img.size
    out = img.transform(img.size, Image.PERSPECTIVE, (1.01, 0.012, -12, 0.004, 1.01, -8, 2e-5, 1e-5),
                        Image.BICUBIC, fillcolor="white")
    grad = np.linspace(0.62, 1.0, w)[None, :, None] * np.linspace(1.0, 0.8, h)[:, None, None]
    arr = (np.asarray(out, dtype=np.float32) * 0.72 + 45) * grad
    rng = np.random.default_rng(seed)
    arr = arr + rng.normal(0, 5, (h, w, 1))
    return Image.fromarray(arr.clip(0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(0.7))


def format_pdf() -> tuple[bytes, list[dict]]:
    """Seite mit bekannter Inline-Formatierung; Unterstreichung/Durchstreichung als Grafik wie in echten PDFs."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    runs = [
        ("Normaler Fließtext", "TNR", 12, {}), ("Fett gesetzter Text", "TNR-B", 12, {"bold": True}),
        ("Kursiv gesetzter Text", "TNR-I", 12, {"italic": True}),
        ("Unterstrichener Text", "TNR", 12, {"underline": True}),
        ("Durchgestrichener Text", "TNR", 12, {"strike": True}),
        ("Hochgestellt", "TNR", 7, {"superscript": True}), ("Tiefgestellt", "TNR", 7, {"subscript": True}),
        ("Arial normal", "Arial", 12, {}), ("Arial fett", "Arial-B", 12, {"bold": True}),
    ]
    truth, y = [], 760
    for text, font, size, attrs in runs:
        base = y + (5 if attrs.get("superscript") else -3 if attrs.get("subscript") else 0)
        if size == 7:
            c.setFont("TNR", 12)
            c.drawString(60, y, "Basis")
            x = 60 + pdfmetrics.stringWidth("Basis ", "TNR", 12)
        else:
            x = 60
        c.setFont(font, size)
        c.drawString(x, base, text)
        width = pdfmetrics.stringWidth(text, font, size)
        if attrs.get("underline"):
            c.line(x, y - 2, x + width, y - 2)
        if attrs.get("strike"):
            c.line(x, y + 3.5, x + width, y + 3.5)
        truth.append({"text": text, **attrs})
        y -= 30
    c.save()
    return buf.getvalue(), truth


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    random.seed(1)
    for i, (lang, text) in enumerate(TEXTS.items()):
        (OUT / f"{lang}.txt").write_text(text, encoding="utf-8")
        pdf = text_pdf(text, "TNR" if i % 2 == 0 else "Arial", 11.5)
        base300 = render(pdf, 300)
        base300.save(OUT / f"{lang}_clean300.png")
        render(pdf, 150).save(OUT / f"{lang}_clean150.png")
        degraded(base300, i).save(OUT / f"{lang}_scan.png")
        photo(base300, i).save(OUT / f"{lang}_photo.png")
    pdf, truth = format_pdf()
    (OUT / "format.pdf").write_bytes(pdf)
    (OUT / "format_truth.json").write_text(json.dumps(truth, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Korpus: {len(list(OUT.glob('*.png')))} Bilder in {OUT}")


if __name__ == "__main__":
    main()
