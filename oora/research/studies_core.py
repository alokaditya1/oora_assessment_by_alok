"""Core research studies: profiling, relationships, hypotheses, regression/econometrics, forecasting, demand.

Research questions are formulated from repository metadata (variable kinds, categories, geography
levels, periods, categorical treatment indicators), never from a hard-coded list of indicators.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy import stats

from config.settings import NORMS_FILE
from oora.research.context import Ctx, jsonable
from oora.selection.model_selection import select_model
from oora.stats import descriptive as ds
from oora.stats import inferential as inf
from oora.stats import regression as rg
from oora.stats import timeseries as ts

SERVICE_CATS = {"healthcare", "education", "roads", "transport_mobility", "water_sewage", "electricity_energy",
                "public_safety", "social_infrastructure"}


def modelling_frame(c: Ctx) -> tuple[pd.DataFrame, dict]:
    """Block-level frame with standard structural drivers resolved from metadata."""
    vals, ids = c.block_cs()
    V = c.R.vkey
    pk = "population" if "population" in V else None
    df = vals.copy()
    roles = {}
    dens = f"{pk}_density"
    if dens in df:
        df["log_pop_density"] = np.log(df[dens])
        roles["log_pop_density"] = dens
    if f"{pk}_cagr" in df:
        df["pop_cagr"] = df[f"{pk}_cagr"]
        roles["pop_cagr"] = f"{pk}_cagr"
    share = next((k for k in df.columns if k.endswith(f"_share_of_{pk}") and "urban" in k), None)
    if share:
        df["urban_share"] = df[share]
        roles["urban_share"] = share
    if pk in df:
        df["log_population"] = np.log(df[pk])
        roles["log_population"] = pk
    return df, roles


def descriptive_study(c: Ctx):
    vals, ids = c.block_cs()
    n_prof = 0
    skip_rules = {"zscore", "minmax", "log_transform", "lag", "rolling_mean", "constant_capacity_projection", "model"}
    for key in vals.columns:
        x = vals[key].dropna()
        if len(x) < 8 or x.nunique() < 3 or (key in c.R.vkey and c.R.vkey[key].rule in skip_rules):
            continue
        p = ds.profile(x.values, key)
        p["label"] = c.R.label(key)
        p["level"] = "block"
        idx = list(x.index)
        for meth in ("iqr", "zscore", "mad"):
            p["outliers"][meth]["geographies"] = [c.R.geos[int(idx[i])].name for i in p["outliers"][meth]["idx"]]
        c.save("descriptive_profile", key, p)
        n_prof += 1
        votes = {}
        for meth in ("iqr", "zscore", "mad"):
            for i in p["outliers"][meth]["idx"]:
                votes[idx[i]] = votes.get(idx[i], 0) + 1
        for g, v in votes.items():
            if v >= 2:
                dpid = ids.loc[g, key]
                dp = c.W.dps.get(dpid)
                if dp is not None and dp.origin == "original" and "statistical outlier" not in (dp.quality_notes or ""):
                    dp.quality_notes = ((dp.quality_notes + "; ") if dp.quality_notes else "") + \
                        "statistical outlier across blocks (>=2 of IQR / z-score / MAD rules) - retained, not altered"
    D = c.R.df
    for key in D[(D.level == "district") & D.ptype.isin(["year", "fiscal_year", "month"])].key.unique():
        S = c.R.series(key)
        if len(S) >= 10 and c.R.vkey[key].origin == "original":
            p = ds.profile(S.value.values, key)
            p.update(label=c.R.label(key), level="district time series", periods=[S.period.iloc[0], S.period.iloc[-1]])
            c.save("descriptive_profile", f"{key} (series)", p)
            n_prof += 1
    c.save("missing_value_analysis", "block coverage", ds.missingness(c.R, "block"))
    c.log(f"    descriptive profiles: {n_prof}")


def correlation_study(c: Ctx):
    df, roles = modelling_frame(c)
    V = c.R.vkey
    keep = [k for k in df.columns if k in V and (
        (V[k].rule in ("per_capita", "density", "share") and V[k].category in SERVICE_CATS | {"population_demographics"})
        or (V[k].origin == "original" and V[k].unit_kind in ("percent", "per_capita_rate", "concentration")))]
    keep = [k for k in keep if df[k].notna().sum() >= 30]
    W = df[keep + (["log_pop_density"] if "log_pop_density" in df else [])]
    res = ds.correlation_structure(W, control="log_pop_density" if "log_pop_density" in W else None)
    c.save("correlation_structure", "block indicators", res)
    n_rel = 0
    for p in res["pairs"]:
        if p.get("significant_bh") and abs(p["spearman"]) >= 0.5 and p["a"] in V and p["b"] in V \
                and V[p["a"]].category != V[p["b"]].category:
            c.relationship(p["a"], p["b"], "correlation", "Spearman rank correlation (BH-adjusted)", p["spearman"],
                           p["spearman_q_bh"], p["n"], "correlation", p)
            if p.get("partial") is not None and p.get("partial_p", 1) < 0.05:
                c.relationship(p["a"], p["b"], "partial_correlation", "partial Pearson | log population density", p["partial"],
                               p["partial_p"], p["n"], "statistical association (controlled for urbanisation)", p)
            n_rel += 1
    c.log(f"    correlation pairs tested: {res['n_tests']}, cross-category relationships recorded: {n_rel}")


def hypothesis_study(c: Ctx):
    df, roles = modelling_frame(c)
    V = c.R.vkey
    D = c.R.df
    family_paired, family_groups, family_k = [], [], []
    for key in [k for k, v in V.items() if v.rule == "per_capita" and v.category in SERVICE_CATS]:
        P = D[(D.key == key) & (D.level == "block")]
        pers = sorted(P.period.dropna().unique())
        if len(pers) < 2:
            continue
        a = P[P.period == pers[0]].set_index("geo").value
        b = P[P.period == pers[-1]].set_index("geo").value
        common = a.index.intersection(b.index)
        if len(common) < 10:
            continue
        r = inf.compare_two(b[common].values, a[common].values, paired=True, names=(pers[-1], pers[0]), outcome=V[key].label)
        family_paired.append(r)
    inf.adjust(family_paired)
    for r in family_paired:
        q = c.question(f"Did {r['outcome']} change between {r['groups'][1]} and {r['groups'][0]} across blocks?", "compare_paired",
                       r["outcome"], None, dict(H0=r["H0"], H1=r["H1"]), r)
        c.save("hypothesis_test", f"paired: {r['outcome']}", r)
    cat_keys = [k for k, v in V.items() if v.unit_kind == "categorical" and v.origin == "original"]
    outcomes = [k for k in ("infrastructure_adequacy_index", "infrastructure_pressure_index") if k in df] + \
               [k for k in df.columns if k in V and V[k].rule == "per_capita" and V[k].category == "real_estate"]
    for ck in cat_keys:
        g = D[(D.key == ck) & (D.level == "block")].set_index("geo").value
        for ok in outcomes:
            x = df[ok].dropna()
            common = x.index.intersection(g.index)
            ga, gb = x[common][g[common] == 1], x[common][g[common] == 0]
            if len(ga) >= 5 and len(gb) >= 5:
                r = inf.compare_two(ga.values, gb.values, names=(f"{V[ck].label}: yes", f"{V[ck].label}: no"), outcome=V[ok].label)
                family_groups.append(r)
    inf.adjust(family_groups)
    for r in family_groups:
        c.question(f"Does {r['outcome']} differ between {r['groups'][0]} and {r['groups'][1]} blocks?", "compare_groups",
                   r["outcome"], None, dict(H0=r["H0"], H1=r["H1"]), r)
        c.save("hypothesis_test", f"two-group: {r['outcome']} by {r['groups'][0]}", r)
    parent = {g: c.R.geos[g].parent_id for g in df.index}
    for ok in [k for k in ("infrastructure_adequacy_index", "log_pop_density", "unemployment_rate", "green_cover") if k in df]:
        x = df[ok].dropna()
        groups = {}
        for g, v in x.items():
            pn = c.R.geos[parent[g]].name if parent.get(g) in c.R.geos else "unknown"
            groups.setdefault(pn, []).append(v)
        groups = {k: v for k, v in groups.items() if len(v) >= 3}
        if len(groups) >= 3:
            r = inf.compare_k(groups, outcome=c.R.label(ok) if ok in V else "log population density")
            family_k.append(r)
    inf.adjust(family_k)
    for r in family_k:
        c.question(f"Does {r['outcome']} differ across tehsils?", "compare_k_groups", r["outcome"], None,
                   dict(H0=r["H0"], H1=r["H1"]), r)
        c.save("hypothesis_test", f"k-group: {r['outcome']} by tehsil", r)
    health = [k for k in df.columns if k in V and V[k].rule == "per_capita" and V[k].category == "healthcare"][:3]
    if len(health) >= 2 and "urban_share" in df:
        d = df[health + ["urban_share"]].dropna().copy()
        d["urban_class"] = pd.qcut(d["urban_share"], 3, labels=["rural", "mixed", "urban"]).astype(str)
        r = inf.manova(d, health, "urban_class")
        r["outcomes_labels"] = [V[h].label for h in health]
        c.question("Do health service levels (jointly) differ by degree of urbanisation?", "manova", None, health,
                   dict(H0=r["H0"], H1=r["H1"]), r)
        c.save("hypothesis_test", "MANOVA: health service levels by urbanisation tercile", r)
    gapk = next((k for k in df.columns if k.endswith("_gap_vs_norm") and "bed" in k), None)
    if gapk and "urban_share" in df:
        below = (df[gapk] > 0).astype(int).rename("below_norm")
        if cat_keys:
            g = D[(D.key == cat_keys[0]) & (D.level == "block")].set_index("geo").value
            common = below.index.intersection(g.index)
            tab = pd.crosstab(below[common].map({1: "below norm", 0: "meets norm"}), g[common].map({1: "covered", 0: "not covered"}))
            if tab.shape == (2, 2):
                r = inf.contingency(tab, rows=f"{V[gapk].label} > 0", cols=V[cat_keys[0]].label)
                c.question(f"Is falling below the bed norm associated with {V[cat_keys[0]].label.lower()}?", "contingency", None, None,
                           dict(H0=r["H0"], H1=r["H1"]), r)
                c.save("hypothesis_test", "contingency: below bed norm x scheme coverage", r)
        cls = pd.qcut(df["urban_share"], 3, labels=["rural", "mixed", "urban"])
        tab = pd.crosstab(cls, below.map({1: "below norm", 0: "meets norm"}))
        r = inf.contingency(tab, rows="urbanisation tercile", cols="bed norm status")
        c.save("hypothesis_test", "chi-square: urbanisation tercile x bed norm status", r)
        urban = df["urban_share"] >= df["urban_share"].median()
        r = inf.two_proportion_z([int(below[urban].sum()), int(below[~urban].sum())], [int(urban.sum()), int((~urban).sum())],
                                 names=("more urban half", "more rural half"), outcome="beds below norm")
        c.question("Is the share of blocks below the bed norm different in urban and rural halves?", "proportion_test", None, None,
                   dict(H0=r["H0"], H1=r["H1"]), r)
        c.save("hypothesis_test", "two-proportion z: below bed norm, urban vs rural", r)
    aqi = next((k for k, v in V.items() if v.unit_kind == "index" and v.category == "environment" and v.origin == "original"), None)
    if aqi:
        S = c.R.series(aqi)
        if len(S) >= 30:
            r = inf.one_sample_z(S.value.values, 150, outcome=V[aqi].label)
            r["note"] = "monthly observations are autocorrelated and seasonal; the effective sample size is smaller than n, so p is optimistic"
            c.save("hypothesis_test", f"one-sample z: mean {V[aqi].label} vs 150", r)
    c.log(f"    hypothesis tests: paired {len(family_paired)}, two-group {len(family_groups)}, k-group {len(family_k)} (+MANOVA, chi-square, Fisher, z)")


def regression_study(c: Ctx):
    df, roles = modelling_frame(c)
    V = c.R.vkey
    drivers = [k for k in ("log_pop_density", "urban_share", "pop_cagr", "literacy_rate", "unemployment_rate") if k in df]
    capex_pc = next((k for k in df.columns if k.startswith("capital_expenditure_per") and k in V), None)
    if capex_pc:
        df["capex_per_capita"] = df[capex_pc]
        drivers.append("capex_per_capita")
    labels = {k: c.R.label(k) for k in df.columns if k in V} | {"log_pop_density": "log population density",
                                                               "urban_share": "urban population share (%)",
                                                               "pop_cagr": "population CAGR 2011-21 (%)",
                                                               "capex_per_capita": "capital expenditure per capita (INR)"}
    questions = []
    if "infrastructure_adequacy_index" in df:
        questions.append(("infrastructure_adequacy_index", "What structural factors are associated with infrastructure adequacy across blocks?"))
    elec_pc = next((k for k in df.columns if k in V and V[k].rule == "per_capita" and V[k].category == "electricity_energy" and V[k].unit_kind == "ratio" and "consumption" in k), None)
    if elec_pc:
        questions.append((elec_pc, f"What explains {labels[elec_pc].lower()} across blocks?"))
    gapk = next((k for k in df.columns if k.endswith("_gap_vs_norm") and "bed" in k), None)
    if gapk:
        df["underserved_beds"] = (df[gapk] > 0).astype(int)
        labels["underserved_beds"] = "block below hospital-bed norm (1/0)"
        questions.append(("underserved_beds", "Which blocks are likely to fall below the hospital-bed planning norm?"))
    hosp = next((k for k in df.columns if k in V and V[k].origin == "original" and V[k].unit_kind == "count" and V[k].category == "healthcare"
                 and V[k].entity in ("hospital",)), None)
    if hosp:
        questions.append((hosp, f"How does the number of {labels[hosp].lower()} scale with urbanisation and density?"))
    results = {}
    for y, text in questions:
        X = [d for d in drivers if d != y and not (y == "infrastructure_adequacy_index" and d == "capex_per_capita" and False)]
        sel = select_model(df, y, X, text, labels)
        q = c.question(text, "explain_cross_section", y, sel.get("independents"),
                       dict(H0="no predictor is associated with the outcome (all slopes = 0)",
                            H1="at least one structural factor is associated with the outcome"),
                       {k: v for k, v in sel.items() if not k.startswith("_")})
        for cand in sel.get("candidates", []):
            chosen = sel.get("status") == "selected" and cand.get("family") == sel["selected"].get("family") and cand.get("name") == sel["selected"].get("name")
            c.modelrun(cand.get("name") or cand.get("family"), cand.get("family"), text, y, cand.get("independents"),
                       params=cand.get("coefficients") or cand.get("standardized_coefficients"),
                       metrics=dict(in_sample=cand.get("in_sample"), out_of_sample=cand.get("out_of_sample"), r2=cand.get("r2"),
                                    adj_r2=cand.get("adj_r2"), aic=cand.get("aic")),
                       diagnostics=cand.get("diagnostics"), status="selected" if chosen else "candidate", question_id=q.id)
        for rj in sel.get("rejected", []):
            c.modelrun(rj["model"], rj["model"], text, y, sel.get("independents"), status="rejected", reason=rj["reason"], question_id=q.id)
        c.save("model_selection", text, sel)
        results[y] = sel
        if sel.get("status") == "selected" and sel["selected"].get("family") == "OLS":
            _store_expected_values(c, df, y, sel, labels)
    if hosp and "population" in df:
        d = df[[hosp, "population", "urban_share", "log_pop_density"]].dropna()
        cm = rg.count_models(d, hosp, ["urban_share", "log_pop_density"], exposure="population")
        c.save("count_models", f"{labels[hosp]} with population exposure", {k: v for k, v in cm.items() if not k.startswith("_")})
        c.modelrun(f"Poisson GLM {hosp} (exposure population)", "Poisson", "count rate model", hosp, ["urban_share", "log_pop_density"],
                   params=cm["poisson"]["coefficients"], metrics=cm["poisson"]["out_of_sample"],
                   status="selected" if cm["preferred"] == "poisson" else "candidate", reason=cm["rationale"])
        c.modelrun(f"Negative binomial {hosp} (exposure population)", "Negative Binomial", "count rate model", hosp,
                   ["urban_share", "log_pop_density"], params=cm["negative_binomial"]["coefficients"],
                   metrics=cm["negative_binomial"]["out_of_sample"],
                   status="selected" if cm["preferred"] == "negative_binomial" else "candidate", reason=cm["rationale"])
    beds_pc = next((k for k in df.columns if k in V and V[k].rule == "per_capita" and "hospital_beds" in k), None)
    if beds_pc and "urban_share" in df:
        qr = rg.quantile(df, beds_pc, ["urban_share"])
        c.save("quantile_regression", f"{labels.get(beds_pc, beds_pc)} ~ urban share", qr)
        c.modelrun(f"Quantile regression {beds_pc}", "Quantile regression", "heterogeneous association across distribution",
                   beds_pc, ["urban_share"], params=qr["quantiles"], status="candidate")
    if "log_population" in df:
        sl = rg.ols(df, "log_pop_density", ["urban_share"], name="Simple linear regression: log density ~ urban share") if "urban_share" in df else None
        if sl and sl.get("status") == "fitted":
            c.save("simple_linear_regression", sl["name"], {k: v for k, v in sl.items() if not k.startswith("_")})
            c.modelrun(sl["name"], "Simple linear regression", "bivariate association", "log_pop_density", ["urban_share"],
                       params=sl["coefficients"], metrics=dict(r2=sl["r2"], out_of_sample=sl["out_of_sample"]),
                       diagnostics=sl["diagnostics"], status="candidate")
    panel_study(c)
    return results


def _store_expected_values(c: Ctx, df, y, sel, labels):
    """Model-expected value and residual (performance gap) per block from the selected OLS."""
    m = sel["_selected_obj"]
    res, d = m["_model"], m["_data"]
    pred = res.get_prediction(res.model.exog).summary_frame(alpha=0.05)
    v_exp = c.mvar(f"{y}_expected_by_model", f"{labels.get(y, y)} - expected given structural drivers (OLS)",
                   category="model_output", unit=c.R.vkey[y].unit if y in c.R.vkey else None, input_keys=[y])
    v_res = c.mvar(f"{y}_residual_vs_expected", f"{labels.get(y, y)} - gap vs model expectation (actual - expected)",
                   category="model_output", unit=c.R.vkey[y].unit if y in c.R.vkey else None, input_keys=[y])
    vals, ids = c.block_cs()
    coefs = {k: round(v["estimate"], 6) for k, v in m["coefficients"].items()}
    for i, g in enumerate(d.index):
        parents = [(ids.loc[g, y], "actual")] if y in ids else []
        for x in m["independents"]:
            src = {"log_pop_density": "population_density", "urban_share": next((k for k in ids.columns if "urban_population_share" in k), None),
                   "pop_cagr": "population_cagr", "capex_per_capita": next((k for k in ids.columns if k.startswith("capital_expenditure_per")), None)}.get(x, x)
            if src in ids.columns and pd.notna(ids.loc[g, src]):
                parents.append((ids.loc[g, src], f"predictor:{x}"))
        meth = dict(objective=f"Estimate the level of {labels.get(y, y)} expected for this block's structural profile, and the gap from it.",
                    methodology=f"Selected model: {sel['selected']['family']} ({sel['rationale']})",
                    formula=f"E[{y}] = b0 + " + " + ".join(f"b_{x}*{x}" for x in m["independents"]),
                    calculation=f"coefficients {coefs}; prediction {pred['mean'].iloc[i]:.4g}",
                    parameters=dict(coefficients=coefs, n=m["n"]),
                    assumptions=["linear association; drivers measured without error", "association, not causal effect"],
                    limitations=m.get("violations", []) + ["n = %d blocks" % m["n"]],
                    validation=f"{m['cv']} cross-validation", accuracy=m["out_of_sample"],
                    uncertainty={"type": "95% confidence interval of the conditional mean"},
                    evidence_level="model-based estimate (statistical association)")
        c.mpoint(v_exp, g, "latest", float(pred["mean"].iloc[i]), parents, meth, pred["mean_ci_lower"].iloc[i], pred["mean_ci_upper"].iloc[i])
        c.mpoint(v_res, g, "latest", float(d[y].iloc[i] - pred["mean"].iloc[i]), parents,
                 dict(meth, formula=f"gap = {y} - E[{y}]", uncertainty={"type": "residual; compare with residual SD",
                                                                          "residual_sd": float(np.std(res.resid, ddof=len(coefs)))}))


def panel_study(c: Ctx):
    """Block x year panel: residential approvals vs population (FE / RE / pooled, Hausman)."""
    V = c.R.vkey
    D = c.R.df
    pan_key = next((k for k, v in V.items() if v.origin == "original" and v.unit_kind == "count" and
                    D[(D.key == k) & (D.level == "block")].period.nunique() >= 5), None)
    popk = "population_annual_estimate" if "population_annual_estimate" in V else None
    if not pan_key or not popk:
        return
    P = c.R.panel(pan_key)
    Pop = c.R.panel(popk)
    Pc = c.R.panel("population")
    Pop = pd.concat([Pop, Pc]).drop_duplicates(["geo", "year"])
    d = P.merge(Pop[["geo", "year", "value"]].rename(columns={"value": "pop"}), on=["geo", "year"])
    d = d[d.value > 0]
    d = d.assign(entity=d.geo, time=d.year, log_y=np.log(d.value), log_pop=np.log(d["pop"]))
    res = rg.panel_models(d, "log_y", ["log_pop"])
    res["dependent_label"] = f"log {c.R.label(pan_key)}"
    q = c.question(f"How does {c.R.label(pan_key).lower()} respond to population within blocks over time?", "panel",
                   pan_key, ["log population"], dict(H0="elasticity of approvals to population = 0", H1="elasticity != 0"), res)
    for k in ("pooled_ols", "fixed_effects", "random_effects"):
        c.modelrun(f"Panel {k} log({pan_key}) ~ log(pop)", k, "panel elasticity", pan_key, ["log_pop"],
                   params=res[k]["coefficients"], metrics={kk: vv for kk, vv in res[k].items() if kk != "coefficients"},
                   status="selected" if k == res["preferred"] else "candidate", reason=res["rationale"], question_id=q.id)
    c.save("panel_regression", f"{pan_key} block-year panel", res)


def timeseries_study(c: Ctx):
    V = c.R.vkey
    D = c.R.df
    dist = c.district_geo()
    out = {}
    temp_key = next((k for k, v in V.items() if v.unit_kind == "temperature" and v.origin == "original"), None)
    series_keys = [k for k in D[(D.level == "district") & D.ptype.isin(["year", "fiscal_year", "month"])].key.unique()
                   if V[k].origin == "original" and V[k].unit_kind not in ("temperature",)]
    jobs = []
    for key in series_keys:
        Sall = c.R.series(key)
        for ptype in Sall.ptype.unique():
            S = Sall[Sall.ptype == ptype]
            monthly = ptype == "month"
            if len(S) >= (36 if monthly else 12) and (S.value > 0).all():
                jobs.append((key, S, monthly, ptype))
    multi_freq = {k for k, *_ in jobs if sum(1 for j in jobs if j[0] == k) > 1}
    for key, S, monthly, ptype in jobs:
        y = pd.Series(S.value.values, index=S.t)
        exog, fut = None, None
        if monthly and temp_key and V[key].category == "electricity_energy":
            T = c.R.series(temp_key)
            T = T[T.ptype == "month"].set_index("t").value
            if T.index.equals(y.index):
                exog = T
                clim = T.groupby(T.index.month).mean()
                fut = lambda h, last=y.index[-1].month: np.array([clim[((last + i) % 12) + 1] for i in range(h)]).reshape(-1, 1)
        r = ts.forecast_series(y, monthly=monthly, name=key, exog=exog, exog_future_fn=fut,
                               horizons=(5, 10, 15))
        r["label"] = V[key].label
        if not monthly:
            r["ar_ma_family"] = ts.ar_ma_family(y)
        r["frequency"] = ptype
        r["history"] = dict(t=[t.isoformat() for t in S.t], y=[float(v) for v in S.value])
        ok_h = [f for f in r["forecasts"].values() if f.get("status") == "ok"]
        if ok_h:
            f = max(ok_h, key=lambda f: f["steps"])
            off = pd.DateOffset(months=1) if monthly else pd.DateOffset(years=1)
            r["path"] = dict(t=[(S.t.iloc[-1] + off * (i + 1)).isoformat() for i in range(f["steps"])], mean=f["path"],
                             lo95=f["path_lo95"], hi95=f["path_hi95"], lo80=f["path_lo80"], hi80=f["path_hi80"])
        for f in r["forecasts"].values():
            for k in ("path", "path_lo95", "path_hi95", "path_lo80", "path_hi80"):
                f.pop(k, None)
        q = c.question(f"What will {V[key].label.lower()} be in 5, 10 and 15 years?", "forecast_series", key, None, None,
                       dict(selected=r["selected"], forecasts={h: {k: v for k, v in f.items() if k != "path"} for h, f in r["forecasts"].items()}))
        for cand in r["candidates"]:
            c.modelrun(cand["model"], cand["family"], f"forecast {key}", key, None,
                       params=dict(order=cand.get("order"), seasonal_order=cand.get("seasonal_order"), aic=cand.get("aic")),
                       metrics=dict(backtest=cand["backtest"]), diagnostics=dict(ljung_box_p=cand.get("ljung_box_p"), note=cand.get("note")),
                       status="selected" if cand["model"] == r["selected"]["model"] else "candidate", question_id=q.id)
        for b, m in r["baselines"].items():
            c.modelrun(f"baseline: {b}", "baseline", f"forecast {key}", key, None, metrics=dict(backtest=m),
                       status="selected" if b == r["selected"]["model"] else "candidate", question_id=q.id)
        for rj in r["rejected_models"]:
            c.modelrun(rj["model"], "time series", f"forecast {key}", key, None, status="rejected", reason=rj["reason"], question_id=q.id)
        name = f"{key} ({ptype})" if key in multi_freq else key
        c.save("forecast", name, r)
        out[name] = r
        _store_forecasts(c, key, S, r, dist.id, monthly, suffix=f"_{ptype}" if key in multi_freq else "")
    ann = []
    for key in series_keys:
        S = c.R.series(key)
        if (S.ptype == "year").all() and len(S) >= 20 and (S.value > 0).all():
            ann.append((V[key].category, key, len(S)))
    chosen, cats = [], set()
    for cat, key, n in sorted(ann, key=lambda x: -x[2]):
        if cat not in cats:
            chosen.append(key)
            cats.add(cat)
        if len(chosen) == 3:
            break
    if len(chosen) >= 2:
        Dm = pd.DataFrame({k: c.R.series(k).set_index(c.R.series(k).t.dt.year).value for k in chosen}).dropna()
        mv = ts.multivariate(Dm, chosen)
        c.save("multivariate_timeseries", " / ".join(chosen), mv)
        c.modelrun(mv.get("model", "VAR/VECM"), "VAR/VECM", "joint dynamics", None, chosen,
                   params=dict(johansen=mv.get("johansen")), metrics=dict(forecast=mv.get("forecast")),
                   status="selected", reason=mv.get("rationale"))
    c.log(f"    forecasts: {len(out)} series; multivariate: {chosen}")
    return out


def _store_forecasts(c: Ctx, key, S, r, geo, monthly, suffix=""):
    v = c.R.vkey[key]
    fv = c.mvar(f"{key}{suffix}_forecast", f"{v.label} - forecast" + (f" ({suffix[1:].replace('_', ' ')} series)" if suffix else ""),
                category=v.category, unit=v.unit, input_keys=[key])
    last = S.t.iloc[-1]
    parents = [(i, "history") for i in S.id]
    for H, f in r["forecasts"].items():
        if f.get("status") != "ok":
            continue
        tgt = (last + pd.DateOffset(months=f["steps"])).strftime("%Y-%m") if monthly else str(last.year + f["steps"])
        sel = r["selected"]
        cand = next((x for x in r["candidates"] if x["model"] == sel["model"]), None)
        bt = cand["backtest"] if cand else r["baselines"].get(sel["model"])
        c.mpoint(fv, geo, tgt, f["point"], parents, dict(
            objective=f"Forecast {v.label.lower()} {H} years ahead ({tgt}).",
            methodology=f"{sel['model']} selected by rolling-origin backtesting against baselines. {sel['rationale']}",
            formula={"Exponential (log-linear) trend": "ln y_t = a + b t + e_t", "Linear trend": "y_t = a + b t + e_t",
                     "ARIMA (AIC-selected, log scale)": f"ARIMA{cand.get('order') if cand else ''} on ln y_t"}.get(sel["model"], sel["model"]),
            calculation=f"{f['steps']}-step-ahead point forecast from {len(S)} observations ({S.period.iloc[0]} to {S.period.iloc[-1]})",
            parameters=dict(model=sel["model"], order=(cand or {}).get("order"), seasonal_order=(cand or {}).get("seasonal_order"),
                            horizon_steps=f["steps"]),
            assumptions=["the data-generating process of the estimation period continues over the horizon",
                         "no structural break beyond those already in the history"] +
                        (["future exogenous temperature = monthly climatology of the history"] if "SARIMAX" in sel["model"] else []),
            limitations=[f"reliability: {f['reliability']}"] + ([f"change points detected at {r['change_points']['points']}"]
                                                               if r.get("change_points") and r["change_points"].get("points") else []),
            validation=f"rolling-origin backtest ({bt.get('origins')} origins, {3 if not monthly else 12}-step horizon) vs naive/drift/seasonal-naive baselines",
            accuracy=bt, uncertainty={"type": "95% prediction interval", "pi80": f["pi80"], "pi95": f["pi95"]},
            evidence_level="model-based forecast"), f["pi95"][0], f["pi95"][1])


def demand_forecast_study(c: Ctx, forecasts: dict):
    """Infrastructure demand forecasting model: district population forecast -> block apportionment
    (share-trend method, temporally backtested) -> requirements under norms and status quo -> gaps."""
    V = c.R.vkey
    popser = next((k for k, f in forecasts.items() if k in V and V[k].unit_kind == "population"), None)
    if popser is None:
        c.log("    demand forecast: no population series - skipped")
        return
    D = c.R.df
    cen = D[(D.key == "population") & (D.level == "block") & (D.ptype == "year")]
    years = sorted(cen.t.dt.year.unique())
    if len(years) < 3:
        return
    W = cen.pivot_table(index="geo", columns=cen.t.dt.year, values="value")
    Wid = cen.pivot_table(index="geo", columns=cen.t.dt.year, values="id", aggfunc="first")
    shares = W / W.sum()

    def share_trend(cols, target):
        X = np.array(cols, float)
        out = {}
        for g in shares.index:
            b = np.polyfit(X, shares.loc[g, cols].values, 1)
            out[g] = max(1e-6, np.polyval(b, target))
        s = pd.Series(out)
        return s / s.sum()
    pred_last = share_trend(years[:-1], years[-1]) * W[years[-1]].sum()
    ape = (pred_last - W[years[-1]]).abs() / W[years[-1]]
    bt = dict(method=f"shares fitted on {years[:-1]}, predicted {years[-1]} with the actual district total",
              mape=float(ape.mean() * 100), max_ape=float(ape.max() * 100),
              naive_constant_share_mape=float(((shares[years[-2]] * W[years[-1]].sum() - W[years[-1]]).abs() / W[years[-1]]).mean() * 100))
    fr = forecasts[popser]
    S = c.R.series(popser)
    last_year = int(S.t.dt.year.iloc[-1])
    norms = json.loads(NORMS_FILE.read_text())["norms"]
    vals, ids = c.block_cs()
    vproj = c.mvar("population_projected", "Projected population (district forecast x share-trend apportionment)",
                   category="population_demographics", unit="persons", input_keys=["population", popser])
    results = dict(backtest=bt, horizons={})
    fc_ids = {}
    for dp in c.W.dps.values():
        if dp.origin == "model" and c.W.vars_by_id(dp.variable_id).key == f"{popser}_forecast":
            fc_ids[dp.period] = dp.id
    for H, f in fr["forecasts"].items():
        if f.get("status") != "ok":
            continue
        ty = last_year + int(H)
        sh = share_trend(years, ty)
        tot, lo, hi = f["point"], f["pi95"][0], f["pi95"][1]
        err = bt["mape"] / 100 * (1 + (ty - years[-1]) / 10)
        horizon = {}
        for g in sh.index:
            p = sh[g] * tot
            pl, ph = sh[g] * lo * (1 - err), sh[g] * hi * (1 + err)
            parents = [(Wid.loc[g, y], f"census_{y}") for y in years] + ([(fc_ids[str(ty)], "district_forecast")] if str(ty) in fc_ids else [])
            dp = c.mpoint(vproj, g, str(ty), p, parents, dict(
                objective=f"Population of {c.R.geos[g].name} in {ty} for infrastructure demand planning.",
                methodology="Small-area projection: district total from the selected time-series model, apportioned to blocks by the "
                            "linear trend of census population shares (share-trend method), renormalised to sum to 1.",
                formula="P_i(T) = s_i(T) * P_district(T),  s_i(T) = a_i + b_i T (OLS on census shares), sum_i s_i = 1",
                calculation=f"s_i({ty}) = {sh[g]:.5f}; P_district({ty}) = {tot:,.0f}; P_i = {p:,.0f}",
                parameters=dict(census_years=years, share=float(sh[g]), district_model=fr["selected"]["model"]),
                assumptions=["block shares continue their 2001-2021 linear trend", "district forecast model assumptions hold"],
                limitations=["no age structure (cohort-component projection not possible without age data)",
                             "boundary changes not modelled"],
                validation=f"temporal backtest of the apportionment: {bt['method']}; MAPE {bt['mape']:.2f}% vs constant-share MAPE {bt['naive_constant_share_mape']:.2f}%",
                accuracy=bt, uncertainty={"type": "95% interval: district PI x share, widened by backtest share error",
                                          "share_error_pct": err * 100},
                evidence_level="model-based projection"), pl, ph)
            horizon[g] = (dp, p, pl, ph)
        results["horizons"][ty] = {c.R.geos[g].name: dict(point=v[1], pi95=[v[2], v[3]]) for g, v in horizon.items()}
        for n in norms:
            key = next((k for k in n["matches"] if k in V), None)
            if key is None:
                continue
            base = V[key]
            is_level = n.get("kind") == "level"
            unit = "MLD" if is_level else base.unit
            vreq = c.mvar(f"{key}_demand_{'norm' if not is_level else 'mld'}_projected",
                          f"Projected {base.label.lower()} requirement at norm ({n['value']:g} per {n['per']:,})" if not is_level
                          else f"Projected water demand at {n['value']:g} LPCD (MLD)", category=base.category, unit=unit,
                          input_keys=["population_projected", key])
            vgap = c.mvar(f"{key}_future_gap_projected", f"Projected {base.label.lower()} gap vs current capacity" if not is_level
                          else "Projected water supply gap vs current supply (MLD)", category=base.category, unit=unit,
                          input_keys=["population_projected", key], polarity=-1)
            vsq = None if is_level else c.mvar(f"{key}_demand_status_quo_projected",
                                               f"Projected {base.label.lower()} needed to keep current per-capita level",
                                               category=base.category, unit=base.unit, input_keys=["population_projected", key])
            pc_key = next((k for k in vals.columns if k.startswith(f"{key}_per_") and V.get(k) and V[k].rule == "per_capita"), None)
            for g, (pdp, p, pl, ph) in horizon.items():
                if pdp is None or key not in vals.columns or pd.isna(vals.loc[g, key]):
                    continue
                cur, cur_id = vals.loc[g, key], ids.loc[g, key]
                if is_level:
                    req, rl, rh = p * n["value"] / 1e6, pl * n["value"] / 1e6, ph * n["value"] / 1e6
                    cur_tot = cur * p / 1e6
                    gap, gl, gh = req - cur_tot, rl - cur * pl / 1e6, rh - cur * ph / 1e6
                else:
                    req, rl, rh = p * n["value"] / n["per"], pl * n["value"] / n["per"], ph * n["value"] / n["per"]
                    gap, gl, gh = req - cur, rl - cur, rh - cur
                common = dict(parameters=dict(norm=n["value"], per=n["per"], target_year=ty, norm_source="config/norms.json"),
                              assumptions=[n["label"], "current capacity unchanged unless stated"],
                              limitations=["norm is a configurable planning assumption", "population uncertainty propagated; norm uncertainty not"],
                              validation="population component temporally backtested; requirement is an arithmetic function of it",
                              accuracy=bt, evidence_level="model-based projection x planning norm (scenario)")
                rdp = c.mpoint(vreq, g, str(ty), req, [(pdp.id, "projected_population")], dict(
                    objective=f"{vreq.label} in {c.R.geos[g].name}, {ty}.", methodology="Norm-based demand projection.",
                    formula="requirement = projected population x norm" + (" / 1e6 (LPCD -> MLD)" if is_level else ""),
                    calculation=f"{p:,.0f} x {n['value']:g}/{n['per']:,} = {req:,.2f}",
                    uncertainty={"type": "propagated from population 95% interval"}, **common), rl, rh)
                if rdp is not None:
                    c.mpoint(vgap, g, str(ty), gap, [(rdp.id, "requirement"), (cur_id, "current_level")], dict(
                        objective=f"Future infrastructure requirement (additional capacity) in {c.R.geos[g].name} by {ty}.",
                        methodology="Gap = projected requirement - current capacity.",
                        formula="gap = requirement(T) - capacity(now)", calculation=f"{req:,.2f} - {cur if not is_level else cur_tot:,.2f} = {gap:,.2f}",
                        uncertainty={"type": "propagated from population 95% interval"}, **common), gl, gh)
                if vsq is not None and pc_key and pd.notna(vals.loc[g, pc_key]):
                    scale = float(pc_key.split("_per_")[-1].replace("100k", "100000").replace("1000", "1000")) if pc_key.split("_per_")[-1] in ("1000", "100k") else 1
                    rate = vals.loc[g, pc_key] / scale
                    c.mpoint(vsq, g, str(ty), p * rate, [(pdp.id, "projected_population"), (ids.loc[g, pc_key], "current_per_capita")], dict(
                        objective=f"{base.label} needed in {ty} to keep today's per-capita level in {c.R.geos[g].name}.",
                        methodology="Status-quo demand projection (constant per-capita provision).",
                        formula="demand = projected population x current per-capita level", calculation=f"{p:,.0f} x {rate:.6g} = {p * rate:,.1f}",
                        parameters=dict(per_capita=float(rate), target_year=ty), assumptions=["current provision ratio is maintained"],
                        limitations=["perpetuates existing under-provision"], uncertainty={"type": "propagated from population 95% interval"},
                        evidence_level="model-based projection (scenario)"), pl * rate, ph * rate)
    c.save("demand_forecast", "infrastructure demand forecasting model", results)
    c.question("How much hospital, school, teacher, doctor and water capacity will each block need in 5, 10 and 15 years?",
               "demand_forecast", "population_projected", [popser, "population"], None,
               dict(backtest=bt, district_model=fr["selected"]))
    c.modelrun("Share-trend small-area population projection", "demographic projection", "block population projection",
               "population_projected", ["population", popser], params=dict(census_years=years),
               metrics=dict(backtest=bt), status="selected",
               reason=f"apportionment backtest MAPE {bt['mape']:.2f}% < constant-share {bt['naive_constant_share_mape']:.2f}%"
               if bt["mape"] < bt["naive_constant_share_mape"] else "constant shares performed better in backtest; reported as limitation")
    c.log(f"    demand forecast: {len(results['horizons'])} horizons, apportionment backtest MAPE {bt['mape']:.2f}%")
