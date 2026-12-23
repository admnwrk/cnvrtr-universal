"""Schreibt erkannte Seiten als DOCX, RTF oder ODT."""
import os
import re
import tempfile
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu, Pt, RGBColor
from odf.opendocument import OpenDocumentText
from odf.style import (MasterPage, PageLayout, PageLayoutProperties, ParagraphProperties, Style,
                       TableCellProperties, TableColumnProperties, TableProperties, TextProperties)
from odf.table import CoveredTableCell, Table as OdfTable, TableCell, TableColumn, TableRow
from odf.teletype import addTextToElement
from odf.text import P, Span

from layout import Block, TableItem

PAGE_DXA = {"a4": (11906, 16838), "a3": (16838, 23811), "letter": (12240, 15840), "legal": (12240, 20160)}
SANS = "Arial"
SERIF = "Times New Roman"


def preset(name: str = "sans") -> dict:
    """Standardschriften, die auf allen drei Systemen vorhanden oder gut ersetzbar sind."""
    family, sizes, h6_bold = (SERIF, (26, 19, 16, 14, 12, 12, 12, 10), False) if name == "serif" else (
        SANS, (24, 18, 15, 13, 12, 11, 11, 9), True)
    keys = ("h1", "h2", "h3", "h4", "h5", "h6", "body", "small")
    return {key: {"fontName": family, "fontSize": size,
                  "bold": key.startswith("h") and (key != "h6" or h6_bold)} for key, size in zip(keys, sizes)}


def clean_text(text: str) -> str:
    """Macht Text XML-tauglich. PDFium liefert manche Bindestriche als U+0002."""
    text = text.replace("\x02", "-")
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]", "", text)


def style_key(block: Block) -> str:
    if block.is_small:
        return "small"
    if block.is_heading:
        return f"h{block.heading_level or 2}"
    return "body"


def page_dxa(page_format: str, orientation: str) -> tuple[int, int]:
    width, height = PAGE_DXA.get(page_format, PAGE_DXA["a4"])
    return (height, width) if orientation == "landscape" else (width, height)


def _source_start(pages: list, index: int) -> str | None:
    source = pages[index].source
    return source if source and (index == 0 or pages[index - 1].source != source) else None


# DOCX

ALIGN = {"left": WD_ALIGN_PARAGRAPH.LEFT, "center": WD_ALIGN_PARAGRAPH.CENTER,
         "right": WD_ALIGN_PARAGRAPH.RIGHT, "justify": WD_ALIGN_PARAGRAPH.JUSTIFY}
TEMPLATE_STYLE = {"h1": "Heading 1", "h2": "Heading 2", "h3": "Heading 3", "h4": "Heading 4",
                  "h5": "Heading 5", "h6": "Heading 6", "body": "Normal", "small": "Caption"}
DOTX_TYPE = b"application/vnd.openxmlformats-officedocument.wordprocessingml.template.main+xml"
DOCX_TYPE = b"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"


# Grenzen gegen präparierte Vorlagen (Zip-Bomben): echte Firmenvorlagen liegen weit darunter.
TEMPLATE_MAX_BYTES = 50 * 1024 * 1024   # entpackt, alle Teile zusammen
TEMPLATE_MAX_ENTRIES = 2000
TEMPLATE_MAX_RATIO = 200                # entpackt / gepackt je Teil


def check_template_archive(path: str) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            items = archive.infolist()
    except zipfile.BadZipFile as exc:
        raise ValueError("Vorlage ist keine gültige Word-Datei") from exc
    if len(items) > TEMPLATE_MAX_ENTRIES:
        raise ValueError("Vorlage enthält zu viele Teile")
    if sum(i.file_size for i in items) > TEMPLATE_MAX_BYTES:
        raise ValueError("Vorlage ist entpackt zu groß")
    for item in items:
        if item.file_size > 1024 * 1024 and item.file_size > TEMPLATE_MAX_RATIO * max(item.compress_size, 1):
            raise ValueError("Vorlage enthält einen auffällig stark gepackten Teil")


def _load_template(path: str) -> Document:
    """python-docx lehnt .dotx nur wegen des Inhaltstyps ab; eine Kopie mit geändertem Typ reicht."""
    check_template_archive(path)
    try:
        doc = Document(path)
    except ValueError:
        handle, patched = tempfile.mkstemp(suffix=".docx")
        os.close(handle)
        try:
            with zipfile.ZipFile(path) as source, zipfile.ZipFile(patched, "w", zipfile.ZIP_DEFLATED) as target:
                for item in source.infolist():
                    data = source.read(item.filename)
                    if item.filename == "[Content_Types].xml":
                        data = data.replace(DOTX_TYPE, DOCX_TYPE)
                    target.writestr(item, data)
            doc = Document(patched)
        finally:
            os.remove(patched)
    body = doc.element.body
    for element in list(body):
        if not element.tag.endswith("}sectPr"):  # Seiteneinrichtung der Vorlage bleibt
            body.remove(element)
    return doc


