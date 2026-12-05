"""Steps 13-15: research methodology documentation, dataset exports and reports.

outputs/datasets/   original_dataset.csv, derived_dataset.csv, variables.csv, lineage.csv, quality_issues.csv,
                    model_runs.csv, research_questions.csv, relationships.csv, methodology.jsonl.gz
outputs/methodology/  one Markdown methodology record for every model point + composite + a sample of derived points
outputs/reports/    extraction, feature engineering, statistical analysis, model selection, validation, methodology
outputs/figures/    charts used by the reports and the presentation
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import text

from config.settings import ENGINE_VERSION, LLM_MODEL, OUTPUTS
from oora.research.methodology import render_markdown

DS, MD, RP, FG = (OUTPUTS / "datasets", OUTPUTS / "methodology", OUTPUTS / "reports", OUTPUTS / "figures")


def _q(s, sql):
    return pd.read_sql(text(sql), s.connection())


def _payloads(s, kind):
    rows = s.execute(text("select name, payload from analysis_results where analysis_type=:k order by id"), dict(k=kind)).all()
    return [(n, p if isinstance(p, dict) or isinstance(p, list) else json.loads(p)) for n, p in rows]


def _f(x, nd=3):
    if x is None:
        return "–"
    if isinstance(x, (int, np.integer)):
        return f"{x:,}"
    try:
        x = float(x)
    except (TypeError, ValueError):
        return str(x)
    if abs(x) >= 1e4:
        return f"{x:,.0f}"
    return f"{x:.{nd}g}" if abs(x) < 1 else f"{x:,.{nd}f}".rstrip("0").rstrip(".")


def _p(x):
    if x is None:
        return "–"
    return "<0.001" if x < 0.001 else f"{x:.3f}"


DP_SQL = """select d.id as datapoint_id, v.key as variable_key, v.label as variable_name, v.category, v.subcategory,
 d.value, d.value_text, d.unit, g.name as geography, g.level as geography_level, g.lat as latitude, g.lon as longitude,
 d.period, d.period_type, d.period_start, d.period_end, doc.filename as source_document, d.source_page,
 d.extraction_ts as extraction_timestamp, d.extraction_confidence as confidence_score, d.quality_status, d.quality_notes,
 d.origin, d.basis as data_classification, d.is_canonical, d.depth as derivation_depth, d.lower as interval_lower,
 d.upper as interval_upper, v.rule as derivation_rule
 from data_points d join variables v on v.id=d.variable_id left join geographies g on g.id=d.geography_id
 left join documents doc on doc.id=d.source_document_id"""


def export_datasets(s, log=print) -> dict:
    DS.mkdir(parents=True, exist_ok=True)
    out = {}
    D = _q(s, DP_SQL)
    D[D.origin == "original"].to_csv(DS / "original_dataset.csv", index=False)
    D[D.origin != "original"].to_csv(DS / "derived_dataset.csv", index=False)
    out["original_rows"], out["derived_rows"] = int((D.origin == "original").sum()), int((D.origin != "original").sum())
    _q(s, "select * from variables").to_csv(DS / "variables.csv", index=False)
    _q(s, "select * from lineage").to_csv(DS / "lineage.csv", index=False)
    _q(s, "select * from quality_issues").to_csv(DS / "quality_issues.csv", index=False)
    _q(s, "select * from model_runs").to_csv(DS / "model_runs.csv", index=False)
    _q(s, "select * from research_questions").to_csv(DS / "research_questions.csv", index=False)
    _q(s, "select * from relationships").to_csv(DS / "relationships.csv", index=False)
    with gzip.open(DS / "methodology.jsonl.gz", "wt") as f:
        for dpid, doc in s.execute(text("select datapoint_id, doc from methodologies")).all():
            f.write(json.dumps(doc if isinstance(doc, dict) else json.loads(doc)) + "\n")
    log(f"    datasets: {out['original_rows']:,} original, {out['derived_rows']:,} derived rows -> {DS}")
    return out


def export_methodology(s, log=print, sample_per_rule=3) -> int:
    MD.mkdir(parents=True, exist_ok=True)
    for f in MD.glob("*.md"):
        f.unlink()
    ids = [r[0] for r in s.execute(text(
        "select d.id from data_points d join variables v on v.id=d.variable_id where d.origin='model' or v.rule='composite_index'")).all()]
    ids += [r[0] for r in s.execute(text(
        "select id from (select d.id, v.rule, row_number() over (partition by v.rule order by d.id) rn from data_points d "
        "join variables v on v.id=d.variable_id where d.origin='derived') where rn <= :k"), dict(k=sample_per_rule)).all()]
    ids = list(dict.fromkeys(ids))
    docs = dict(s.execute(text("select datapoint_id, doc from methodologies where datapoint_id in (%s)" % ",".join(f"'{i}'" for i in ids))).all())
    index = ["# Methodology records", "", f"{len(ids):,} records rendered here (every model-generated point, every composite index value, "
             f"and {sample_per_rule} examples of each derivation rule). Every other data point: `python -m oora explain <id>` "
             "or `GET /datapoints/<id>/methodology`; all records: `datasets/methodology.jsonl.gz`.", "",
             "| Data point | Variable | Geography | Period | Value |", "|---|---|---|---|---|"]
    for i in ids:
        d = docs.get(i)
        if d is None:
            continue
        d = d if isinstance(d, dict) else json.loads(d)
        (MD / f"{i}.md").write_text(render_markdown(d))
        fo = d.get("final_output") or {}
        index.append(f"| [{i}]({i}.md) | {d.get('data_point_name')} | {fo.get('geography', '')} | {fo.get('period', '')} | {_f(fo.get('value'))} |")
    (MD / "README.md").write_text("\n".join(index))
    log(f"    methodology: {len(ids):,} Markdown records -> {MD}")
    return len(ids)


def figures(s, log=print):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    FG.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 130, "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
    made = []
    for name, p in _payloads(s, "forecast"):
        hist = p.get("history") or {}
        if not hist or not any(f.get("status") == "ok" for f in p["forecasts"].values()):
            continue
        fig, ax = plt.subplots(figsize=(6.4, 3.2))
        t = pd.to_datetime(hist["t"])
        ax.plot(t, hist["y"], color="#1f3b57", lw=1.6, label="observed")
        path = p.get("path") or {}
        if path:
            tt = pd.to_datetime(path["t"])
            ax.plot(tt, path["mean"], color="#d1495b", lw=1.6, label=f"forecast: {p['selected']['model']}")
            ax.fill_between(tt, path["lo95"], path["hi95"], color="#d1495b", alpha=0.15, label="95% prediction interval")
            ax.fill_between(tt, path["lo80"], path["hi80"], color="#d1495b", alpha=0.25, label="80% prediction interval")
        ax.set_title(f"{p.get('label', name)}: forecast", loc="left", fontsize=10)
        ax.legend(frameon=False, fontsize=7, loc="upper left")
        fn = FG / f"forecast_{name.replace(' ', '_').replace('(', '').replace(')', '')}.png"
        fig.tight_layout()
        fig.savefig(fn)
        plt.close(fig)
        made.append(fn.name)
    B = _q(s, "select g.id, g.name, g.lat, g.lon, d.value, v.key from data_points d join variables v on v.id=d.variable_id "
              "join geographies g on g.id=d.geography_id where g.level='block' and v.key in "
              "('infrastructure_adequacy_index','underserved_healthcare_area','population')")
    if not B.empty:
        P = B.pivot_table(index=["id", "name", "lat", "lon"], columns="key", values="value", aggfunc="last").reset_index()
        if "infrastructure_adequacy_index" in P:
            fig, ax = plt.subplots(figsize=(6, 5))
            sc = ax.scatter(P.lon, P.lat, c=P.infrastructure_adequacy_index, cmap="RdYlGn", s=np.sqrt(P.get("population", 1e4)) / 4,
                            edgecolor="k", lw=0.4)
            if "underserved_healthcare_area" in P:
                u = P[P.underserved_healthcare_area == 1]
                ax.scatter(u.lon, u.lat, s=np.sqrt(u.get("population", 1e4)) / 4 + 60, facecolor="none", edgecolor="#000", lw=1.4,
                           label="underserved for hospital beds (2SFCA)")
                ax.legend(frameon=False, fontsize=7, loc="lower left")
            for r in P.itertuples():
                ax.annotate(r.name, (r.lon, r.lat), fontsize=5, xytext=(3, 3), textcoords="offset points")
            plt.colorbar(sc, ax=ax, shrink=0.7, label="Infrastructure Adequacy Index (0-100)")
            ax.set_title("Infrastructure adequacy by block (size = population)", loc="left", fontsize=10)
            ax.set_xlabel("longitude")
            ax.set_ylabel("latitude")
            fig.tight_layout()
            fig.savefig(FG / "map_adequacy_underserved.png")
            plt.close(fig)
            made.append("map_adequacy_underserved.png")
    for name, p in _payloads(s, "difference_in_differences"):
        ev = p["event_study"]
        yrs = sorted(int(y) for y in ev)
        est = [ev[str(y)]["estimate"] for y in yrs]
        lo = [ev[str(y)]["ci95"][0] for y in yrs]
        hi = [ev[str(y)]["ci95"][1] for y in yrs]
        fig, ax = plt.subplots(figsize=(6, 3))
        ax.axhline(0, color="#999", lw=0.8)
        ax.axvline(p["policy_start"] - 0.5, color="#999", ls="--", lw=0.8)
        ax.errorbar(yrs, est, yerr=[np.subtract(est, lo), np.subtract(hi, est)], fmt="o", color="#1f3b57", capsize=3)
        ax.set_title(f"Event study: {p['treatment_label']} -> {p['outcome_label']} (ref. year {p['policy_start'] - 1})", loc="left", fontsize=9)
        fig.tight_layout()
        fig.savefig(FG / "did_event_study.png")
        plt.close(fig)
        made.append("did_event_study.png")
    M = _q(s, "select status, family from model_runs where family != 'advanced method'")
    if not M.empty:
        fig, ax = plt.subplots(figsize=(6, 3))
        M.groupby("status").size().reindex(["selected", "candidate", "rejected"]).fillna(0).plot.barh(ax=ax, color=["#2e7d32", "#90a4ae", "#c62828"])
        ax.set_title("Automated model selection: outcomes across all objectives", loc="left", fontsize=10)
        fig.tight_layout()
        fig.savefig(FG / "model_selection_outcomes.png")
        plt.close(fig)
        made.append("model_selection_outcomes.png")
    F = _q(s, "select coalesce(v.rule, json_extract(m.doc, '$.reproducibility.rule')) rule, count(*) n from data_points d "
              "join variables v on v.id=d.variable_id join methodologies m on m.datapoint_id=d.id where d.origin!='original' group by 1 order by 2")
    if not F.empty:
        fig, ax = plt.subplots(figsize=(6, 4.5))
        ax.barh(F.rule.fillna("other"), F.n, color="#1f3b57")
        ax.set_title("Generated data points by derivation rule", loc="left", fontsize=10)
        fig.tight_layout()
        fig.savefig(FG / "features_by_rule.png")
        plt.close(fig)
        made.append("features_by_rule.png")
    log(f"    figures: {len(made)} -> {FG}")
    return made


def _hdr(title):
    return [f"# {title}", "", f"_Engine {ENGINE_VERSION} · LLM {LLM_MODEL} (local, Ollama) · generated from `outputs/oora.db`_", ""]


def report_extraction(s):
    L = _hdr("1. PDF extraction & data understanding report")
    docs = _q(s, "select d.filename, d.n_pages, count(distinct p.id) pages, sum(p.n_tables) tables, "
                 "sum(case when p.method like '%ocr%' then 1 else 0 end) ocr_pages from documents d join pages p on p.document_id=d.id group by d.id")
    pts = _q(s, "select doc.filename, count(*) n, sum(d.value is null) missing, avg(d.extraction_confidence) conf from data_points d "
                "join documents doc on doc.id=d.source_document_id where d.origin='original' group by 1")
    D = docs.merge(pts, on="filename", how="left")
    L += ["## Documents", "", "| Document | Pages | Tables | OCR pages | Observations | Missing | Mean confidence |", "|---|---|---|---|---|---|---|"]
    for r in D.itertuples():
        L.append(f"| {r.filename} | {r.pages} | {int(r.tables or 0)} | {int(r.ocr_pages or 0)} | {int(r.n or 0):,} | {int(r.missing or 0)} | {_f(r.conf)} |")
    L += ["", f"**Total:** {int(D.n.sum()):,} original observations from {len(D)} documents.", ""]
    B = _q(s, "select basis, quality_status, count(*) n from data_points where origin='original' group by 1,2")
    L += ["## Observation status", "", "| Classification | Quality status | n |", "|---|---|---|"] + \
         [f"| {r.basis} | {r.quality_status} | {r.n:,} |" for r in B.itertuples()] + [""]
    Q = _q(s, "select issue_type, detail from quality_issues where issue_type!='duplicate'")
    nd = s.execute(text("select count(*) from quality_issues where issue_type='duplicate'")).scalar()
    L += ["## Data-quality issues (never silently resolved)", "", f"- Duplicate reports of the same value across documents: **{nd}** (kept, linked, one canonical)."]
    L += [f"- **{r.issue_type}**: {r.detail}" for r in Q.itertuples()] + [""]
    V = _q(s, "select key, label, category, unit, unit_kind, classified_by, classification from variables where origin='original'")
    L += ["## Variable classification (LLM + rules)", "",
          "Each new variable is classified by the local LLM (structured JSON, temperature 0) and by a keyword rule base. "
          "The rule category is authoritative when it is specific; agreement is recorded. Units stated in the document always "
          "override the LLM. Numbers are never produced by the LLM.", "",
          "| Variable | Category | Unit | Unit kind | LLM category | Agree |", "|---|---|---|---|---|---|"]
    agree = 0
    for r in V.itertuples():
        c = r.classification if isinstance(r.classification, dict) else (json.loads(r.classification) if r.classification else {})
        a = c.get("llm_rule_agree")
        agree += bool(a)
        L.append(f"| {r.label} | {r.category} | {r.unit} | {r.unit_kind} | {c.get('llm_category', '–')} | {'yes' if a else ('no' if a is False else '–')} |")
    L += ["", f"LLM/rule agreement: {agree}/{len(V)}.", ""]
    for n, p in _payloads(s, "unmatched_narrative_facts"):
        L += ["## Narrative facts not matched to a known variable (reported, not stored as data)", ""]
        L += [f"- {x.get('sentence', x)}" if isinstance(x, dict) else f"- {x}" for x in (p if isinstance(p, list) else [p])][:20]
    return "\n".join(L)


def report_features(s):
    L = _hdr("2. Automated feature engineering report")
    F = _q(s, "select coalesce(v.rule, json_extract(m.doc, '$.reproducibility.rule')) rule, count(distinct v.id) vars, count(*) pts "
              "from data_points d join variables v on v.id=d.variable_id join methodologies m on m.datapoint_id=d.id "
              "where d.origin!='original' group by 1 order by 3 desc")
    L += ["Derived indicators are discovered from metadata (unit kind, entity, category, geography level, period structure, "
          "subset relationships, configurable norms) - no indicator is programmed by name. Every value is written through a "
          "single writer that enforces lineage, a variable-level DAG (no circular derivations), unique signatures (no duplicates), "
          "valid inputs (no unsupported estimates) and a depth cap.", "",
          "| Rule | Variables | Data points |", "|---|---|---|"] + [f"| {r.rule} | {r.vars} | {r.pts:,} |" for r in F.itertuples()]
    nv = s.execute(text("select count(*) from variables where origin in ('derived','model')")).scalar()
    L += ["", f"**Total:** {nv} new derived/model variables and {int(F.pts.sum()):,} generated data points. Aggregation rules "
          "(aggregate_sum / aggregate_weighted_mean) write higher-level values of existing variables, so their variables are not new.", "",
          "![](../figures/features_by_rule.png)", ""]
    for n, p in _payloads(s, "composite_sensitivity"):
        L += ["## Composite index sensitivity", "", "```json", json.dumps(p, indent=1, default=str)[:3000], "```", ""]
    for n, p in _payloads(s, "incremental_upload"):
        L += [f"## Incremental upload: {n}", "", f"New original variables: {', '.join(p['new_original_variables'])}", "",
              f"Derived indicators discovered automatically: **{p['new_derived_variables']}**", ""]
        L += [f"- `{r}`: " + "; ".join(v[:6]) for r, v in p["new_derived_by_rule"].items()] + [""]
    return "\n".join(L)


def report_statistics(s):
    L = _hdr("3. Statistical analysis report")
    prof = _payloads(s, "descriptive_profile")
    L += ["## 3.1 Descriptive statistics", "", f"{len(prof)} statistical profiles generated automatically (central tendency, dispersion, "
          "shape, best-fitting distribution by AIC, outliers by IQR / z-score / MAD). Standardised transforms (z-scores, 0-100 scores, logs, lags) are not profiled.", "",
          "| Variable | n | Mean | Median | SD | CV | Skew | Best distribution | Outliers (IQR) |", "|---|---|---|---|---|---|---|---|---|"]
    for n, p in prof:
        L.append(f"| {p.get('label', n)} | {p.get('n')} | {_f(p.get('mean'))} | {_f(p.get('median'))} | {_f(p.get('std'))} | {_f(p.get('cv'))} | "
                 f"{_f(p.get('skewness'))} | {(p.get('distribution') or {}).get('best', '–')} | {len(p['outliers']['iqr']['idx'])} |")
    L += ["", "## 3.2 Inferential statistics (hypothesis tests with multiple-testing correction)", "",
          "| Test | Outcome | Method (auto-selected) | Statistic | p | Holm-adjusted p | Effect size | Conclusion |", "|---|---|---|---|---|---|---|---|"]
    for n, p in _payloads(s, "hypothesis_test"):
        es = p.get("effect_size") or {}
        es_s = ", ".join(f"{k}={_f(v)}" for k, v in es.items()) if isinstance(es, dict) else _f(es)
        adj = ((p.get("adjusted") or {}).get("holm") or {})
        es_s = f"{es.get('name')} = {_f(es.get('value'))} ({es.get('magnitude')})" if isinstance(es, dict) and "name" in es else es_s
        L.append(f"| {n.split(':')[0]} | {p.get('outcome', '')} | {p.get('test', p.get('method', ''))} | {_f(p.get('statistic'))} | {_p(p.get('p'))} | "
                 f"{_p(adj.get('p_adj'))} | {es_s} | {p.get('conclusion_adjusted') or p.get('conclusion', '')[:90]} |")
    L += ["", "## 3.3 Regression & econometrics", ""]
    for n, p in _payloads(s, "model_selection"):
        L += [f"### {n}", "", f"- Outcome: **{p.get('dependent_label')}** ({p['data_profile']['variable_type']}, n={p['data_profile']['n']})",
              f"- Predictors after screening: {', '.join(p.get('independents', []))}", f"- Decision: **{p.get('status')}** – {p.get('rationale') or p.get('reason')}"]
        sel = p.get("selected") or {}
        if sel.get("coefficients"):
            L += ["", "| Term | Estimate | SE | p | 95% CI |", "|---|---|---|---|---|"]
            for k, v in sel["coefficients"].items():
                ci = v.get("ci95") or [None, None]
                L.append(f"| {k} | {_f(v.get('estimate'))} | {_f(v.get('se'))} | {_p(v.get('p'))} | [{_f(ci[0])}, {_f(ci[1])}] |")
        if sel.get("diagnostics"):
            L += ["", "Diagnostics: " + ", ".join(f"{k}={_f(v) if not isinstance(v, dict) else json.dumps(v, default=str)[:80]}"
                                                for k, v in sel["diagnostics"].items() if not isinstance(v, list))[:900]]
        L += ["", "Rejected: " + "; ".join(f"{r['model']} ({r['reason']})" for r in p.get("rejected", [])) or "none", ""]
    for kind in ("panel_regression", "count_models", "quantile_regression", "simple_linear_regression", "spatial_regression", "bayesian_regression"):
        for n, p in _payloads(s, kind):
            L += [f"### {kind.replace('_', ' ').title()}: {n}", "", "```json", json.dumps(p, indent=1, default=str)[:2500], "```", ""]
    L += ["## 3.4 Time series & forecasting", "", "Candidates (linear/exponential trend, SES, Holt, damped Holt, Holt-Winters, (S)ARIMA(X)) are compared "
          "with naive / drift / seasonal-naive / moving-average baselines by rolling-origin backtesting; models with autocorrelated residuals "
          "(Ljung-Box p<0.01) are rejected; horizons longer than the history are refused.", "",
          "| Series | Frequency | n | Selected | 5-yr (95% PI) | 10-yr (95% PI) | 15-yr (95% PI) |", "|---|---|---|---|---|---|---|"]

    def fc(f):
        return f"{_f(f['point'])} [{_f(f['pi95'][0])}, {_f(f['pi95'][1])}]" if f.get("status") == "ok" else f"refused: {f.get('reason', '')[:60]}"
    for n, p in _payloads(s, "forecast"):
        F = p["forecasts"]
        L.append(f"| {p.get('label', n)} | {p.get('frequency', '')} | {p.get('n')} | {p['selected']['model']} | {fc(F['5'])} | {fc(F['10'])} | {fc(F['15'])} |")
    L += [""] + [f"![](../figures/{f.name})" for f in sorted(FG.glob("forecast_*.png"))[:6]] + [""]
    for n, p in _payloads(s, "multivariate_timeseries"):
        L += [f"### Multivariate: {n}", "", "```json", json.dumps(p, indent=1, default=str)[:2000], "```", ""]
    for n, p in _payloads(s, "demand_forecast"):
        bt = p["backtest"]
        L += ["## 3.5 Infrastructure demand forecasting model", "",
              "District population forecast (selected time-series model) -> block apportionment by census share trend -> requirements under "
              "configurable norms and under status-quo provision -> gap vs current capacity, with propagated 95% intervals.", "",
              f"Apportionment backtest: {bt['method']}: MAPE **{bt['mape']:.2f}%** (constant-share baseline {bt['naive_constant_share_mape']:.2f}%).", ""]
    for n, p in _payloads(s, "monte_carlo"):
        L += [f"Monte Carlo ({n}): " + ", ".join(f"{k}={_f(v)}" for k, v in p["quantiles"].items()), ""]
    for n, p in _payloads(s, "scenario_analysis"):
        L += ["| Scenario | Population | Norm (beds/1000) | Beds required | Additional |", "|---|---|---|---|---|"] + \
             [f"| {k} | {_f(v['population'])} | {v['norm']} | {_f(v['beds_required'])} | {_f(v['additional'])} |" for k, v in p.items()] + [""]
    L += ["## 3.6 Advanced statistical modelling", ""]
    for n, p in _payloads(s, "method_catalog"):
        L += ["| Method | When appropriate | Decision | Reason |", "|---|---|---|---|"] + \
             [f"| {m} | {v['appropriate']} | **{v['decision']}** | {v['reason']} |" for m, v in p.items()] + [""]
    for n, p in _payloads(s, "difference_in_differences"):
        a = p["att"]
        L += [f"### Difference-in-differences: {n}", "", f"ATT = **{_f(a['estimate'])}** (SE {_f(a['se'])}, 95% CI [{_f(a['ci95'][0])}, {_f(a['ci95'][1])}], p {_p(a['p'])}) "
              f"≈ {p.get('att_pct_effect', 0):.1f}% on the outcome. Pre-trend joint test p = {_p(p['pre_trend_test'].get('p'))}. {p['identification']}", "",
              "![](../figures/did_event_study.png)", ""]
    for kind in ("propensity_score_matching", "pca_factor_analysis", "clustering", "anomaly_detection", "markov_chain", "bayesian_inference", "path_analysis"):
        for n, p in _payloads(s, kind):
            L += [f"### {kind.replace('_', ' ').title()}: {n}", "", "```json", json.dumps(p, indent=1, default=str)[:1800], "```", ""]
    L += ["## 3.7 Geospatial analysis", ""]
    for n, p in _payloads(s, "spatial_autocorrelation"):
        g = p["global_moran"]
        hh = [v["name"] for v in p["lisa"]["units"].values() if v["cluster"] == "HH"]
        ll = [v["name"] for v in p["lisa"]["units"].values() if v["cluster"] == "LL"]
        L.append(f"- **{n}**: Moran's I = {g['I']:.3f} (p = {_p(g['p_permutation'])}) – {g['interpretation']}; LISA HH: {', '.join(hh) or '–'}; LL: {', '.join(ll) or '–'}")
    for n, p in _payloads(s, "spatial_interpolation"):
        L.append(f"- **Interpolation of {n}**: selected {p['selected']} by LOO-CV (RMSE " + ", ".join(f"{k} {_f(v.get('rmse'))}" for k, v in p["loo_cv"].items()) + ")")
    for n, p in _payloads(s, "gwr_decision"):
        L.append(f"- **GWR**: {p.get('status')} – {p.get('reason', '')}")
    for n, p in _payloads(s, "underserved_areas"):
        L.append(f"- **Underserved ({n})**: {', '.join(p['blocks'])} (rule: {p['rule']})")
    L += ["", "![](../figures/map_adequacy_underserved.png)", ""]
    for n, p in _payloads(s, "cross_functional"):
        L += ["## 3.8 Cross-functional analysis", "", "| Outcome | Elasticity to population | 95% CI | Reading |", "|---|---|---|---|"] + \
             [f"| {e['label']} | {e['elasticity']:.3f} | [{e['ci95'][0]:.3f}, {e['ci95'][1]:.3f}] | {e['reading']} |" for e in p.get("population_elasticities", [])]
        ev = p.get("evidence_levels", {})
        L += ["", "Evidence levels of recorded relationships: " + ", ".join(f"{k}: {v}" for k, v in ev.get("counts", {}).items()), ""]
        L += [f"- **{k}** – {v}" for k, v in ev.get("definitions", {}).items()] + [""]
    return "\n".join(L)


def report_models(s):
    L = _hdr("4. Automated model selection report")
    M = _q(s, "select objective, name, family, status, reason, metrics from model_runs order by objective, status desc")
    L += [f"{len(M)} model evaluations across {M.objective.nunique()} objectives: {int((M.status == 'selected').sum())} selected, "
          f"{int((M.status == 'candidate').sum())} compared and not selected, {int((M.status == 'rejected').sum())} rejected with documented reasons.", "",
          "![](../figures/model_selection_outcomes.png)", ""]
    for obj, g in M.groupby("objective", sort=False):
        L += [f"### {obj}", "", "| Model | Family | Status | Key metric | Reason |", "|---|---|---|---|---|"]
        for r in g.itertuples():
            m = r.metrics if isinstance(r.metrics, dict) else (json.loads(r.metrics) if r.metrics else {})
            key = ""
            if m:
                oos = (m.get("out_of_sample") or {})
                bt = (m.get("backtest") or {})
                key = (f"RMSE_oos {_f(oos.get('rmse'))}, R2_oos {_f(oos.get('r2_oos'))}" if oos.get("rmse") is not None else
                       f"AUC {_f(oos.get('auc'))}" if oos.get("auc") is not None else
                       f"backtest RMSE {_f(bt.get('rmse'))}, MASE {_f(bt.get('mase'))}" if bt else
                       f"LOO RMSE {_f(m.get('rmse'))}" if m.get("rmse") is not None else "")
            L.append(f"| {r.name} | {r.family} | **{r.status}** | {key} | {(r.reason or '')[:180]} |")
        L.append("")
    return "\n".join(L)


def report_validation(s):
    L = _hdr("5. Model validation & accuracy report")
    vals = _payloads(s, "validation")
    if vals:
        v = vals[-1][1]
        L += [f"Summary: {v['summary']}", "", "| Check | Status | Detail |", "|---|---|---|"] + \
             [f"| {c['check']} | **{c['status']}** | {c['detail']} |" for c in v["checks"]] + [""]
        gt = next((c for c in v["checks"] if c["check"].startswith("extraction accuracy")), None)
        if gt and gt.get("by_variable"):
            L += ["## Extraction accuracy by variable (synthetic corpus ground truth)", "", "| Variable | Accuracy |", "|---|---|"] + \
                 [f"| {k} | {x:.2%} |" for k, x in gt["by_variable"].items()] + [""]
    L += ["## Predictive accuracy", "", "- Cross-sectional models: k-fold / leave-one-out out-of-sample RMSE, MAE, R2_oos (or AUC for binary outcomes).",
          "- Forecasts: rolling-origin backtests vs naive / drift / seasonal-naive baselines (RMSE, MAE, MAPE, MASE); prediction intervals reported for every horizon.",
          "- Spatial interpolation: leave-one-station-out cross-validation.", "- Demand model: temporal backtest of block apportionment (2001+2011 -> 2021).",
          "- **Limitation:** future values (2028-2038) have no ground truth; accuracy statements refer to backtests, not realised outcomes.", ""]
    for n, p in _payloads(s, "forecast"):
        sel = p["selected"]
        bt = next((c["backtest"] for c in p["candidates"] if c["model"] == sel["model"]), p["baselines"].get(sel["model"], {}))
        L.append(f"- {p.get('label', n)}: {sel['model']} – backtest RMSE {_f(bt.get('rmse'))}, MAPE {_f(bt.get('mape'))}%, MASE {_f(bt.get('mase'))} ({bt.get('origins')} origins)")
    return "\n".join(L)


def report_methodology(s):
    L = _hdr("6. Research methodology report")
    L += ["## Principles", "",
          "1. **Numbers come from documents or from statistics, never from the LLM.** The LLM labels and classifies; every token it labels must appear verbatim in the source.",
          "2. **Original vs generated** are separated in the schema (`origin`, `basis`), and every generated value carries lineage to the original observations and a methodology record.",
          "3. **Methods are selected, not sprayed.** Each method has eligibility rules (variable type, n, distribution, structure); failing methods are recorded as rejected with reasons.",
          "4. **Uncertainty is always reported**: confidence intervals (regression), credible intervals (Bayesian), prediction intervals (forecasts, kriging), propagated intervals (demand).",
          "5. **Correlation is not causation.** Relationships are labelled by evidence level; causal language is used only for DiD / PSM estimates, with their identifying assumptions.",
          "6. **Missing data and conflicts are reported**, never imputed silently. Conflicts keep all values; one canonical value is chosen by a documented rule.", "",
          "## Research questions formulated automatically", ""]
    Qs = _q(s, "select objective_type, text, status from research_questions")
    for t, g in Qs.groupby("objective_type"):
        L += [f"**{t}** ({len(g)})", ""] + [f"- {x}" for x in g.text.head(8)] + [""]
    L += ["## Methodology record (16 required elements)", "",
          "Every generated data point has: research objective; input variables (IDs, values); original data sources (document + page); "
          "statistical methodology; mathematical formula; calculation process (substituted numbers); model parameters; assumptions; data limitations; "
          "validation methodology; accuracy metrics; uncertainty; final output; evidence level; model version; execution timestamp – plus a reproducibility block "
          "(rule, signature, ordered input IDs, machine-readable recompute spec, CLI command).", "",
          "See `outputs/methodology/` for rendered examples and `datasets/methodology.jsonl.gz` for all records.", ""]
    ex = s.execute(text("select doc from methodologies m join data_points d on d.id=m.datapoint_id join variables v on v.id=d.variable_id "
                        "where v.key like '%hospital_beds_future_gap%' limit 1")).scalar()
    if ex:
        L += ["## Example: projected hospital-bed gap", "", render_markdown(ex if isinstance(ex, dict) else json.loads(ex))]
    return "\n".join(L)


def export_reports(s, log=print):
    RP.mkdir(parents=True, exist_ok=True)
    reps = {"01_extraction_report.md": report_extraction, "02_feature_engineering_report.md": report_features,
            "03_statistical_analysis_report.md": report_statistics, "04_model_selection_report.md": report_models,
            "05_validation_report.md": report_validation, "06_research_methodology_report.md": report_methodology}
    for fn, f in reps.items():
        (RP / fn).write_text(f(s))
    log(f"    reports: {len(reps)} -> {RP}")
    return list(reps)


def export_all(s, log=print) -> dict:
    out = export_datasets(s, log)
    out["methodology_files"] = export_methodology(s, log)
    out["figures"] = len(figures(s, log))
    out["reports"] = len(export_reports(s, log))
    return out
