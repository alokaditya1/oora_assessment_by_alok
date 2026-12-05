"""Task 1 - PDF ingestion: text, tables (incl. multi-page), OCR for scanned pages, narrative sentences.

Tools: PyMuPDF (text layer, rendering for OCR), pdfplumber (ruled-table detection), Tesseract CLI (OCR).
Output is purely *structural* (tables, sentences, page refs). Interpretation happens in tables.py /
narrative.py, so the same structures can come from Docling or another extractor without code changes.
"""
from __future__ import annotations

import hashlib
import re
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf as fitz
import pdfplumber

from config.settings import TESSERACT_BIN

CAPTION_RE = re.compile(r"^(table|annexure|statement|exhibit)\s*[\w.\-]*\s*[:.\-]", re.I)


@dataclass
class TableBlock:
    page_no: int
    caption: str
    header: list[str]
    rows: list[list[str]]
    table_ref: str
    method: str = "text"
    continued: bool = False
    suspect_cols: list = field(default_factory=list)


@dataclass
class Sentence:
    page_no: int
    text: str


@dataclass
class PageOut:
    page_no: int
    text: str
    method: str
    n_tables: int


@dataclass
class DocExtraction:
    path: Path
    sha256: str
    title: str
    pages: list[PageOut] = field(default_factory=list)
    tables: list[TableBlock] = field(default_factory=list)
    sentences: list[Sentence] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _clean(c) -> str:
    return re.sub(r"\s+", " ", str(c)).strip() if c is not None else ""


def _caption_above(page, bbox, last_caption: str | None) -> str | None:
    top = max(0, bbox[1] - 40)
    txt = page.crop((0, top, page.width, bbox[1])).extract_text() or ""
    lines = [l.strip() for l in txt.splitlines() if l.strip()]
    for k in range(len(lines) - 1, -1, -1):
        if CAPTION_RE.match(lines[k]):
            return " ".join(lines[k:])
    return None


BOILERPLATE_RE = re.compile(r"SYNTHETIC DEVELOPMENT CORPUS|^Page \d+$|^Government of", re.I)


def _split_sentences(text: str) -> list[str]:
    """Join wrapped body lines into sentences; headings and boilerplate lines become boundaries."""
    lines = [l.strip() for l in text.splitlines() if l.strip() and not BOILERPLATE_RE.search(l.strip())]
    buf = []
    for i, l in enumerate(lines):
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        heading = len(l) < 70 and not re.search(r"[.,;:]$", l) and (not nxt or nxt[:1].isupper())
        buf.append(l + (" ||| " if heading else " "))
    text = re.sub(r"\s+", " ", "".join(buf))
    text = text.replace("|||", ". ")
    parts = re.split(r"(?<=[.;])\s+(?=[A-Z])", text)
    return [p.strip() for p in parts if len(p.strip()) > 20]


def ocr_page(fz_page, dpi: int = 300, clip=None) -> tuple[str, list[TableBlock]]:
    """OCR an image-only page (or an image region) with Tesseract; rebuild a table from word x-positions."""
    pix = fz_page.get_pixmap(dpi=dpi, clip=clip)
    with tempfile.TemporaryDirectory() as td:
        img = Path(td) / "p.png"
        pix.save(str(img))
        try:
            tsv = subprocess.run([TESSERACT_BIN, str(img), "stdout", "--psm", "4", "tsv"], capture_output=True,
                                 text=True, timeout=120).stdout
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return "", []
    words = []
    for line in tsv.splitlines()[1:]:
        p = line.split("\t")
        if len(p) == 12 and p[11].strip() and float(p[10]) > 30:
            words.append(dict(block=int(p[2]), par=int(p[3]), line=int(p[4]), left=int(p[6]), top=int(p[7]),
                              width=int(p[8]), text=p[11].strip()))
    if not words:
        return "", []
    words.sort(key=lambda w: (w["top"], w["left"]))
    lines, cur = [], [words[0]]
    for w in words[1:]:
        if abs(w["top"] - cur[-1]["top"]) <= 18:
            cur.append(w)
        else:
            lines.append(sorted(cur, key=lambda x: x["left"]))
            cur = [w]
    lines.append(sorted(cur, key=lambda x: x["left"]))
    text = "\n".join(" ".join(w["text"] for w in l) for l in lines)

    def cells(line, gap=45):
        out, cur_t, last_end, starts = [], [], None, []
        for w in line:
            if last_end is not None and w["left"] - last_end > gap:
                out.append(" ".join(cur_t))
                cur_t = []
            if not cur_t:
                starts.append(w["left"])
            cur_t.append(w["text"])
            last_end = w["left"] + w["width"]
        out.append(" ".join(cur_t))
        return out, starts

    tables = []
    caption = None
    header, hstarts, rows = None, None, []
    for l in lines:
        cs, st = cells(l)
        if header is None:
            if len(cs) >= 2 and not any(re.search(r"\d", c) for c in cs[1:]):
                header, hstarts = cs, st
            elif len(cs) == 1:
                caption = cs[0]
            continue
        row = [""] * len(header)
        for w in l:
            j = min(range(len(hstarts)), key=lambda k: abs(hstarts[k] - w["left"]) if w["left"] >= hstarts[k] - 60 else 1e9)
            row[j] = (row[j] + " " + w["text"]).strip()
        if sum(bool(c) for c in row) >= 2:
            rows.append(row)
    if header and rows:
        tables.append(TableBlock(page_no=fz_page.number + 1, caption=caption or "", header=header, rows=rows,
                                 table_ref="", method="ocr"))
    return text, tables


