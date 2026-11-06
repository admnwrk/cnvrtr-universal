"""Optionale KI-Korrektur: eindeutige OCR-Fehler und falsche Überschriftenebenen.

Ändert nur Text und Überschriftenebene von Absätzen, nie Tabellen oder Seitenstruktur. Ein Fehler
lässt den betroffenen Text unverändert und wird als Warnung gemeldet; die Umwandlung läuft weiter.
Der API-Schlüssel kommt über die Umgebung, nie über die Befehlszeile.
"""
import json
import os
import ssl
import threading
import urllib.error
import urllib.parse
import urllib.request

import truststore

from layout import Block

MAX_BLOCKS = 400
ENDPOINTS = {"openAI": "https://api.openai.com/v1", "grok": "https://api.x.ai/v1",
             "openRouter": "https://openrouter.ai/api/v1"}
SYSTEM_PROMPT = (
    "Du bekommst eine nummerierte Liste von Textblöcken aus einem automatisch (OCR) erfassten Dokument, jeweils "
    "mit Index, aktuellem Text und aktuell erkannter Überschriften-Ebene (falls vorhanden). Korrigiere NUR "
    "eindeutige OCR-Fehler im Text und offensichtlich falsch erkannte Überschriften-Ebenen (1 = größte Überschrift, "
    "6 = kleinste; kein Wert = Fließtext). Antworte AUSSCHLIESSLICH mit einem JSON-Array von Objekten der Form "
    '{"index": <int>, "text": <string, optional>, "headingLevel": <1-6, optional>, "isHeading": <bool, optional>}. '
    "Lasse ein Feld weg, wenn du daran nichts ändern willst. Gib für unveränderte Blöcke gar kein Objekt zurück. "
    "Kein Fließtext außerhalb des JSON-Arrays."
)


def _post(url: str, headers: dict, body: dict) -> dict:
    request = urllib.request.Request(url, json.dumps(body).encode("utf-8"),
                                     {"Content-Type": "application/json", **headers}, method="POST")
    context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)  # Zertifikate des Systems, auch firmeneigene
    try:
        with urllib.request.urlopen(request, timeout=120, context=context) as response:
            return json.load(response)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from None


def complete(config: dict, prompt: str) -> str:
    """Ein Aufruf mit Text hinein und Text heraus, je nach Anbieter."""
    method = config.get("method")
    model = config.get("model") or ""
    key = os.environ.get("CNVRTR_AI_KEY", "")
    if not model:
        raise RuntimeError("Kein Modell eingestellt")
    if method == "ollama":
        base = config.get("baseUrl") or "http://localhost:11434"
        if urllib.parse.urlparse(base).scheme not in ("http", "https"):
            raise RuntimeError("Ungültige Server-Adresse")
        base = base.rstrip("/") + "/v1"
        headers = {}
    else:
        if not key:
            raise RuntimeError("Kein API-Schlüssel hinterlegt")
        headers = {"Authorization": f"Bearer {key}"}
        provider = "openRouter" if method == "openRouter" else config.get("provider")
        if provider == "anthropic":
            data = _post("https://api.anthropic.com/v1/messages",
                         {"x-api-key": key, "anthropic-version": "2023-06-01"},
                         {"model": model, "max_tokens": 8192, "system": SYSTEM_PROMPT,
                          "messages": [{"role": "user", "content": prompt}]})
            return data["content"][0]["text"]
        if provider == "gemini":
            name = urllib.parse.quote(model, safe="")
            data = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{name}:generateContent",
                         {"x-goog-api-key": key},  # Im Kopf, damit der Schlüssel in keinem URL-Protokoll landet
                         {"system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                          "contents": [{"role": "user", "parts": [{"text": prompt}]}]})
            return data["candidates"][0]["content"]["parts"][0]["text"]
        if provider not in ENDPOINTS:
            raise RuntimeError(f"Unbekannter Anbieter: {provider}")
        base = ENDPOINTS[provider]
        if provider == "openRouter":
            headers["X-Title"] = "Cnvrtr"
    data = _post(f"{base}/chat/completions", headers, {"model": model, "messages": [
        {"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]})
    return data["choices"][0]["message"]["content"]


def is_typo_fix(original: str, corrected: str) -> bool:
    """Lässt nur Korrekturen zu, nicht Umformulierungen: höchstens rund 20 % Abstand."""
    limit = max(2, len(original) // 5)
    if abs(len(original) - len(corrected)) > limit:
        return False
    previous = list(range(len(corrected) + 1))
    for i, a in enumerate(original, 1):
        current = [i]
        for j, b in enumerate(corrected, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (a != b)))
        previous = current
    return previous[-1] <= limit


def parse_response(response: str) -> list[dict]:
    """Modelle schreiben trotz Anweisung oft Code-Zäune oder einen Satz um das Array."""
    start, end = response.find("["), response.rfind("]")
    if start < 0 or end <= start:
        raise ValueError("Antwort enthält kein JSON-Array")
    items = json.loads(response[start:end + 1])
    if not isinstance(items, list):
        raise ValueError("Antwort ist kein Array")
    return [item for item in items if isinstance(item, dict)]


def apply_response(chunk: list[Block], items: list[dict]) -> None:
    for item in items:
        index = item.get("index")
        if not isinstance(index, int) or not 0 <= index < len(chunk):
            continue
        block = chunk[index]
        text = item.get("text")
        if isinstance(text, str) and text and is_typo_fix(block.text, text):
            block.set_text(text)
        level = item.get("headingLevel")
        if isinstance(level, int) and 1 <= level <= 6:
            block.heading_level, block.is_heading, block.is_bold = level, True, True
        if item.get("isHeading") is False:
            block.heading_level, block.is_heading, block.is_bold = None, False, False
        elif item.get("isHeading") is True:
            block.is_heading, block.is_bold = True, True


def _prompt(chunk: list[Block]) -> str:
    def info(block: Block) -> str:
        if block.is_heading:
            return f"heading H{block.heading_level}" if block.heading_level else "heading (Ebene unklar)"
        return "Fließtext"
    return "\n".join(f"[{i}] ({info(block)}): {block.text}" for i, block in enumerate(chunk))


def refine(pages: list, config: dict, skip: threading.Event, on_progress=lambda: None) -> list[str]:
    """Gibt Warnungen zurück. Blöcke über der Obergrenze bleiben wie erkannt."""
    blocks = [item for page in pages for item in page.items if isinstance(item, Block)]
    if not blocks:
        return []
    chunk = blocks[:MAX_BLOCKS]
    on_progress()
    outcome: dict = {}

    def call():
        try:
            outcome["text"] = complete(config, _prompt(chunk))
        except Exception as exc:
            outcome["error"] = exc

    # In einem Hintergrund-Thread, damit „Überspringen“ nicht bis zum Zeitlimit warten muss.
    worker = threading.Thread(target=call, daemon=True)
    worker.start()
    while worker.is_alive():
        if skip.wait(0.1):
            return []
    warnings = []
    if len(blocks) > MAX_BLOCKS:
        warnings.append(f"KI-Korrektur: nur die ersten {MAX_BLOCKS} von {len(blocks)} Absätzen geprüft")
    if "error" in outcome:
        return warnings + [f"KI-Korrektur übersprungen: {outcome['error']}"]
    try:
        apply_response(chunk, parse_response(outcome["text"]))
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        warnings.append(f"KI-Korrektur übersprungen: {exc}")
    return warnings
