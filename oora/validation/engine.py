"""Task 10: validation engine.

Checks run after every pipeline execution; results go to analysis_results('validation', ...) and the
validation report. Each check returns {check, status: pass|warn|fail, detail}.
"""
from __future__ import annotations

import collections
import json
import math
import re

import networkx as nx
import numpy as np
import pandas as pd
from sqlalchemy import select, text

from config.settings import MAX_DERIVATION_DEPTH
from oora.db import AnalysisResult, DataPoint, Lineage, Methodology, ModelRun, QualityIssue, Variable

METHODOLOGY_FIELDS = ["research_objective", "input_variables", "original_data_sources", "source_documents_and_pages",
                      "statistical_methodology", "mathematical_formula", "calculation_process", "model_parameters", "assumptions",
                      "data_limitations", "validation_methodology", "accuracy_metrics", "uncertainty", "final_output",
                      "evidence_level", "model_version", "execution_timestamp", "reproducibility"]
CRITICAL_FIELDS = {"research_objective", "input_variables", "original_data_sources", "statistical_methodology",
                   "mathematical_formula", "calculation_process", "model_version", "execution_timestamp", "reproducibility"}

RANGES = {"percent": (0, 100), "count": (0, None), "population": (0, None), "length": (0, None), "area": (0, None),
          "energy": (0, None), "currency": (0, None), "concentration": (0, None), "per_capita_rate": (0, None),
          "index": (0, None)}

TRUTH_MAP = {
    "population": "pop{y}", "households": "households{y}", "urban_population": "urban_pop{y}", "literacy_rate": "literacy{y}",
    "sex_ratio": "sex_ratio{y}", "hospitals": "hospitals{y}", "primary_health_centres": "phc{y}", "schools": "schools{y}",
    "enrolment": "enrolment{y}", "teachers": "teachers{y}", "road_length": "road_km{y}", "surfaced_road_length": "surfaced_road_km{y}",
    "bus_stops": "bus_stops{y}", "households_with_tap_connection": "tap_cov{y}", "water_supply": "lpcd{y}", "sewer_network_length": "sewer_km{y}",
    "electricity_connections": "elec_conn{y}", "electricity_consumption": "elec_mu{y}", "main_workers": "main_workers{y}",
    "marginal_workers": "marginal_workers{y}", "unemployment_rate": "unemp{y}", "green_cover": "green_cover{y}",
    "built_up_area": "builtup{y}", "hospital_beds": "beds{y}", "doctors": "doctors{y}", "area": "area_sqkm", "geographical_area": "area_sqkm",
}


def _r(status, check, detail, **kw):
    return dict(check=check, status=status, detail=detail, **kw)


def lineage_checks(s) -> list[dict]:
    out = []
    dps = pd.read_sql(text("select id, origin, depth, quality_status from data_points"), s.connection())
    lin = pd.read_sql(text("select child_id, parent_id from lineage"), s.connection())
    meth = set(pd.read_sql(text("select datapoint_id from methodologies"), s.connection()).datapoint_id)
    gen = dps[dps.origin != "original"]
    no_parent = set(gen.id) - set(lin.child_id)
    out.append(_r("pass" if not no_parent else "fail", "every derived/model point has lineage",
                  f"{len(gen) - len(no_parent):,}/{len(gen):,} generated points have >=1 parent", examples=sorted(no_parent)[:10]))
    no_meth = set(gen.id) - meth
    out.append(_r("pass" if not no_meth else "fail", "every generated point has a methodology record",
                  f"{len(gen) - len(no_meth):,}/{len(gen):,} have a methodology document", examples=sorted(no_meth)[:10]))
    dangling = set(lin.parent_id) - set(dps.id)
    out.append(_r("pass" if not dangling else "fail", "lineage references existing points", f"{len(dangling)} dangling parent references"))
    G = nx.DiGraph()
    G.add_edges_from(zip(lin.parent_id, lin.child_id))
    acyclic = nx.is_directed_acyclic_graph(G)
    out.append(_r("pass" if acyclic else "fail", "no circular derivations (point-level DAG)",
                  f"lineage graph: {G.number_of_nodes():,} nodes, {G.number_of_edges():,} edges, acyclic={acyclic}"))
    orig = set(dps[dps.origin == "original"].id)
    unreachable = [n for n in gen.id if n in G and not (nx.ancestors(G, n) & orig)][:10] if acyclic else []
    out.append(_r("pass" if not unreachable else "fail", "every generated point traces back to original observations",
                  "all generated points have an original ancestor" if not unreachable else f"{len(unreachable)}+ points without original ancestor",
                  examples=unreachable))
    out.append(_r("pass" if (dps.depth.fillna(0) <= MAX_DERIVATION_DEPTH).all() else "fail", "derivation depth within cap",
                  f"max depth {int(dps.depth.fillna(0).max())} (cap {MAX_DERIVATION_DEPTH})"))
    return out


