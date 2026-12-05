"""Generic interpretation of extracted tables and sentences into candidate observations.

No document-specific code. Each column gets a role (geography / period / indicator / value / unit /
coordinate / id / attribute / numeric variable) from its header and contents, and the table is then
read with one of six layouts:

  long       Indicator | Value | Unit | Year
  edges      Origin | Destination | <numeric>          (network links)
  points     <name/id> | ... | Latitude | Longitude    (facilities, stations; also geo coordinates)
  wide       <geo> | 2015 | 2016 | ...                (periods as columns; variable from caption)
  series     Year/Month | var1 | var2 ...             (time series for the document's default geography)
  standard   <geo> | var1 | var2 ...                  (cross-section; period from header or caption)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from oora.units import caption_period, parse_number, parse_period, parse_unit, split_header, years_in

LEVELS = ["state", "district", "tehsil", "taluka", "block", "mandal", "city", "town", "ward", "village",
          "locality", "facility", "station", "site", "hospital", "school"]
LEVEL_RANK = {l: i for i, l in enumerate(LEVELS)}
LEVEL_ALIAS = {"taluka": "tehsil", "mandal": "block", "town": "city", "hospital": "facility", "school": "facility",
               "site": "station"}
POINT_LEVELS = {"facility", "station"}
TOTAL_RE = re.compile(r"^(district\s+total|grand\s+total|total|all\s+blocks|all)$", re.I)
YES = {"yes", "y", "covered", "true"}
NO = {"no", "n", "not covered", "false"}


@dataclass
class Candidate:
    label: str
    unit_raw: str | None
    value: float | None
    value_raw: str
    value_status: str
    geo_name: str
    geo_level: str
    period_raw: str | None
    page: int
    table_ref: str
    caption: str
    row_label: str
    col_header: str
    method: str
    confidence: float
    period_source: str = "header"
    is_aggregate_row: bool = False
    value_text: str | None = None
    context: str = ""
    notes: list = field(default_factory=list)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def header_role(h: str) -> tuple[str, str | None]:
    low = _norm(h).lower()
    base = re.sub(r"\(.*?\)", "", low).strip()
    if base in ("latitude", "lat"):
        return "lat", None
    if base in ("longitude", "lon", "long", "lng"):
        return "lon", None
    if base in ("year", "month", "period", "fy", "financial year", "date", "quarter"):
        return "period", None
    if base in ("indicator", "parameter", "item", "variable", "particulars"):
        return "indicator", None
    if base == "value":
        return "value", None
    if base in ("unit", "units"):
        return "unit", None
    if base in ("origin", "from"):
        return "origin", None
    if base in ("destination", "to"):
        return "destination", None
    if base.endswith(" id") or base.endswith(" code") or base in ("id", "code", "s. no.", "sl. no.", "sr. no."):
        return "id", None
    first = base.split(" ")[0] if base else ""
    if base in LEVELS or (first in LEVELS and len(base.split()) <= 2 and first not in ("hospital", "school")):
        lvl = first if first in LEVELS else base
        return "geo", LEVEL_ALIAS.get(lvl, lvl)
    return "other", None


def _is_numeric_col(cells: list[str]) -> bool:
    vals = [parse_number(c)[1] for c in cells if _norm(c)]
    if not vals:
        return False
    ok = sum(v == "ok" for v in vals)
    miss = sum(v in ("missing", "zero_dash") for v in vals)
    return ok >= 1 and (ok + miss) / len(vals) >= 0.6


def caption_parts(caption: str) -> tuple[str, str | None]:
    """'Table 8.1: Residential building approvals (dwelling units) by block, 2015-2023'
    -> ('Residential building approvals', 'dwelling units')."""
    c = re.sub(r"^(table|annexure|statement|exhibit)\s*[\w.\-]*\s*[:.\-]\s*", "", caption or "", flags=re.I)
    unit = None
    for m in re.finditer(r"\(([^)]*)\)", c):
        if parse_unit(m.group(1)):
            unit = m.group(1)
    c = re.sub(r"\([^)]*\)", "", c)
    c = re.split(r"\s+by\s+|,\s*(?:census\s*)?(?:19|20)\d{2}|\s+(?:19|20)\d{2}", c, flags=re.I)[0]
    return _norm(c).strip(" ,.-"), unit


def interpret_table(t, default_geo: tuple[str, str]) -> tuple[list[Candidate], list[dict], list[dict]]:
    """Return (candidates, geo_facts, edges)."""
    header = [_norm(h) for h in t.header]
    rows = [r + [""] * (len(header) - len(r)) for r in t.rows]
    ncol = len(header)
    roles = [header_role(h) for h in header]
    cols = [[r[j] for r in rows] for j in range(ncol)]
    numeric = [_is_numeric_col(c) for c in cols]
    cap_var, cap_unit = caption_parts(t.caption)
    cap_per = caption_period(t.caption)
    method = "ocr" if t.method == "ocr" else "table"
    suspect_headers = {header[j] for j in getattr(t, "suspect_cols", []) if j < len(header)}
    base_conf = 0.75 if method == "ocr" else 0.95
    cands, geos, edges = [], [], []
    r_of = {k: [j for j, (r, _) in enumerate(roles) if r == k] for k in
            ("lat", "lon", "period", "indicator", "value", "unit", "origin", "destination", "id", "geo", "other")}

    def mk(label, unit_raw, raw, geo, row_label, col_header, period_raw, period_source, aggregate=False, conf=None):
        v, st = parse_number(raw)
        vt = None
        low = _norm(raw).lower()
        if st == "not_numeric" and (low in YES or low in NO):
            vt, v, st = _norm(raw), (1.0 if low in YES else 0.0), "categorical"
        c = Candidate(label=label, unit_raw=unit_raw, value=v, value_raw=raw, value_status=st, geo_name=geo[0],
                      geo_level=geo[1], period_raw=period_raw, page=t.page_no, table_ref=t.table_ref,
                      caption=t.caption, row_label=row_label, col_header=col_header, method=method,
                      confidence=conf or base_conf, period_source=period_source, is_aggregate_row=aggregate,
                      value_text=vt, context=f"{t.caption} | row={row_label} | col={col_header}")
        if col_header in suspect_headers:
            c.notes.append("possibly truncated: source table runs past the page edge / header cut off")
            c.confidence = round(c.confidence - 0.5, 3)
        if period_source == "caption":
            c.confidence = round(c.confidence - 0.03, 3)
        if period_raw is None:
            c.confidence = round(c.confidence - 0.15, 3)
            c.notes.append("reporting period not stated")
        if unit_raw is None and st == "ok":
            c.notes.append("unit not stated in document")
        return c

    if r_of["indicator"] and r_of["value"]:
        ji, jv = r_of["indicator"][0], r_of["value"][0]
        ju = r_of["unit"][0] if r_of["unit"] else None
        jp = r_of["period"][0] if r_of["period"] else None
        for r in rows:
            per = r[jp] if jp is not None and r[jp] else (cap_per["label"] if cap_per else None)
            cands.append(mk(r[ji], r[ju] if ju is not None else None, r[jv], default_geo, r[ji], header[jv], per,
                            "row" if jp is not None else "caption"))
        return cands, geos, edges

    if r_of["origin"] and r_of["destination"]:
        jo, jd = r_of["origin"][0], r_of["destination"][0]
        for j in range(ncol):
            if numeric[j] and j not in (jo, jd):
                lab, unit, _ = split_header(header[j])
                for r in rows:
                    v, st = parse_number(r[j])
                    edges.append(dict(origin=r[jo], destination=r[jd], label=lab, unit=unit, value=v,
                                      page=t.page_no, table_ref=t.table_ref, caption=t.caption))
        return cands, geos, edges

    geo_cols = [(j, roles[j][1]) for j in r_of["geo"]]
    if r_of["lat"] and r_of["lon"]:
        jla, jlo = r_of["lat"][0], r_of["lon"][0]
        name_col, level = None, None
        for j, lvl in geo_cols:
            if lvl in POINT_LEVELS:
                name_col, level = j, lvl
                break
        if name_col is None:
            text_cols = [j for j in range(ncol) if not numeric[j] and roles[j][0] in ("other", "id")]
            for j in text_cols:
                if len(set(cols[j])) == len(rows):
                    name_col = j
                    lvl = re.sub(r"\(.*?\)", "", header[j].lower()).strip().split(" ")[0]
                    level = LEVEL_ALIAS.get(lvl, lvl) if lvl in LEVELS else "facility"
                    break
        if name_col is None and geo_cols:
            jg, lvl = geo_cols[0]
            for r in rows:
                geos.append(dict(name=r[jg], level=lvl, lat=parse_number(r[jla])[0], lon=parse_number(r[jlo])[0],
                                 source=t.table_ref, page=t.page_no))
            return cands, geos, edges
        id_col = r_of["id"][0] if r_of["id"] and r_of["id"][0] != name_col else None
        parent_cols = [(j, l) for j, l in geo_cols if j != name_col]
        attr_cols = [j for j in range(ncol) if not numeric[j] and j not in (name_col, id_col, jla, jlo)
                     and j not in [p for p, _ in parent_cols]]
        for r in rows:
            nm = r[name_col] + (f" [{r[id_col]}]" if id_col is not None else "")
            g = dict(name=nm, level=level, lat=parse_number(r[jla])[0], lon=parse_number(r[jlo])[0],
                     attrs={header[j]: r[j] for j in attr_cols}, source=t.table_ref, page=t.page_no)
            if parent_cols:
                g["parent_name"], g["parent_level"] = r[parent_cols[0][0]], parent_cols[0][1]
            geos.append(g)
            for j in range(ncol):
                if numeric[j] and j not in (jla, jlo, name_col, id_col):
                    lab, unit, hper = split_header(header[j])
                    per = hper or (cap_per["label"] if cap_per else None)
                    cands.append(mk(lab, unit or cap_unit, r[j], (nm, level), nm, header[j], per,
                                    "header" if hper else "caption"))
        return cands, geos, edges

    main_geo = None
    if geo_cols:
        main_geo = max(geo_cols, key=lambda x: LEVEL_RANK.get(x[1], 0))
        parents = [g for g in geo_cols if g != main_geo]
        for r in rows:
            nm = r[main_geo[0]]
            if not nm or TOTAL_RE.match(nm):
                continue
            g = dict(name=nm, level=main_geo[1], source=t.table_ref, page=t.page_no)
            if parents:
                pj, pl = max(parents, key=lambda x: LEVEL_RANK.get(x[1], 0))
                g["parent_name"], g["parent_level"] = r[pj], pl
            geos.append(g)

    def row_geo(r):
        if main_geo is None:
            return default_geo, False
        nm = r[main_geo[0]]
        if TOTAL_RE.match(nm or ""):
            return default_geo, True
        return (nm, main_geo[1]), False

    value_cols = [j for j in range(ncol) if roles[j][0] == "other" and j not in r_of["period"]]
    period_headers = {j: parse_period(header[j]) for j in value_cols}
    wide = [j for j in value_cols if period_headers[j] and period_headers[j]["type"] != "range"]

    if len(wide) >= 2:
        label = cap_var or "Unnamed indicator"
        for r in rows:
            geo, agg = row_geo(r)
            for j in wide:
                cands.append(mk(label, cap_unit, r[j], geo, geo[0], header[j], period_headers[j]["label"], "header",
                                aggregate=agg))
        return cands, geos, edges

    if r_of["period"]:
        jp = r_of["period"][0]
        for j in value_cols:
            if not numeric[j]:
                continue
            lab, unit, _ = split_header(header[j])
            if unit is None and cap_unit:
                unit = cap_unit
                if cap_var and cap_var.lower() not in lab.lower():
                    lab = f"{cap_var} - {lab}"
            for r in rows:
                geo, agg = row_geo(r)
                cands.append(mk(lab, unit, r[j], geo, r[jp], header[j], r[jp], "row", aggregate=agg))
        return cands, geos, edges

    for j in value_cols:
        lab, unit, hper = split_header(header[j])
        if unit is None and cap_unit and numeric[j]:
            unit = cap_unit
        per = hper or (cap_per["label"] if cap_per else None)
        psrc = "header" if hper else "caption"
        for r in rows:
            geo, agg = row_geo(r)
            if not numeric[j]:
                low = _norm(r[j]).lower()
                if low in YES or low in NO:
                    cands.append(mk(lab, unit, r[j], geo, geo[0], header[j], per, psrc, aggregate=agg))
                continue
            cands.append(mk(lab, unit, r[j], geo, geo[0], header[j], per, psrc, aggregate=agg))
    return cands, geos, edges


NUM_RE = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?:\s*(lakh|crore|per cent|%))?", re.I)
STOPW = {"in", "with", "and", "of", "as", "per", "to", "from", "at", "the", "a", "an", "is", "was", "for", "on", "by",
         "between", "across", "compared", "implying", "were", "had"}


def narrative_tokens(sentence: str) -> list[tuple[str, str | None, int]]:
    out = []
    for m in NUM_RE.finditer(sentence):
        tok, mult = m.group(1), m.group(2)
        if re.fullmatch(r"(19|20)\d{2}", tok) and not mult:
            continue
        pre = sentence[max(0, m.start() - 8):m.start()].lower()
        if re.search(r"(table|annexure|page|section)\s*$", pre):
            continue
        if re.fullmatch(r"\d+\.", sentence[m.start():m.end() + 1]) and m.start() == 0:
            continue
        win = sentence[max(0, m.start() - 40):m.end() + 40].lower()
        if re.search(r"(varied|ranged|ranging|range[sd]?)\s+(from|between)", win):
            continue
        out.append((tok, mult, m.start()))
    return out


def rule_label_narrative(sentence: str, tok: str, mult: str | None, pos: int) -> tuple[str | None, str | None]:
    """Fallback labeller: noun phrase after the number, or subject before 'stood at/was/reached'."""
    after = sentence[pos + len(tok):]
    if mult:
        after = after[after.lower().find(mult.lower()) + len(mult):]
    words = re.findall(r"[A-Za-z][A-Za-z\-\.]*", after)[:5]
    phrase = []
    for w in words:
        if w.lower() in STOPW:
            break
        phrase.append(w)
    unit = None
    if mult and mult.lower() in ("per cent", "%"):
        unit = "%"
    elif mult:
        unit = mult.lower()
    if phrase and phrase[0].lower() in ("sq", "km", "mu", "beds", "lakh", "crore", "persons", "students"):
        if phrase[0].lower() in ("sq", "km", "mu"):
            unit = (unit + " " if unit else "") + " ".join(phrase[:2] if phrase[0].lower() == "sq" else phrase[:1])
            phrase = []
    if not phrase or (unit and unit.startswith(("lakh", "crore", "%"))):
        before = sentence[:pos]
        m = re.search(r"(?:the\s+)?([A-Za-z][A-Za-z ]{2,60}?)\s+(?:of the district\s+)?(?:stood at|was|reached|of|recorded|measured|rose to|grew from|to)\s*(?:Rs\s*)?$",
                      before, re.I)
        if m:
            cand = [w for w in m.group(1).split() if w.lower() not in STOPW]
            phrase = cand[-3:]
            if unit and unit.startswith(("lakh", "crore")) and phrase and "persons" not in unit:
                unit = unit + (" persons" if any(w.lower() in ("population", "persons") for w in phrase) else "")
    label = " ".join(phrase).strip(" .,") or None
    return label, unit