def _docx_paragraph(doc, block: Block, typography: dict, template: bool) -> None:
    key = style_key(block)
    paragraph = doc.add_paragraph()
    paragraph.alignment = ALIGN.get(block.alignment, WD_ALIGN_PARAGRAPH.LEFT)
    style = typography.get(key) or typography["body"]
    if template:
        name = TEMPLATE_STYLE[key]
        paragraph.style = doc.styles[name if name in [s.name for s in doc.styles] else "Normal"]
    else:
        paragraph.paragraph_format.space_before = Pt(14 if block.is_heading else 0)
        paragraph.paragraph_format.space_after = Pt(8 if block.is_heading else 6)
        if block.is_heading:  # Ohne Word-Formatvorlage trotzdem in der Navigation sichtbar
            outline = OxmlElement("w:outlineLvl")
            outline.set(qn("w:val"), str((block.heading_level or 2) - 1))
            paragraph._p.get_or_add_pPr().append(outline)
    for index, part in enumerate(block.runs):
        run = paragraph.add_run(clean_text(part.text) + (" " if index < len(block.runs) - 1 else ""))
        if not template:
            run.font.name = style["fontName"]
            run.font.size = Pt(float(style["fontSize"]))
            run.font.color.rgb = RGBColor(0, 0, 0)
        run.bold = part.bold or block.is_bold or (style["bold"] if not template else False) or None
        run.italic = part.italic or None
        run.underline = part.underline or None
        run.font.strike = part.strike or None
        run.font.superscript = part.superscript or None
        run.font.subscript = part.subscript or None


def _docx_table(doc, item: TableItem, typography: dict, template: bool) -> None:
    table = item.table
    grid = doc.add_table(rows=table.rows, cols=table.cols)
    if "Table Grid" in [s.name for s in doc.styles]:
        grid.style = "Table Grid"
    grid.autofit = False
    section = doc.sections[-1]
    usable = section.page_width - section.left_margin - section.right_margin
    span = table.xs[-1] - table.xs[0]
    for column in range(table.cols):
        width = int(usable * (table.xs[column + 1] - table.xs[column]) / span)
        grid.columns[column].width = width
        for cell in grid.columns[column].cells:
            cell.width = width
    merged = set()
    for r0, c0, r1, c1 in set(table.spans.values()):
        if (r1, c1) != (r0, c0) and (r0, c0) not in merged:
            grid.cell(r0, c0).merge(grid.cell(r1, c1))
            merged.add((r0, c0))
    style = typography["body"]
    for (row, column), text in item.cells.items():
        cell = grid.cell(row, column)
        cell.text = clean_text(text)
        if not template:
            for run in cell.paragraphs[0].runs:
                run.font.name = style["fontName"]
                run.font.size = Pt(float(style["fontSize"]))
    doc.add_paragraph()


def write_docx(pages: list, dst: Path, size: tuple[int, int], typography: dict, template_path: str | None) -> list[str]:
    warnings = []
    template = bool(template_path)
    doc = None
    if template:
        try:
            doc = _load_template(template_path)
        except Exception as exc:  # Eine kaputte Vorlage darf die Umwandlung nicht verhindern.
            warnings.append(f"Vorlage nicht nutzbar: {exc}")
            template = False
    if doc is None:
        doc = Document()
    if not template:
        normal = doc.styles["Normal"]
        normal.font.name = typography["body"]["fontName"]
        normal.font.size = Pt(float(typography["body"]["fontSize"]))
    section = doc.sections[0]
    if not template:  # Mit Vorlage gelten deren Seitenformat und Ränder
        section.page_width, section.page_height = Emu(size[0] * 635), Emu(size[1] * 635)
    wrote = False
    for index, page in enumerate(pages):
        source = _source_start(pages, index)
        if source:
            if wrote:
                doc.add_page_break()
            _docx_paragraph(doc, Block([_plain(source)], is_heading=True, heading_level=2, is_bold=True), typography, template)
        for item in page.items:
            if isinstance(item, Block):
                _docx_paragraph(doc, item, typography, template)
            else:
                _docx_table(doc, item, typography, template)
            wrote = True
    doc.save(dst)
    return warnings


def _plain(text: str):
    from layout import Run
    return Run(text)


# RTF

RTF_ALIGN = {"left": r"\ql", "center": r"\qc", "right": r"\qr", "justify": r"\qj"}