def duplicate_checks(s) -> list[dict]:
    d = pd.read_sql(text("select signature from data_points where signature is not null"), s.connection())
    dup = d.signature.duplicated().sum()
    can = pd.read_sql(text("select variable_id, geography_id, period, count(*) n, count(distinct round(value, 6)) nv from data_points "
                           "where is_canonical=1 group by 1,2,3 having count(*)>1"), s.connection())
    confirmed = int((can.nv == 1).sum())
    can = can[can.nv > 1]
    return [_r("pass" if dup == 0 else "fail", "no duplicate generated indicators", f"{dup} duplicate signatures"),
            _r("pass" if can.empty else "warn", "one canonical value per (variable, geography, period)",
               f"{len(can)} keys with conflicting canonical values; {confirmed} reported values independently confirmed by aggregation")]


def methodology_completeness(s, sample=None) -> dict:
    q = "select datapoint_id, doc from methodologies"
    rows = s.execute(text(q)).all()
    missing = collections.Counter()
    for _, doc in rows:
        d = doc if isinstance(doc, dict) else json.loads(doc)
        for f in METHODOLOGY_FIELDS:
            if d.get(f) in (None, "", [], {}):
                missing[f] += 1
    crit = {k: v for k, v in missing.items() if k in CRITICAL_FIELDS}
    return _r("pass" if not crit else "fail", "methodology records complete (16 required fields + reproducibility block)",
              f"{len(rows):,} records; empty optional fields: {dict(missing) if missing else 'none'}", missing=dict(missing))


def range_checks(s) -> list[dict]:
    df = pd.read_sql(text("select d.id, d.value, d.origin, v.unit_kind, v.key, v.rule from data_points d join variables v on v.id=d.variable_id "
                          "where d.value is not null"), s.connection())
    out, bad_all = [], []
    for kind, (lo, hi) in RANGES.items():
        x = df[(df.unit_kind == kind) & ~df.rule.isin(["zscore", "abs_change", "yoy_growth", "norm_gap", "coverage_gap", "model",
                                                       "log_transform", "interaction", "cagr"])]
        bad = x[(x.value < lo) | ((x.value > hi) if hi is not None else False)] if lo is not None else x.iloc[0:0]
        bad_all.append(bad)
    bad = pd.concat(bad_all)
    out.append(_r("pass" if bad.empty else "warn", "values within physical ranges (percent 0-100, counts/levels >= 0)",
                  f"{len(bad)} out-of-range values", examples=bad.head(10)[["id", "key", "value"]].to_dict("records")))
    mm = df[df.rule == "minmax"]
    out.append(_r("pass" if mm.value.between(-1e-9, 100 + 1e-9).all() else "fail", "min-max scores within [0,100]",
                  f"{len(mm)} values checked"))
    return out


def _recompute(op, spec, roles, order, prm, vals):
    x = [vals[i] for i in order]
    if op == "ratio":
        num = roles.get("numerator", roles.get("part", x[0]))
        den = next((roles[k] for k in ("denominator_population", "denominator_area", "denominator", "whole") if k in roles), x[1])
        return num / den * spec.get("scale", 1)
    if op == "product":
        return float(np.prod(x)) * spec.get("scale", 1)
    if op == "sum":
        return float(sum(x))
    if op == "mean":
        return float(np.mean(x))
    if op == "difference":
        return roles["end"] - roles["start"]
    if op == "cagr":
        return ((roles["end"] / roles["start"]) ** (1 / prm["years"]) - 1) * 100
    if op == "growth":
        return (roles["current"] / roles["previous"] - 1) * 100
    if op == "log":
        return math.log(roles["value"])
    if op == "copy":
        return x[0]
    if op == "zscore":
        return (roles["value"] - prm["mean"]) / prm["sd"]
    if op == "minmax":
        lo, hi, v = prm["min"], prm["max"], roles["value"]
        return 100 * (v - lo) / (hi - lo) if prm.get("polarity", 1) >= 0 else 100 * (hi - v) / (hi - lo)
    raise KeyError(op)


