"""Shared context for research studies: storage of analyses, questions, model runs and model data points."""
from __future__ import annotations

import datetime as dt
import json
import math
import traceback

import numpy as np
import pandas as pd

from config.settings import ENGINE_VERSION
from oora.db import AnalysisResult, ModelRun, Relationship, ResearchQuestion
from oora.stats.data import Repo
from oora.store import DerivedWriter
from oora.units import parse_period


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, (list, tuple, set)):
        return [jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return None if (math.isnan(f) or math.isinf(f)) else f
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return jsonable(o.tolist())
    if isinstance(o, (pd.Timestamp, dt.datetime, dt.date)):
        return o.isoformat()
    if isinstance(o, pd.Series):
        return jsonable(o.to_dict())
    if isinstance(o, pd.DataFrame):
        return jsonable(o.to_dict("records"))
    if o is None or isinstance(o, (str, int, bool)):
        return o
    return str(o)


class Ctx:
    def __init__(self, s, run_id=None, log=print):
        self.s, self.run_id, self.log = s, run_id, log
        self.R = Repo(s)
        self.W = DerivedWriter(s, run_id)
        self.counts = {}
        self.failures = []

    def refresh(self):
        self.s.flush()
        self.R.reload()

    def save(self, analysis_type, name, payload):
        self.s.add(AnalysisResult(analysis_type=analysis_type, name=name, payload=jsonable(payload), run_id=self.run_id))
        self.counts[analysis_type] = self.counts.get(analysis_type, 0) + 1
        return payload

    def question(self, text, objective_type, dependent=None, independents=None, hypothesis=None, result=None, source="engine"):
        q = ResearchQuestion(text=text, objective_type=objective_type, dependent=dependent, independents=jsonable(independents),
                             hypothesis=jsonable(hypothesis), status="answered" if result is not None else "open",
                             result=jsonable(result), source=source)
        self.s.add(q)
        self.s.flush()
        return q

    def modelrun(self, name, family, objective, dependent, independents, params=None, metrics=None, diagnostics=None,
                 status="candidate", reason=None, question_id=None):
        self.s.add(ModelRun(question_id=question_id, name=name, family=family, objective=objective, dependent=dependent,
                            independents=jsonable(independents), params=jsonable(params), metrics=jsonable(metrics),
                            diagnostics=jsonable(diagnostics), status=status, reason=reason, version=ENGINE_VERSION,
                            run_id=self.run_id))

    def relationship(self, a, b, kind, method, estimate, p, n, evidence, detail=None):
        self.s.add(Relationship(var_a=a, var_b=b, kind=kind, method=method, estimate=_f(estimate), p_value=_f(p), n=n,
                                evidence_level=evidence, source="stat", detail=jsonable(detail)))

    def mvar(self, key, label, *, category, unit, unit_kind="model_estimate", input_keys=(), polarity=0, description=None):
        return self.W.variable(key, label, category=category, unit=unit, unit_kind=unit_kind, rule="model",
                               input_keys=[k for k in input_keys if k in self.W.vars], polarity=polarity,
                               description=description, origin="model")

    def mpoint(self, var, geo, period, value, parents, method, lower=None, upper=None, value_text=None):
        method = dict(method)
        method.setdefault("rule", "model")
        method.setdefault("evidence_level", "model-based estimate")
        pm = parse_period(str(period)) if period is not None else None
        dp = self.W.add(var, geography_id=int(geo), period=str(period) if period is not None else None, value=value,
                        parents=[(p, r) for p, r in parents if p in self.W.dps], method=jsonable(method), origin="model",
                        lower=_f(lower), upper=_f(upper), period_meta=pm, value_text=value_text)
        return dp

    def safely(self, name, fn, *a, **k):
        try:
            return fn(*a, **k)
        except Exception as e:
            self.failures.append(dict(study=name, error=f"{type(e).__name__}: {e}", trace=traceback.format_exc()[-1500:]))
            self.log(f"    !! {name} failed: {type(e).__name__}: {e}")
            self.save("study_failure", name, self.failures[-1])
            return None

    def district_geo(self):
        return next(g for g in self.R.geos.values() if g.level == "district")

    def block_cs(self):
        vals, ids = self.R.cross_section(level="block")
        return vals, ids

    def keys_by_rule(self, rule):
        return [v.key for v in self.R.vars.values() if v.rule == rule]


def _f(x):
    if x is None:
        return None
    try:
        f = float(x)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return None
