"""Tasks 1-3: from PDFs to a repository of original observations with full source references.

Steps per upload (idempotent: a document whose SHA-256 is already stored is skipped):
  extract -> preserve raw records -> resolve geography -> resolve variable synonyms (rules + LLM)
  -> classify variables (LLM + rules) -> label narrative facts (LLM, guarded) -> normalise units
  -> store data points -> detect duplicates, conflicts, aggregate mismatches and missing values.
"""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path

from sqlalchemy import func, select

from config.settings import CONFLICT_REL_TOL
from oora import db
from oora.db import (AnalysisResult, DataPoint, Document, Geography, Page, QualityIssue, RawRecord, Relationship,
                     Variable)
from oora.extraction.interpret import (Candidate, interpret_table, narrative_tokens, rule_label_narrative)
from oora.extraction.pdf_extract import extract_pdf
from oora.extraction.tabular_extract import SUPPORTED_SUFFIXES as TABULAR_SUFFIXES, extract_tabular
from oora.llm import classifier
from oora.units import parse_number, parse_period, parse_unit, years_in

SAME_EXTRA = {"public", "total", "combined", "hospital", "district", "government", "number", "all"}
QUALIFIERS = {"urban", "rural", "surfaced", "paved", "unpaved", "main", "marginal", "female", "male", "sanctioned",
              "private", "aided", "residential", "commercial"}
DIFFERENT = {"estimated", "projected", "target", "rate", "per", "density", "growth", "share", "mean", "average",
             "length", "capacity"}


class IdGen:
    def __init__(self, s, prefix):
        self.prefix = prefix
        last = s.execute(select(func.max(DataPoint.id)).where(DataPoint.id.like(f"DP-{prefix}-%"))).scalar()
        self.n = int(last.split("-")[-1]) if last else 0

    def __call__(self):
        self.n += 1
        return f"DP-{self.prefix}-{self.n:06d}"


def _toks(label: str) -> set[str]:
    return set(classifier.make_key(label).split("_"))


def resolve_synonyms(labels: dict[str, str]) -> tuple[dict[str, str], list[dict]]:
    """labels: {label: context}. Returns ({label: canonical_label}, relations).

    Rules decide when the token difference is clearly generic (same), a qualifier (subset) or a
    different measurement type; the LLM is consulted only for ambiguous pairs."""
    canon = {l: l for l in labels}
    rels = []
    items = sorted(labels, key=lambda l: (len(_toks(l)), l))
    for a in items:
        for b in items:
            if a == b:
                continue
            ta, tb = _toks(a), _toks(b)
            if not ta or not ta < tb:
                continue
            extra = tb - ta
            if extra & DIFFERENT:
                verdict, by = "different", "rules"
            elif extra <= SAME_EXTRA:
                verdict, by = "same", "rules"
            elif extra <= QUALIFIERS:
                verdict, by = "subset", "rules"
            else:
                llm = classifier.relation(b, labels[b], a, labels[a])
                verdict, by = (llm or "different"), ("llm" if llm else "rules")
                if verdict == "same" and extra & QUALIFIERS:
                    verdict = "subset"
            if verdict == "same":
                if canon[a] == a:
                    canon[a] = canon[b]
            pair = (classifier.make_key(b), classifier.make_key(a))
            if pair[0] != pair[1] and pair not in {(r["ka"], r["kb"]) for r in rels}:
                rels.append(dict(a=b, b=a, ka=pair[0], kb=pair[1], relation=verdict, decided_by=by))
    return canon, rels


def detect_district(texts: list[str]) -> str:
    c = collections.Counter()
    for t in texts:
        for m in re.finditer(r"\b([A-Z][a-z]{2,})\s+[Dd]istrict\b", t):
            if m.group(1) not in ("The", "This", "Each", "Government", "Total", "Synthetic"):
                c[m.group(1)] += 1
    return c.most_common(1)[0][0] if c else "District"