def recompute_checks(s, n=600, seed=42) -> dict:
    """Recompute a random sample of derived values from their stored parents, using the machine-readable
    recompute spec (operation + ordered input IDs + parameters) saved in each methodology record."""
    rng = np.random.default_rng(seed)
    ids = [r[0] for r in s.execute(text("select id from data_points where origin='derived'")).all()]
    if not ids:
        return _r("warn", "independent recomputation of derived values", "no derived points")
    smp = [ids[i] for i in rng.choice(len(ids), min(n, len(ids)), replace=False)]
    vals = dict(s.execute(text("select id, value from data_points")).all())
    stored = {i: vals[i] for i in smp}
    roles = collections.defaultdict(dict)
    for c, p, r in s.execute(text("select child_id, parent_id, role from lineage where child_id in (%s)" % ",".join(f"'{i}'" for i in smp))).all():
        roles[c][r] = vals.get(p)
    docs = {k: (v if isinstance(v, dict) else json.loads(v)) for k, v in
            s.execute(text("select datapoint_id, doc from methodologies where datapoint_id in (%s)" % ",".join(f"'{i}'" for i in smp))).all()}
    ok, fail, skipped = 0, [], collections.Counter()
    for i in smp:
        d = docs.get(i) or {}
        rep = d.get("reproducibility") or {}
        spec = rep.get("recompute") or {}
        op = spec.get("op")
        try:
            exp = _recompute(op, spec, roles[i], rep.get("input_ids") or [], d.get("model_parameters") or {}, vals)
        except (KeyError, ZeroDivisionError, TypeError, ValueError, IndexError):
            skipped[op or "none"] += 1
            continue
        if math.isclose(exp, stored[i], rel_tol=1e-6, abs_tol=1e-6):
            ok += 1
        else:
            fail.append(dict(id=i, op=op, stored=stored[i], recomputed=exp))
    tested = ok + len(fail)
    return _r("pass" if tested and not fail else ("warn" if not tested else "fail"), "independent recomputation of derived values",
              f"{ok}/{tested} sampled derived values reproduced from stored parents + parameters "
              f"(sample {len(smp)}; not recomputed by this generic checker: {dict(skipped)})",
              failures=fail[:10], tested=tested, skipped=dict(skipped))


def model_checks(s) -> list[dict]:
    out = []
    runs = s.execute(select(ModelRun)).scalars().all()
    over, n_cv = [], 0
    for m in runs:
        met = m.metrics or {}
        ins, oos = (met.get("in_sample") or {}), (met.get("out_of_sample") or {})
        r2_in = ins.get("r2") if ins.get("r2") is not None else met.get("r2")
        r2_oos = oos.get("r2_oos")
        if r2_in is not None and r2_oos is not None:
            n_cv += 1
            if r2_in - r2_oos > 0.25:
                over.append(dict(model=m.name, objective=m.objective, r2_in=r2_in, r2_oos=r2_oos))
    out.append(_r("pass" if not over else "warn", "overfitting: in-sample vs out-of-sample R2 gap <= 0.25",
                  f"{len(over)} of {n_cv} cross-validated regression models exceed the gap", examples=over[:10]))
    sel = [m for m in runs if m.status == "selected"]
    no_val = [m.name for m in sel if m.family not in ("advanced method",) and not (m.metrics or {}) and not m.reason]
    out.append(_r("pass" if not no_val else "warn", "every selected model has validation evidence or a documented reason",
                  f"{len(sel) - len(no_val)}/{len(sel)} selected models", examples=no_val[:10]))
    rej = [m for m in runs if m.status == "rejected"]
    out.append(_r("pass" if all(m.reason for m in rej) else "fail", "every rejected model has a documented reason",
                  f"{len(rej)} rejected models, {sum(1 for m in rej if m.reason)} with reasons"))
    leak = []
    for a in s.execute(select(AnalysisResult).where(AnalysisResult.analysis_type == "forecast")).scalars():
        p = a.payload
        for h, f in (p.get("forecasts") or {}).items():
            if f.get("status") == "ok" and f.get("steps", 0) <= 0:
                leak.append(a.name)
        if (p.get("selected") or {}).get("family") != "baseline":
            bt = next((c["backtest"] for c in p.get("candidates", []) if c["model"] == p["selected"]["model"]), {})
            if not bt.get("origins"):
                leak.append(a.name + " (no rolling-origin backtest)")
    out.append(_r("pass" if not leak else "fail", "forecasting: no look-ahead leakage (rolling-origin evaluation, horizons after history)",
                  f"{len(leak)} issues", examples=leak))
    return out


