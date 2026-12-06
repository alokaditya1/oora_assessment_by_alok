"""Task 1 - spreadsheet ingestion: Excel workbooks (.xlsx/.xlsm) and delimited text (.csv/.tsv).

Produces the same DocExtraction structure as pdf_extract, so interpretation, LLM classification, storage,
feature discovery, statistics and lineage run unchanged. Mapping:

  workbook sheet / CSV file  -> "page" (page_no = 1-based sheet index; sheet name recorded in the page text)
  block of rows between blank rows -> one TableBlock
  single-cell rows above a block    -> table caption ("Table 3: Hospital beds by block (no.), 2022")
  single-cell rows below a block    -> narrative sentences (notes, footnotes with numbers)

Caption fallback when a sheet has no title row: the sheet name, or the file name for CSVs and default
sheet names ("Sheet1"). Two-row headers produced by merged cells are flattened ("Beds" + "2022" -> "Beds 2022").
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import re
from pathlib import Path

from oora.extraction.pdf_extract import DocExtraction, PageOut, Sentence, TableBlock, _split_sentences, sha256_file

EXCEL_SUFFIXES = {".xlsx", ".xlsm"}
TEXT_SUFFIXES = {".csv", ".tsv"}
SUPPORTED_SUFFIXES = EXCEL_SUFFIXES | TEXT_SUFFIXES
DEFAULT_SHEET_RE = re.compile(r"^(sheet|tabelle|feuil|hoja)\s*\d*$", re.I)
YEAR_RE = re.compile(r"^(19|20)\d{2}(-\d{2,4})?$")
NUMERIC_RE = re.compile(r"^[\s\-–+]*[\d,.]+\s*(%|lakh|crore)?\s*$", re.I)


def _cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "Yes" if v else "No"
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else repr(round(v, 10))
    if isinstance(v, (dt.datetime, dt.date)):
        d = v.date() if isinstance(v, dt.datetime) else v
        return str(d.year) if (d.month, d.day) == (1, 1) else d.isoformat()
    return re.sub(r"\s+", " ", str(v)).strip()


def _read_excel(path: Path) -> list[tuple[str, list[list[str]]]]:
    try:
        import openpyxl
    except ImportError as e:
        raise RuntimeError("Excel support needs openpyxl: pip install openpyxl") from e
    wb = openpyxl.load_workbook(path, data_only=True, read_only=False)
    sheets = []
    for ws in wb.worksheets:
        if ws.sheet_state != "visible":
            continue
        grid = [[_cell(c) for c in row] for row in ws.iter_rows(values_only=True)]
        for rng in ws.merged_cells.ranges:
            top = grid[rng.min_row - 1][rng.min_col - 1] if rng.min_row - 1 < len(grid) else ""
            if rng.min_row == rng.max_row:
                for c in range(rng.min_col, rng.max_col + 1):
                    if c - 1 < len(grid[rng.min_row - 1]):
                        grid[rng.min_row - 1][c - 1] = top
        sheets.append((ws.title, grid))
    wb.close()
    return sheets


def _read_text(path: Path) -> list[tuple[str, list[list[str]]]]:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    sample = text[:20000]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel_tab if path.suffix.lower() == ".tsv" else csv.excel
    grid = [[_cell(c) for c in row] for row in csv.reader(io.StringIO(text), dialect)]
    return [(path.stem, grid)]


def _blocks(grid: list[list[str]]) -> list[list[list[str]]]:
    out, cur = [], []
    for row in grid:
        if any(c for c in row):
            cur.append(row)
        elif cur:
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def _trim(rows: list[list[str]]) -> list[list[str]]:
    width = max((max((j for j, c in enumerate(r) if c), default=-1) for r in rows), default=-1) + 1
    lead = min((next(j for j, c in enumerate(r) if c) for r in rows if any(r)), default=0)
    return [(r + [""] * width)[lead:width] for r in rows]


def _is_header_row(r: list[str]) -> bool:
    """Every filled cell is a label or a period (2018, 2015-16), not a measured value."""
    vals = [c for c in r if c]
    return bool(vals) and all(not NUMERIC_RE.match(c) or YEAR_RE.match(c) for c in vals)


def _flatten_header(rows: list[list[str]]) -> tuple[list[str], list[list[str]]]:
    """Merge a two-row header (group row over sub-columns) into one row."""
    h0 = rows[0]
    grouped = any(not c for c in h0[1:]) or len({c for c in h0 if c}) < sum(bool(c) for c in h0)
    if len(rows) >= 3 and grouped and _is_header_row(rows[1]) and not _is_header_row(rows[2]):
        h1 = rows[1]
        filled, last = [], ""
        for c in h0:
            last = c or last
            filled.append(last)
        header = []
        for j, (a, b) in enumerate(zip(filled, h1)):
            if j == 0:
                header.append(a or b)
            elif a and b and a != b:
                header.append(_join_group(a, b))
            else:
                header.append(b or a)
        return header, rows[2:]
    return h0, rows[1:]


def _join_group(group: str, sub: str) -> str:
    """'Hospital beds (no.)' + '2022' -> 'Hospital beds 2022 (no.)' so split_header still finds the unit."""
    m = re.search(r"\s*(\([^)]*\))\s*$", group)
    if m:
        return f"{group[: m.start()].strip()} {sub} {m.group(1)}"
    return f"{group} {sub}"


def _caption_from_name(name: str) -> str:
    s = re.sub(r"^\d+[_\-\s]+", "", name)
    return re.sub(r"[_\-]+", " ", s).strip().capitalize()


def extract_tabular(path: str | Path) -> DocExtraction:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError(f"{path.name}: unsupported spreadsheet type {suffix}")
    out = DocExtraction(path=path, sha256=sha256_file(path), title=_caption_from_name(path.stem))
    sheets = _read_excel(path) if suffix in EXCEL_SUFFIXES else _read_text(path)
    t_counter = 0
    for sno, (sheet_name, grid) in enumerate(sheets, start=1):
        fallback = _caption_from_name(path.stem) if (suffix in TEXT_SUFFIXES or DEFAULT_SHEET_RE.match(sheet_name)) \
            else sheet_name
        n_tables = 0
        pending_caption: list[str] = []
        lines = [f"[sheet: {sheet_name}]"]
        for block in _blocks(grid):
            block = _trim(block)
            lines += [" | ".join(c for c in r if c) for r in block]
            single = [r for r in block if sum(bool(c) for c in r) == 1]
            if len(single) == len(block):
                text = " ".join(c for r in block for c in r if c)
                if re.search(r"\d", text) and len(block) == 1 and len(text) < 160 and not text.endswith("."):
                    pending_caption.append(text)
                else:
                    for snt in _split_sentences(text):
                        if re.search(r"\d", snt):
                            out.sentences.append(Sentence(sno, snt))
                    pending_caption = [text] if len(text) < 160 and not text.endswith(".") else []
                continue
            k = 0
            while k < len(block) and sum(bool(c) for c in block[k]) == 1:
                pending_caption.append(next(c for c in block[k] if c))
                k += 1
            body = block[k:]
            notes = []
            while len(body) > 2 and sum(bool(c) for c in body[-1]) == 1 and len(next(c for c in body[-1] if c)) > 30:
                notes.insert(0, next(c for c in body[-1] if c))
                body = body[:-1]
            if len(body) < 2:
                pending_caption = []
                continue
            header, rows = _flatten_header(body)
            keep = [j for j in range(len(header)) if header[j] or any(j < len(r) and r[j] for r in rows)]
            header = [header[j] or f"Column {j + 1}" for j in keep]
            rows = [[r[j] if j < len(r) else "" for j in keep] for r in rows]
            caption = pending_caption[-1] if pending_caption else fallback
            t_counter += 1
            n_tables += 1
            tb = TableBlock(page_no=sno, caption=caption, header=header, rows=rows,
                            table_ref=f"{path.stem}!{sheet_name}#T{t_counter}", method="sheet")
            empty_hdr = [h for h in header if h.startswith("Column ")]
            if empty_hdr:
                out.warnings.append(f"sheet {sheet_name}: table {tb.table_ref} has unnamed columns {empty_hdr}")
            out.tables.append(tb)
            for note in notes:
                for snt in _split_sentences(note):
                    if re.search(r"\d", snt):
                        out.sentences.append(Sentence(sno, snt))
            pending_caption = []
        if not n_tables:
            out.warnings.append(f"sheet {sheet_name}: no table found")
        out.pages.append(PageOut(sno, "\n".join(lines), "sheet", n_tables))
    return out