def _geo(s, cache, name, level, parent=None, lat=None, lon=None, attrs=None):
    key = (name.strip().casefold(), level)
    g = cache.get(key)
    if g is None:
        g = s.execute(select(Geography).where(func.lower(Geography.name) == name.strip().lower(),
                                              Geography.level == level)).scalar()
        if g is None:
            g = Geography(name=name.strip(), level=level, attrs={})
            s.add(g)
            s.flush()
        cache[key] = g
    if parent is not None and g.parent_id is None and parent.id != g.id:
        g.parent_id = parent.id
    if lat is not None and lon is not None:
        g.lat, g.lon = lat, lon
    if attrs:
        g.attrs = {**(g.attrs or {}), **attrs}
    return g


SUPPORTED_SUFFIXES = {".pdf"} | TABULAR_SUFFIXES


def extract_document(path: Path):
    """Pick the extractor by file type; every extractor returns the same DocExtraction structure."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf(path)
    if suffix in TABULAR_SUFFIXES:
        return extract_tabular(path)
    raise ValueError(f"{path.name}: unsupported file type {suffix} (supported: {', '.join(sorted(SUPPORTED_SUFFIXES))})")


def ingest_pdfs(paths: list[str | Path], run_id: int | None = None, log=print) -> dict:
    db.init_db()
    s = db.session()
    stats = collections.Counter()
    extracted = []
    for p in paths:
        p = Path(p)
        ex = extract_document(p)
        if s.execute(select(Document).where(Document.sha256 == ex.sha256)).scalar():
            log(f"  skip (already ingested): {p.name}")
            stats["skipped_docs"] += 1
            continue
        doc = Document(filename=p.name, sha256=ex.sha256, title=ex.title, n_pages=len(ex.pages))
        s.add(doc)
        s.flush()
        for pg in ex.pages:
            s.add(Page(document_id=doc.id, page_no=pg.page_no, text=pg.text, method=pg.method, n_tables=pg.n_tables))
        extracted.append((doc, ex))
        stats["documents"] += 1
        stats["pages"] += len(ex.pages)
        stats["tables"] += len({t.table_ref for t in ex.tables})
        stats["ocr_tables"] += sum(t.method == "ocr" for t in ex.tables)
        stats["spreadsheet_tables"] += sum(t.method == "sheet" for t in ex.tables)
        for w in ex.warnings:
            log(f"  warning {p.name}: {w}")
    if not extracted:
        s.commit()
        return dict(stats)

    all_text = [pg.text for _, ex in extracted for pg in ex.pages] + [r[0] for r in s.execute(select(Page.text)).all() if r[0]]
    district_name = detect_district(all_text)
    gcache: dict = {}
    district = _geo(s, gcache, district_name, "district")
    default_geo = (district_name, "district")

    cands: list[tuple[Document, Candidate]] = []
    geo_facts, edges = [], []
    for doc, ex in extracted:
        for t in ex.tables:
            c, g, e = interpret_table(t, default_geo)
            cands += [(doc, x) for x in c]
            geo_facts += g
            edges += [dict(x, document=doc.filename) for x in e]

    for g in sorted(geo_facts, key=lambda x: "parent_name" not in x):
        parent = None
        if g.get("parent_name"):
            parent = _geo(s, gcache, g["parent_name"], g["parent_level"])
        _geo(s, gcache, g["name"], g["level"], parent, g.get("lat"), g.get("lon"), g.get("attrs"))
    for (nm, lvl), g in list(gcache.items()):
        if g.parent_id is None and lvl != "district":
            if lvl == "tehsil" or not any(x.level == "tehsil" for x in gcache.values()):
                g.parent_id = district.id
    s.flush()
    known_geos = sorted({g.name for g in s.execute(select(Geography)).scalars() if g.level in ("district", "tehsil", "block")},
                        key=len, reverse=True)

    table_labels = sorted({c.label for _, c in cands})
    unmatched = []
    existing = [v.label for v in s.execute(select(Variable)).scalars()]
    for doc, ex in extracted:
        for sent in ex.sentences:
            toks = narrative_tokens(sent.text)
            if not toks:
                continue
            llm_facts = {f["token"]: f for f in classifier.label_narrative(
                sent.text + "\nExisting variable names (reuse one if it is the same quantity): " +
                "; ".join(sorted(set(table_labels + existing))[:60]),
                [t for t, _, _ in toks], known_geos)} if toks else {}
            for tok, mult, pos in toks:
                f = llm_facts.get(tok)
                if f is not None and not f.get("is_statistic", True):
                    continue
                if f:
                    label, unit_txt, by = str(f.get("variable") or "").strip(), (f.get("unit") or None), "llm"
                else:
                    label, unit_txt = rule_label_narrative(sent.text, tok, mult, pos)
                    by = "rules"
                if not label or len(label) > 60:
                    stats["narrative_unlabelled"] += 1
                    continue
                known_keys = {classifier.make_key(l) for l in table_labels + existing}
                lk = classifier.make_key(label)
                match = lk if lk in known_keys else next(
                    (k for k in known_keys if set(lk.split("_")) >= set(k.split("_")) and
                     set(lk.split("_")) - set(k.split("_")) <= SAME_EXTRA), None)
                if match is None:
                    unmatched.append(dict(document=doc.filename, page=sent.page_no, sentence=sent.text, token=tok,
                                          label=label, labelled_by=by))
                    stats["narrative_unmatched"] += 1
                    continue
                label = next(l for l in table_labels + existing if classifier.make_key(l) == match)
                if mult and mult.lower() in ("lakh", "crore") and (not unit_txt or mult.lower() not in str(unit_txt).lower()):
                    unit_txt = f"{mult} {unit_txt or ''}".strip()
                if mult and mult.lower() in ("per cent", "%"):
                    unit_txt = "%"
                per = str(f.get("period")) if f and f.get("period") and str(f.get("period")) in sent.text else None
                if per is None:
                    ys = [(abs(m.start() - pos), m.group(0)) for m in re.finditer(r"\b(?:19|20)\d{2}(?:-\d{2})?\b", sent.text)]
                    per = min(ys)[1] if ys else None
                geo_name = next((g for g in known_geos if re.search(rf"\b{re.escape(g)}\b", sent.text) and g != district_name), None)
                geo_lvl = "block" if geo_name and any(k == (geo_name.casefold(), "block") for k in gcache) else "district"
                raw_val = tok + (f" {mult}" if mult and mult.lower() in ("lakh", "crore") else "")
                v, st = parse_number(raw_val)
                cands.append((doc, Candidate(
                    label=label[0].upper() + label[1:], unit_raw=unit_txt, value=v, value_raw=raw_val, value_status=st,
                    geo_name=geo_name or district_name, geo_level=geo_lvl if geo_name else "district", period_raw=per,
                    page=sent.page_no, table_ref=f"{doc.filename}#narrative", caption="", row_label="",
                    col_header="", method="narrative", confidence=0.8 if by == "llm" else 0.65,
                    period_source="sentence", context=sent.text, notes=[f"narrative fact labelled by {by}"])))
                stats[f"narrative_facts_{by}"] += 1

    lab_ctx = {}
    for _, c in cands:
        lab_ctx.setdefault(c.label, c.caption or c.context[:120])
    for v in s.execute(select(Variable).where(Variable.origin == "original")).scalars():
        lab_ctx.setdefault(v.label, v.description or "")
    canon, rels = resolve_synonyms(lab_ctx)
    for r in rels:
        s.add(Relationship(var_a=r["ka"], var_b=r["kb"], kind=r["relation"],
                           method="label semantics", evidence_level="definitional", source=r["decided_by"],
                           detail=r))
    vcache = {v.key: v for v in s.execute(select(Variable)).scalars()}
    to_classify = {}
    for _, c in cands:
        lab = canon.get(c.label, c.label)
        key = classifier.make_key(lab)
        if key not in vcache and key not in to_classify:
            to_classify[key] = dict(label=lab, unit_raw=c.unit_raw, context=c.caption or c.context[:120])
    log(f"  classifying {len(to_classify)} new variables (LLM available: {classifier.client.available()})")
    cls = classifier.classify_variables(list(to_classify.values()))
    for key, it in to_classify.items():
        c = cls[it["label"]]
        pu = parse_unit(it["unit_raw"]) if it["unit_raw"] else None
        unit = pu["unit"] if pu else None
        kind = c["unit_kind"]
        if pu and kind != "population":
            kind = pu["unit_kind"]
        if unit is None:
            unit = {"population": "persons", "count": "no.", "index": "index", "percent": "%"}.get(kind)
            if "index" in it["label"].lower():
                unit, kind = "index", "index"
        v = Variable(key=key, label=it["label"], category=c["category"], subcategory=c.get("subcategory"), unit=unit,
                     unit_kind=kind, entity=c.get("entity"), polarity=c.get("polarity", 0), origin="original",
                     description=c.get("description"), classified_by=c["classified_by"],
                     classification={k: v for k, v in c.items() if k not in ("key",)})
        s.add(v)
        vcache[key] = v
    s.flush()

    nid = IdGen(s, "O")
    for doc, c in cands:
        lab = canon.get(c.label, c.label)
        var = vcache[classifier.make_key(lab)]
        geo = _geo(s, gcache, c.geo_name, c.geo_level)
        if geo.parent_id is None and geo.level not in ("district",):
            geo.parent_id = district.id
        rr = RawRecord(document_id=doc.id, page_no=c.page, kind="ocr_cell" if c.method == "ocr" else
                       ("narrative" if c.method == "narrative" else "table_cell"), table_ref=c.table_ref,
                       row_label=c.row_label, column_header=c.col_header, raw_text=c.value_raw, context=c.context)
        s.add(rr)
        s.flush()
        pu = parse_unit(c.unit_raw) if c.unit_raw else None
        value = c.value
        notes = list(c.notes)
        basis = "reported"
        unit = var.unit
        if pu:
            if value is not None and pu["scale"] != 1.0:
                value = value * pu["scale"]
                notes.append(f"converted from {c.unit_raw} to {pu['unit']} (x{pu['scale']})")
            unit = pu["unit"] if pu["unit_kind"] == var.unit_kind or var.unit_kind == "population" else var.unit
        else:
            if c.value_status == "ok":
                basis = "reported_inferred_metadata"
                notes.append(f"unit inferred as '{var.unit}' from variable classification")
        per = parse_period(c.period_raw) if c.period_raw else None
        if c.period_source == "caption" and per:
            notes.append("period taken from table caption")
        status = "ok"
        if c.value_status in ("missing", "zero_dash"):
            status = "missing"
            notes.append("cell marked '-' (may mean zero / not applicable)" if c.value_status == "zero_dash" else "value not reported (NA)")
        elif c.value_status == "not_numeric":
            status = "unparseable"
            notes.append(f"could not parse numeric value from '{c.value_raw}'")
        elif per is None:
            status = "incomplete"
        if c.value_status == "categorical":
            notes.append(f"categorical '{c.value_text}' encoded as {int(value)} (1=yes, 0=no)")
        if status == "ok" and any(n.startswith("possibly truncated") for n in notes):
            status = "suspect"
        dp = DataPoint(id=nid(), variable_id=var.id, value=value, value_text=c.value_text, unit=unit,
                       geography_id=geo.id, period=per["label"] if per else None,
                       period_start=per["start"] if per else None, period_end=per["end"] if per else None,
                       period_type=per["type"] if per else None, origin="original", basis=basis,
                       source_document_id=doc.id, source_page=c.page, raw_record_id=rr.id,
                       extraction_confidence=round(c.confidence, 3), quality_status=status,
                       quality_notes="; ".join(notes) or None, is_canonical=status in ("ok", "incomplete"),
                       run_id=run_id)
        if c.is_aggregate_row:
            dp.quality_notes = ((dp.quality_notes + "; ") if dp.quality_notes else "") + "aggregate (total) row"
        s.add(dp)
        if status == "suspect":
            s.flush()
            s.add(QualityIssue(datapoint_id=dp.id, issue_type="suspect_truncation",
                               detail=f"value '{c.value_raw}' in column '{c.col_header}' ({c.table_ref}, p.{c.page}) may be truncated; "
                                      "excluded from canonical data and all derivations"))
        stats["original_datapoints"] += 1
        stats[f"status_{status}"] += 1
    if unmatched:
        s.add(AnalysisResult(analysis_type="unmatched_narrative_facts", name="narrative numbers not linked to a measured variable",
                             payload=unmatched, run_id=run_id))
    if edges:
        s.add(AnalysisResult(analysis_type="network_edges", name="road links", payload=edges, run_id=run_id))
    s.commit()
    q = detect_quality_issues(s)
    stats.update(q)
    s.commit()
    s.close()
    return dict(stats)


ingest_documents = ingest_pdfs


def detect_quality_issues(s) -> dict:
    """Duplicates, conflicts and aggregate mismatches across ALL original data points."""
    stats = collections.Counter()
    s.query(QualityIssue).filter(QualityIssue.issue_type.in_(["duplicate", "conflict", "aggregate_mismatch"])).delete()
    dps = s.execute(select(DataPoint).where(DataPoint.origin == "original", DataPoint.value.is_not(None),
                                            DataPoint.quality_status.in_(["ok", "duplicate", "conflict", "incomplete"]))).scalars().all()
    groups = collections.defaultdict(list)
    for d in dps:
        groups[(d.variable_id, d.geography_id, d.period)].append(d)
    rank = {"table_cell": 0, "ocr_cell": 1, "narrative": 2}
    raw_kind = dict(s.execute(select(RawRecord.id, RawRecord.kind)).all())
    for key, grp in groups.items():
        if len(grp) < 2:
            continue
        grp.sort(key=lambda d: (rank.get(raw_kind.get(d.raw_record_id), 3), -(d.extraction_confidence or 0), d.id))
        ref = grp[0]
        vals = collections.Counter(round(d.value, 6) for d in grp)
        top, cnt = vals.most_common(1)[0]
        if cnt > 1 and cnt > len(grp) / 2:
            ref = next(d for d in grp if round(d.value, 6) == top)
        for d in grp:
            d.is_canonical = d is ref
            if d is ref:
                continue
            rel = abs(d.value - ref.value) / max(abs(ref.value), 1e-9)
            if rel <= CONFLICT_REL_TOL:
                d.quality_status = "duplicate"
                s.add(QualityIssue(datapoint_id=d.id, issue_type="duplicate",
                                   detail=f"same value as {ref.id} (source page {ref.source_page})", related=[ref.id]))
                stats["duplicates"] += 1
            else:
                d.quality_status = "conflict"
                ref.quality_notes = ((ref.quality_notes or "") + f"; conflicts with {d.id}").strip("; ")
                s.add(QualityIssue(datapoint_id=d.id, issue_type="conflict",
                                   detail=f"value {d.value:g} differs from canonical {ref.value:g} ({ref.id}) by {100 * rel:.1f}%",
                                   related=[ref.id]))
                stats["conflicts"] += 1
    s.flush()
    geos = {g.id: g for g in s.execute(select(Geography)).scalars()}
    additive = {v.id for v in s.execute(select(Variable)).scalars()
                if v.unit_kind in ("count", "population", "area", "length", "currency", "energy")}
    canon_dps = [d for d in dps if d.is_canonical and d.variable_id in additive]
    by_vp = collections.defaultdict(list)
    for d in canon_dps:
        by_vp[(d.variable_id, d.period)].append(d)
    for (vid, per), grp in by_vp.items():
        for parent in [d for d in grp if geos[d.geography_id].level in ("district", "tehsil", "block")]:
            pg = geos[parent.geography_id]
            for lvl in ("block", "facility"):
                kids = [d for d in grp if geos[d.geography_id].level == lvl and _is_desc(geos, d.geography_id, pg.id)]
                if len(kids) < 3:
                    continue
                n_expected = sum(1 for g in geos.values() if g.level == lvl and _is_desc(geos, g.id, pg.id))
                tot = sum(k.value for k in kids)
                rel = abs(tot - parent.value) / max(abs(parent.value), 1e-9)
                complete = len(kids) == n_expected
                if complete and rel > CONFLICT_REL_TOL:
                    parent.quality_status = "conflict" if parent.quality_status == "ok" else parent.quality_status
                    s.add(QualityIssue(datapoint_id=parent.id, issue_type="aggregate_mismatch",
                                       detail=f"reported {pg.level} value {parent.value:g} vs sum of {len(kids)} {lvl}-level values "
                                              f"{tot:g} ({100 * rel:.1f}% difference)", related=[k.id for k in kids]))
                    stats["aggregate_mismatches"] += 1
                break
    return dict(stats)


def _is_desc(geos, gid, ancestor_id) -> bool:
    seen = set()
    g = geos.get(gid)
    while g is not None and g.parent_id and g.id not in seen:
        seen.add(g.id)
        if g.parent_id == ancestor_id:
            return True
        g = geos.get(g.parent_id)
    return False
