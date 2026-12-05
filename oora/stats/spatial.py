"""Task 4F: geospatial statistics - autocorrelation, hot spots, spatial regression, interpolation,
kernel density, network accessibility and underserved-area detection."""
from __future__ import annotations

import math
import warnings

import networkx as nx
import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")


def hav(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lon2 - lon1) / 2) ** 2
    return 2 * r * np.arcsin(np.sqrt(a))


def weights(coords: pd.DataFrame, k=4):
    from libpysal.weights import KNN
    w = KNN.from_array(np.column_stack([coords.lon.values, coords.lat.values]), k=k)
    w.transform = "r"
    return w


def global_moran(y: pd.Series, coords: pd.DataFrame, k=4, perms=9999) -> dict:
    from esda.moran import Moran
    idx = y.dropna().index.intersection(coords.index)
    w = weights(coords.loc[idx], k)
    m = Moran(y.loc[idx].values, w, permutations=perms)
    return dict(method=f"Global Moran's I, {k}-nearest-neighbour row-standardised weights, {perms} permutations",
                I=float(m.I), expected_I=float(m.EI), z=float(m.z_sim), p_permutation=float(m.p_sim), p_normal=float(m.p_norm), n=len(idx),
                interpretation=("positive spatial autocorrelation (similar values cluster)" if m.I > m.EI and m.p_sim < 0.05 else
                                "negative spatial autocorrelation (dispersion)" if m.I < m.EI and m.p_sim < 0.05 else
                                "no significant spatial autocorrelation"))


def lisa(y: pd.Series, coords: pd.DataFrame, k=4, perms=9999, alpha=0.05) -> dict:
    from esda.moran import Moran_Local
    idx = y.dropna().index.intersection(coords.index)
    w = weights(coords.loc[idx], k)
    ml = Moran_Local(y.loc[idx].values, w, permutations=perms, seed=42)
    lab = {1: "HH", 2: "LH", 3: "LL", 4: "HL"}
    out = {}
    for g, q, p, Ii in zip(idx, ml.q, ml.p_sim, ml.Is):
        out[int(g)] = dict(local_I=float(Ii), quadrant=lab[int(q)], p=float(p), cluster=lab[int(q)] if p < alpha else "not significant")
    return dict(method="Local Moran's I (LISA), conditional permutation", units=out,
                n_significant=sum(1 for v in out.values() if v["cluster"] != "not significant"))


def getis_ord(y: pd.Series, coords: pd.DataFrame, k=4, perms=9999, alpha=0.05) -> dict:
    from esda.getisord import G_Local
    idx = y.dropna().index.intersection(coords.index)
    w = weights(coords.loc[idx], k)
    w.transform = "b"
    g = G_Local(y.loc[idx].values, w, star=True, permutations=perms, seed=42, transform="B")
    out = {}
    for gid, z, p in zip(idx, g.Zs, g.p_sim):
        out[int(gid)] = dict(z=float(z), p=float(p), spot="hot spot" if (p < alpha and z > 0) else "cold spot" if (p < alpha and z < 0) else "not significant")
    return dict(method="Getis-Ord Gi* (includes focal unit), binary KNN weights", units=out)


