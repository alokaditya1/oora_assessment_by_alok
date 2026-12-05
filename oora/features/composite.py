"""Composite indicators: Infrastructure Adequacy Index (equal and PCA weights) and Infrastructure Pressure Index.

Components are selected automatically: one normalised (0-100, polarity-oriented) service indicator per
infrastructure category, with full block coverage, preferring per-capita measures, then coverage
percentages, then densities. Weighting sensitivity is reported (rank correlation and leave-one-out).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.decomposition import PCA

from oora.db import AnalysisResult

SERVICE_CATS = ["healthcare", "education", "roads", "transport_mobility", "water_sewage", "electricity_energy",
                "public_safety", "social_infrastructure"]
PREF = {"per_capita": 0, "": 1, "share": 2, "density": 3}


def build_composites(eng, F: pd.DataFrame):
    M = F[(F.rule == "minmax") & (F.level == "block")]
    if M.empty:
        return
    nblocks = F[F.level == "block"].geo.nunique()
    comps = []
    for cat in SERVICE_CATS:
        cand = []
        for key, g in M[M.category == cat].groupby("key"):
            base = eng.var(key[: -len("_norm100")])
            if base is None or g.geo.nunique() < nblocks:
                continue
            rule = base.rule or ""
            if rule not in PREF:
                continue
            cand.append((PREF[rule], key, g))
        if cand:
            cand.sort(key=lambda x: (x[0], x[1]))
            comps.append(cand[0])
    if len(comps) < 3:
        eng.log("    composite: fewer than 3 categories with complete normalised indicators - index not built")
        return
    X = pd.DataFrame({key: g.set_index("geo").value for _, key, g in comps}).dropna()
    ids = pd.DataFrame({key: g.set_index("geo").id for _, key, g in comps}).loc[X.index]
    keys = list(X.columns)
    labels = [eng.var(k).label for k in keys]
    k = len(keys)
    w_eq = np.repeat(1 / k, k)
    Z = (X - X.mean()) / X.std(ddof=1)
    pca = PCA(n_components=min(k, len(X) - 1)).fit(Z.values)
    load = pca.components_[0]
    load = load if load.sum() >= 0 else -load
    w_pca = np.abs(load) / np.abs(load).sum()
    idx_eq = X.values @ w_eq
    idx_pca = X.values @ w_pca
    rho, _ = stats.spearmanr(idx_eq, idx_pca)
    loo = {}
    for j, kk in enumerate(keys):
        wj = np.delete(w_eq, j)
        wj = wj / wj.sum()
        loo[eng.var(kk).label] = float(stats.spearmanr(idx_eq, np.delete(X.values, j, axis=1) @ wj)[0])
    period = "latest"
    years = sorted({str(int(y)) for y in F[F.id.isin(ids.values.ravel())].year.dropna()})
    if years:
        period = years[-1]
    sens = dict(components=labels, keys=keys, weights_equal=w_eq.tolist(), weights_pca=w_pca.tolist(),
                pca_explained_variance_ratio=pca.explained_variance_ratio_.tolist(),
                spearman_equal_vs_pca=float(rho), leave_one_out_spearman=loo, n_blocks=len(X),
                component_years=years)
    eng.s.add(AnalysisResult(analysis_type="composite_sensitivity", name="Infrastructure Adequacy Index", payload=sens))
    common_assump = ["components are substitutable (compensatory aggregation)",
                     "min-max normalisation over observed blocks; each category weighted as stated",
                     "component indicators may refer to different years: " + ", ".join(years)]
    lim = [f"rank agreement between equal and PCA weights: Spearman {rho:.3f}",
           f"leave-one-component-out minimum rank correlation: {min(loo.values()):.3f}",
           "relative index: comparable only within this set of blocks"]
    variants = [("infrastructure_adequacy_index", "Infrastructure Adequacy Index (equal weights, 0-100)", w_eq, "equal weights"),
                ("infrastructure_adequacy_index_pca", "Infrastructure Adequacy Index (PCA weights, 0-100)", w_pca,
                 f"first principal component loadings (explains {100 * pca.explained_variance_ratio_[0]:.1f}% of variance)")]
    adequacy_ids = {}
    for vkey, vlabel, w, wdesc in variants:
        nv = eng._newvar(vkey, vlabel, category="composite", unit="score 0-100", unit_kind="index", rule="composite_index",
                         input_keys=keys, polarity=1, description="Composite of normalised service-level indicators")
        if nv is None:
            continue
        for geo in X.index:
            val = float(X.loc[geo].values @ w)
            parts = " + ".join(f"{wi:.3f}*{xi:.1f}" for wi, xi in zip(w, X.loc[geo].values))
            dp = eng._add(nv, int(geo), period, val, [(ids.loc[geo, kk], f"component:{eng.var(kk).label}") for kk in keys], dict(
                rule="composite_index",
                objective="Summarise relative adequacy of social and physical infrastructure in one comparable score per block.",
                methodology=f"Composite indicator (OECD/JRC handbook approach): {k} normalised components, one per infrastructure category; weights = {wdesc}.",
                formula="I = sum_j w_j * score_j,  sum_j w_j = 1", calculation=f"{parts} = {val:.2f}",
                parameters=dict(components=labels, weights=[round(x, 4) for x in w]),
                assumptions=common_assump, limitations=lim, evidence_level="composite index (descriptive)",
                uncertainty={"type": "weighting sensitivity", "spearman_equal_vs_pca": round(float(rho), 3),
                             "note": "uncertainty reflects weighting choice; components themselves are deterministic"},
                validation="Weights sum to 1; recomputed from stored component scores; rank stability tested under PCA weights and leave-one-component-out.",
                recompute=dict(op="weighted_sum", weights=list(map(float, w)))), signature=f"{vkey}|{geo}|{period}")
            if dp is not None and vkey == "infrastructure_adequacy_index":
                adequacy_ids[int(geo)] = (dp.id, val)
    pk = eng.population_key(F)
    D = F[(F.key == f"{pk}_density") & (F.level == "block")]
    C = F[(F.key == f"{pk}_cagr") & (F.level == "block")]
    if D.empty or C.empty or not adequacy_ids:
        return
    D = D[D.year == D.year.max()].set_index("geo")
    C = C.assign(end=C.period.str[-4:]).sort_values("end").groupby("geo").tail(1).set_index("geo")
    common = [g for g in adequacy_ids if g in D.index and g in C.index]
    dens, gr = D.loc[common, "value"].astype(float), C.loc[common, "value"].astype(float)
    mm = lambda s: 100 * (s - s.min()) / (s.max() - s.min())
    nd, ng = mm(np.log(dens)), mm(gr)
    nv = eng._newvar("infrastructure_pressure_index", "Infrastructure Pressure Index (0-100, higher = more pressure)",
                     category="composite", unit="score 0-100", unit_kind="index", rule="composite_index",
                     input_keys=[f"{pk}_density", f"{pk}_cagr", "infrastructure_adequacy_index"], polarity=-1)
    if nv is None:
        return
    for g in common:
        a_id, a_val = adequacy_ids[g]
        val = (nd[g] + ng[g] + (100 - a_val)) / 3
        eng._add(nv, int(g), period, float(val), [(D.loc[g, "id"], "population_density"), (C.loc[g, "id"], "population_cagr"),
                                                  (a_id, "adequacy_index")], dict(
            rule="composite_index",
            objective="Identify blocks where demand growth and density meet low service adequacy (emerging infrastructure gaps).",
            methodology="Equal-weight composite of normalised log population density, normalised population CAGR and the adequacy deficit (100 - adequacy).",
            formula="P = (norm(ln density) + norm(CAGR) + (100 - Adequacy)) / 3",
            calculation=f"({nd[g]:.1f} + {ng[g]:.1f} + {100 - a_val:.1f}) / 3 = {val:.2f}",
            parameters=dict(weights=[1 / 3, 1 / 3, 1 / 3], density_transform="log"),
            assumptions=["growth, density and adequacy deficit contribute equally to pressure"],
            limitations=["descriptive prioritisation score, not a causal or forecast quantity"],
            evidence_level="composite index (descriptive)", recompute=dict(op="pressure")),
            signature=f"infrastructure_pressure_index|{g}|{period}")