def _rtf_escape(text: str) -> str:
    out = []
    for ch in clean_text(text):
        code = ord(ch)
        if ch in "\\{}":
            out.append("\\" + ch)
        elif ch == "\n":
            out.append(r"\line ")
        elif code < 128:
            out.append(ch)
        else:
            units = [code] if code < 0x10000 else [0xD800 + ((code - 0x10000) >> 10), 0xDC00 + ((code - 0x10000) & 0x3FF)]
            out += [f"\\u{unit if unit < 32768 else unit - 65536}?" for unit in units]
    return "".join(out)


def _rtf_block(block: Block, typography: dict, fonts: dict) -> str:
    style = typography.get(style_key(block)) or typography["body"]
    parts = []
    for index, run in enumerate(block.runs):
        control = f"\\f{fonts[style['fontName']]}\\fs{round(float(style['fontSize']) * 2)}"
        if run.bold or block.is_bold or style["bold"]:
            control += r"\b"
        if run.italic:
            control += r"\i"
        if run.underline:
            control += r"\ul"
        if run.strike:
            control += r"\strike"
        control += r"\super" if run.superscript else r"\sub" if run.subscript else ""
        tail = " " if index < len(block.runs) - 1 else ""
        parts.append(f"{{{control} {_rtf_escape(run.text + tail)}}}")
    before = r"\sb280" if block.is_heading else ""
    after = r"\sa160" if block.is_heading else r"\sa120"
    return f"\\pard{RTF_ALIGN.get(block.alignment, RTF_ALIGN['left'])}{before}{after} {''.join(parts)}\\par"


def _rtf_table(item: TableItem, usable: int, typography: dict, fonts: dict) -> str:
    table = item.table
    style = typography["body"]
    span = table.xs[-1] - table.xs[0]
    edges = [round(usable * (x - table.xs[0]) / span) for x in table.xs[1:]]
    border = "".join(f"\\clbrdr{side}\\brdrs\\brdrw10" for side in "tlbr")
    out = []
    for row in range(table.rows):
        head, cells = r"\trowd\trgaph70", []
        column = 0
        while column < table.cols:
            r0, c0, r1, c1 = table.spans[(row, column)]
            # Waagerecht verbundene Zellen werden zu einer breiten Zelle, senkrecht per Merge-Marker.
            vertical = r"\clvmgf" if r1 > r0 and row == r0 else r"\clvmrg" if r1 > r0 else ""
            head += f"{vertical}{border}\\cellx{edges[c1]}"
            text = item.cells.get((r0, c0), "") if row == r0 else ""
            cells.append(f"\\pard\\intbl\\f{fonts[style['fontName']]}\\fs{round(float(style['fontSize']) * 2)} {_rtf_escape(text)}\\cell")
            column = c1 + 1
        out.append(head + "\n" + "\n".join(cells) + "\n\\row")
    return "\n".join(out) + "\n\\pard\\par"


def write_rtf(pages: list, dst: Path, size: tuple[int, int], typography: dict) -> None:
    names = sorted({style["fontName"] for style in typography.values()})
    fonts = {name: index for index, name in enumerate(names)}
    table = "".join(f"{{\\f{i}\\fnil\\fcharset0 {_rtf_escape(name)};}}" for name, i in fonts.items())
    margin = 1440
    usable = size[0] - 2 * margin
    body, wrote = [], False
    for index, page in enumerate(pages):
        source = _source_start(pages, index)
        if source:
            if wrote:
                body.append(r"\page")
            body.append(_rtf_block(Block([_plain(source)], is_heading=True, heading_level=2, is_bold=True), typography, fonts))
        for item in page.items:
            body.append(_rtf_block(item, typography, fonts) if isinstance(item, Block) else _rtf_table(item, usable, typography, fonts))
            wrote = True
    head = (r"{\rtf1\ansi\ansicpg1252\deff0\uc1{\fonttbl" + table + "}"
            + f"\\paperw{size[0]}\\paperh{size[1]}\\margl{margin}\\margr{margin}\\margt{margin}\\margb{margin}")
    dst.write_text(head + "\n" + "\n".join(body) + "\n}", encoding="ascii")


# ODT

ODF_ALIGN = {"left": "start", "center": "center", "right": "end", "justify": "justify"}


