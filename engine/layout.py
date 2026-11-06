"""Baut aus Zeilen mit Positionen Absätze: Ausrichtung, Überschriften, Lesereihenfolge.

Folgt dem LayoutAnalyzer der Mac-App. Bei juristischen Texten sind Überschriften oft zentriert,
aber nicht größer als der Fließtext; deshalb zählt Zentrierung mehr als die Schriftgröße.
"""
import re
from dataclasses import dataclass, field

from tables import Word

SECTION_MARKER = re.compile(r"^[§$]{1,2}\s*\d+\.?$")
FUSED_MARKER = re.compile(r"^[§$]{1,2}\s*(\d+)\.?\s+(\S.*)$")
LETTERED_ITEM = re.compile(r"^[a-zA-Z]\.$")
FIRST_ITEM = re.compile(r"^1[.)]\s")
NUMBERED_ITEM = re.compile(r"^(\d+[.)]|[a-z]\.)\s")
PAGE_FOOTER = re.compile(r"^(Seite|Page)\s+\d+\s+(von|of)\s+\d+\.?$", re.I)
STYLE_FIELDS = ("bold", "italic", "underline", "strike", "superscript", "subscript")


@dataclass
class Run:
    text: str
    bold: bool = False
    italic: bool = False
    underline: bool = False
    strike: bool = False
    superscript: bool = False
    subscript: bool = False

    def style(self) -> tuple:
        return tuple(getattr(self, name) for name in STYLE_FIELDS)


@dataclass
class Block:
    runs: list[Run]
    alignment: str = "left"
    is_heading: bool = False
    heading_level: int | None = None
    is_bold: bool = False
    is_small: bool = False

    @property
    def text(self) -> str:
        return " ".join(run.text for run in self.runs)

    def set_text(self, text: str) -> None:
        """Ersetzt den Text. Ein Lauf bleibt übrig, mit dem Stil des längsten bisherigen."""
        main = max(self.runs, key=lambda run: len(run.text))
        self.runs = [Run(text, *main.style())]


@dataclass
class TableItem:
    table: object
    cells: dict


@dataclass
class Page:
    number: int
    items: list = field(default_factory=list)
    used_ocr: bool = False
    source: str | None = None


def plain_block(text: str, **kwargs) -> Block:
    return Block([Run(text)], **kwargs)


@dataclass
class _Line:
    words: list[Word]

    @property
    def x0(self) -> float:
        return min(w.x0 for w in self.words)

    @property
    def x1(self) -> float:
        return max(w.x1 for w in self.words)

    @property
    def y0(self) -> float:
        return min(w.y0 for w in self.words)

    @property
    def y1(self) -> float:
        return max(w.y1 for w in self.words)

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)


def _split_gaps(lines: list[_Line], gap: float = 0.04) -> list[_Line]:
    """Tesseract fasst nebeneinanderstehende Spalten zu einer Zeile zusammen."""
    out = []
    for line in lines:
        words = sorted(line.words, key=lambda w: w.x0)
        part = [words[0]]
        for word in words[1:]:
            if word.x0 - part[-1].x1 > gap:
                out.append(_Line(part))
                part = []
            part.append(word)
        out.append(_Line(part))
    return out


