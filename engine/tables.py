"""Erkennt gerasterte Tabellen auf einem Seitenbild, unabhängig von der Textquelle.

Arbeitet nur mit Linien: Tabellen ohne sichtbare Linien werden nicht erkannt. Koordinaten
im Ergebnis sind relativ zur Seite (0..1, Ursprung oben links).
"""
from dataclasses import dataclass

import numpy as np
import pypdfium2.raw as raw
from PIL import Image

WORK_WIDTH = 1240


@dataclass
class Word:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    bold: bool = False
    italic: bool = False
    underline: bool = False
    strike: bool = False
    superscript: bool = False
    subscript: bool = False
    size: float = 0.0


@dataclass
class Table:
    xs: list[float]
    ys: list[float]
    spans: dict[tuple[int, int], tuple[int, int, int, int]]  # Zelle -> (r0, c0, r1, c1) des Bereichs

    @property
    def rows(self) -> int:
        return len(self.ys) - 1

    @property
    def cols(self) -> int:
        return len(self.xs) - 1

    def contains(self, x: float, y: float) -> bool:
        return self.xs[0] <= x <= self.xs[-1] and self.ys[0] <= y <= self.ys[-1]

    def cell_at(self, x: float, y: float) -> tuple[int, int]:
        row = min(max(np.searchsorted(self.ys, y) - 1, 0), self.rows - 1)
        col = min(max(np.searchsorted(self.xs, x) - 1, 0), self.cols - 1)
        return self.spans[(int(row), int(col))][:2]


def _runs(line: np.ndarray, min_len: int, gap: int) -> list[tuple[int, int]]:
    """Lange Läufe in einer Pixelzeile; kurze Lücken werden überbrückt."""
    idx = np.flatnonzero(line)
    if idx.size < min_len:
        return []
    breaks = np.flatnonzero(np.diff(idx) > gap + 1)
    starts = np.r_[idx[0], idx[breaks + 1]]
    ends = np.r_[idx[breaks], idx[-1]] + 1
    return [(int(a), int(b)) for a, b in zip(starts, ends) if b - a >= min_len]