class _Odt:
    def __init__(self, size: tuple[int, int], typography: dict):
        self.doc = OpenDocumentText()
        self.typography = typography
        self.count = 0
        layout = PageLayout(name="CnvrtrPage")
        layout.addElement(PageLayoutProperties(
            pagewidth=f"{size[0] / 1440:.3f}in", pageheight=f"{size[1] / 1440:.3f}in",
            margintop="1in", marginbottom="1in", marginleft="1in", marginright="1in"))
        self.doc.automaticstyles.addElement(layout)
        self.doc.masterstyles.addElement(MasterPage(name="Standard", pagelayoutname=layout))
        self.usable = size[0] / 1440 - 2
        cell = Style(name="CnvrtrCell", family="table-cell")
        cell.addElement(TableCellProperties(border="0.5pt solid #000000", padding="0.04in"))
        self.doc.automaticstyles.addElement(cell)
        self.cell_style = cell

    def name(self, prefix: str) -> str:
        self.count += 1
        return f"{prefix}{self.count}"

    def paragraph(self, block: Block, page_break: bool = False) -> None:
        font = self.typography.get(style_key(block)) or self.typography["body"]
        style = Style(name=self.name("P"), family="paragraph")
        props = {"marginbottom": "0.11in" if block.is_heading else "0.08in",
                 "margintop": "0.2in" if block.is_heading else "0in",
                 "textalign": ODF_ALIGN.get(block.alignment, "start")}
        if page_break:
            props["breakbefore"] = "page"
        style.addElement(ParagraphProperties(**props))
        style.addElement(TextProperties(fontfamily=font["fontName"], fontsize=f"{float(font['fontSize'])}pt",
                                        fontweight="bold" if font["bold"] or block.is_bold else "normal", color="#000000"))
        self.doc.automaticstyles.addElement(style)
        p = P(stylename=style)
        for index, run in enumerate(block.runs):
            attrs = {}
            if run.bold:
                attrs["fontweight"] = "bold"
            if run.italic:
                attrs["fontstyle"] = "italic"
            if run.underline:
                attrs.update(textunderlinestyle="solid", textunderlinewidth="auto", textunderlinecolor="font-color")
            if run.strike:
                attrs.update(textlinethroughstyle="solid", textlinethroughtype="single")
            if run.superscript:
                attrs["textposition"] = "super"
            elif run.subscript:
                attrs["textposition"] = "sub"
            text = clean_text(run.text) + (" " if index < len(block.runs) - 1 else "")
            if attrs:
                span_style = Style(name=self.name("T"), family="text")
                span_style.addElement(TextProperties(**attrs))
                self.doc.automaticstyles.addElement(span_style)
                span = Span(stylename=span_style)
                addTextToElement(span, text)
                p.addElement(span)
            else:
                addTextToElement(p, text)
        self.doc.text.addElement(p)

    def table(self, item: TableItem) -> None:
        table = item.table
        style = Style(name=self.name("Tb"), family="table")
        style.addElement(TableProperties(width=f"{self.usable:.3f}in", align="margins"))
        self.doc.automaticstyles.addElement(style)
        out = OdfTable(name=self.name("Tabelle"), stylename=style)
        span = table.xs[-1] - table.xs[0]
        for column in range(table.cols):
            col_style = Style(name=self.name("C"), family="table-column")
            col_style.addElement(TableColumnProperties(
                columnwidth=f"{self.usable * (table.xs[column + 1] - table.xs[column]) / span:.3f}in"))
            self.doc.automaticstyles.addElement(col_style)
            out.addElement(TableColumn(stylename=col_style))
        for row in range(table.rows):
            element = TableRow()
            for column in range(table.cols):
                r0, c0, r1, c1 = table.spans[(row, column)]
                if (row, column) != (r0, c0):
                    element.addElement(CoveredTableCell())
                    continue
                cell = TableCell(stylename=self.cell_style, numbercolumnsspanned=c1 - c0 + 1, numberrowsspanned=r1 - r0 + 1)
                paragraph = P()
                addTextToElement(paragraph, clean_text(item.cells.get((r0, c0), "")))
                cell.addElement(paragraph)
                element.addElement(cell)
            out.addElement(element)
        self.doc.text.addElement(out)
        self.doc.text.addElement(P())


def write_odt(pages: list, dst: Path, size: tuple[int, int], typography: dict) -> None:
    odt = _Odt(size, typography)
    wrote = False
    for index, page in enumerate(pages):
        source = _source_start(pages, index)
        if source:
            odt.paragraph(Block([_plain(source)], is_heading=True, heading_level=2, is_bold=True), page_break=wrote)
        for item in page.items:
            odt.paragraph(item) if isinstance(item, Block) else odt.table(item)
            wrote = True
    # save() hängt die Endung selbst an, wenn sie fehlt; der Teilname behält sie deshalb.
    odt.doc.save(str(dst))


def write(pages: list, dst: Path, output_format: str, size: tuple[int, int], typography: dict | None = None,
          template: str | None = None) -> list[str]:
    """Schreibt erst in eine Teildatei: Ein Abbruch hinterlässt kein halbes Dokument."""
    typography = {**preset(), **(typography or {})}
    part = dst.with_name(f"{dst.stem}.part{dst.suffix}")
    warnings: list[str] = []
    try:
        if output_format == "rtf":
            write_rtf(pages, part, size, typography)
        elif output_format == "odt":
            write_odt(pages, part, size, typography)
        else:
            warnings = write_docx(pages, part, size, typography, template)
        part.replace(dst)
    finally:
        part.unlink(missing_ok=True)
    return warnings
