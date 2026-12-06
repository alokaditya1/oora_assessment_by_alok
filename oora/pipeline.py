"""Task 10: automated data-generation workflow (the 15 steps of the assignment, in executable order).

    run(pdfs)      full pipeline: ingest -> features -> research studies -> validation -> documentation/exports
    upload(pdfs)   incremental: ingest new documents and let the feature engine discover the new derived
                   indicators they enable (no indicator is programmed by name), then validate and report the diff.
"""
from __future__ import annotations

import datetime as dt
import time
from pathlib import Path

from sqlalchemy import select, text

from config.settings import ENGINE_VERSION, LLM_MODEL, OUTPUTS
from oora import db
from oora.db import PipelineRun, Variable

STEP_NAMES = {
    1: "Upload documents (PDF, Excel, CSV)", 2: "Extract and process information", 3: "Classify information with open-source LLM",
    4: "Store original observations", 5: "Profile available datasets", 6: "Identify relationships between variables",
    7: "Discover potential derived indicators", 8: "Formulate research questions", 9: "Identify required input variables",
    10: "Select statistical methodologies", 11: "Execute statistical calculations and models", 12: "Validate generated outputs",
    13: "Generate research methodology documentation", 14: "Store derived data points", 15: "Make new derived data available",
}


class Runner:
    def __init__(self, log=print):
        self.log = log
        db.init_db()
        self.s = db.session()
        self.run = PipelineRun(config=dict(engine_version=ENGINE_VERSION, llm_model=LLM_MODEL), steps=[])
        self.s.add(self.run)
        self.s.commit()

    def step(self, nums, fn, *a, **k):
        nums = nums if isinstance(nums, (list, tuple)) else [nums]
        title = " / ".join(f"[{n}] {STEP_NAMES[n]}" for n in nums)
        self.log(f"\n== {title}")
        t0 = time.time()
        out = fn(*a, **k)
        self.run.steps = list(self.run.steps or []) + [dict(steps=nums, title=title, seconds=round(time.time() - t0, 1),
                                                            result=_brief(out))]
        self.s.commit()
        return out

    def finish(self, status="completed"):
        self.run.status, self.run.finished = status, dt.datetime.utcnow()
        self.s.commit()


def _brief(o):
    if isinstance(o, dict):
        return {k: v for k, v in o.items() if isinstance(v, (int, float, str, bool)) or v is None}
    return None


def _ingest(R: Runner, pdfs):
    from oora.ingest import ingest_pdfs
    st = ingest_pdfs(pdfs, run_id=R.run.id, log=R.log)
    R.s.expire_all()
    return dict(st)


def _features(R: Runner):
    from oora.features.engine import FeatureEngine
    st = FeatureEngine(R.s, R.run.id, R.log).run()
    R.s.commit()
    return dict(st)


def _studies(R: Runner, names):
    from oora.research import studies_advanced as A
    from oora.research import studies_core as C
    from oora.research.context import Ctx
    c = Ctx(R.s, R.run.id, R.log)
    out = {}
    fc = None
    for n in names:
        fn = getattr(C, n, None) or getattr(A, n)
        R.log(f"  -> {n}")
        if n == "demand_forecast_study":
            res = c.safely(n, fn, c, fc or {})
        else:
            res = c.safely(n, fn, c)
        if n == "timeseries_study":
            fc = res
        c.refresh()
        R.s.commit()
    out.update(c.counts)
    out["model_points"] = c.W.stats.get("model_points", 0)
    out["failures"] = len(c.failures)
    return out


def _validate(R: Runner):
    from oora.validation.engine import run_validation
    r = run_validation(R.s, R.log)
    R.s.commit()
    return dict(r["summary"])


def _document(R: Runner):
    from oora.reports.export import export_all
    return export_all(R.s, R.log)


def run(pdfs: list[str | Path], reset=False, log=print, skip_reports=False) -> int:
    if reset:
        db.init_db(reset=True)
    R = Runner(log)
    try:
        R.step([1, 2, 3, 4], _ingest, R, pdfs)
        R.step(7, _features, R)
        R.step(5, _studies, R, ["descriptive_study"])
        R.step(6, _studies, R, ["correlation_study"])
        R.step([8, 9, 10, 11], _studies, R, ["hypothesis_study", "regression_study", "timeseries_study", "demand_forecast_study",
                                             "advanced_study", "spatial_study", "cross_functional_study"])
        R.step(12, _validate, R)
        if not skip_reports:
            R.step([13, 14, 15], _document, R)
        R.finish()
    except Exception:
        R.finish("failed")
        raise
    return R.run.id


def upload(pdfs: list[str | Path], log=print) -> dict:
    """Incremental ingestion: report which derived indicators the new data made possible."""
    s0 = db.session()
    before_vars = {v.key for v in s0.execute(select(Variable)).scalars()}
    before_pts = s0.execute(text("select count(*) from data_points")).scalar()
    s0.close()
    R = Runner(log)
    R.step([1, 2, 3, 4], _ingest, R, pdfs)
    R.step(7, _features, R)
    R.step(12, _validate, R)
    R.finish()
    s = db.session()
    new = [v for v in s.execute(select(Variable)).scalars() if v.key not in before_vars]
    after_pts = s.execute(text("select count(*) from data_points")).scalar()
    orig = [v for v in new if v.origin == "original"]
    der = [v for v in new if v.origin != "original"]
    by_rule = {}
    for v in der:
        by_rule.setdefault(v.rule, []).append(v.label)
    res = dict(new_original_variables=[f"{v.label} [{v.category}, {v.unit}]" for v in orig],
               new_derived_variables=len(der), new_derived_by_rule=by_rule, new_data_points=after_pts - before_pts)
    from oora.db import AnalysisResult
    s.add(AnalysisResult(analysis_type="incremental_upload", name=", ".join(Path(p).name for p in pdfs), payload=res, run_id=R.run.id))
    s.commit()
    log(f"\nNew original variables ({len(orig)}):")
    for x in res["new_original_variables"]:
        log(f"   + {x}")
    log(f"Derived indicators discovered automatically: {len(der)}")
    for rule, labs in sorted(by_rule.items()):
        log(f"   [{rule}] {len(labs)}: " + "; ".join(labs[:4]) + (" ..." if len(labs) > 4 else ""))
    log(f"New data points: {res['new_data_points']:,}")
    return res
