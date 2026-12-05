"""Task 4A: descriptive statistics, distribution and missing-value analysis, correlation structure."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.stats.multitest import multipletests

warnings.filterwarnings("ignore", category=RuntimeWarning)


def outliers(x: np.ndarray) -> dict:
    x = np.asarray(x, float)
    q1, q3 = np.percentile(x, [25, 75])
    iqr = q3 - q1
    lo, hi = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    z = (x - x.mean()) / x.std(ddof=1) if x.std(ddof=1) > 0 else np.zeros_like(x)
    med = np.median(x)
    mad = np.median(np.abs(x - med))
    mz = 0.6745 * (x - med) / mad if mad > 0 else np.zeros_like(x)
    return dict(iqr=dict(lower_fence=lo, upper_fence=hi, idx=np.where((x < lo) | (x > hi))[0].tolist()),
                zscore=dict(threshold=3, idx=np.where(np.abs(z) > 3)[0].tolist()),
                mad=dict(threshold=3.5, mad=mad, idx=np.where(np.abs(mz) > 3.5)[0].tolist()))


def best_distribution(x: np.ndarray) -> dict:
    x = np.asarray(x, float)
    cands = {"normal": stats.norm}
    if (x > 0).all():
        cands.update(lognormal=stats.lognorm, gamma=stats.gamma, exponential=stats.expon)
    res = {}
    for name, dist in cands.items():
        try:
            params = dist.fit(x, floc=0) if name in ("lognormal", "gamma", "exponential") else dist.fit(x)
            ll = np.sum(dist.logpdf(x, *params))
            k = len(params) - (1 if name in ("lognormal", "gamma", "exponential") else 0)
            res[name] = dict(aic=float(2 * k - 2 * ll), params=[float(p) for p in params],
                             ks_p=float(stats.kstest(x, dist.cdf, args=params).pvalue))
        except Exception:
            continue
    best = min(res, key=lambda k: res[k]["aic"]) if res else None
    return dict(best=best, candidates=res)


def profile(x, name="") -> dict:
    x = pd.Series(x).astype(float)
    n_total = len(x)
    x = x.dropna()
    n = len(x)
    if n < 3:
        return dict(name=name, n=n, note="too few observations to profile")
    a = x.values
    vals, counts = np.unique(np.round(a, 6), return_counts=True)
    mode = float(vals[counts.argmax()]) if counts.max() > 1 else None
    out = dict(name=name, n=n, missing=n_total - n, mean=float(a.mean()), median=float(np.median(a)),
               mode=mode, mode_note=None if mode is not None else "no repeated value (continuous data); mode undefined",
               variance=float(a.var(ddof=1)), std=float(a.std(ddof=1)),
               cv=float(a.std(ddof=1) / a.mean()) if a.mean() > 0 and (a > 0).all() else None, min=float(a.min()), max=float(a.max()),
               percentiles={str(p): float(np.percentile(a, p)) for p in (5, 10, 25, 50, 75, 90, 95)},
               quartiles=[float(q) for q in np.percentile(a, [25, 50, 75])],
               skewness=float(stats.skew(a, bias=False)) if n > 2 else None,
               excess_kurtosis=float(stats.kurtosis(a, bias=False)) if n > 3 else None)
    out["outliers"] = outliers(a)
    if 3 <= n <= 5000:
        sw = stats.shapiro(a)
        out["shapiro"] = dict(W=float(sw.statistic), p=float(sw.pvalue), normal_at_5pct=bool(sw.pvalue > 0.05))
    if n >= 20:
        out["dagostino_p"] = float(stats.normaltest(a).pvalue)
    out["distribution"] = best_distribution(a) if n >= 8 else None
    return out


def partial_corr(df: pd.DataFrame, x: str, y: str, controls: list[str]) -> tuple[float, float, int]:
    """Partial Pearson correlation by residualising x and y on the controls (OLS)."""
    d = df[[x, y] + controls].dropna()
    n = len(d)
    if n < len(controls) + 5:
        return np.nan, np.nan, n
    Z = np.column_stack([np.ones(n)] + [d[c].values for c in controls])
    rx = d[x].values - Z @ np.linalg.lstsq(Z, d[x].values, rcond=None)[0]
    ry = d[y].values - Z @ np.linalg.lstsq(Z, d[y].values, rcond=None)[0]
    r = np.corrcoef(rx, ry)[0, 1]
    dof = n - 2 - len(controls)
    t = r * np.sqrt(dof / max(1e-12, 1 - r * r))
    p = 2 * stats.t.sf(abs(t), dof)
    return float(r), float(p), n


def correlation_structure(W: pd.DataFrame, control: str | None = None, alpha=0.05) -> dict:
    """Covariance, Pearson, Spearman (with BH-adjusted p-values) and partial correlations."""
    W = W.dropna(axis=1, thresh=int(0.8 * len(W)))
    cols = list(W.columns)
    pairs = []
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            d = W[[a, b]].dropna()
            if len(d) < 8 or d[a].std() == 0 or d[b].std() == 0:
                continue
            pr, pp = stats.pearsonr(d[a], d[b])
            sr, sp = stats.spearmanr(d[a], d[b])
            rec = dict(a=a, b=b, n=len(d), pearson=float(pr), pearson_p=float(pp), spearman=float(sr), spearman_p=float(sp),
                       covariance=float(np.cov(d[a], d[b])[0, 1]))
            if control and control not in (a, b):
                rec["partial"], rec["partial_p"], _ = partial_corr(W, a, b, [control])
                rec["partial_control"] = control
            pairs.append(rec)
    if pairs:
        adj = multipletests([p["spearman_p"] for p in pairs], alpha=alpha, method="fdr_bh")
        for p, q, rej in zip(pairs, adj[1], adj[0]):
            p["spearman_q_bh"] = float(q)
            p["significant_bh"] = bool(rej)
    return dict(variables=cols, pairs=pairs, n_tests=len(pairs),
                pearson=W.corr(method="pearson").round(4).to_dict(), spearman=W.corr(method="spearman").round(4).to_dict(),
                covariance=W.cov().round(6).to_dict())


def missingness(R, level="block") -> dict:
    """Coverage of each variable over the geography level, and whether missingness relates to urbanisation."""
    D = R.df[(R.df.level == level)]
    n_geo = sum(1 for g in R.geos.values() if g.level == level)
    allv = R.s.execute(__import__("sqlalchemy").text(
        "select v.key, count(*) filter (where d.value is null), count(*) from data_points d join variables v on v.id=d.variable_id "
        "join geographies g on g.id=d.geography_id where d.origin='original' and g.level=:lvl group by v.key"), {"lvl": level}).all()
    out = []
    for key, n_null, n_all in allv:
        cov = D[D.key == key].geo.nunique()
        out.append(dict(variable=key, reported_cells=int(n_all), missing_cells=int(n_null),
                        geographies_with_value=int(cov), coverage=round(cov / n_geo, 3) if n_geo else None))
    return dict(level=level, n_geographies=n_geo, variables=sorted(out, key=lambda r: r["coverage"] or 0))
