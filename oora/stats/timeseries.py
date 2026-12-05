"""Task 4D: time-series analysis and forecasting with rolling-origin backtesting against baselines.

forecast_series() runs the complete workflow for one series:
  stationarity (ADF + KPSS, level and differences) -> decomposition (STL, seasonal data) -> change points
  -> eligibility of each candidate model (with explicit rejection reasons) -> rolling-origin backtest
  of every eligible candidate AND the naive/drift/seasonal-naive baselines -> selection (must beat the
  best baseline, else the baseline is used) -> forecasts at the requested horizons with 80/95% intervals.
multivariate() covers VAR / VECM with Johansen and Engle-Granger cointegration and Granger causality.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import ruptures as rpt
from statsmodels.tsa.api import VAR
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.exponential_smoothing.ets import ETSModel
from statsmodels.tsa.seasonal import STL
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tsa.stattools import adfuller, coint, grangercausalitytests, kpss
from statsmodels.tsa.vector_ar.vecm import VECM, coint_johansen, select_coint_rank
from statsmodels.stats.diagnostic import acorr_ljungbox

warnings.filterwarnings("ignore")


def stationarity(y: pd.Series) -> dict:
    out = {}
    for name, s in (("level", y), ("diff1", y.diff().dropna())):
        s = s.dropna()
        if len(s) < 8:
            continue
        try:
            a = adfuller(s, autolag="AIC")
            k = kpss(s, regression="c", nlags="auto")
            out[name] = dict(adf_stat=float(a[0]), adf_p=float(a[1]), kpss_stat=float(k[0]), kpss_p=float(k[1]),
                             verdict=("stationary" if a[1] < 0.05 and k[1] > 0.05 else
                                      "non-stationary" if a[1] >= 0.05 and k[1] <= 0.05 else "inconclusive"))
        except Exception as e:
            out[name] = dict(error=str(e))
    d = 0 if out.get("level", {}).get("verdict") == "stationary" else 1
    if d == 1 and out.get("diff1", {}).get("verdict") == "non-stationary":
        d = 2
    out["suggested_d"] = d
    return out


def change_points(y: pd.Series, pen=None) -> dict:
    g = np.log(y[y > 0]).diff().dropna() if (y > 0).all() else y.diff().dropna()
    if len(g) < 8:
        return dict(points=[])
    sig = np.asarray(g, float).reshape(-1, 1)
    algo = rpt.Pelt(model="l2", min_size=3).fit(sig)
    sd = 1.4826 * np.median(np.abs(sig - np.median(sig)))
    pen = pen or 2 * max(sd, 1e-6) ** 2 * np.log(len(sig))
    bkps = algo.predict(pen=pen)[:-1]
    idx = [str(g.index[b]) for b in bkps if b < len(g)]
    return dict(method="PELT (L2 cost, min segment 3) on log growth rates; penalty = 2 * sigma_MAD^2 * ln(n)", penalty=float(pen), points=idx,
                segment_mean_growth=[float(s.mean()) for s in np.split(np.asarray(g), bkps)] if bkps else [float(g.mean())])


class Candidate:
    def __init__(self, name, family, fit_fn, min_n, seasonal=False, params=None):
        self.name, self.family, self.fit_fn, self.min_n, self.seasonal, self.params = name, family, fit_fn, min_n, seasonal, params or {}


def _ets(y, trend=None, damped=False, seasonal=None, sp=None, err="add"):
    m = ETSModel(y, error=err, trend=trend, damped_trend=damped, seasonal=seasonal, seasonal_periods=sp)
    return m.fit(disp=False, maxiter=2000)


def _fc_ets(res, h, alpha):
    p = res.get_prediction(start=len(res.data.endog), end=len(res.data.endog) + h - 1)
    sf = p.summary_frame(alpha=alpha)
    return sf["mean"].values, sf["pi_lower"].values, sf["pi_upper"].values


def _fc_arima(res, h, alpha, exog=None):
    f = res.get_forecast(h, exog=exog)
    ci = np.asarray(f.conf_int(alpha=alpha))
    return np.asarray(f.predicted_mean), ci[:, 0], ci[:, 1]


def _trend(y, log=False):
    t = np.arange(len(y))
    z = np.log(y) if log else y
    X = np.column_stack([np.ones_like(t), t])
    beta, res, *_ = np.linalg.lstsq(X, z, rcond=None)
    resid = z - X @ beta
    s2 = resid @ resid / (len(y) - 2)
    XtXi = np.linalg.inv(X.T @ X)
    return dict(beta=beta, s2=s2, XtXi=XtXi, n=len(y), log=log, resid=resid)


def _fc_trend(m, h, alpha):
    from scipy import stats
    t = np.arange(m["n"], m["n"] + h)
    X = np.column_stack([np.ones_like(t), t])
    mean = X @ m["beta"]
    se = np.sqrt(m["s2"] * (1 + np.einsum("ij,jk,ik->i", X, m["XtXi"], X)))
    q = stats.t.ppf(1 - alpha / 2, m["n"] - 2)
    lo, hi = mean - q * se, mean + q * se
    if m["log"]:
        return np.exp(mean), np.exp(lo), np.exp(hi)
    return mean, lo, hi


def _best_arima(y, d, seasonal=None, exog=None, log=False):
    best = None
    z = np.log(y) if log else y
    orders = [(p, d, q) for p in range(3) for q in range(3)]
    sorders = [(0, 0, 0, 0)] if not seasonal else [(P, 1, Q, seasonal) for P in (0, 1) for Q in (0, 1)]
    for o in orders:
        for so in sorders:
            try:
                trend = "t" if (d == 1 and not seasonal) else ("n" if d >= 1 else "c")
                if seasonal or exog is not None:
                    r = SARIMAX(z, order=o, seasonal_order=so, exog=exog, trend=trend if not seasonal else "n").fit(disp=False)
                else:
                    r = ARIMA(z, order=o, trend=trend).fit()
                if best is None or r.aic < best[0].aic:
                    best = (r, o, so)
            except Exception:
                continue
    return best


def candidates_for(n, monthly, has_exog):
    C = []
    if not monthly:
        C += [Candidate("Linear trend", "regression", lambda y: ("trend", _trend(y)), 6),
              Candidate("Exponential (log-linear) trend", "regression", lambda y: ("trend", _trend(y, log=True)), 6),
              Candidate("Simple exponential smoothing", "exponential smoothing", lambda y: ("ets", _ets(y)), 8),
              Candidate("Holt linear trend", "exponential smoothing", lambda y: ("ets", _ets(y, trend="add")), 10),
              Candidate("Holt damped trend", "exponential smoothing", lambda y: ("ets", _ets(y, trend="add", damped=True)), 12),
              Candidate("ARIMA (AIC-selected, log scale)", "ARIMA", lambda y: ("arima_log", _best_arima(y, stationarity(np.log(y))["suggested_d"], log=True)), 15)]
    else:
        C += [Candidate("Holt-Winters additive", "exponential smoothing", lambda y: ("ets", _ets(y, trend="add", seasonal="add", sp=12)), 36, True),
              Candidate("Holt-Winters damped additive", "exponential smoothing", lambda y: ("ets", _ets(y, trend="add", damped=True, seasonal="add", sp=12)), 36, True),
              Candidate("SARIMA (AIC-selected)", "SARIMA", lambda y: ("arima", _best_arima(y, 1, seasonal=12)), 48, True)]
    return C


def _baseline_fc(name, y, h, sp=12):
    y = np.asarray(y, float)
    if name == "naive":
        return np.repeat(y[-1], h)
    if name == "drift":
        slope = (y[-1] - y[0]) / (len(y) - 1)
        return y[-1] + slope * np.arange(1, h + 1)
    if name == "seasonal naive":
        return np.array([y[-sp + (i % sp)] for i in range(h)])
    if name.startswith("moving average"):
        return np.repeat(y[-3:].mean(), h)
    if name.startswith("weighted moving average"):
        w = np.array([1, 2, 3])
        return np.repeat((y[-3:] * w).sum() / w.sum(), h)
    raise ValueError(name)


def _fit_forecast(cand, y, h, alpha=0.05, exog_fit=None, exog_fc=None):
    y = pd.Series(np.asarray(y, float))
    kind, m = cand.fit_fn(y) if exog_fit is None else cand.fit_fn(y, exog_fit)
    if kind == "trend":
        return _fc_trend(m, h, alpha) + (m,)
    if kind == "ets":
        return _fc_ets(m, h, alpha) + (m,)
    res, o, so = m
    if kind == "arima_log":
        mean, lo, hi = _fc_arima(res, h, alpha)
        return np.exp(mean), np.exp(lo), np.exp(hi), (res, o, so)
    mean, lo, hi = _fc_arima(res, h, alpha, exog=exog_fc)
    return mean, lo, hi, (res, o, so)


def backtest(y: pd.Series, fc_fn, h: int, origins: list[int]) -> dict:
    errs, ape, scaled = [], [], []
    yv = np.asarray(y, float)
    scale = np.mean(np.abs(np.diff(yv))) or 1.0
    for o in origins:
        train, test = yv[:o], yv[o:o + h]
        try:
            pred = np.asarray(fc_fn(pd.Series(train, index=y.index[:o]), len(test)), float)
        except Exception:
            return dict(failed=True)
        e = test - pred
        errs += list(e)
        ape += list(np.abs(e / test))
        scaled += list(np.abs(e) / scale)
    errs = np.array(errs)
    return dict(mae=float(np.mean(np.abs(errs))), rmse=float(np.sqrt(np.mean(errs ** 2))),
                mape=float(np.mean(ape) * 100), mase=float(np.mean(scaled)), n_forecasts=len(errs), origins=len(origins))


def forecast_series(y: pd.Series, monthly=False, horizons=(5, 10, 15), name="series", exog: pd.Series | None = None,
                    exog_future_fn=None) -> dict:
    y = y.astype(float)
    n = len(y)
    sp = 12 if monthly else None
    out = dict(series=name, n=n, frequency="monthly" if monthly else "annual", start=str(y.index[0]), end=str(y.index[-1]))
    out["stationarity"] = stationarity(np.log(y) if (y > 0).all() else y)
    out["change_points"] = change_points(y) if not monthly else None
    if monthly and n >= 24:
        stl = STL(y.values, period=12, robust=True).fit()
        var_r = np.var(stl.resid)
        out["decomposition"] = dict(method="STL (robust)", trend_strength=float(max(0, 1 - var_r / np.var(stl.trend + stl.resid))),
                                    seasonal_strength=float(max(0, 1 - var_r / np.var(stl.seasonal + stl.resid))),
                                    seasonal_profile=[float(x) for x in pd.Series(stl.seasonal).groupby(np.arange(n) % 12).mean()])
    step = 12 if monthly else 1
    bt_h = 12 if monthly else 3
    first = max(int(n * 0.6), 36 if monthly else 10)
    origins = list(range(first, n - bt_h + 1, 6 if monthly else 1))
    baselines = (["seasonal naive", "naive"] if monthly else ["naive", "drift", "moving average (3)", "weighted moving average (3,2,1)"])
    res_b = {b: backtest(y, lambda tr, h, b=b: _baseline_fc(b, tr, h), bt_h, origins) for b in baselines}
    cands, rejected = [], []
    for c in candidates_for(n, monthly, exog is not None):
        if n < c.min_n:
            rejected.append(dict(model=c.name, reason=f"requires at least {c.min_n} observations, series has {n}"))
            continue
        if c.family in ("regression",) and out["change_points"] and out["change_points"]["points"]:
            note = f"structural break(s) detected at {out['change_points']['points']}; a single global trend may be misspecified"
        else:
            note = None
        bt = backtest(y, lambda tr, h, c=c: _fit_forecast(c, tr, h)[0], bt_h, origins)
        if bt.get("failed"):
            rejected.append(dict(model=c.name, reason="estimation failed during backtesting"))
            continue
        cands.append(dict(model=c.name, family=c.family, backtest=bt, note=note, _c=c))
    if monthly and exog is not None and n >= 48:
        ex = exog.astype(float)

        def sx_fc(tr, h):
            i0 = len(tr)
            r = _best_sarimax_fixed(tr, ex.iloc[:i0])
            return np.asarray(r.get_forecast(h, exog=ex.iloc[i0:i0 + h].values.reshape(-1, 1)).predicted_mean)
        bt = backtest(y, sx_fc, bt_h, origins)
        if not bt.get("failed"):
            cands.append(dict(model="SARIMAX (temperature exogenous)", family="SARIMAX", backtest=bt,
                              note="backtest uses observed temperature (oracle exog); forecasts use monthly climatology", _c=None))
    best_base = min(res_b, key=lambda k: res_b[k]["rmse"])
    out["baselines"] = res_b
    out["best_baseline"] = best_base
    out["rejected_models"] = rejected
    for c in cands:
        try:
            if c["_c"] is not None:
                *_, m = _fit_forecast(c["_c"], y, 1)
                resid = (m[0].resid if isinstance(m, tuple) else (m.resid if hasattr(m, "resid") else m["resid"]))
                lb = acorr_ljungbox(np.asarray(resid)[1:], lags=[min(10, n // 4)], return_df=True)
                c["ljung_box_p"] = float(lb["lb_pvalue"].iloc[0])
                if isinstance(m, tuple):
                    c["order"], c["seasonal_order"] = m[1], m[2]
                    c["aic"] = float(m[0].aic)
                elif hasattr(m, "aic"):
                    c["aic"] = float(m.aic)
        except Exception:
            c["ljung_box_p"] = None
    ok = [c for c in cands if c.get("ljung_box_p") is None or c["ljung_box_p"] > 0.01]
    for c in cands:
        if c not in ok:
            rejected.append(dict(model=c["model"], reason=f"residuals autocorrelated (Ljung-Box p={c['ljung_box_p']:.3g})"))
    out["candidates"] = [{k: v for k, v in c.items() if k != "_c"} for c in cands]
    if ok:
        best = min(ok, key=lambda c: c["backtest"]["rmse"])
        beats = best["backtest"]["rmse"] < res_b[best_base]["rmse"]
    else:
        best, beats = None, False
    if best is None or not beats:
        out["selected"] = dict(model=best_base, family="baseline",
                               rationale=f"no candidate beat the best baseline ({best_base}, RMSE {res_b[best_base]['rmse']:.4g}) in rolling-origin backtesting; complex models rejected")
        sel_c = None
    else:
        out["selected"] = dict(model=best["model"], family=best["family"],
                               rationale=f"lowest rolling-origin RMSE ({best['backtest']['rmse']:.4g}) among models with white-noise residuals; "
                                         f"{100 * (1 - best['backtest']['rmse'] / res_b[best_base]['rmse']):.1f}% lower than best baseline ({best_base})")
        sel_c = best["_c"]
    fc = {}
    for H in horizons:
        h = H * step
        if h > n:
            fc[str(H)] = dict(status="rejected", reason=f"horizon of {h} steps exceeds the {n} observations of history")
            continue
        if sel_c is None and out["selected"]["model"] == "SARIMAX (temperature exogenous)":
            pass
        if sel_c is None:
            if out["selected"]["family"] == "baseline":
                mean = _baseline_fc(best_base, y.values, h, sp or 12)
                sd = np.std(np.diff(y.values)) * np.sqrt(np.arange(1, h + 1))
                lo95, hi95, lo80, hi80 = mean - 1.96 * sd, mean + 1.96 * sd, mean - 1.28 * sd, mean + 1.28 * sd
            else:
                ex = exog.astype(float)
                fut = exog_future_fn(h)
                r = _best_sarimax_fixed(y, ex)
                mean, lo95, hi95 = _fc_arima(r, h, 0.05, exog=fut)
                _, lo80, hi80 = _fc_arima(r, h, 0.20, exog=fut)
        else:
            mean, lo95, hi95, _ = _fit_forecast(sel_c, y, h, 0.05)
            _, lo80, hi80, _ = _fit_forecast(sel_c, y, h, 0.20)
        fc[str(H)] = dict(status="ok", steps=h, point=float(mean[-1]), pi80=[float(lo80[-1]), float(hi80[-1])],
                          pi95=[float(lo95[-1]), float(hi95[-1])],
                          reliability="low (horizon > half of history: extrapolation)" if h > n / 2 else "moderate",
                          path=[float(v) for v in mean], path_lo95=[float(v) for v in lo95], path_hi95=[float(v) for v in hi95],
                          path_lo80=[float(v) for v in lo80], path_hi80=[float(v) for v in hi80])
    out["forecasts"] = fc
    return out


def _best_sarimax_fixed(y, exog):
    return SARIMAX(np.asarray(y, float), exog=np.asarray(exog, float).reshape(-1, 1), order=(1, 1, 1),
                   seasonal_order=(0, 1, 1, 12)).fit(disp=False)


def ar_ma_family(y: pd.Series) -> dict:
    """Demonstrate AR, MA, ARMA on the stationary (differenced log) series and compare by AIC."""
    z = np.log(y).diff().dropna() if (y > 0).all() else y.diff().dropna()
    out = {}
    for name, order in (("AR(1)", (1, 0, 0)), ("AR(2)", (2, 0, 0)), ("MA(1)", (0, 0, 1)), ("ARMA(1,1)", (1, 0, 1))):
        try:
            r = ARIMA(z.values, order=order, trend="c").fit()
            lb = acorr_ljungbox(r.resid, lags=[min(6, len(z) // 3)], return_df=True)
            out[name] = dict(aic=float(r.aic), bic=float(r.bic), params=dict(zip(r.param_names, map(float, r.params))),
                             ljung_box_p=float(lb["lb_pvalue"].iloc[0]))
        except Exception as e:
            out[name] = dict(error=str(e))
    best = min((k for k in out if "aic" in out[k]), key=lambda k: out[k]["aic"], default=None)
    return dict(transformed="first difference of log (growth rate)", models=out, best_by_aic=best)


def multivariate(df: pd.DataFrame, names: list[str], horizon=5) -> dict:
    """VAR or VECM on log levels, chosen by Johansen cointegration rank."""
    L = np.log(df[names].astype(float)).dropna()
    n = len(L)
    out = dict(variables=names, n=n, transform="natural log")
    out["integration"] = {c: stationarity(L[c])["suggested_d"] for c in names}
    eg = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            t, p, _ = coint(L[a], L[b])
            eg[f"{a}~{b}"] = dict(statistic=float(t), p=float(p))
    out["engle_granger"] = eg
    if n < 15:
        out["status"] = "rejected"
        out["reason"] = f"n={n} too short for a {len(names)}-variable VAR/VECM"
        return out
    jo = coint_johansen(L.values, det_order=0, k_ar_diff=1)
    rank = select_coint_rank(L.values, det_order=0, k_ar_diff=1, method="trace", signif=0.05).rank
    out["johansen"] = dict(trace_stats=jo.lr1.tolist(), crit_95=jo.cvt[:, 1].tolist(), selected_rank=int(rank))
    if rank >= 1 and all(d >= 1 for d in out["integration"].values()):
        m = VECM(L.values, k_ar_diff=1, coint_rank=rank, deterministic="co").fit()
        fc, lo, hi = m.predict(steps=horizon, alpha=0.05)
        out.update(model="VECM", alpha_loadings=m.alpha.tolist(), beta=m.beta.tolist(),
                   forecast={c: dict(point=float(np.exp(fc[-1, j])), pi95=[float(np.exp(lo[-1, j])), float(np.exp(hi[-1, j]))])
                             for j, c in enumerate(names)},
                   rationale=f"Johansen trace test indicates {rank} cointegrating relation(s) among I(1) series -> VECM preserves the long-run equilibrium")
    else:
        D = L.diff().dropna()
        sel = VAR(D).select_order(maxlags=min(3, len(D) // (3 * len(names))))
        p = max(1, int(sel.aic))
        r = VAR(D).fit(p)
        fc = r.forecast_interval(D.values[-p:], steps=horizon, alpha=0.05)
        lastL = L.values[-1]
        out.update(model=f"VAR({p}) in log differences", aic=float(r.aic), stable=bool(r.is_stable()),
                   forecast={c: dict(point=float(np.exp(lastL[j] + fc[0][:, j].sum())),
                                     pi95=[float(np.exp(lastL[j] + fc[1][:, j].sum())), float(np.exp(lastL[j] + fc[2][:, j].sum()))])
                             for j, c in enumerate(names)},
                   rationale="no cointegration (or not all series I(1)) -> VAR on stationary differences; PIs of cumulative growth approximate (sum of per-step bounds is conservative)")
        D_ = D
        gc = {}
        for a in names:
            for b in names:
                if a != b:
                    try:
                        t = grangercausalitytests(D_[[a, b]], maxlag=p, verbose=False)
                        gc[f"{b} -> {a}"] = float(t[p][0]["ssr_ftest"][1])
                    except Exception:
                        pass
        out["granger_p"] = gc
        out["granger_note"] = "Granger causality is predictive precedence, not causal effect"
    return out