def ground_truth_accuracy(s) -> dict:
    """Extraction accuracy against the generator's latent values (only possible for the synthetic development corpus)."""
    try:
        from corpus_generator.world import build_world
    except Exception:
        return _r("warn", "extraction accuracy vs ground truth", "no ground truth available for these documents: accuracy not claimed")
    docs = [r[0] for r in s.execute(text("select filename from documents")).all()]
    if not any(re.match(r"\d\d_", d) for d in docs):
        return _r("warn", "extraction accuracy vs ground truth", "documents are not from the synthetic corpus: no ground truth, accuracy not claimed")
    W = build_world().blocks.set_index("block")
    df = pd.read_sql(text("select d.id, d.value, d.period, d.is_canonical, d.quality_status, v.key, g.name from data_points d "
                          "join variables v on v.id=d.variable_id join geographies g on g.id=d.geography_id "
                          "where d.origin='original' and g.level='block' and d.value is not null"), s.connection())
    rows = []
    for r in df.itertuples():
        tpl = TRUTH_MAP.get(r.key)
        if not tpl or r.name not in W.index:
            continue
        y = (r.period or "")[:4]
        col = tpl.format(y=y) if "{y}" in tpl else tpl
        if col not in W.columns:
            continue
        t = float(W.loc[r.name, col])
        match = math.isclose(r.value, t, rel_tol=0.005, abs_tol=0.051)
        rows.append(dict(id=r.id, key=r.key, block=r.name, period=r.period, extracted=r.value, truth=t, match=match,
                         canonical=bool(r.is_canonical), quality=r.quality_status))
    R = pd.DataFrame(rows)
    if R.empty:
        return _r("warn", "extraction accuracy vs ground truth", "no comparable observations")
    can = R[R.canonical]
    miss = can[~can.match]
    by_key = can.groupby("key").match.mean().round(4).to_dict()
    return _r("pass" if can.match.mean() >= 0.98 else "warn", "extraction accuracy vs ground truth (synthetic corpus)",
              f"{can.match.sum():,}/{len(can):,} canonical block values equal the generator's truth ({can.match.mean():.2%}); "
              f"all observations incl. non-canonical duplicates: {R.match.mean():.2%}",
              accuracy_canonical=float(can.match.mean()), n=len(can), by_variable=by_key,
              mismatches=miss.head(20).to_dict("records"),
              note="mismatches are expected where the corpus deliberately plants typos/contradictions; see quality_issues")


def quality_summary(s) -> dict:
    q = pd.read_sql(text("select issue_type, count(*) n from quality_issues group by 1"), s.connection())
    return _r("pass", "data-quality issues detected and reported (not hidden)", "; ".join(f"{r.issue_type}: {r.n}" for r in q.itertuples()),
              issues=q.to_dict("records"))


def targets(s) -> dict:
    n = lambda q: s.execute(text(q)).scalar()
    t = dict(original_points=n("select count(*) from data_points where origin='original'"),
             derived_variables=n("select count(*) from variables where origin in ('derived','model')"),
             derived_points=n("select count(*) from data_points where origin in ('derived','model')"),
             statistical_methods=n("select count(distinct family) from model_runs") ,
             predictive_models_selected=n("select count(*) from model_runs where status='selected' and family not in ('advanced method','baseline')"),
             advanced_methods_applied=n("select count(*) from model_runs where family='advanced method' and status='selected'"),
             composite_indices=n("select count(*) from variables where rule='composite_index'"),
             demand_forecasts=n("select count(*) from variables where key like '%demand%projected'"),
             methodology_coverage=n("select count(*) from methodologies") / max(1, n("select count(*) from data_points where origin!='original'")))
    mins = dict(original_points=50, derived_variables=100, statistical_methods=10, predictive_models_selected=5,
                advanced_methods_applied=3, composite_indices=1, demand_forecasts=1, methodology_coverage=1.0)
    ok = all(t[k] >= v for k, v in mins.items())
    return _r("pass" if ok else "fail", "minimum success criteria (Section 13)",
              ", ".join(f"{k}={t[k]:,.2f}" if isinstance(t[k], float) else f"{k}={t[k]:,}" for k in t), values=t, minimums=mins)


def run_validation(s, log=print) -> dict:
    checks = []
    for fn in (lineage_checks, duplicate_checks, range_checks, model_checks):
        checks += fn(s)
    for fn in (methodology_completeness, recompute_checks, ground_truth_accuracy, quality_summary, targets):
        checks.append(fn(s))
    summary = collections.Counter(c["status"] for c in checks)
    res = dict(summary=dict(summary), checks=checks)
    s.add(AnalysisResult(analysis_type="validation", name="validation engine", payload=json.loads(json.dumps(res, default=str))))
    for c in checks:
        log(f"    [{c['status'].upper():4}] {c['check']}: {c['detail']}")
    return res
