"""Task 4E: advanced statistical modelling.

METHOD_CATALOG documents when each advanced method is appropriate, what data it needs and whether the
current repository supports it. The model-selection engine reads it to apply or reject each method,
with the reason recorded.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from scipy.cluster.hierarchy import cophenet, fcluster, linkage
from scipy.spatial.distance import pdist
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.covariance import MinCovDet
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import silhouette_score
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import StandardScaler

RNG = np.random.default_rng(42)

METHOD_CATALOG = {
    "Bayesian regression": dict(appropriate="small samples where prior information or full posterior uncertainty matters; coefficients reported as credible intervals",
                                requires="continuous outcome, n >= k + 3"),
    "Bayesian inference": dict(appropriate="updating beliefs about a parameter (rate, proportion) with data; posterior probability statements",
                               requires="likelihood + prior for the parameter"),
    "Monte Carlo simulation": dict(appropriate="propagating uncertainty of several uncertain inputs through a model to an output distribution",
                                   requires="distribution for each uncertain input"),
    "Markov chains": dict(appropriate="systems moving between discrete states over time; transition probabilities and long-run shares",
                          requires="sequence of categorical states (>= 2 periods)"),
    "Survival analysis": dict(appropriate="time-to-event data with censoring (e.g. time until a facility reaches capacity)",
                              requires="event times and censoring indicators"),
    "Principal Component Analysis": dict(appropriate="reducing many correlated indicators to a few orthogonal components; deriving index weights",
                                         requires=">= 3 correlated continuous variables, n > variables"),
    "Factor Analysis": dict(appropriate="identifying latent constructs behind observed indicators",
                            requires="KMO >= 0.6 and significant Bartlett sphericity"),
    "K-Means Clustering": dict(appropriate="partitioning units into k compact groups (typologies)", requires="continuous standardised features"),
    "Hierarchical Clustering": dict(appropriate="nested typologies; no need to fix k in advance", requires="distance matrix"),
    "Gaussian Mixture Models": dict(appropriate="soft (probabilistic) clustering with elliptical clusters; BIC chooses k",
                                    requires="continuous features, n >> parameters"),
    "Anomaly Detection": dict(appropriate="flagging units whose multivariate profile is unusual (data errors or genuinely exceptional areas)",
                              requires="continuous features"),
    "Structural Equation Modelling": dict(appropriate="testing a hypothesised network of direct and indirect effects among (latent) variables",
                                          requires="n >= 100-200 for latent SEM; path analysis with observed variables is feasible at smaller n"),
    "Causal Inference": dict(appropriate="estimating effects of an intervention under explicit identification assumptions",
                             requires="treatment, outcome, and a credible identification strategy"),
    "Difference-in-Differences": dict(appropriate="policy applied to some units at a known time, outcome observed before and after for treated and control units",
                                      requires="panel with pre and post periods; parallel pre-trends"),
    "Propensity Score Matching": dict(appropriate="non-random treatment where selection depends on observed covariates",
                                      requires="covariates measured before treatment; overlap"),
    "Regression Discontinuity": dict(appropriate="treatment assigned by a threshold on a running variable",
                                     requires="a running variable with a known cut-off"),
}


def bayesian_linear_regression(df, y, X, prior_scale=10.0, draws=4000) -> dict:
    """Conjugate Normal-Inverse-Gamma Bayesian linear regression (closed form, exact posterior)."""
    d = df[[y] + X].dropna()
    n, k = len(d), len(X) + 1
    Xm = np.column_stack([np.ones(n), StandardScaler().fit_transform(d[X])])
    yv = d[y].values
    ys = (yv - yv.mean()) / yv.std(ddof=1)
    V0i = np.eye(k) / prior_scale ** 2
    a0, b0 = 2.0, 1.0
    Vn = np.linalg.inv(V0i + Xm.T @ Xm)
    mn = Vn @ (Xm.T @ ys)
    an = a0 + n / 2
    bn = b0 + 0.5 * (ys @ ys - mn @ np.linalg.inv(Vn) @ mn)
    sig2 = stats.invgamma.rvs(an, scale=bn, size=draws, random_state=42)
    betas = np.array([RNG.multivariate_normal(mn, s * Vn) for s in sig2])
    names = ["intercept"] + X
    post = {nm: dict(mean=float(betas[:, j].mean()), sd=float(betas[:, j].std()),
                     ci95=[float(np.percentile(betas[:, j], 2.5)), float(np.percentile(betas[:, j], 97.5))],
                     p_positive=float((betas[:, j] > 0).mean())) for j, nm in enumerate(names)}
    fit = betas @ Xm.T
    r2 = np.var(fit, axis=1) / (np.var(fit, axis=1) + sig2)
    ols = np.linalg.lstsq(Xm, ys, rcond=None)[0]
    return dict(method="Bayesian linear regression (conjugate Normal-Inverse-Gamma, exact posterior sampling)",
                dependent=y, predictors=X, n=n, scale="standardised outcome and predictors",
                prior=dict(beta=f"N(0, {prior_scale}^2 sigma^2)", sigma2=f"InvGamma({a0}, {b0})"),
                posterior=post, bayesian_r2=dict(mean=float(r2.mean()), ci95=[float(np.percentile(r2, 2.5)), float(np.percentile(r2, 97.5))]),
                ols_comparison={nm: float(b) for nm, b in zip(names, ols)},
                interpretation="credible intervals are direct probability statements about coefficients given the data and prior; "
                               "the weak prior gives estimates close to OLS")


def beta_binomial(successes, n, a0=1, b0=1, threshold=0.5, label="proportion") -> dict:
    a, b = a0 + successes, b0 + n - successes
    return dict(method="Bayesian inference: Beta-Binomial conjugate update", parameter=label, prior=f"Beta({a0},{b0})",
                data=dict(successes=int(successes), n=int(n)), posterior=f"Beta({a},{b})",
                posterior_mean=float(a / (a + b)), ci95=[float(stats.beta.ppf(.025, a, b)), float(stats.beta.ppf(.975, a, b))],
                prob_above_threshold=dict(threshold=threshold, p=float(stats.beta.sf(threshold, a, b))))


def pca_factor(W: pd.DataFrame) -> dict:
    from factor_analyzer import FactorAnalyzer
    from factor_analyzer.factor_analyzer import calculate_bartlett_sphericity, calculate_kmo
    W = W.dropna()
    Z = StandardScaler().fit_transform(W)
    pca = PCA().fit(Z)
    n_kaiser = int((pca.explained_variance_ > 1).sum())
    out = dict(variables=list(W.columns), n=len(W),
               pca=dict(explained_variance_ratio=pca.explained_variance_ratio_.round(4).tolist(),
                        eigenvalues=pca.explained_variance_.round(4).tolist(), kaiser_components=n_kaiser,
                        loadings_pc1=dict(zip(W.columns, pca.components_[0].round(4).tolist())),
                        loadings_pc2=dict(zip(W.columns, pca.components_[1].round(4).tolist())) if len(W.columns) > 1 else {}))
    chi2, bp = calculate_bartlett_sphericity(W)
    _, kmo = calculate_kmo(W)
    out["factor_analysis_suitability"] = dict(kmo=float(kmo), bartlett_chi2=float(chi2), bartlett_p=float(bp))
    if kmo >= 0.6 and bp < 0.05:
        nf = max(1, min(n_kaiser, len(W.columns) - 1))
        fa = FactorAnalyzer(n_factors=nf, rotation="varimax" if nf > 1 else None)
        fa.fit(W)
        out["factor_analysis"] = dict(n_factors=nf, rotation="varimax" if nf > 1 else "none",
                                      loadings=pd.DataFrame(fa.loadings_, index=W.columns).round(3).to_dict(),
                                      communalities=dict(zip(W.columns, fa.get_communalities().round(3).tolist())),
                                      variance=np.asarray(fa.get_factor_variance()).round(4).tolist())
    else:
        out["factor_analysis"] = dict(status="rejected", reason=f"KMO={kmo:.2f} (<0.6) or Bartlett p={bp:.3g}: correlations too weak for latent factors")
    return out


def clustering(W: pd.DataFrame, kmax=6) -> dict:
    W = W.dropna()
    Z = StandardScaler().fit_transform(W)
    res = dict(variables=list(W.columns), n=len(W))
    sil = {}
    for k in range(2, min(kmax, len(W) - 1) + 1):
        km = KMeans(k, n_init=20, random_state=42).fit(Z)
        sil[k] = float(silhouette_score(Z, km.labels_))
    kbest = max(sil, key=sil.get)
    km = KMeans(kbest, n_init=20, random_state=42).fit(Z)
    res["kmeans"] = dict(k_selected=kbest, silhouette_by_k=sil, labels=dict(zip(W.index.astype(str), km.labels_.tolist())),
                         centroids=pd.DataFrame(StandardScaler().fit(W).inverse_transform(km.cluster_centers_), columns=W.columns).round(3).to_dict("records"))
    L = linkage(Z, "ward")
    coph, _ = cophenet(L, pdist(Z))
    hl = fcluster(L, kbest, "maxclust")
    res["hierarchical"] = dict(linkage="ward", cophenetic_correlation=float(coph), k=kbest,
                               labels=dict(zip(W.index.astype(str), (hl - 1).tolist())),
                               agreement_with_kmeans_ari=float(_ari(km.labels_, hl)))
    bics = {}
    for k in range(1, min(kmax, len(W) // 4) + 1):
        g = GaussianMixture(k, covariance_type="diag", random_state=42, n_init=5).fit(Z)
        bics[k] = float(g.bic(Z))
    kg = min(bics, key=bics.get)
    g = GaussianMixture(kg, covariance_type="diag", random_state=42, n_init=5).fit(Z)
    res["gmm"] = dict(k_selected_by_bic=kg, bic_by_k=bics, covariance="diag (limited n)",
                      labels=dict(zip(W.index.astype(str), g.predict(Z).tolist())),
                      max_membership_prob=dict(zip(W.index.astype(str), g.predict_proba(Z).max(axis=1).round(3).tolist())))
    return res


def spatially_constrained_clusters(W: pd.DataFrame, coords: pd.DataFrame, k=4, knn=4) -> dict:
    from sklearn.neighbors import kneighbors_graph
    idx = W.dropna().index.intersection(coords.index)
    Z = StandardScaler().fit_transform(W.loc[idx])
    conn = kneighbors_graph(coords.loc[idx, ["lat", "lon"]].values, knn, include_self=False)
    ag = AgglomerativeClustering(n_clusters=k, connectivity=conn, linkage="ward").fit(Z)
    return dict(method=f"Ward agglomerative clustering constrained by {knn}-nearest-neighbour contiguity (regionalisation)",
                k=k, labels=dict(zip(idx.astype(str), ag.labels_.tolist())), silhouette=float(silhouette_score(Z, ag.labels_)))


def _ari(a, b):
    from sklearn.metrics import adjusted_rand_score
    return adjusted_rand_score(a, b)


def anomalies(W: pd.DataFrame) -> dict:
    W = W.dropna()
    Z = StandardScaler().fit_transform(W)
    iso = IsolationForest(n_estimators=500, contamination="auto", random_state=42).fit(Z)
    score = -iso.score_samples(Z)
    mcd = MinCovDet(random_state=42, support_fraction=0.75).fit(Z)
    md2 = mcd.mahalanobis(Z)
    cut = stats.chi2.ppf(0.975, Z.shape[1])
    flags = {str(i): dict(isolation_score=float(s), robust_mahalanobis2=float(m), iso_flag=bool(f == -1), mcd_flag=bool(m > cut))
             for i, s, m, f in zip(W.index, score, md2, iso.predict(Z))}
    return dict(method="Isolation Forest + robust Mahalanobis distance (MCD)", chi2_cutoff_97_5=float(cut), units=flags,
                flagged_both=[k for k, v in flags.items() if v["iso_flag"] and v["mcd_flag"]])


def markov_chain(states: pd.Series, labels: list[str]) -> dict:
    s = list(states)
    k = len(labels)
    T = np.zeros((k, k))
    for a, b in zip(s[:-1], s[1:]):
        T[labels.index(a), labels.index(b)] += 1
    counts = T.copy()
    P = np.divide(T, T.sum(axis=1, keepdims=True), out=np.zeros_like(T), where=T.sum(axis=1, keepdims=True) > 0)
    w, v = np.linalg.eig(P.T)
    st = np.real(v[:, np.argmin(np.abs(w - 1))])
    st = st / st.sum()
    return dict(method="first-order discrete-time Markov chain (MLE transition matrix)", states=labels,
                transition_counts=counts.astype(int).tolist(), transition_matrix=P.round(4).tolist(),
                stationary_distribution=dict(zip(labels, st.round(4).tolist())),
                expected_persistence_periods={l: float(1 / (1 - P[i, i])) if P[i, i] < 1 else None for i, l in enumerate(labels)})


def difference_in_differences(P: pd.DataFrame, outcome: str, treat_col: str, start_year: int) -> dict:
    """Two-way fixed effects DiD with entity-clustered SEs, plus event-study pre-trend test."""
    d = P.copy()
    d["post"] = (d.year >= start_year).astype(int)
    d["did"] = d[treat_col] * d["post"]
    m = smf.ols(f"{outcome} ~ did + C(entity) + C(year)", d).fit(cov_type="cluster", cov_kwds={"groups": d["entity"]})
    est, se = float(m.params["did"]), float(m.bse["did"])
    ci = m.conf_int().loc["did"].tolist()
    years = sorted(d.year.unique())
    for y in years:
        if y != start_year - 1:
            d[f"ev_{y}"] = ((d.year == y) & (d[treat_col] == 1)).astype(int)
    evs = [f"ev_{y}" for y in years if y != start_year - 1]
    es = smf.ols(f"{outcome} ~ {' + '.join(evs)} + C(entity) + C(year)", d).fit(cov_type="cluster", cov_kwds={"groups": d["entity"]})
    leads = [f"ev_{y}" for y in years if y < start_year - 1]
    pre = {}
    if leads:
        wt = es.wald_test(" , ".join(f"{l} = 0" for l in leads), scalar=True)
        pre = dict(leads=leads, wald_stat=float(wt.statistic), p=float(wt.pvalue),
                   parallel_trends_plausible=bool(wt.pvalue > 0.05))
    event = {y: dict(estimate=float(es.params[f"ev_{y}"]), ci95=es.conf_int().loc[f"ev_{y}"].tolist()) for y in years if y != start_year - 1}
    return dict(method="Difference-in-differences, two-way fixed effects (entity + year), SE clustered by entity",
                outcome=outcome, treatment=treat_col, policy_start=start_year, n_obs=int(len(d)),
                n_treated=int(d.groupby("entity")[treat_col].max().sum()), n_control=int((d.groupby("entity")[treat_col].max() == 0).sum()),
                att=dict(estimate=est, se=se, ci95=ci, p=float(m.pvalues["did"])),
                pre_trend_test=pre, event_study=event,
                identification="Causal interpretation requires parallel trends in the absence of treatment and no anticipation or spillovers; "
                               "pre-period event-study coefficients test the first assumption.")


def propensity_matching(df: pd.DataFrame, treat: str, outcome: str, covars: list[str], caliper_sd=0.2) -> dict:
    d = df[[treat, outcome] + covars].dropna().copy()
    Z = StandardScaler().fit_transform(d[covars])
    lr = LogisticRegression(C=1.0, max_iter=5000).fit(Z, d[treat])
    d["ps"] = lr.predict_proba(Z)[:, 1]
    d["lps"] = np.log(d.ps / (1 - d.ps))
    cal = caliper_sd * d.lps.std()
    T, C = d[d[treat] == 1], d[d[treat] == 0]
    pairs = []
    for i, r in T.iterrows():
        dist = (C.lps - r.lps).abs()
        j = dist.idxmin()
        if dist[j] <= cal:
            pairs.append((i, j))
    def smd(a, b):
        return float((a.mean() - b.mean()) / np.sqrt((a.var() + b.var()) / 2)) if (a.var() + b.var()) > 0 else 0.0
    mt = d.loc[[p[0] for p in pairs]]
    mc = d.loc[[p[1] for p in pairs]]
    bal = {c: dict(smd_before=smd(T[c], C[c]), smd_after=smd(mt[c], mc[c]) if pairs else None) for c in covars}
    diffs = mt[outcome].values - mc[outcome].values if pairs else np.array([])
    att = float(diffs.mean()) if len(diffs) else None
    boot = [RNG.choice(diffs, len(diffs)).mean() for _ in range(3000)] if len(diffs) > 1 else []
    return dict(method="Propensity score matching (logit PS, 1:1 nearest neighbour with replacement, caliper 0.2 SD of logit PS)",
                treatment=treat, outcome=outcome, covariates=covars, n_treated=len(T), n_control=len(C), n_matched=len(pairs),
                att=att, att_bootstrap_ci95=[float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))] if boot else None,
                balance=bal, common_support=dict(treated_ps_range=[float(T.ps.min()), float(T.ps.max())],
                                                 control_ps_range=[float(C.ps.min()), float(C.ps.max())]),
                note="valid only if selection into treatment depends on the listed observed covariates (conditional independence)")


def monte_carlo(fn, dists: dict, n=20000) -> dict:
    """dists: name -> callable(size) returning draws. fn(dict of arrays) -> array of outputs."""
    draws = {k: f(n) for k, f in dists.items()}
    y = np.asarray(fn(draws), float)
    q = np.percentile(y, [5, 25, 50, 75, 95])
    sens = {k: float(stats.spearmanr(v, y)[0]) for k, v in draws.items() if np.std(v) > 0}
    return dict(method=f"Monte Carlo simulation ({n:,} draws, seed 42)", mean=float(y.mean()), sd=float(y.std()),
                quantiles=dict(zip(["p5", "p25", "p50", "p75", "p95"], q.round(4).tolist())),
                rank_sensitivity_spearman=sens)


def path_analysis(df: pd.DataFrame, equations: dict[str, list[str]]) -> dict:
    """Recursive path model (SEM with observed variables) estimated equation-by-equation with standardised coefficients."""
    cols = sorted({c for k, v in equations.items() for c in [k] + v})
    d = df[cols].dropna()
    Zd = (d - d.mean()) / d.std(ddof=1)
    paths, r2 = {}, {}
    for yv, xs in equations.items():
        m = smf.ols(f"{yv} ~ {' + '.join(xs)}", Zd).fit()
        r2[yv] = float(m.rsquared)
        for x in xs:
            paths[f"{x} -> {yv}"] = dict(beta=float(m.params[x]), p=float(m.pvalues[x]), ci95=m.conf_int().loc[x].tolist())
    indirect = {}
    for (a, b) in [tuple(k.split(" -> ")) for k in paths]:
        for (c, e) in [tuple(k.split(" -> ")) for k in paths]:
            if b == c:
                indirect[f"{a} -> {b} -> {e}"] = paths[f"{a} -> {b}"]["beta"] * paths[f"{c} -> {e}"]["beta"]
    return dict(method="Path analysis (structural equation model with observed variables, recursive, OLS per equation, standardised)",
                n=len(d), paths=paths, r2=r2, indirect_effects=indirect,
                note="full latent-variable SEM rejected: n is far below the ~100-200 needed for stable estimation")