def extract_pdf(path: str | Path) -> DocExtraction:
    path = Path(path)
    out = DocExtraction(path=path, sha256=sha256_file(path), title=path.stem)
    fz = fitz.open(str(path))
    meta_title = (fz.metadata or {}).get("title")
    if meta_title:
        out.title = meta_title
    last_table: TableBlock | None = None
    t_counter = 0
    with pdfplumber.open(str(path)) as pdf:
        for i, page in enumerate(pdf.pages):
            pno = i + 1
            fz_page = fz[i]
            text = fz_page.get_text("text") or ""
            parea = fz_page.rect.width * fz_page.rect.height
            big = [fitz.Rect(ii["bbox"]) for ii in fz_page.get_image_info()
                   if (ii["bbox"][2] - ii["bbox"][0]) * (ii["bbox"][3] - ii["bbox"][1]) > 0.08 * parea]
            if (len(text.strip()) < 40 and fz_page.get_images()) or big:
                text_ocr, ocr_tables = "", []
                for clip in (big or [None]):
                    t_txt, t_tabs = ocr_page(fz_page, clip=clip)
                    text_ocr += t_txt + "\n"
                    ocr_tables += t_tabs
                for t in ocr_tables:
                    t_counter += 1
                    t.table_ref = f"{path.stem}#T{t_counter}"
                    out.tables.append(t)
                out.pages.append(PageOut(pno, text + "\n" + text_ocr, "ocr", len(ocr_tables)))
                if not ocr_tables:
                    out.warnings.append(f"page {pno}: OCR produced no table")
                continue
            has_images = bool(fz_page.get_images())
            found = page.find_tables()
            bboxes = []
            for t in found:
                rows = [[_clean(c) for c in r] for r in t.extract()]
                rows = [r for r in rows if any(r)]
                if len(rows) < 2:
                    continue
                bboxes.append(t.bbox)
                caption = _caption_above(page, t.bbox, last_table.caption if last_table else None)
                header = rows[0]
                body = rows[1:]
                continued = False
                if caption is None and last_table is not None and header == last_table.header:
                    caption, continued = last_table.caption, True
                if continued:
                    tb = TableBlock(pno, caption, header, body, last_table.table_ref, "text", True)
                else:
                    t_counter += 1
                    tb = TableBlock(pno, caption or "", header, body, f"{path.stem}#T{t_counter}", "text")
                susp = set()
                if t.bbox[2] >= page.width - 1.0:
                    susp.add(len(header) - 1)
                if t.bbox[0] <= 1.0:
                    susp.add(0)
                susp |= {j for j, h in enumerate(header) if h.count("(") != h.count(")")}
                if susp:
                    tb.suspect_cols = sorted(susp)
                    out.warnings.append(f"page {pno}: table {tb.table_ref} runs past the page edge or has a cut-off header; "
                                        f"columns {[header[j] for j in tb.suspect_cols]} flagged as possibly truncated")
                out.tables.append(tb)
                last_table = tb
            def outside(obj):
                cx = (obj.get("x0", 0) + obj.get("x1", 0)) / 2
                cy = (obj.get("top", 0) + obj.get("bottom", 0)) / 2
                return not any(b[0] - 2 <= cx <= b[2] + 2 and b[1] - 2 <= cy <= b[3] + 2 for b in bboxes)
            narrative = page.filter(outside).extract_text() or ""
            for s in _split_sentences(narrative):
                if CAPTION_RE.match(s):
                    continue
                if re.search(r"\d", s):
                    out.sentences.append(Sentence(pno, s))
            if has_images and not bboxes and len(text.strip()) >= 40:
                out.warnings.append(f"page {pno}: contains images/charts; chart values are not digitised")
            out.pages.append(PageOut(pno, text, "text", len(bboxes)))
    fz.close()
    return out
