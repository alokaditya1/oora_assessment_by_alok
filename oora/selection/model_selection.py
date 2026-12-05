"""Task 6: automated statistical model selection for cross-sectional objectives.

select_model(df, y, candidates_X, objective) runs the 11 required steps:
  1 objective    2 dependent/independent variables (with collinearity screening)
  3-5 dataset characteristics: variable type, distribution, sample size, missingness
  6 assumption tests (via each model's diagnostics)   7 eligible methodologies (rule table)
  8 fit and compare candidates out of sample         9 select by validation metric
  10 outputs with uncertainty                        11 documented rationale incl. rejections
The engine can refuse to predict: if no candidate beats the mean-only benchmark out of sample, no
model is selected and the reason is recorded.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from oora.stats import regression as rg


def variable_type(y: pd.Series) -> str:
    v = y.dropna()
    if v.nunique() == 2:
        return "binary"
    if (v >= 0).all() and np.allclose(v, v.round()) and v.max() > 2:
        return "count"
    if (v > 0).all():
        return "continuous_positive"
    return "continuous"


def screen_predictors(df, y, X, max_k=None, r_max=0.85) -> tuple[list[str], list[dict]]:
    """Keep predictors with full data; drop near-duplicates (|r| > r_max), keeping the one more correlated with y."""
    notes = []
    X = [x for x in X if x in df and df[x].notna().mean() >= 0.9 and df[x].std() > 0]
    corr_y = {x: abs(df[[x, y]].dropna().corr().iloc[0, 1]) for x in X}
    X = sorted(X, key=lambda x: -corr_y[x])
    keep = []
    for x in X:
        clash = [k for k in keep if abs(df[[x, k]].dropna().corr().iloc[0, 1]) > r_max]
        if clash:
            notes.append(dict(variable=x, action="dropped", reason=f"|r| > {r_max} with {clash[0]} (redundant, would inflate VIF)"))
        else:
            keep.append(x)
    n = df[[y] + keep].dropna().shape[0]
    max_k = max_k or max(1, n // 10)
    if len(keep) > max_k:
        for x in keep[max_k:]:
            notes.append(dict(variable=x, action="dropped", reason=f"events-per-variable rule: n={n} supports at most {max_k} predictors"))
        keep = keep[:max_k]
    return keep, notes


def select_model(df: pd.DataFrame, y: str, X: list[str], objective: str, labels: dict | None = None) -> dict:
    labels = labels or {}
    rec = dict(objective=objective, dependent=y, dependent_label=labels.get(y, y))
    d0 = df[[y] + [x for x in X if x in df]]
    rec["missingness"] = {c: int(d0[c].isna().sum()) for c in d0.columns}
    Xs, notes = screen_predictors(df, y, X)
    rec["predictor_screening"] = notes
    rec["independents"] = Xs
    d = df[[y] + Xs].dropna()
    n = len(d)
    vt = variable_type(d[y])
    sk = float(stats.skew(d[y])) if n > 2 else None
    sw = float(stats.shapiro(d[y]).pvalue) if n >= 3 else None
    rec["data_profile"] = dict(n=n, variable_type=vt, skewness=sk, shapiro_p=sw, n_predictors=len(Xs),
                               obs_per_predictor=round(n / max(1, len(Xs)), 1))
    cands, rejected = [], []

    def reject(name, reason):
        rejected.append(dict(model=name, reason=reason))

    if not Xs:
        rec.update(status="no_model", reason="no usable predictors after screening", candidates=[], rejected=rejected)
        return rec
    if vt == "binary":
        reject("OLS (linear probability model)", "binary outcome: predictions outside [0,1] and heteroscedastic by construction")
        reject("Poisson / Negative Binomial", "outcome is not a count")
        cands.append(rg.logistic(d, y, Xs))
    elif vt == "count":
        reject("OLS", "count outcome: OLS ignores the mean-variance relationship and can predict negative counts")
        cm = rg.count_models(d, y, Xs)
        for k in ("poisson", "negative_binomial"):
            c = cm[k]
            c.update(dependent=y, independents=Xs, n=n, status="fitted")
            cands.append(c)
        rec["count_model_rationale"] = cm["rationale"]
    else:
        o = rg.ols(d, y, Xs)
        cands.append(o)
        if len(Xs) >= 2:
            for kind in ("ridge", "lasso", "elasticnet"):
                cands.append(rg.penalised(d, y, Xs, kind))
        else:
            reject("Ridge / Lasso / Elastic Net", "single predictor: penalisation has nothing to select or stabilise")
        top = Xs[0]
        p2 = rg.polynomial(d, y, top, 2)
        if p2.get("status") == "fitted" and p2["coefficients"].get(f"{top}^2", {}).get("p", 1) < 0.05:
            cands.append(p2)
        else:
            reject(f"Polynomial (degree 2) in {top}", "quadratic term not significant (p >= 0.05): no evidence of curvature")
        if vt == "continuous_positive" and sk is not None and sk > 1:
            cands.append(rg.glm_gamma(d, y, Xs))
            dl = d.assign(**{f"log_{y}": np.log(d[y])})
            lo = rg.ols(dl, f"log_{y}", Xs, name=f"Log-linear OLS log({y})")
            if lo.get("status") == "fitted":
                yhat_raw = np.exp(lo["_data"][f"log_{y}"] - lo["_model"].resid)
                lo["note"] = "fitted on log scale; out-of-sample metrics are on the log scale and not comparable with level models"
                lo["comparable"] = False
            cands.append(lo)
        else:
            reject("Gamma GLM / log-linear", "outcome not strictly positive and right-skewed (skew <= 1)")
    def score(c):
        oos = c.get("out_of_sample") or {}
        if vt == "binary":
            return oos.get("auc") or 0
        return -(oos.get("rmse") or np.inf)
    fitted = [c for c in cands if c.get("status", "fitted") == "fitted" and c.get("comparable", True)]
    for c in cands:
        if c.get("status") == "rejected":
            reject(c.get("family"), c.get("reason"))
    viable = []
    for c in fitted:
        oos = c.get("out_of_sample") or {}
        if vt != "binary" and (oos.get("r2_oos") is None or oos["r2_oos"] <= 0):
            reject(c.get("family"), f"out-of-sample R2 = {oos.get('r2_oos')}: no better than predicting the mean")
            continue
        if vt == "binary" and (oos.get("auc") or 0) <= 0.6:
            reject(c.get("family"), f"cross-validated AUC = {oos.get('auc')}: little discriminative ability")
            continue
        viable.append(c)
    rec["candidates"] = [_strip(c) for c in cands]
    rec["rejected"] = rejected
    if not viable:
        rec.update(status="no_model", reason="every candidate failed validation; the system declines to produce predictions for this objective")
        return rec
    best = max(viable, key=score)
    simple_order = ["OLS", "Logistic regression", "Poisson GLM (log link)", "Ridge", "Elastic Net", "Lasso"]
    for fam in simple_order:
        alt = next((c for c in viable if c.get("family") == fam), None)
        if alt is not None and abs(score(alt) - score(best)) <= 0.02 * abs(score(best)):
            if alt is not best:
                rec["parsimony_note"] = f"{fam} chosen over {best.get('family')}: within 2% of the best validation score and simpler"
            best = alt
            break
    rec.update(status="selected", selected=_strip(best), _selected_obj=best,
               rationale=_rationale(best, viable, vt))
    return rec


def _strip(c):
    return {k: v for k, v in c.items() if not k.startswith("_")}


def _rationale(best, viable, vt):
    oos = best.get("out_of_sample", {})
    metric = f"cross-validated AUC {oos.get('auc'):.3f}" if vt == "binary" else f"out-of-sample RMSE {oos.get('rmse'):.4g} (R2_oos {oos.get('r2_oos'):.3f})"
    v = best.get("violations") or []
    return (f"{best.get('family')} selected for a {vt} outcome: best {metric} among {len(viable)} validated candidates. "
            + (f"Assumption issues handled: {'; '.join(v)}." if v else "No major assumption violations detected."))