def spatial_regression(df: pd.DataFrame, y: str, X: list[str], coords: pd.DataFrame, k=4) -> dict:
    """OLS with spatial diagnostics; LM tests choose between spatial lag and spatial error (Anselin rule)."""
    import spreg
    d = df[[y] + X].dropna()
    idx = d.index.intersection(coords.index)
    d = d.loc[idx]
    w = weights(coords.loc[idx], k)
    Y, Xm = d[[y]].values, d[X].values
    ols = spreg.OLS(Y, Xm, w=w, spat_diag=True, moran=True, name_y=y, name_x=X)
    lm = dict(lm_lag=(float(ols.lm_lag[0]), float(ols.lm_lag[1])), lm_error=(float(ols.lm_error[0]), float(ols.lm_error[1])),
              rlm_lag=(float(ols.rlm_lag[0]), float(ols.rlm_lag[1])), rlm_error=(float(ols.rlm_error[0]), float(ols.rlm_error[1])),
              moran_residuals=(float(ols.moran_res[0]), float(ols.moran_res[2])))
    lag = spreg.ML_Lag(Y, Xm, w=w, name_y=y, name_x=X)
    err = spreg.ML_Error(Y, Xm, w=w, name_y=y, name_x=X)
    sig = lambda p: p < 0.05
    if not sig(lm["lm_lag"][1]) and not sig(lm["lm_error"][1]):
        choice, why = "OLS", "neither LM-lag nor LM-error significant: no spatial dependence in residuals"
    elif sig(lm["lm_lag"][1]) and not sig(lm["lm_error"][1]):
        choice, why = "spatial lag", "only LM-lag significant"
    elif sig(lm["lm_error"][1]) and not sig(lm["lm_lag"][1]):
        choice, why = "spatial error", "only LM-error significant"
    else:
        choice = "spatial lag" if lm["rlm_lag"][1] < lm["rlm_error"][1] else "spatial error"
        why = "both LM tests significant: robust LM tests decide"
    def coefs(m, names):
        return {n: dict(estimate=float(b), se=float(s), p=float(p)) for n, b, s, (_, p) in zip(names, m.betas.ravel(), m.std_err, m.z_stat)}
    return dict(method="Spatial econometrics (PySAL spreg): OLS + LM diagnostics, ML spatial lag and spatial error models",
                dependent=y, independents=X, n=len(d), lm_tests=lm, selected=choice, selection_rule=why,
                ols=dict(r2=float(ols.r2), aic=float(ols.aic), coefficients=coefs(ols, ["CONSTANT"] + X) if hasattr(ols, "z_stat") else
                         {n: dict(estimate=float(b), p=float(p)) for n, b, (_, p) in zip(["CONSTANT"] + X, ols.betas.ravel(), ols.t_stat)}),
                spatial_lag=dict(rho=float(lag.rho), pseudo_r2=float(lag.pr2), aic=float(lag.aic), logll=float(lag.logll),
                                 coefficients=coefs(lag, ["CONSTANT"] + X + ["W_" + y])),
                spatial_error=dict(lambda_=float(err.lam), pseudo_r2=float(err.pr2), aic=float(err.aic), logll=float(err.logll),
                                   coefficients=coefs(err, ["CONSTANT"] + X + ["lambda"])))


def gwr_eligibility(n: int, k: int) -> dict:
    need = max(50, 10 * (k + 1))
    if n < need:
        return dict(method="Geographically Weighted Regression", status="rejected",
                    reason=f"n={n} spatial units; GWR estimates a separate regression at every location with an adaptive "
                           f"bandwidth and needs roughly >= {need} units for stable local coefficients and bandwidth selection. "
                           "Local coefficients at this n would be dominated by noise; the global spatial lag/error model is used instead.")
    return dict(status="eligible")


def kde_at(points: pd.DataFrame, targets: pd.DataFrame, weight_col=None, bw_km=None) -> dict:
    """Gaussian kernel density of facility points evaluated at target locations (per sq km)."""
    P = points[["lat", "lon"]].values
    w = points[weight_col].values.astype(float) if weight_col else np.ones(len(P))
    if bw_km is None:
        lat0 = P[:, 0].mean()
        xy = np.column_stack([P[:, 1] * 111.32 * math.cos(math.radians(lat0)), P[:, 0] * 110.57])
        bw_km = float(np.mean(xy.std(axis=0)) * len(P) ** (-1 / 6))
    dens = {}
    for g, r in targets.iterrows():
        d = hav(r.lat, r.lon, P[:, 0], P[:, 1])
        dens[int(g)] = float(np.sum(w * np.exp(-0.5 * (d / bw_km) ** 2)) / (2 * math.pi * bw_km ** 2))
    return dict(method=f"Gaussian kernel density estimation, bandwidth {bw_km:.2f} km (Scott's rule)", bandwidth_km=bw_km,
                weight=weight_col or "count", density=dens)


def idw(xy_known, z, xy_target, power=2):
    out = []
    for t in xy_target:
        d = hav(t[0], t[1], xy_known[:, 0], xy_known[:, 1])
        if (d < 1e-6).any():
            out.append(float(z[d.argmin()]))
            continue
        wts = 1 / d ** power
        out.append(float(np.sum(wts * z) / wts.sum()))
    return np.array(out)


