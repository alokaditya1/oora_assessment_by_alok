"""REST API (FastAPI). Start with `python -m oora serve`, docs at http://127.0.0.1:8000/docs."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Query, UploadFile
from sqlalchemy import text

from config.settings import ROOT
from oora import db

app = FastAPI(title="OORA Statistical Research & Data Intelligence Engine", version="1.0.0")
UPLOADS = ROOT / "data" / "uploads"
JOBS: dict[str, dict] = {}


def _rows(sql, **kw):
    s = db.session()
    try:
        r = s.execute(text(sql), kw)
        cols = list(r.keys())
        return [dict(zip(cols, row)) for row in r.all()]
    finally:
        s.close()


def _json(v):
    return v if not isinstance(v, str) else json.loads(v)


@app.get("/")
def root():
    return {"service": app.title, "docs": "/docs", "endpoints": [r.path for r in app.routes if hasattr(r, "methods")]}


@app.get("/summary")
def summary():
    return dict(documents=_rows("select count(*) n from documents")[0]["n"],
                data_points=_rows("select origin, count(*) n from data_points group by 1"),
                variables=_rows("select origin, count(*) n from variables group by 1"),
                model_runs=_rows("select status, count(*) n from model_runs group by 1"),
                quality_issues=_rows("select issue_type, count(*) n from quality_issues group by 1"))


@app.get("/documents")
def documents():
    return _rows("select id, filename, title, n_pages, sha256 from documents")


@app.get("/variables")
def variables(category: str | None = None, origin: str | None = None):
    sql = "select id, key, label, category, subcategory, unit, unit_kind, entity, polarity, origin, rule from variables where 1=1"
    kw = {}
    if category:
        sql += " and category=:c"
        kw["c"] = category
    if origin:
        sql += " and origin=:o"
        kw["o"] = origin
    return _rows(sql, **kw)


@app.get("/datapoints")
def datapoints(variable: str | None = None, geography: str | None = None, origin: str | None = None,
               limit: int = Query(200, le=5000), offset: int = 0):
    sql = ("select d.id, v.key variable, v.label, d.value, d.value_text, d.unit, g.name geography, g.level, d.period, d.origin, "
           "d.basis, d.quality_status, d.lower, d.upper, doc.filename source_document, d.source_page from data_points d "
           "join variables v on v.id=d.variable_id left join geographies g on g.id=d.geography_id "
           "left join documents doc on doc.id=d.source_document_id where 1=1")
    kw = dict(l=limit, o=offset)
    if variable:
        sql += " and v.key=:v"
        kw["v"] = variable
    if geography:
        sql += " and g.name=:g"
        kw["g"] = geography
    if origin:
        sql += " and d.origin=:or"
        kw["or"] = origin
    return _rows(sql + " order by d.id limit :l offset :o", **kw)


@app.get("/datapoints/{dp_id}")
def datapoint(dp_id: str):
    r = _rows("select d.*, v.key variable_key, v.label variable_name, v.category, g.name geography, doc.filename source_document "
              "from data_points d join variables v on v.id=d.variable_id left join geographies g on g.id=d.geography_id "
              "left join documents doc on doc.id=d.source_document_id where d.id=:i", i=dp_id)
    if not r:
        raise HTTPException(404, "data point not found")
    return r[0]


@app.get("/datapoints/{dp_id}/methodology")
def methodology(dp_id: str, format: str = "json"):
    r = _rows("select doc from methodologies where datapoint_id=:i", i=dp_id)
    if not r:
        o = _rows("select d.id, d.origin, doc.filename, d.source_page, rr.raw_text, rr.context from data_points d "
                  "left join documents doc on doc.id=d.source_document_id left join raw_records rr on rr.id=d.raw_record_id where d.id=:i", i=dp_id)
        if not o:
            raise HTTPException(404, "data point not found")
        return dict(original_observation=o[0], note="original observations have source references instead of a derivation methodology")
    doc = _json(r[0]["doc"])
    if format == "markdown":
        from fastapi.responses import PlainTextResponse

        from oora.research.methodology import render_markdown
        return PlainTextResponse(render_markdown(doc), media_type="text/markdown")
    return doc


@app.get("/datapoints/{dp_id}/lineage")
def lineage(dp_id: str, depth: int = 6):
    par = {}
    for r in _rows("select child_id, parent_id, role from lineage"):
        par.setdefault(r["child_id"], []).append((r["parent_id"], r["role"]))
    info = {r["id"]: r for r in _rows("select d.id, v.label, d.value, d.origin, g.name geography, d.period, doc.filename document, d.source_page page "
                                      "from data_points d join variables v on v.id=d.variable_id left join geographies g on g.id=d.geography_id "
                                      "left join documents doc on doc.id=d.source_document_id")}
    if dp_id not in info:
        raise HTTPException(404, "data point not found")

    def tree(i, role=None, d=0):
        n = dict(info[i], role=role)
        if d < depth:
            n["parents"] = [tree(p, r, d + 1) for p, r in par.get(i, [])]
        return n
    return tree(dp_id)


@app.get("/relationships")
def relationships(evidence: str | None = None, limit: int = 500):
    sql = "select * from relationships" + (" where evidence_level=:e" if evidence else "") + " limit :l"
    return _rows(sql, e=evidence, l=limit)


@app.get("/models")
def models(status: str | None = None):
    rows = _rows("select id, name, family, objective, dependent, status, reason, metrics from model_runs" + (" where status=:s" if status else ""), s=status)
    for r in rows:
        r["metrics"] = _json(r["metrics"])
    return rows


@app.get("/questions")
def questions():
    return _rows("select id, objective_type, text, dependent, status from research_questions")


@app.get("/analyses")
def analyses(type: str | None = None):
    if type is None:
        return _rows("select analysis_type, count(*) n from analysis_results group by 1")
    rows = _rows("select id, name, payload from analysis_results where analysis_type=:t", t=type)
    for r in rows:
        r["payload"] = _json(r["payload"])
    return rows


@app.get("/validation")
def validation():
    r = _rows("select payload from analysis_results where analysis_type='validation' order by id desc limit 1")
    return _json(r[0]["payload"]) if r else {}


@app.get("/quality-issues")
def quality_issues():
    return _rows("select * from quality_issues")


def _upload_job(job, paths):
    from oora.pipeline import upload
    logs = []
    try:
        res = upload(paths, log=logs.append)
        JOBS[job].update(status="completed", result=res, log=logs)
    except Exception as e:
        JOBS[job].update(status="failed", error=str(e), log=logs)


@app.post("/upload")
async def upload_documents(background: BackgroundTasks, files: list[UploadFile] = File(...)):
    """Upload PDFs, Excel workbooks (.xlsx/.xlsm) or CSV/TSV files; ingestion + automatic indicator
    discovery runs as a background job."""
    from oora.ingest import SUPPORTED_SUFFIXES
    UPLOADS.mkdir(parents=True, exist_ok=True)
    paths = []
    for f in files:
        if Path(f.filename).suffix.lower() not in SUPPORTED_SUFFIXES:
            raise HTTPException(400, f"{f.filename}: unsupported file type (accepted: {', '.join(sorted(SUPPORTED_SUFFIXES))})")
        dest = UPLOADS / Path(f.filename).name
        with dest.open("wb") as out:
            shutil.copyfileobj(f.file, out)
        paths.append(dest)
    job = f"job-{len(JOBS) + 1}"
    JOBS[job] = dict(status="running", files=[p.name for p in paths])
    background.add_task(_upload_job, job, paths)
    return dict(job=job, status="running", poll=f"/jobs/{job}")


def _openapi():
    """Mark multipart file fields as binary so Swagger UI (/docs) shows a file picker for each item."""
    if app.openapi_schema:
        return app.openapi_schema
    from fastapi.openapi.utils import get_openapi
    schema = get_openapi(title=app.title, version=app.version, routes=app.routes)

    def walk(node):
        if isinstance(node, dict):
            if node.get("contentMediaType") == "application/octet-stream":
                node.setdefault("type", "string")
                node["format"] = "binary"
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(schema)
    app.openapi_schema = schema
    return schema


app.openapi = _openapi


@app.get("/jobs/{job}")
def job_status(job: str):
    if job not in JOBS:
        raise HTTPException(404, "unknown job")
    return JOBS[job]