def _segments(mask: np.ndarray, min_len: int, thick: int, gap: int) -> list[tuple[int, int, int]]:
    """Linien als (Position, Start, Ende). Flächen liefern ihre beiden Kanten."""
    open_groups: list[list[int]] = []  # p0, p1, a, b
    done: list[list[int]] = []
    for pos in range(mask.shape[0]):
        current = _runs(mask[pos], min_len, gap)
        next_open = []
        for a, b in current:
            for group in open_groups:
                if group[1] == pos - 1 and min(b, group[3]) - max(a, group[2]) > 0.5 * min(b - a, group[3] - group[2]):
                    open_groups.remove(group)
                    group[1], group[2], group[3] = pos, min(a, group[2]), max(b, group[3])
                    next_open.append(group)
                    break
            else:
                next_open.append([pos, pos, a, b])
        done += open_groups
        open_groups = next_open
    done += open_groups
    out = []
    for p0, p1, a, b in done:
        if p1 - p0 + 1 <= thick:
            out.append(((p0 + p1) // 2, a, b))
        else:
            out += [(p0, a, b), (p1, a, b)]
    return out


def _cluster(values: list[int], tol: int) -> list[int]:
    result: list[list[int]] = []
    for value in sorted(values):
        if result and value - result[-1][-1] <= tol:
            result[-1].append(value)
        else:
            result.append([value])
    return [int(np.mean(group)) for group in result]


def _build_spans(mask: np.ndarray, xs: list[int], ys: list[int]) -> dict:
    """Fehlt zwischen zwei Zellen die Trennlinie, gehören sie zu einem verbundenen Bereich."""
    rows, cols = len(ys) - 1, len(xs) - 1
    parent = {(r, c): (r, c) for r in range(rows) for c in range(cols)}

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def has_line(region: np.ndarray, axis: int) -> bool:
        # Eine einzelne Pixelspalte oder -zeile muss fast durchgehend sein; Buchstaben schaffen das nicht.
        return region.size > 0 and bool(region.mean(axis=axis).max() > 0.85)

    for r in range(rows):
        for c in range(cols):
            pad_y = max(2, (ys[r + 1] - ys[r]) // 6)
            pad_x = max(2, (xs[c + 1] - xs[c]) // 6)
            if c + 1 < cols and not has_line(mask[ys[r] + pad_y:ys[r + 1] - pad_y, xs[c + 1] - 3:xs[c + 1] + 4], 0):
                parent[find((r, c + 1))] = find((r, c))
            if r + 1 < rows and not has_line(mask[ys[r + 1] - 3:ys[r + 1] + 4, xs[c] + pad_x:xs[c + 1] - pad_x], 1):
                parent[find((r + 1, c))] = find((r, c))
    groups: dict = {}
    for cell in parent:
        groups.setdefault(find(cell), []).append(cell)
    spans = {}
    for cells in groups.values():
        r0, c0 = min(a for a, _ in cells), min(b for _, b in cells)
        r1, c1 = max(a for a, _ in cells), max(b for _, b in cells)
        rectangular = len(cells) == (r1 - r0 + 1) * (c1 - c0 + 1)
        for cell in cells:
            spans[cell] = (r0, c0, r1, c1) if rectangular else (*cell, *cell)
    return spans


def _grid(hs: list, vs: list, tol: int = 6) -> tuple[list[int], list[int]]:
    """Behält nur Linien, die mit beiden Enden an querende Linien stoßen.

    So fallen Link-Unterstreichungen und Flächen hinter Inline-Code heraus, denn deren
    Enden liegen frei in der Zelle. Wiederholt, bis sich nichts mehr ändert.
    """
    hs, vs = list(hs), list(vs)
    while True:
        ys = [s[1] for s in hs]
        xs = [s[1] for s in vs]
        keep_v = [s for s in vs if any(abs(s[2] - y) <= tol for y in ys) and any(abs(s[3] - y) <= tol for y in ys)]
        xs = [s[1] for s in keep_v]
        keep_h = [s for s in hs if any(abs(s[2] - x) <= tol for x in xs) and any(abs(s[3] - x) <= tol for x in xs)]
        if len(keep_v) == len(vs) and len(keep_h) == len(hs):
            break
        hs, vs = keep_h, keep_v
    if not hs or not vs:
        return [], []
    # Eine echte Trennlinie läuft über den größten Teil der Tabelle. Rahmen um Inline-Code
    # stützen sich sonst gegenseitig, reichen aber nur über einen Teil einer Zelle.
    def strong(segments: list, extent: int) -> list[int]:
        return [pos for pos in _cluster([s[1] for s in segments], 4)
                if sum(s[3] - s[2] for s in segments if abs(s[1] - pos) <= 4) >= 0.6 * extent]

    y_values = strong(hs, max(s[3] for s in hs) - min(s[2] for s in hs))
    x_values = strong(vs, max(s[3] for s in vs) - min(s[2] for s in vs))
    y_values = [y for i, y in enumerate(y_values) if i == 0 or y - y_values[i - 1] > 8]
    x_values = [x for i, x in enumerate(x_values) if i == 0 or x - x_values[i - 1] > 12]
    return x_values, y_values


def detect_tables(image: Image.Image) -> list[Table]:
    """Scans: Linien aus dem Bild. Bilder sind vorher geradezurichten (deskew)."""
    scale = WORK_WIDTH / image.width
    gray = np.asarray(image.convert("L").resize((WORK_WIDTH, round(image.height * scale))), dtype=np.int16)
    mask = gray < int(np.median(gray)) - 45
    height, width = mask.shape
    return _tables_from_mask(mask, int(width * 0.12), int(height * 0.025), gap=3)


def detect_vector_tables(page) -> list[Table]:
    """PDFs mit Textebene: Linien direkt aus den Vektorobjekten, robust auch bei feinsten Linien."""
    page_w, page_h = page.get_size()
    width = WORK_WIDTH
    height = round(WORK_WIDTH * page_h / page_w)
    mask = np.zeros((height, width), dtype=bool)
    sx, sy = width / page_w, height / page_h
    for obj in page.get_objects(filter=[raw.FPDF_PAGEOBJ_PATH]):
        left, bottom, right, top = obj.get_bounds()
        if (right - left) * (top - bottom) > 0.5 * page_w * page_h:
            continue  # Seitenhintergrund oder Satzspiegel, keine Tabelle
        x0, x1 = int(left * sx), int(right * sx)
        y0, y1 = int((page_h - top) * sy), int((page_h - bottom) * sy)
        x0, x1 = np.clip([x0, x1], 0, width - 1)
        y0, y1 = np.clip([y0, y1], 0, height - 1)
        if x1 - x0 > 3 and y1 - y0 > 3:  # Fläche oder Rahmen: nur die Kanten zählen
            mask[y0, x0:x1 + 1] = mask[y1, x0:x1 + 1] = True
            mask[y0:y1 + 1, x0] = mask[y0:y1 + 1, x1] = True
        else:
            mask[y0:y1 + 1, x0:x1 + 1] = True
    return _tables_from_mask(mask, int(width * 0.03), int(height * 0.008), gap=3)


def _tables_from_mask(mask: np.ndarray, min_h: int, min_v: int, gap: int) -> list[Table]:
    height, width = mask.shape
    h_segs = _segments(mask, min_h, 7, gap)
    v_segs = _segments(mask.T, min_v, 7, gap)
    if not h_segs or not v_segs:
        return []

    # Verbundene Liniengruppen über Kreuzungspunkte.
    segs = [("h", *s) for s in h_segs] + [("v", *s) for s in v_segs]
    parent = list(range(len(segs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    tol = 5
    for i, (_, y, a, b) in enumerate(segs[:len(h_segs)]):
        for j, (_, x, c, d) in enumerate(segs[len(h_segs):], len(h_segs)):
            if a - tol <= x <= b + tol and c - tol <= y <= d + tol:
                parent[find(i)] = find(j)
    groups: dict[int, list[int]] = {}
    for i in range(len(segs)):
        groups.setdefault(find(i), []).append(i)

    tables = []
    for members in groups.values():
        hs = [segs[i] for i in members if segs[i][0] == "h"]
        vs = [segs[i] for i in members if segs[i][0] == "v"]
        if len(hs) < 2 or len(vs) < 3:
            continue
        left, right = min(s[2] for s in hs), max(s[3] for s in hs)
        top, bottom = min(s[2] for s in vs), max(s[3] for s in vs)
        xs, ys = _grid(hs, vs)
        if len(xs) < 3 or len(ys) < 2:
            continue
        spans = _build_spans(mask, xs, ys)
        tables.append(Table([x / width for x in xs], [y / height for y in ys], spans))
    return sorted(tables, key=lambda t: t.ys[0])


def erase_lines(image: Image.Image, tables: list[Table]) -> Image.Image:
    """Übermalt die Tabellenlinien, damit Tesseract sie nicht als Zeichen liest."""
    if not tables:
        return image
    out = np.asarray(image.convert("RGB")).copy()
    h, w = out.shape[:2]
    fill = np.median(out.reshape(-1, 3), axis=0)
    pad = max(2, round(w / WORK_WIDTH * 4))
    for table in tables:
        px = [int(x * w) for x in table.xs]
        py = [int(y * h) for y in table.ys]
        for r in range(table.rows):
            for c in range(table.cols):
                x0, x1, y0, y1 = px[c], px[c + 1], py[r], py[r + 1]
                span = table.spans[(r, c)]
                # Innerhalb verbundener Zellen gibt es keine Linie, dort steht Text.
                if c == 0 or table.spans[(r, c - 1)] != span:
                    out[max(y0 - pad, 0):y1 + pad, max(x0 - pad, 0):x0 + pad] = fill
                if c == table.cols - 1:
                    out[max(y0 - pad, 0):y1 + pad, max(x1 - pad, 0):x1 + pad] = fill
                if r == 0 or table.spans[(r - 1, c)] != span:
                    out[max(y0 - pad, 0):y0 + pad, max(x0 - pad, 0):x1 + pad] = fill
                if r == table.rows - 1:
                    out[max(y1 - pad, 0):y1 + pad, max(x0 - pad, 0):x1 + pad] = fill
    return Image.fromarray(out)


def deskew(image: Image.Image, limit: float = 4.0, step: float = 0.1) -> Image.Image:
    """Richtet Scans gerade: gewählt wird der Winkel mit der schärfsten Zeilenstruktur."""
    small = image.convert("L")
    small.thumbnail((1000, 1000))
    arr = np.asarray(small, dtype=np.int16)
    binary = Image.fromarray(((arr < np.median(arr) - 40) * 255).astype("uint8"))

    def score(angle: float) -> float:
        rotated = np.asarray(binary.rotate(angle, resample=Image.BILINEAR), dtype=np.float32)
        return float(np.var(rotated.sum(axis=1)))

    coarse = max(np.arange(-limit, limit + 0.01, 0.5), key=score)
    best = max(np.arange(coarse - 0.5, coarse + 0.51, step), key=score)
    if abs(best) < 0.15:
        return image
    fill = int(np.median(np.asarray(image.convert("L"))))
    return image.convert("RGB").rotate(float(best), resample=Image.BICUBIC, fillcolor=(fill, fill, fill))


def place_words(lines: list[list[Word]], tables: list[Table]) -> list:
    """Verteilt Wörter auf Tabellen und Absätze, in der Reihenfolge des ersten Auftretens.

    Ergebnis: Liste aus list[Word] (Zeile) und (Table, Zellen-Texte).
    """
    cells: list[dict] = [{} for _ in tables]
    items: list = []
    placed = [False] * len(tables)
    for line in lines:
        rest: list[Word] = []
        for word in line:
            cx, cy = (word.x0 + word.x1) / 2, (word.y0 + word.y1) / 2
            for index, table in enumerate(tables):
                if table.contains(cx, cy):
                    cells[index].setdefault(table.cell_at(cx, cy), []).append(word)
                    if not placed[index]:
                        if rest:
                            items.append(rest)
                            rest = []
                        placed[index] = True
                        items.append(index)
                    break
            else:
                rest.append(word)
        if rest:
            items.append(rest)
    # Tabellen ohne erkannten Text entfallen.
    return [(tables[i], {k: _cell_text(v) for k, v in cells[i].items()}) if isinstance(i, int) else i for i in items]


def _cell_text(words: list[Word]) -> str:
    """Setzt den Zellentext zusammen; ein Bindestrich am Zeilenende verbindet ohne Leerzeichen."""
    words = sorted(words, key=lambda w: (w.y0 + w.y1) / 2)
    rows: list[list[Word]] = []
    for word in words:
        mid = (word.y0 + word.y1) / 2
        if rows and abs(mid - sum((w.y0 + w.y1) / 2 for w in rows[-1]) / len(rows[-1])) < (word.y1 - word.y0) * 0.6:
            rows[-1].append(word)
        else:
            rows.append([word])
    text = ""
    for row in rows:
        part = " ".join(w.text for w in sorted(row, key=lambda w: w.x0))
        text += part if not text or text.endswith("-") else " " + part
    return text
