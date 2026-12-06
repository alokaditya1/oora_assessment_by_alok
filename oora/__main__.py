"""Command-line interface.

    python -m oora run [--pdfs DIR_OR_FILES...] [--reset]   full 15-step pipeline (default corpus: data/raw)
    python -m oora upload FILE [...]                        incremental ingestion (.pdf .xlsx .xlsm .csv .tsv) + indicator discovery
    python -m oora explain DP-ID                            full methodology of any data point
    python -m oora lineage DP-ID                            lineage tree down to the original observations
    python -m oora validate                                 run the validation engine
    python -m oora report                                   regenerate datasets, methodology records, figures, reports
    python -m oora status                                   repository summary
    python -m oora serve [--port 8000]                      REST API (FastAPI)
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

from config.settings import ROOT

SUPPORTED = {".pdf", ".xlsx", ".xlsm", ".csv", ".tsv"}


def _pdfs(items):
    out = []
    for it in items or [str(ROOT / "data" / "raw")]:
        p = Path(it)
        out += sorted(f for f in p.iterdir() if f.suffix.lower() in SUPPORTED and not f.name.startswith(("~$", "."))) \
            if p.is_dir() else [p]
    bad = [str(f) for f in out if f.suffix.lower() not in SUPPORTED]
    if bad:
        sys.exit(f"unsupported file type: {', '.join(bad)} (supported: {', '.join(sorted(SUPPORTED))})")
    if not out:
        sys.exit("no input documents found")
    return out


def cmd_run(a):
    from oora.pipeline import run
    rid = run(_pdfs(a.pdfs), reset=a.reset, skip_reports=a.no_reports)
    print(f"\npipeline run {rid} completed")


def cmd_upload(a):
    from oora.pipeline import upload
    upload(_pdfs(a.files))
    if not a.no_reports:
        from oora import db
        from oora.reports.export import export_all
        export_all(db.session())


def cmd_explain(a):
    from sqlalchemy import text

    from oora import db
    from oora.research.methodology import render_markdown
    s = db.session()
    doc = s.execute(text("select doc from methodologies where datapoint_id=:i"), dict(i=a.id)).scalar()
    if doc is None:
        r = s.execute(text("select d.id, v.label, d.value, d.unit, g.name, d.period, doc.filename, d.source_page, d.quality_status, "
                           "d.extraction_confidence, d.basis, d.quality_notes, rr.raw_text from data_points d join variables v on v.id=d.variable_id "
                           "left join geographies g on g.id=d.geography_id left join documents doc on doc.id=d.source_document_id "
                           "left join raw_records rr on rr.id=d.raw_record_id where d.id=:i"), dict(i=a.id)).first()
        if r is None:
            sys.exit(f"no data point {a.id}")
        print(f"# {r[0]} - ORIGINAL observation\n\n- Variable: {r[1]}\n- Value: {r[2]} {r[3] or ''}\n- Geography: {r[4]}\n- Period: {r[5]}\n"
              f"- Source: {r[6]}, page {r[7]}\n- Classification: {r[10]}\n- Quality: {r[8]} {('(' + r[11] + ')') if r[11] else ''}\n"
              f"- Extraction confidence: {r[9]}\n- Verbatim source record: {r[12]}")
        return
    doc = doc if isinstance(doc, dict) else json.loads(doc)
    print(json.dumps(doc, indent=1, default=str) if a.json else render_markdown(doc))


def cmd_lineage(a):
    from sqlalchemy import text

    from oora import db
    s = db.session()
    info = {r[0]: r[1:] for r in s.execute(text("select d.id, v.label, d.value, g.name, d.period, d.origin, doc.filename, d.source_page "
                                                "from data_points d join variables v on v.id=d.variable_id left join geographies g on g.id=d.geography_id "
                                                "left join documents doc on doc.id=d.source_document_id")).all()}
    par = {}
    for c, p, r in s.execute(text("select child_id, parent_id, role from lineage")).all():
        par.setdefault(c, []).append((p, r))

    def show(i, role="", depth=0, seen=frozenset()):
        lab, v, g, per, o, doc, pg = info[i]
        src = f"  <- {doc} p.{pg}" if o == "original" else ""
        print(f"{'   ' * depth}{'└─ ' if depth else ''}{i} [{o}] {lab} = {v:,.6g} ({g}, {per}){' role=' + role if role else ''}{src}")
        if depth < a.depth and i not in seen:
            for p, r in par.get(i, []):
                show(p, r, depth + 1, seen | {i})
    if a.id not in info:
        sys.exit(f"no data point {a.id}")
    show(a.id)


def cmd_validate(a):
    from oora import db
    from oora.validation.engine import run_validation
    s = db.session()
    r = run_validation(s)
    s.commit()
    print(r["summary"])


def cmd_report(a):
    from oora import db
    from oora.reports.export import export_all
    export_all(db.session())


def cmd_status(a):
    from sqlalchemy import text

    from oora import db
    s = db.session()
    q = lambda x: s.execute(text(x)).all()
    print("documents:", q("select count(*) from documents")[0][0])
    for o, n in q("select origin, count(*) from data_points group by 1"):
        print(f"data points [{o}]: {n:,}")
    for o, n in q("select origin, count(*) from variables group by 1"):
        print(f"variables [{o}]: {n:,}")
    for st, n in q("select status, count(*) from model_runs group by 1"):
        print(f"model runs [{st}]: {n}")
    print("research questions:", q("select count(*) from research_questions")[0][0])
    print("lineage edges:", q("select count(*) from lineage")[0][0])


def cmd_serve(a):
    import uvicorn
    uvicorn.run("oora.api:app", host=a.host, port=a.port, reload=False)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m oora", description="OORA statistical research & data intelligence engine")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("--pdfs", nargs="*")
    p.add_argument("--reset", action="store_true", help="drop and recreate the database first")
    p.add_argument("--no-reports", action="store_true")
    p.set_defaults(f=cmd_run)
    p = sub.add_parser("upload")
    p.add_argument("files", nargs="+")
    p.add_argument("--no-reports", action="store_true")
    p.set_defaults(f=cmd_upload)
    p = sub.add_parser("explain")
    p.add_argument("id")
    p.add_argument("--json", action="store_true")
    p.set_defaults(f=cmd_explain)
    p = sub.add_parser("lineage")
    p.add_argument("id")
    p.add_argument("--depth", type=int, default=6)
    p.set_defaults(f=cmd_lineage)
    for n, f in (("validate", cmd_validate), ("report", cmd_report), ("status", cmd_status)):
        sub.add_parser(n).set_defaults(f=f)
    p = sub.add_parser("serve")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    p.set_defaults(f=cmd_serve)
    a = ap.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    main()