def interpolate(stations: pd.DataFrame, value: str, targets: pd.DataFrame) -> dict:
    """IDW (powers 1-3) vs ordinary kriging (variogram models), chosen by leave-one-out CV."""
    from pykrige.ok import OrdinaryKriging
    S = stations.dropna(subset=[value])
    xy, z = S[["lat", "lon"]].values, S[value].values.astype(float)
    n = len(S)
    cv = {}
    for pw in (1, 2, 3):
        pred = [idw(np.delete(xy, i, 0), np.delete(z, i), xy[i:i + 1], pw)[0] for i in range(n)]
        e = z - np.array(pred)
        cv[f"IDW p={pw}"] = dict(rmse=float(np.sqrt(np.mean(e ** 2))), mae=float(np.mean(np.abs(e))))
    for vm in ("linear", "spherical", "exponential", "gaussian"):
        pred = []
        try:
            for i in range(n):
                m = np.ones(n, bool)
                m[i] = False
                ok = OrdinaryKriging(xy[m, 1], xy[m, 0], z[m], variogram_model=vm, coordinates_type="geographic")
                pred.append(float(ok.execute("points", [xy[i, 1]], [xy[i, 0]])[0][0]))
            e = z - np.array(pred)
            cv[f"Kriging {vm}"] = dict(rmse=float(np.sqrt(np.mean(e ** 2))), mae=float(np.mean(np.abs(e))))
        except Exception as ex:
            cv[f"Kriging {vm}"] = dict(error=str(ex)[:120])
    ok_models = {k: v for k, v in cv.items() if "rmse" in v}
    best = min(ok_models, key=lambda k: ok_models[k]["rmse"])
    T = targets[["lat", "lon"]].values
    if best.startswith("IDW"):
        pw = int(best.split("=")[1])
        est = idw(xy, z, T, pw)
        var = None
        params = dict(power=pw)
    else:
        vm = best.split()[1]
        ok = OrdinaryKriging(xy[:, 1], xy[:, 0], z, variogram_model=vm, coordinates_type="geographic")
        est, var = ok.execute("points", T[:, 1], T[:, 0])
        est, var = np.asarray(est), np.asarray(var)
        params = dict(variogram_model=vm, variogram_parameters=[float(p) for p in ok.variogram_model_parameters])
    loo_rmse = ok_models[best]["rmse"]
    return dict(method="Spatial interpolation: IDW vs ordinary kriging, selected by leave-one-out cross-validation",
                variable=value, n_stations=n, loo_cv=cv, selected=best, parameters=params,
                estimates={int(g): dict(value=float(v), kriging_variance=(float(var[i]) if var is not None else None),
                                        pi95=[float(v - 1.96 * (math.sqrt(var[i]) if var is not None else loo_rmse)),
                                              float(v + 1.96 * (math.sqrt(var[i]) if var is not None else loo_rmse))])
                           for i, (g, v) in enumerate(zip(targets.index, est))},
                uncertainty_note="kriging variance gives a location-specific prediction interval" if var is not None else
                "IDW has no model-based variance; +/-1.96 x LOO-CV RMSE used as an empirical interval")


def network_accessibility(edges: list[dict], blocks: pd.DataFrame, supply: dict, demand: dict, catchment_km=30.0) -> dict:
    """Shortest-path road distances (Dijkstra) + Two-Step Floating Catchment Area (2SFCA) accessibility."""
    G = nx.Graph()
    for e in edges:
        if e.get("value") is not None:
            G.add_edge(e["origin"], e["destination"], weight=float(e["value"]))
    names = {g: r["name"] for g, r in blocks.iterrows()}
    nodes = [g for g in blocks.index if names[g] in G]
    dist = {g: nx.single_source_dijkstra_path_length(G, names[g], weight="weight") for g in nodes}
    D = lambda a, b: 0.0 if a == b else dist[a].get(names[b], np.inf)
    R = {}
    for j in nodes:
        pop = sum(demand.get(i, 0) for i in nodes if D(j, i) <= catchment_km)
        R[j] = supply.get(j, 0) / pop if pop > 0 else 0.0
    A = {i: sum(R[j] for j in nodes if D(i, j) <= catchment_km) for i in nodes}
    nearest_major = {}
    major = [j for j in nodes if supply.get(j, 0) >= np.percentile(list(supply.values()), 75)]
    for i in nodes:
        nearest_major[i] = float(min((D(i, j) for j in major), default=np.inf))
    deg = dict(G.degree())
    btw = nx.betweenness_centrality(G, weight="weight")
    return dict(method=f"Network analysis on {G.number_of_nodes()} nodes / {G.number_of_edges()} road links; "
                       f"2SFCA accessibility with {catchment_km:.0f} km road-distance catchment",
                catchment_km=catchment_km, accessibility_per_1000={int(i): float(A[i] * 1000) for i in nodes},
                distance_to_nearest_major_supply_km={int(i): nearest_major[i] for i in nodes},
                network=dict(nodes=G.number_of_nodes(), edges=G.number_of_edges(), connected=nx.is_connected(G),
                             diameter_km=float(max(max(v.values()) for v in dist.values())) if dist else None,
                             betweenness={names[i]: float(btw[names[i]]) for i in nodes},
                             degree={names[i]: int(deg[names[i]]) for i in nodes}))


def nearest_distance(points: pd.DataFrame, targets: pd.DataFrame) -> dict:
    P = points[["lat", "lon"]].values
    return {int(g): float(hav(r.lat, r.lon, P[:, 0], P[:, 1]).min()) for g, r in targets.iterrows()}
