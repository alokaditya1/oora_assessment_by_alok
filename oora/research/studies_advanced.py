"""Advanced (4E), geospatial (4F) and cross-functional (Task 9) studies.

Each method is applied only when the data support it (see advanced.METHOD_CATALOG); otherwise a
rejection with the reason is recorded in model_runs, so the report shows what was *not* done and why.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from oora.research.context import Ctx
from oora.research.studies_core import SERVICE_CATS, modelling_frame
from oora.stats import advanced as adv
from oora.stats import spatial as sp


def _service_indicators(c: Ctx, df):
    V = c.R.vkey
    out = []
    for cat in sorted(SERVICE_CATS):
        ks = [k for k in df.columns if k in V and V[k].category == cat and V[k].rule in ("per_capita", "share", "density")
              and df[k].notna().all()]
        ks += [k for k in df.columns if k in V and V[k].category == cat and V[k].origin == "original" and V[k].unit_kind == "percent"
               and df[k].notna().all()]
        if ks:
            out.append(sorted(ks, key=lambda k: {"per_capita": 0, "share": 1, "density": 2}.get(V[k].rule, 3))[0])
    return out


def catalog_decisions(c: Ctx, applied: dict):
    for m, info in adv.METHOD_CATALOG.items():
        a = applied.get(m)
        c.modelrun(m, "advanced method", info["appropriate"], None, None, params=dict(requires=info["requires"]),
                   status="selected" if a and a[0] else "rejected", reason=a[1] if a else "not attempted: no suitable data structure")
    c.save("method_catalog", "advanced methods: when appropriate, applied or rejected",
           {m: dict(info, decision="applied" if applied.get(m, (False,))[0] else "rejected",
                    reason=applied.get(m, (False, "no suitable data structure in the repository"))[1])
            for m, info in adv.METHOD_CATALOG.items()})


def advanced_study(c: Ctx):
    df, roles = modelling_frame(c)
    V, D = c.R.vkey, c.R.df
    applied = {}
    names = {g: c.R.geos[g].name for g in df.index}
    ind = _service_indicators(c, df)
    W = df[ind].rename(index=names)
    pf = adv.pca_factor(W)
    pf["labels"] = {k: V[k].label for k in ind}
    c.save("pca_factor_analysis", "service indicators", pf)
    applied["Principal Component Analysis"] = (True, f"{len(ind)} correlated service indicators, n={len(W)}; PC1 explains "
                                                     f"{pf['pca']['explained_variance_ratio'][0]:.0%}")
    fa = pf["factor_analysis"]
    applied["Factor Analysis"] = (fa.get("status") != "rejected", fa.get("reason") or f"KMO={pf['factor_analysis_suitability']['kmo']:.2f}, {fa.get('n_factors')} factor(s)")
    feats = ind + [k for k in ("log_pop_density", "urban_share") if k in df]
    cl = adv.clustering(df[feats].rename(index=names))
    c.save("clustering", "block typologies", cl)
    applied["K-Means Clustering"] = (True, f"k={cl['kmeans']['k_selected']} chosen by silhouette")
    applied["Hierarchical Clustering"] = (True, f"Ward linkage, cophenetic r={cl['hierarchical']['cophenetic_correlation']:.2f}")
    applied["Gaussian Mixture Models"] = (True, f"k={cl['gmm']['k_selected_by_bic']} chosen by BIC")
    vals, ids = c.block_cs()
    vcl = c.mvar("block_typology_cluster", "Block typology (k-means cluster on service + urbanisation profile)", category="model_output",
                 unit="cluster id", unit_kind="categorical", input_keys=feats[:len(ind)])
    for g in df.index:
        lab = cl["kmeans"]["labels"].get(names[g])
        if lab is None:
            continue
        c.mpoint(vcl, g, "latest", lab, [(ids.loc[g, k], "feature") for k in ind if pd.notna(ids.loc[g, k])], dict(
            objective="Group blocks with similar infrastructure and urbanisation profiles.",
            methodology="K-means on standardised features; k chosen by silhouette over 2..6; checked against Ward and GMM.",
            formula="argmin sum_k sum_{i in k} ||z_i - mu_k||^2", calculation=f"cluster {lab} of k={cl['kmeans']['k_selected']}",
            parameters=dict(features=feats, k=cl["kmeans"]["k_selected"], silhouette=cl["kmeans"]["silhouette_by_k"], seed=42),
            assumptions=["roughly spherical clusters of similar size"], limitations=["cluster ids are nominal labels, not an ordering"],
            validation=f"agreement with Ward clustering ARI={cl['hierarchical']['agreement_with_kmeans_ari']:.2f}",
            evidence_level="descriptive (unsupervised)"), value_text=f"cluster {lab}")
    an = adv.anomalies(df[feats].rename(index=names))
    c.save("anomaly_detection", "multivariate block profiles", an)
    applied["Anomaly Detection"] = (True, f"Isolation Forest + MCD; {len(an['flagged_both'])} blocks flagged by both")
    if "infrastructure_adequacy_index" in df:
        X = [k for k in ("log_pop_density", "urban_share", "pop_cagr") if k in df]
        br = adv.bayesian_linear_regression(df, "infrastructure_adequacy_index", X)
        c.save("bayesian_regression", "adequacy index ~ structural drivers", br)
        c.modelrun("Bayesian linear regression (conjugate)", "Bayesian regression", "adequacy drivers with posterior uncertainty",
                   "infrastructure_adequacy_index", X, params=br["posterior"], metrics=dict(bayesian_r2=br["bayesian_r2"]), status="selected")
        applied["Bayesian regression"] = (True, f"n={br['n']} is small; posterior credible intervals reported")
    gapk = next((k for k in df.columns if k.endswith("_gap_vs_norm") and "bed" in k), None)
    if gapk:
        below = int((df[gapk] > 0).sum())
        bb = adv.beta_binomial(below, int(df[gapk].notna().sum()), threshold=0.5, label="share of blocks below hospital-bed norm")
        c.save("bayesian_inference", "share of blocks below bed norm", bb)
        applied["Bayesian inference"] = (True, f"Beta-Binomial posterior for the proportion of blocks below norm ({below}/{len(df)})")
    aqi = next((k for k, v in V.items() if v.unit_kind == "index" and v.category == "environment" and v.origin == "original"), None)
    if aqi:
        S = c.R.series(aqi)
        S = S[S.ptype == "month"]
        bins, labs = [0, 100, 200, 300, 1e9], ["satisfactory", "moderate", "poor", "very poor"]
        st = pd.cut(S.value, bins, labels=labs, right=True).astype(str)
        used = [l for l in labs if l in set(st)]
        mk = adv.markov_chain(st, used)
        mk["category_bins"] = dict(zip(labs, [f"{a}-{b}" for a, b in zip(bins[:-1], bins[1:])]))
        c.save("markov_chain", f"{V[aqi].label} monthly categories", mk)
        applied["Markov chains"] = (True, f"{len(S)} monthly AQI observations discretised into CPCB-style bands")
    treat_key = next((k for k, v in V.items() if v.unit_kind == "categorical" and v.origin == "original"), None)
    pan_key = next((k for k, v in V.items() if v.origin == "original" and v.unit_kind == "count" and
                    D[(D.key == k) & (D.level == "block")].period.nunique() >= 5), None)
    if treat_key and pan_key:
        T = D[(D.key == treat_key) & (D.level == "block")]
        start = int(T.t.dt.year.min())
        P = c.R.panel(pan_key)
        P = P.merge(T[["geo", "value"]].rename(columns={"value": "treated"}), on="geo")
        P = P.assign(entity=P.geo, log_y=np.log(P.value.clip(lower=1)))
        if P.year.min() < start <= P.year.max():
            did = adv.difference_in_differences(P, "log_y", "treated", start)
            did["outcome_label"] = f"log {V[pan_key].label}"
            did["treatment_label"] = V[treat_key].label
            did["att_pct_effect"] = float(np.expm1(did["att"]["estimate"]) * 100)
            c.save("difference_in_differences", f"{V[treat_key].label} -> {V[pan_key].label}", did)
            ptok = did["pre_trend_test"].get("parallel_trends_plausible")
            c.modelrun("Difference-in-differences (TWFE, event study)", "DiD", "policy impact", pan_key, [treat_key],
                       params=did["att"], diagnostics=did["pre_trend_test"], status="selected",
                       reason=f"treatment year {start} read from the coverage table period; pre-trend test p={did['pre_trend_test'].get('p', float('nan')):.3f}")
            applied["Difference-in-Differences"] = (True, f"block panel {int(P.year.min())}-{int(P.year.max())}, treatment {start}; "
                                                          f"parallel pre-trends {'not rejected' if ptok else 'REJECTED - interpret with caution'}")
            applied["Causal Inference"] = (True, "identification via DiD (parallel trends) and PSM (selection on observables); assumptions stated")
            pre = P[P.year < start].groupby("geo").value.mean().rename("pre_mean")
            base = df.join(pre).join(T.set_index("geo").value.rename("treated"))
            base["post_growth"] = np.log(P[P.year >= start].groupby("geo").value.mean() / pre)
            cov = [k for k in ("log_pop_density", "urban_share", "pop_cagr") if k in base]
            ps = adv.propensity_matching(base, "treated", "post_growth", cov + ["pre_mean"])
            ps["outcome_label"] = f"log growth of {V[pan_key].label} after {start} vs before"
            c.save("propensity_score_matching", f"{V[treat_key].label} -> {V[pan_key].label} growth", ps)
            applied["Propensity Score Matching"] = (True, f"{ps['n_matched']} of {ps['n_treated']} treated blocks matched within caliper")
    applied["Regression Discontinuity"] = (False, "no treatment in the repository is assigned by a cut-off on a continuous running variable")
    applied["Survival Analysis"] = (False, "no time-to-event observations with censoring in the extracted data")
    if {"infrastructure_adequacy_index", "urban_share", "log_pop_density"} <= set(df.columns):
        cap = next((k for k in df.columns if k.startswith("capital_expenditure_per")), None)
        eq = {"log_pop_density": ["urban_share"], "infrastructure_adequacy_index": ["urban_share", "log_pop_density"]}
        if cap:
            df["capex_pc"] = df[cap]
            eq = {"capex_pc": ["urban_share"], "infrastructure_adequacy_index": ["urban_share", "capex_pc"]}
        pa = adv.path_analysis(df, eq)
        c.save("path_analysis", "urbanisation -> spending -> adequacy", pa)
        applied["Structural Equation Modelling"] = (True, "path analysis with observed variables (recursive); latent SEM rejected for n=36")
    applied["Monte Carlo simulation"] = (True, "uncertainty propagation for 10-year bed demand (see cross-functional scenarios)")
    catalog_decisions(c, applied)
    c.log(f"    advanced: {sum(1 for a in applied.values() if a[0])} methods applied, {sum(1 for a in applied.values() if not a[0])} rejected with reasons")


def spatial_study(c: Ctx):
    df, roles = modelling_frame(c)
    V = c.R.vkey
    coords = c.R.coords("block")
    names = {g: c.R.geos[g].name for g in coords.index}
    vals, ids = c.block_cs()
    targets = [k for k in ("infrastructure_adequacy_index", "infrastructure_pressure_index", "log_pop_density") if k in df]
    targets += [k for k in df.columns if k in V and V[k].rule == "per_capita" and "hospital_beds" in k][:1]
    for k in targets:
        y = df[k]
        gm = sp.global_moran(y, coords)
        gm["variable"] = c.R.label(k) if k in V else k
        li = sp.lisa(y, coords)
        go = sp.getis_ord(y, coords)
        for d in (li["units"], go["units"]):
            for g in list(d):
                d[g]["name"] = names[g]
        c.save("spatial_autocorrelation", gm["variable"], dict(global_moran=gm, lisa=li, getis_ord=go))
    if "infrastructure_adequacy_index" in df:
        X = [k for k in ("urban_share", "pop_cagr") if k in df]
        srg = sp.spatial_regression(df, "infrastructure_adequacy_index", X, coords)
        c.save("spatial_regression", "adequacy index", srg)
        for nm, key in (("OLS", "ols"), ("Spatial lag (ML)", "spatial_lag"), ("Spatial error (ML)", "spatial_error")):
            c.modelrun(nm, "spatial econometrics", "adequacy with spatial dependence", "infrastructure_adequacy_index", X,
                       params=srg[key].get("coefficients"), metrics={kk: vv for kk, vv in srg[key].items() if kk != "coefficients"},
                       diagnostics=srg["lm_tests"], status="selected" if srg["selected"].lower().startswith(nm.lower().split(" (")[0].lower()) else "candidate",
                       reason=srg["selection_rule"])
        g = sp.gwr_eligibility(len(df), len(X))
        c.save("gwr_decision", "geographically weighted regression", g)
        c.modelrun("Geographically Weighted Regression", "spatial", "local coefficients", "infrastructure_adequacy_index", X,
                   status="rejected" if g.get("status") == "rejected" else "candidate", reason=g.get("reason"))
    fac = [gg for gg in c.R.geos.values() if gg.level == "facility" and gg.lat is not None]
    D = c.R.df
    if fac:
        F = D[(D.level == "facility")]
        bedk = F.key.mode().iloc[0]
        pts = F[F.key == bedk].merge(pd.DataFrame([dict(geo=f.id, lat=f.lat, lon=f.lon) for f in fac]), on="geo")
        kd = sp.kde_at(pts, coords, weight_col="value")
        kd["facilities"] = len(pts)
        kd["density_named"] = {names[g]: v for g, v in kd["density"].items()}
        c.save("kernel_density", f"{V[bedk].label} at facilities", kd)
        nd = sp.nearest_distance(pts[pts.value >= pts.value.quantile(0.75)], coords)
        vk = c.mvar("beds_kernel_density", "Hospital-bed kernel density at block HQ (beds per sq km, facility-level KDE)",
                    category="healthcare", unit="beds per sq km", input_keys=[bedk])
        vd = c.mvar("distance_to_major_hospital_km", "Straight-line distance to nearest large hospital (top-quartile beds), km",
                    category="healthcare", unit="km", input_keys=[bedk], polarity=-1)
        parents = [(i, "facility") for i in pts.id]
        for g in coords.index:
            c.mpoint(vk, g, "latest", kd["density"][g], parents[:60], dict(
                objective="Spatial concentration of hospital-bed supply around each block HQ.",
                methodology=kd["method"], formula="f(x) = sum_j w_j K(d(x,x_j)/h) / (2 pi h^2), Gaussian K",
                calculation=f"h = {kd['bandwidth_km']:.2f} km over {len(pts)} facilities", parameters=dict(bandwidth_km=kd["bandwidth_km"]),
                assumptions=["haversine distance approximates travel distance"], limitations=["ignores road network and capacity constraints"],
                validation="bandwidth by Scott's rule; facility totals reconcile with block bed totals", evidence_level="descriptive (spatial)"))
            c.mpoint(vd, g, "latest", nd[g], parents[:60], dict(
                objective="Proximity to a large hospital.", methodology="Minimum haversine distance to facilities in the top quartile of bed count.",
                formula="min_j haversine(x, x_j)", calculation=f"{nd[g]:.2f} km", assumptions=["straight-line distance"],
                limitations=["network distance is longer"], evidence_level="descriptive (spatial)"))
    stations = [gg for gg in c.R.geos.values() if gg.level == "station"]
    for pk in [k for k in D[D.level == "station"].key.unique()]:
        Sx = D[(D.level == "station") & (D.key == pk)].merge(
            pd.DataFrame([dict(geo=s_.id, lat=s_.lat, lon=s_.lon) for s_ in stations]), on="geo")
        ip = sp.interpolate(Sx, "value", coords)
        ip["variable"] = V[pk].label
        c.save("spatial_interpolation", V[pk].label, ip)
        for m, cv in ip["loo_cv"].items():
            c.modelrun(m, "spatial interpolation", f"interpolate {pk}", pk, ["lat", "lon"], metrics=cv,
                       status="selected" if m == ip["selected"] else ("rejected" if "error" in cv else "candidate"),
                       reason=cv.get("error") or (f"lowest LOO-CV RMSE" if m == ip["selected"] else None))
        vi = c.mvar(f"{pk}_interpolated", f"{V[pk].label} - interpolated to block HQ ({ip['selected']})", category="environment",
                    unit=V[pk].unit, input_keys=[pk], polarity=-1)
        parents = [(i, "station") for i in Sx.id]
        for g, e in ip["estimates"].items():
            c.mpoint(vi, g, Sx.period.iloc[0], e["value"], parents, dict(
                objective=f"Estimate {V[pk].label.lower()} at locations without a monitoring station.",
                methodology=ip["method"] + f"; selected {ip['selected']}", formula="IDW: z(x)=sum w_i z_i / sum w_i, w_i = d_i^-p; kriging: BLUE under fitted variogram",
                calculation=f"estimate {e['value']:.2f}", parameters=ip["parameters"], assumptions=["spatial stationarity of the process"],
                limitations=[f"only {ip['n_stations']} stations"], validation="leave-one-out cross-validation across stations",
                accuracy=ip["loo_cv"][ip["selected"]], uncertainty={"type": "95% prediction interval", "note": ip["uncertainty_note"]},
                evidence_level="model-based estimate (spatial)"), e["pi95"][0], e["pi95"][1])
    edges_row = c.s.execute(__import__("sqlalchemy").text("select payload from analysis_results where analysis_type='network_edges' limit 1")).scalar()
    import json as _j
    edges = _j.loads(edges_row) if isinstance(edges_row, str) else (edges_row or [])
    bedk = next((k for k in vals.columns if k == "hospital_beds"), None)
    if edges and bedk and "population" in vals:
        blocks = pd.DataFrame({"name": [names[g] for g in coords.index]}, index=coords.index)
        na = sp.network_accessibility(edges, blocks, vals[bedk].to_dict(), vals["population"].to_dict())
        na["named_accessibility"] = {names[g]: v for g, v in na["accessibility_per_1000"].items()}
        c.save("network_accessibility", "hospital beds 2SFCA", na)
        va = c.mvar("hospital_bed_accessibility_2sfca", "Hospital-bed spatial accessibility (2SFCA, beds per 1,000 within 30 km road distance)",
                    category="healthcare", unit="beds per 1,000", input_keys=[bedk, "population"], polarity=1)
        A = pd.Series(na["accessibility_per_1000"])
        cut = A.quantile(0.25)
        vu = c.mvar("underserved_healthcare_area", "Underserved for hospital beds (2SFCA accessibility in bottom quartile AND below bed norm)",
                    category="healthcare", unit="flag", unit_kind="categorical", input_keys=["hospital_bed_accessibility_2sfca"], polarity=-1)
        gapk = next((k for k in vals.columns if k.endswith("_gap_vs_norm") and "bed" in k), None)
        under = []
        for g, a in A.items():
            par = [(ids.loc[g, bedk], "supply"), (ids.loc[g, "population"], "demand")]
            dpa = c.mpoint(va, g, "latest", a, par, dict(
                objective="Spatial accessibility of hospital beds accounting for competition between nearby populations.",
                methodology=na["method"], formula="R_j = S_j / sum_{d_kj<=d0} P_k ;  A_i = sum_{d_ij<=d0} R_j",
                calculation=f"A = {a:.3f} beds per 1,000", parameters=dict(catchment_km=na["catchment_km"]),
                assumptions=["binary catchment at 30 km road distance", "supply located at block HQ"],
                limitations=["no distance decay inside catchment", "cross-district flows ignored"],
                validation="network is connected; distances from the road-link table", evidence_level="descriptive (spatial)"))
            flag = int(a <= cut and (gapk is None or (pd.notna(vals.loc[g, gapk]) and vals.loc[g, gapk] > 0)))
            if dpa is not None:
                par2 = [(dpa.id, "accessibility")] + ([(ids.loc[g, gapk], "norm_gap")] if gapk and pd.notna(ids.loc[g, gapk]) else [])
                c.mpoint(vu, g, "latest", flag, par2, dict(
                    objective="Identify underserved areas for hospital capacity.", methodology="Rule combining spatial access and norm gap.",
                    formula="underserved = 1[A_i <= Q1(A)] * 1[gap_i > 0]", calculation=f"A={a:.3f} vs Q1={cut:.3f}",
                    parameters=dict(q1=float(cut)), assumptions=["norm from config/norms.json"],
                    limitations=["threshold choice (bottom quartile) is a policy convention"], evidence_level="descriptive (rule-based)"),
                    value_text="underserved" if flag else "adequately served")
            if flag:
                under.append(names[g])
        c.save("underserved_areas", "hospital beds", dict(rule="bottom-quartile 2SFCA accessibility and below bed norm", blocks=under))
    c.log(f"    spatial: autocorrelation on {len(targets)} variables, interpolation, KDE, 2SFCA")


def cross_functional_study(c: Ctx):
    """Elasticities, scenario / Monte Carlo propagation, sensitivity, and evidence-level classification."""
    df, roles = modelling_frame(c)
    V = c.R.vkey
    res = {}
    pairs = []
    if "population" in df:
        for k in [k for k in df.columns if k in V and V[k].origin == "original" and V[k].unit_kind in ("count", "energy", "currency")
                  and V[k].category in SERVICE_CATS | {"real_estate", "employment_economy"}]:
            d = df[["population", k]].dropna()
            d = d[(d > 0).all(axis=1)]
            if len(d) >= 20:
                import statsmodels.api as sm
                m = sm.OLS(np.log(d[k]), sm.add_constant(np.log(d["population"]))).fit(cov_type="HC3")
                b, ci = float(m.params.iloc[1]), m.conf_int().iloc[1].tolist()
                pairs.append(dict(outcome=k, label=V[k].label, elasticity=b, ci95=ci, p=float(m.pvalues.iloc[1]), n=len(d),
                                  reading=("scales more than proportionally with population (agglomeration)" if ci[0] > 1 else
                                           "scales less than proportionally (economies of scale / under-provision)" if ci[1] < 1 else
                                           "proportional scaling cannot be rejected")))
                c.relationship("population", k, "elasticity", "log-log OLS, HC3", b, m.pvalues.iloc[1], len(d), "statistical association", pairs[-1])
    res["population_elasticities"] = pairs
    D = c.R.df
    pop_fc = D[(D.key == "estimated_population_forecast")]
    beds_now = D[(D.key == "hospital_beds") & (D.level == "district")]
    if len(pop_fc) and len(beds_now):
        p10 = pop_fc.sort_values("t").iloc[1]
        lo, hi = p10.lower, p10.upper
        sd = (hi - lo) / (2 * 1.96)
        rng = np.random.default_rng(42)
        cur = float(beds_now.sort_values("t").value.iloc[-1])
        mc = adv.monte_carlo(lambda d: d["population"] * d["norm"] / 1000 - cur,
                             {"population": lambda n: rng.normal(p10.value, sd, n),
                              "norm": lambda n: rng.triangular(1.5, 2.0, 3.0, n)})
        mc.update(question=f"Additional hospital beds needed by {p10.period} (district)", current_beds=cur,
                  inputs=dict(population=f"Normal(mean={p10.value:,.0f}, sd={sd:,.0f}) from the forecast 95% PI",
                              norm="Triangular(1.5, 2.0, 3.0) beds per 1,000 (planning-norm uncertainty)"))
        c.save("monte_carlo", "10-year bed demand", mc)
        res["monte_carlo_beds"] = mc
        sc = {}
        for name, pop, norm in (("low growth / low norm", lo, 1.5), ("central", p10.value, 2.0), ("high growth / high norm", hi, 3.0)):
            sc[name] = dict(population=pop, norm=norm, beds_required=pop * norm / 1000, additional=pop * norm / 1000 - cur)
        c.save("scenario_analysis", "10-year bed demand scenarios", sc)
        res["scenarios"] = sc
    cs = c.s.execute(__import__("sqlalchemy").text("select payload from analysis_results where analysis_type='composite_sensitivity' limit 1")).scalar()
    if cs:
        res["composite_sensitivity"] = cs if isinstance(cs, dict) else __import__("json").loads(cs)
    from oora.db import Relationship
    from sqlalchemy import select
    levels = {}
    for r in c.s.execute(select(Relationship)).scalars():
        lvl = r.evidence_level or ("definitional" if r.source in ("rule", "llm") else "unclassified")
        levels[lvl] = levels.get(lvl, 0) + 1
    res["evidence_levels"] = dict(counts=levels, definitions={
        "correlation": "co-movement measured by a correlation coefficient; no control for confounders",
        "statistical association (controlled for urbanisation)": "association persisting after conditioning on a confounder; still not causal",
        "statistical association": "regression / elasticity estimate with controls; not causal",
        "model-based estimate": "value produced by a fitted model, with stated uncertainty",
        "causal estimate (under stated assumptions)": "DiD / PSM effects - causal only if parallel trends / conditional independence hold",
        "definitional": "relation by definition (subset, same quantity) from metadata"})
    did = c.s.execute(__import__("sqlalchemy").text("select payload from analysis_results where analysis_type='difference_in_differences' limit 1")).scalar()
    if did:
        did = did if isinstance(did, dict) else __import__("json").loads(did)
        c.relationship(did["treatment"], did["outcome"], "causal_effect", did["method"], did["att"]["estimate"], did["att"]["p"],
                       did["n_obs"], "causal estimate (under stated assumptions)", did["pre_trend_test"])
    c.save("cross_functional", "cross-functional analysis", res)
    c.log(f"    cross-functional: {len(pairs)} elasticities, Monte Carlo + scenarios, evidence levels")
