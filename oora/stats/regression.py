"""Task 4C: regression and econometric models with full diagnostics and out-of-sample validation.

Every fit returns a dict with: family, formula, n, coefficients (estimate, SE, p, 95% CI), in-sample fit
(R2, adj R2, AIC/BIC, pseudo-R2), out-of-sample metrics (k-fold / LOO MAE, RMSE, MAPE), diagnostics
(VIF, Breusch-Pagan, White, Durbin-Watson, Breusch-Godfrey, Jarque-Bera, Shapiro on residuals, Cook's
distance, overdispersion) and a list of assumption violations, so the model-selection engine can reject
models whose assumptions fail.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats
from sklearn.linear_model import ElasticNetCV, LassoCV, LogisticRegression, RidgeCV
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import KFold, LeaveOneOut, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from statsmodels.stats.diagnostic import acorr_breusch_godfrey, het_breuschpagan, het_white
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.stattools import durbin_watson, jarque_bera

warnings.filterwarnings("ignore")


def metrics(y, yhat) -> dict:
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    e = y - yhat
    nz = np.abs(y) > 1e-9
    return dict(mae=float(np.mean(np.abs(e))), rmse=float(np.sqrt(np.mean(e ** 2))),
                mape=float(np.mean(np.abs(e[nz] / y[nz])) * 100) if nz.any() else None,
                r2_oos=float(1 - np.sum(e ** 2) / np.sum((y - y.mean()) ** 2)) if np.var(y) > 0 else None)


def vif(X: pd.DataFrame) -> dict:
    Xc = sm.add_constant(X, has_constant="add")
    return {c: float(variance_inflation_factor(Xc.values, i)) for i, c in enumerate(Xc.columns) if c != "const"}


def _coef_table(res) -> dict:
    ci = res.conf_int()
    return {k: dict(estimate=float(res.params[k]), se=float(res.bse[k]), p=float(res.pvalues[k]),
                    ci95=[float(ci.loc[k, 0]), float(ci.loc[k, 1])]) for k in res.params.index}


def _cv_splits(n):
    return LeaveOneOut() if n <= 40 else KFold(5, shuffle=True, random_state=42)


def ols(df: pd.DataFrame, y: str, X: list[str], name=None, time_order=False) -> dict:
    d = df[[y] + X].dropna()
    n, k = len(d), len(X)
    out = dict(family="OLS", name=name or f"OLS {y} ~ {' + '.join(X)}", dependent=y, independents=X, n=n)
    if n < k + 5:
        return out | dict(status="rejected", reason=f"n={n} too small for {k} predictors (need >= k+5)")
    Xm = sm.add_constant(d[X])
    res = sm.OLS(d[y], Xm).fit()
    resid = res.resid
    diag = dict(vif=vif(d[X]) if k > 1 else {})
    bp = het_breuschpagan(resid, Xm)
    diag["breusch_pagan_p"] = float(bp[1])
    try:
        diag["white_p"] = float(het_white(resid, Xm)[1])
    except Exception:
        diag["white_p"] = None
    diag["durbin_watson"] = float(durbin_watson(resid))
    if time_order:
        diag["breusch_godfrey_p"] = float(acorr_breusch_godfrey(res, nlags=min(2, n // 5))[1])
    jb = jarque_bera(resid)
    diag["jarque_bera_p"] = float(jb[1])
    diag["shapiro_resid_p"] = float(stats.shapiro(resid).pvalue) if n >= 3 else None
    infl = res.get_influence()
    cooks = infl.cooks_distance[0]
    diag["max_cooks_distance"] = float(cooks.max())
    diag["influential_obs"] = [str(i) for i in d.index[cooks > 4 / n]]
    robust = None
    if diag["breusch_pagan_p"] < 0.05:
        rr = sm.OLS(d[y], Xm).fit(cov_type="HC3")
        robust = _coef_table(rr)
    yhat = np.empty(n)
    for tr, te in _cv_splits(n).split(d):
        r = sm.OLS(d[y].iloc[tr], Xm.iloc[tr]).fit()
        yhat[te] = r.predict(Xm.iloc[te])
    viol = []
    if diag["breusch_pagan_p"] < 0.05:
        viol.append("heteroscedasticity (Breusch-Pagan p<0.05): HC3 robust standard errors reported")
    if diag["jarque_bera_p"] < 0.05:
        viol.append("non-normal residuals (Jarque-Bera p<0.05): inference relies on large-sample approximation")
    if diag["vif"] and max(diag["vif"].values()) > 10:
        viol.append(f"multicollinearity (max VIF={max(diag['vif'].values()):.1f} > 10)")
    if time_order and diag.get("breusch_godfrey_p", 1) < 0.05:
        viol.append("residual autocorrelation (Breusch-Godfrey p<0.05)")
    return out | dict(status="fitted", formula=f"{y} ~ {' + '.join(X)}", coefficients=_coef_table(res),
                      robust_coefficients_hc3=robust, r2=float(res.rsquared), adj_r2=float(res.rsquared_adj),
                      aic=float(res.aic), bic=float(res.bic), f_p=float(res.f_pvalue),
                      in_sample=metrics(d[y], res.fittedvalues), out_of_sample=metrics(d[y], yhat),
                      cv="leave-one-out" if n <= 40 else "5-fold", diagnostics=diag, violations=viol,
                      _model=res, _data=d)


def polynomial(df, y, x, degree=2) -> dict:
    d = df[[y, x]].dropna().copy()
    for p in range(2, degree + 1):
        d[f"{x}^{p}"] = d[x] ** p
    r = ols(d, y, [x] + [f"{x}^{p}" for p in range(2, degree + 1)], name=f"Polynomial (deg {degree}) {y} ~ {x}")
    r["family"] = "Polynomial OLS"
    if r.get("status") == "fitted":
        r["note"] = "VIF between x and x^2 is structurally high; centring would reduce it without changing fit"
    return r


def penalised(df, y, X, kind="ridge") -> dict:
    d = df[[y] + X].dropna()
    n = len(d)
    if n < 10:
        return dict(family=kind, status="rejected", reason="n < 10")
    est = {"ridge": RidgeCV(alphas=np.logspace(-3, 3, 50)),
           "lasso": LassoCV(cv=min(5, n // 3), random_state=42, max_iter=50000),
           "elasticnet": ElasticNetCV(l1_ratio=[.1, .3, .5, .7, .9], cv=min(5, n // 3), random_state=42, max_iter=50000)}[kind]
    pipe = make_pipeline(StandardScaler(), est)
    pipe.fit(d[X], d[y])
    m = pipe[-1]
    yhat = cross_val_predict(make_pipeline(StandardScaler(), est), d[X], d[y], cv=_cv_splits(n))
    coefs = dict(zip(X, map(float, m.coef_)))
    return dict(family={"ridge": "Ridge", "lasso": "Lasso", "elasticnet": "Elastic Net"}[kind], dependent=y, independents=X, n=n,
                status="fitted", alpha=float(m.alpha_), l1_ratio=float(getattr(m, "l1_ratio_", 0) or 0),
                standardized_coefficients=coefs, selected=[k for k, v in coefs.items() if abs(v) > 1e-8],
                r2=float(pipe.score(d[X], d[y])), in_sample=metrics(d[y], pipe.predict(d[X])),
                out_of_sample=metrics(d[y], yhat), cv="nested: inner CV for penalty, outer " + ("LOO" if n <= 40 else "5-fold"),
                _model=pipe, _data=d)


def logistic(df, y, X) -> dict:
    d = df[[y] + X].dropna()
    n = len(d)
    out = dict(family="Logistic regression", dependent=y, independents=X, n=n)
    if d[y].nunique() != 2:
        return out | dict(status="rejected", reason="dependent variable is not binary")
    events = int(min(d[y].sum(), n - d[y].sum()))
    if events < 5 * len(X):
        out["warning"] = f"only {events} minority-class events for {len(X)} predictors (rule of thumb >= 10 per predictor)"
    try:
        res = sm.Logit(d[y], sm.add_constant(d[X])).fit(disp=0)
        coefs = _coef_table(res)
        odds = {k: float(np.exp(v["estimate"])) for k, v in coefs.items()}
        pr2 = float(res.prsquared)
    except Exception as e:
        res, coefs, odds, pr2 = None, {}, {}, None
        out["warning"] = f"maximum likelihood failed ({type(e).__name__}); penalised logistic used for prediction"
    clf = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=5000))
    proba = cross_val_predict(clf, d[X], d[y], cv=_cv_splits(n), method="predict_proba")[:, 1]
    auc = roc_auc_score(d[y], proba) if d[y].nunique() == 2 else None
    acc = float(((proba > 0.5) == d[y]).mean())
    brier = float(np.mean((proba - d[y]) ** 2))
    return out | dict(status="fitted", coefficients=coefs, odds_ratios=odds, pseudo_r2=pr2,
                      out_of_sample=dict(auc=float(auc) if auc is not None else None, accuracy=acc, brier=brier),
                      cv="leave-one-out" if n <= 40 else "5-fold", _model=res, _data=d)


def count_models(df, y, X, exposure: str | None = None) -> dict:
    """Poisson GLM vs Negative Binomial; overdispersion test decides."""
    cols = [y] + X + ([exposure] if exposure else [])
    d = df[cols].dropna()
    n = len(d)
    Xm = sm.add_constant(d[X])
    off = np.log(d[exposure]) if exposure else None
    pois = sm.GLM(d[y], Xm, family=sm.families.Poisson(), offset=off).fit()
    disp = float(pois.pearson_chi2 / pois.df_resid)
    mu = pois.mu
    aux = ((d[y] - mu) ** 2 - d[y]) / mu
    ct = sm.OLS(aux, mu).fit()
    ct_p = float(ct.pvalues.iloc[0])
    nb = sm.NegativeBinomial(d[y], Xm, offset=off).fit(disp=0, maxiter=500)

    def oos(kind):
        yhat = np.empty(n)
        for tr, te in _cv_splits(n).split(d):
            o_tr = off.iloc[tr] if off is not None else None
            o_te = off.iloc[te] if off is not None else None
            if kind == "poisson":
                m = sm.GLM(d[y].iloc[tr], Xm.iloc[tr], family=sm.families.Poisson(), offset=o_tr).fit()
                yhat[te] = m.predict(Xm.iloc[te], offset=o_te)
            else:
                m = sm.NegativeBinomial(d[y].iloc[tr], Xm.iloc[tr], offset=o_tr).fit(disp=0, maxiter=500)
                yhat[te] = m.predict(Xm.iloc[te], offset=o_te)
        return metrics(d[y], yhat)
    res = dict(dependent=y, independents=X, exposure=exposure, n=n,
               poisson=dict(family="Poisson GLM (log link)", coefficients=_coef_table(pois), aic=float(pois.aic),
                            deviance=float(pois.deviance), pearson_dispersion=disp, out_of_sample=oos("poisson"),
                            incidence_rate_ratios={k: float(np.exp(v)) for k, v in pois.params.items()}),
               negative_binomial=dict(family="Negative Binomial (NB2)", coefficients=_coef_table(nb), aic=float(nb.aic),
                                      alpha=float(nb.params.get("alpha", np.nan)), out_of_sample=oos("nb")),
               overdispersion=dict(pearson_chi2_over_df=disp, cameron_trivedi_p=ct_p,
                                   overdispersed=bool(disp > 1.5 or ct_p < 0.05)))
    res["preferred"] = "negative_binomial" if res["overdispersion"]["overdispersed"] and nb.aic < pois.aic else "poisson"
    res["rationale"] = (f"Pearson dispersion {disp:.2f}, Cameron-Trivedi p={ct_p:.3g}; AIC Poisson {pois.aic:.1f} vs NB {nb.aic:.1f} -> "
                        f"{res['preferred']}")
    res["_models"] = dict(poisson=pois, negative_binomial=nb)
    return res


def quantile(df, y, X, qs=(0.25, 0.5, 0.75)) -> dict:
    d = df[[y] + X].dropna()
    f = f"{y} ~ " + " + ".join(X)
    out = {}
    for q in qs:
        r = smf.quantreg(f, d).fit(q=q)
        out[str(q)] = dict(coefficients=_coef_table(r), pseudo_r2=float(r.prsquared))
    return dict(family="Quantile regression", dependent=y, independents=X, n=len(d), quantiles=out,
                note="coefficients that differ across quantiles indicate heterogeneous effects across the distribution")


def glm_gamma(df, y, X) -> dict:
    d = df[[y] + X].dropna()
    if (d[y] <= 0).any():
        return dict(family="Gamma GLM", status="rejected", reason="dependent variable has non-positive values")
    Xm = sm.add_constant(d[X])
    r = sm.GLM(d[y], Xm, family=sm.families.Gamma(link=sm.families.links.Log())).fit()
    n = len(d)
    yhat = np.empty(n)
    for tr, te in _cv_splits(n).split(d):
        m = sm.GLM(d[y].iloc[tr], Xm.iloc[tr], family=sm.families.Gamma(link=sm.families.links.Log())).fit()
        yhat[te] = m.predict(Xm.iloc[te])
    return dict(family="Gamma GLM (log link)", dependent=y, independents=X, n=n, status="fitted",
                coefficients=_coef_table(r), aic=float(r.aic), deviance=float(r.deviance),
                out_of_sample=metrics(d[y], yhat), _model=r, _data=d)


def panel_models(P: pd.DataFrame, y: str, X: list[str]) -> dict:
    """Pooled OLS, entity fixed effects (+time effects), random effects, Hausman test (linearmodels)."""
    from linearmodels.panel import PanelOLS, PooledOLS, RandomEffects
    d = P.set_index(["entity", "time"])[[y] + X].dropna()
    exog = sm.add_constant(d[X])
    pooled = PooledOLS(d[y], exog).fit(cov_type="clustered", cluster_entity=True)
    fe = PanelOLS(d[y], d[X], entity_effects=True, time_effects=True, drop_absorbed=True).fit(cov_type="clustered", cluster_entity=True)
    fe_e = PanelOLS(d[y], d[X], entity_effects=True).fit()
    re = RandomEffects(d[y], exog).fit()
    common = [c for c in X if c in fe_e.params.index and c in re.params.index]
    b = fe_e.params[common] - re.params[common]
    V = fe_e.cov.loc[common, common] - re.cov.loc[common, common]
    try:
        H = float(b.T @ np.linalg.pinv(V.values) @ b)
        hp = float(stats.chi2.sf(H, len(common)))
    except Exception:
        H, hp = None, None

    def tab(r):
        return {k: dict(estimate=float(r.params[k]), se=float(r.std_errors[k]), p=float(r.pvalues[k]),
                        ci95=[float(r.conf_int().loc[k, "lower"]), float(r.conf_int().loc[k, "upper"])]) for k in r.params.index}
    out = dict(family="Panel data regression", dependent=y, independents=X,
               n_obs=int(d.shape[0]), n_entities=int(d.index.get_level_values(0).nunique()),
               n_periods=int(d.index.get_level_values(1).nunique()),
               pooled_ols=dict(coefficients=tab(pooled), r2=float(pooled.rsquared)),
               fixed_effects=dict(coefficients=tab(fe), r2_within=float(fe.rsquared_within), effects="entity + time",
                                  cov="clustered by entity", f_poolability_p=float(fe.f_pooled.pval) if fe.f_pooled is not None else None),
               random_effects=dict(coefficients=tab(re), r2=float(re.rsquared), theta=float(np.asarray(re.theta).mean())),
               hausman=dict(statistic=H, p=hp, df=len(common)))
    out["preferred"] = "fixed_effects" if (hp is not None and hp < 0.05) else "random_effects"
    out["rationale"] = (f"Hausman p={hp:.3g}: " + ("reject consistency of RE -> fixed effects" if hp is not None and hp < 0.05
                                                  else "RE not rejected -> random effects is efficient")) if hp is not None else "Hausman test unavailable"
    return out