def _columns(lines: list[_Line]) -> tuple[list[_Line], int] | None:
    """Zwei saubere Spalten oder nebeneinanderstehende Unterschriften, sonst None."""
    if len(lines) < 4:
        return None
    mid = lambda line: (line.x0 + line.x1) / 2
    left = [l for l in lines if mid(l) < 0.48]
    right = [l for l in lines if mid(l) > 0.52]
    middle = len(lines) - len(left) - len(right)
    if len(left) < 2 or len(right) < 2 or middle > max(1, len(lines) // 10):
        return None
    if any(l.x1 >= 0.5 for l in left) or any(l.x0 <= 0.5 for l in right):
        return None
    return sorted(left, key=lambda l: l.y0) + sorted(right, key=lambda l: l.y0), len(left)


def _reading_order(lines: list[_Line], keep_order: bool) -> tuple[list[_Line], int | None]:
    found = _columns(_split_gaps(lines))
    if found:
        return found
    return (lines if keep_order else sorted(lines, key=lambda l: (round(l.y0, 3), l.x0))), None


def _alignment(lines: list[_Line], marker: bool) -> str:
    if marker:
        return "center"
    if len(lines) == 1:
        left, right = lines[0].x0, 1 - lines[0].x1
        # Fast volle Zeilen können zufällig symmetrisch stehen, sind aber kein zentrierter Text.
        if abs(left - right) < 0.035 and left > 0.08 and right > 0.08 and lines[0].x1 - lines[0].x0 < 0.7:
            return "center"
        return "right" if right < 0.04 and left > 0.3 else "left"
    if max(l.x1 - l.x0 for l in lines) > 0.55:
        return "left"
    # Ein hängender Einzug verschiebt nur die erste Zeile.
    reference = lines[1:] if len(lines) > 2 else lines
    if max(l.x0 for l in reference) - min(l.x0 for l in reference) < 0.02:
        return "left"
    if max(l.x1 for l in lines) - min(l.x1 for l in lines) < 0.02:
        return "left"
    centers = [(l.x0 + l.x1) / 2 for l in lines]
    if max(centers) - min(centers) < 0.035 and abs(sum(centers) / len(centers) - 0.5) < 0.08:
        return "center"
    return "left"


def _level(relative: float) -> int:
    if relative >= 1.8:
        return 1
    if relative >= 1.5:
        return 2
    if relative >= 1.3:
        return 3
    if relative >= 1.15:
        return 4
    return 2


def _runs(lines: list[_Line]) -> list[Run]:
    runs: list[Run] = []
    for line in lines:
        for word in line.words:
            run = Run(word.text, word.bold, word.italic, word.underline, word.strike, word.superscript, word.subscript)
            if runs and runs[-1].style() == run.style():
                runs[-1].text += " " + word.text
            else:
                runs.append(run)
    return runs


def _make_block(lines: list[_Line], median: float) -> Block:
    text = " ".join(l.text for l in lines)
    average = sum(l.y1 - l.y0 for l in lines) / len(lines)
    relative = average / median if median > 0 else 1.0
    marker = len(lines) == 1 and bool(SECTION_MARKER.match(text.strip()))
    alignment = _alignment(lines, marker)
    words = text.split()
    all_bold = all(w.bold for l in lines for w in l.words)
    bold_title = all_bold and len(words) <= 12 and not text.rstrip().endswith((".", ";", ",", ":"))
    heading = marker or relative > 1.25 or (alignment == "center" and len(words) <= 12) or bold_title
    return Block(_runs(lines), alignment, heading, _level(relative) if heading else None, heading,
                 is_small=not heading and relative < 0.8)


def _split_fused(block: Block) -> list[Block]:
    """Trennt „§ 13 Vorkaufsrecht“, wenn die OCR Nummer und Titel zu einer Zeile verschmolzen hat."""
    match = FUSED_MARKER.match(block.text.strip()) if block.alignment == "center" else None
    if not match:
        return [block]
    return [plain_block(f"§ {match[1]}", alignment="center", is_heading=True, is_bold=True, heading_level=2),
            plain_block(match[2], alignment="center", is_heading=True, is_bold=True, heading_level=2)]


def build_blocks(raw_lines: list[list[Word]], median: float | None = None, keep_order: bool = False) -> list[Block]:
    lines = [_Line(words) for words in raw_lines if words]
    if not lines:
        return []
    ordered, column_break = _reading_order(lines, keep_order)
    if median is None:
        median = median_height(raw_lines)
    blocks, group, previous = [], [], None

    def flush():
        nonlocal group
        if group:
            blocks.append(_make_block(group, median))
            group = []

    for index, line in enumerate(ordered):
        text = line.text.strip()
        marker = bool(SECTION_MARKER.match(text))
        if index == column_break:
            flush()
            previous = None
        if previous is not None:
            gap = line.y0 - previous.y1
            jumped = line.y0 < previous.y0 - median * 0.5  # Sprung nach oben: anderer Textfluss
            if gap > median * 0.5 or jumped or marker or LETTERED_ITEM.match(text):
                flush()
        group.append(line)
        previous = line
        if marker:
            flush()
    flush()
    return [part for block in blocks if not PAGE_FOOTER.match(block.text.strip()) for part in _split_fused(block)]


def median_height(raw_lines: list[list[Word]]) -> float:
    heights = sorted(max(w.y1 for w in words) - min(w.y0 for w in words) for words in raw_lines if words)
    return heights[len(heights) // 2] if heights else 0.0


def page_items(raw_items: list, keep_order: bool = False) -> list:
    """Aus der Liste von place_words: Absätze aus Zeilen bauen, Tabellen bleiben an ihrer Stelle."""
    median = median_height([item for item in raw_items if isinstance(item, list)])
    out, pending = [], []

    def flush():
        nonlocal pending
        out.extend(build_blocks(pending, median, keep_order))
        pending = []

    for item in raw_items:
        if isinstance(item, list):
            pending.append(item)
        else:
            flush()
            out.append(TableItem(*item))
    flush()
    return out


def _blocks(pages: list[Page]) -> list[tuple[Page, Block]]:
    return [(page, item) for page in pages for item in page.items if isinstance(item, Block)]


def reconcile_section_markers(pages: list[Page]) -> None:
    """Ergänzt ein von der OCR verschlucktes „§ N“, wenn die Nummernfolge es eindeutig belegt.

    Gilt nur, wenn schon echte Marker da waren und auf den Titel der erste Punkt („1. …“) folgt.
    """
    flat = _blocks(pages)
    last, seen, after_marker = None, False, False
    for index, (page, block) in enumerate(flat):
        text = block.text.strip()
        if SECTION_MARKER.match(text):
            last, seen, after_marker = int(re.sub(r"\D", "", text)), True, True
            block.set_text(f"§ {last}")
            continue
        following = index + 1 < len(flat) and FIRST_ITEM.match(flat[index + 1][1].text.strip())
        if seen and page.used_ocr and not after_marker and block.is_heading and block.alignment == "center" and following:
            last += 1
            page.items.insert(page.items.index(block), plain_block(
                f"§ {last}", alignment="center", is_heading=True, is_bold=True, heading_level=2))
        after_marker = False


def strip_running_headers(pages: list[Page]) -> None:
    """Entfernt kurze Kopf- und Fußzeilen, die sich auf vielen Seiten wörtlich wiederholen."""
    if len(pages) < 3:
        return

    def edges(page: Page) -> list[Block]:
        blocks = [item for item in page.items if isinstance(item, Block)]
        return [blocks[0], blocks[-1]] if blocks else []

    def key(block: Block) -> str:
        return block.text.strip().lower()

    counts: dict[str, int] = {}
    for page in pages:
        for text in {key(b) for b in edges(page) if len(b.text.split()) <= 10}:
            counts[text] = counts.get(text, 0) + 1
    limit = max(3, len(pages) // 2)
    running = {text for text, count in counts.items() if count >= limit and text}
    for page in pages:
        for block in edges(page):
            if key(block) in running and block in page.items:
                page.items.remove(block)


def merge_across_pages(pages: list[Page]) -> None:
    """Verbindet einen Absatz, den nur der Seitenwechsel des Scans getrennt hat."""
    for current, following in zip(pages, pages[1:]):
        if not current.items or not following.items:
            continue
        last, first = current.items[-1], following.items[0]
        if not isinstance(last, Block) or not isinstance(first, Block):
            continue
        if last.is_heading or first.is_heading or last.alignment != "left" or first.alignment != "left":
            continue
        if NUMBERED_ITEM.match(first.text.strip()):
            continue
        last.runs += first.runs
        following.items.pop(0)
