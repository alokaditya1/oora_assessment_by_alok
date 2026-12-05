"""Task 4B: hypothesis-testing engine with automatic test selection, effect sizes and corrections.

Every test returns a structured record: H0, H1, the assumption checks that drove test selection, the
statistic, p-value, effect size (with interpretation), confidence interval and a plain conclusion that
never goes beyond association.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.multivariate.manova import MANOVA
from statsmodels.stats.multicomp import pairwise_tukeyhsd
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.oneway import anova_oneway
from statsmodels.stats.proportion import proportions_ztest

RNG = np.random.default_rng(42)


def _normal(x):
    x = np.asarray(x, float)
    if len(x) < 3:
        return None, None
    p = stats.shapiro(x).pvalue
    return bool(p > 0.05), float(p)


def cohen_d(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    sp = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
    d = (a.mean() - b.mean()) / sp if sp > 0 else 0.0
    g = d * (1 - 3 / (4 * (len(a) + len(b)) - 9))
    return float(d), float(g)


def magnitude(d, kind="d"):
    d = abs(d)
    cuts = {"d": (0.2, 0.5, 0.8), "r": (0.1, 0.3, 0.5), "eta2": (0.01, 0.06, 0.14), "v": (0.1, 0.3, 0.5)}[kind]
    return "negligible" if d < cuts[0] else "small" if d < cuts[1] else "medium" if d < cuts[2] else "large"


def bootstrap_ci(x, stat=np.median, B=5000, alpha=0.05, y=None):
    x = np.asarray(x, float)
    if y is None:
        bs = [stat(RNG.choice(x, len(x), replace=True)) for _ in range(B)]
    else:
        y = np.asarray(y, float)
        bs = [stat(RNG.choice(x, len(x), replace=True)) - stat(RNG.choice(y, len(y), replace=True)) for _ in range(B)]
    return [float(np.percentile(bs, 100 * alpha / 2)), float(np.percentile(bs, 100 * (1 - alpha / 2)))]


def permutation_test(a, b, B=10000, paired=False):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if paired:
        d = a - b
        obs = d.mean()
        signs = RNG.choice([-1, 1], size=(B, len(d)))
        null = (signs * d).mean(axis=1)
    else:
        obs = a.mean() - b.mean()
        pooled = np.concatenate([a, b])
        null = np.empty(B)
        for i in range(B):
            RNG.shuffle(pooled)
            null[i] = pooled[:len(a)].mean() - pooled[len(a):].mean()
    p = (np.sum(np.abs(null) >= abs(obs)) + 1) / (B + 1)
    return float(obs), float(p)


def compare_two(a, b, paired=False, names=("group A", "group B"), outcome="outcome", alpha=0.05) -> dict:
    a, b = np.asarray(a, float), np.asarray(b, float)
    rec = dict(outcome=outcome, groups=list(names), n=[len(a), len(b)], paired=paired,
               H0=f"The {'mean difference' if paired else 'distribution/mean'} of {outcome} is the same for {names[0]} and {names[1]}",
               H1=f"{outcome} differs between {names[0]} and {names[1]} (two-sided)")
    if paired:
        d = a - b
        nd, pn = _normal(d)
        rec["assumptions"] = dict(differences_normal=nd, shapiro_p=pn)
        if nd:
            t = stats.ttest_rel(a, b)
            rec.update(test="paired t-test", statistic=float(t.statistic), p=float(t.pvalue))
            se = d.std(ddof=1) / np.sqrt(len(d))
            tc = stats.t.ppf(1 - alpha / 2, len(d) - 1)
            rec["ci_mean_diff"] = [float(d.mean() - tc * se), float(d.mean() + tc * se)]
            dz = d.mean() / d.std(ddof=1) if d.std(ddof=1) > 0 else 0.0
            rec["effect_size"] = dict(name="Cohen's d_z", value=float(dz), magnitude=magnitude(dz))
        else:
            w = stats.wilcoxon(a, b)
            rec.update(test="Wilcoxon signed-rank test", statistic=float(w.statistic), p=float(w.pvalue))
            n = len(d)
            r_rb = 1 - 2 * w.statistic / (n * (n + 1) / 2) if n else 0
            rec["effect_size"] = dict(name="matched-pairs rank-biserial r", value=float(r_rb), magnitude=magnitude(r_rb, "r"))
        rec["mean_difference"] = float(d.mean())
        rec["bootstrap_ci_mean_diff"] = bootstrap_ci(d, np.mean)
        rec["permutation_p"] = permutation_test(a, b, paired=True)[1]
    else:
        na, pa = _normal(a)
        nb, pb = _normal(b)
        lev = stats.levene(a, b)
        eqvar = bool(lev.pvalue > 0.05)
        rec["assumptions"] = dict(normal_a=na, shapiro_p_a=pa, normal_b=nb, shapiro_p_b=pb, levene_p=float(lev.pvalue),
                                  equal_variance=eqvar)
        if na and nb:
            t = stats.ttest_ind(a, b, equal_var=eqvar)
            rec.update(test="Student t-test" if eqvar else "Welch t-test", statistic=float(t.statistic), p=float(t.pvalue))
            d, g = cohen_d(a, b)
            rec["effect_size"] = dict(name="Hedges' g", value=g, cohen_d=d, magnitude=magnitude(g))
        else:
            u = stats.mannwhitneyu(a, b, alternative="two-sided")
            rec.update(test="Mann-Whitney U test", statistic=float(u.statistic), p=float(u.pvalue))
            r_rb = 1 - 2 * u.statistic / (len(a) * len(b))
            rec["effect_size"] = dict(name="rank-biserial r", value=float(-r_rb), magnitude=magnitude(r_rb, "r"))
        rec["mean_difference"] = float(a.mean() - b.mean())
        rec["bootstrap_ci_mean_diff"] = bootstrap_ci(a, np.mean, y=b)
        rec["permutation_p"] = permutation_test(a, b)[1]
    rec["selection_rationale"] = _why(rec)
    rec["conclusion"] = _conclude(rec, alpha)
    return rec


def compare_k(groups: dict, outcome="outcome", alpha=0.05) -> dict:
    names = list(groups)
    arrs = [np.asarray(groups[k], float) for k in names]
    rec = dict(outcome=outcome, groups=names, n=[len(a) for a in arrs],
               H0=f"{outcome} has the same central tendency in all {len(names)} groups",
               H1=f"at least one group differs in {outcome}")
    norm = [_normal(a)[0] for a in arrs]
    lev = stats.levene(*arrs)
    eqvar = bool(lev.pvalue > 0.05)
    rec["assumptions"] = dict(all_normal=all(bool(x) for x in norm), levene_p=float(lev.pvalue), equal_variance=eqvar,
                              min_group_n=min(len(a) for a in arrs))
    allx = np.concatenate(arrs)
    if all(bool(x) for x in norm) and min(len(a) for a in arrs) >= 3:
        if eqvar:
            f = stats.f_oneway(*arrs)
            rec.update(test="one-way ANOVA", statistic=float(f.statistic), p=float(f.pvalue))
        else:
            r = anova_oneway(arrs, use_var="unequal")
            rec.update(test="Welch ANOVA", statistic=float(r.statistic), p=float(r.pvalue))
        ssb = sum(len(a) * (a.mean() - allx.mean()) ** 2 for a in arrs)
        sst = ((allx - allx.mean()) ** 2).sum()
        eta = ssb / sst if sst > 0 else 0
        rec["effect_size"] = dict(name="eta squared", value=float(eta), magnitude=magnitude(eta, "eta2"))
        labels = np.concatenate([[k] * len(a) for k, a in zip(names, arrs)])
        tk = pairwise_tukeyhsd(allx, labels)
        rec["post_hoc"] = dict(method="Tukey HSD", table=[list(map(str, r)) for r in tk.summary().data[1:]])
    else:
        h = stats.kruskal(*arrs)
        rec.update(test="Kruskal-Wallis H test", statistic=float(h.statistic), p=float(h.pvalue))
        n, k = len(allx), len(arrs)
        eps = (h.statistic - k + 1) / (n - k)
        rec["effect_size"] = dict(name="epsilon squared", value=float(eps), magnitude=magnitude(eps, "eta2"))
    rec["selection_rationale"] = _why(rec)
    rec["conclusion"] = _conclude(rec, alpha)
    return rec


def manova(df: pd.DataFrame, outcomes: list[str], group: str) -> dict:
    d = df[outcomes + [group]].dropna()
    d = d.rename(columns={c: f"y{i}" for i, c in enumerate(outcomes)})
    formula = " + ".join(f"y{i}" for i in range(len(outcomes))) + f" ~ C({group})"
    m = MANOVA.from_formula(formula, data=d)
    res = m.mv_test().results[f"C({group})"]["stat"]
    pillai = res.loc["Pillai's trace"]
    rec = dict(test="MANOVA (Pillai's trace)", outcomes=outcomes, group=group, n=len(d),
               H0=f"the mean vector of ({', '.join(outcomes)}) is equal across {group} groups",
               H1="mean vectors differ for at least one group",
               statistic=float(pillai["Value"]), F=float(pillai["F Value"]), p=float(pillai["Pr > F"]),
               all_statistics={k: {kk: float(vv) for kk, vv in res.loc[k].items()} for k in res.index},
               selection_rationale="multiple correlated continuous outcomes compared across groups jointly; Pillai's trace is the most robust MANOVA statistic to violations of homogeneity of covariance")
    rec["conclusion"] = _conclude(rec, 0.05)
    return rec


def contingency(table: pd.DataFrame, rows="row", cols="col") -> dict:
    t = np.asarray(table, float)
    chi2, p, dof, exp = stats.chi2_contingency(t, correction=t.shape == (2, 2))
    rec = dict(rows=rows, cols=cols, table=table.astype(int).values.tolist(), row_labels=list(map(str, table.index)),
               col_labels=list(map(str, table.columns)), expected=exp.round(2).tolist(),
               H0=f"{rows} and {cols} are independent", H1=f"{rows} and {cols} are associated")
    small = (exp < 5).mean() > 0.2 or (exp < 1).any()
    n = t.sum()
    v = np.sqrt(chi2 / (n * (min(t.shape) - 1))) if n > 0 else 0
    if small and t.shape == (2, 2):
        orr, pf = stats.fisher_exact(t)
        rec.update(test="Fisher's exact test", statistic=float(orr), p=float(pf), odds_ratio=float(orr))
        rec["selection_rationale"] = "2x2 table with expected counts < 5 in more than 20% of cells: chi-square approximation unreliable, exact test used"
    else:
        rec.update(test="Pearson chi-square test" + (" (Yates-corrected)" if t.shape == (2, 2) else ""), statistic=float(chi2),
                   p=float(p), dof=int(dof))
        rec["selection_rationale"] = "expected counts adequate for the chi-square approximation"
        if t.shape == (2, 2):
            rec["fisher_p_for_reference"] = float(stats.fisher_exact(t)[1])
    rec["effect_size"] = dict(name="Cramer's V", value=float(v), magnitude=magnitude(v, "v"))
    rec["conclusion"] = _conclude(rec, 0.05)
    return rec


def two_proportion_z(success: list[int], n: list[int], names=("A", "B"), outcome="event") -> dict:
    z, p = proportions_ztest(success, n)
    p1, p2 = success[0] / n[0], success[1] / n[1]
    h = 2 * np.arcsin(np.sqrt(p1)) - 2 * np.arcsin(np.sqrt(p2))
    rec = dict(test="two-proportion z-test", outcome=outcome, groups=list(names), counts=success, n=n,
               proportions=[p1, p2], statistic=float(z), p=float(p),
               H0=f"the proportion with {outcome} is equal in {names[0]} and {names[1]}", H1="proportions differ",
               effect_size=dict(name="Cohen's h", value=float(h), magnitude=magnitude(h)),
               selection_rationale="binary outcome compared between two independent groups; normal approximation to the binomial",
               assumptions=dict(min_expected=float(min(min(success), min(np.array(n) - np.array(success))))))
    if rec["assumptions"]["min_expected"] < 5:
        rec["warning"] = "fewer than 5 successes/failures in a group: normal approximation is weak; see Fisher's exact test"
    rec["conclusion"] = _conclude(rec, 0.05)
    return rec


def one_sample_z(x, mu0, sigma=None, outcome="value") -> dict:
    x = np.asarray(x, float)
    s = sigma if sigma is not None else x.std(ddof=1)
    z = (x.mean() - mu0) / (s / np.sqrt(len(x)))
    p = 2 * stats.norm.sf(abs(z))
    rec = dict(test="one-sample z-test", outcome=outcome, n=len(x), mean=float(x.mean()), mu0=mu0, statistic=float(z), p=float(p),
               ci=[float(x.mean() - 1.96 * s / np.sqrt(len(x))), float(x.mean() + 1.96 * s / np.sqrt(len(x)))],
               H0=f"mean {outcome} equals {mu0}", H1=f"mean {outcome} differs from {mu0}",
               selection_rationale="large-sample test of a mean against a reference value; sigma estimated by the sample SD (valid as n >= 30 by CLT)" if sigma is None else "known sigma")
    if len(x) < 30 and sigma is None:
        rec["warning"] = "n < 30 with estimated sigma: a t-test is more appropriate; z reported for demonstration"
    rec["conclusion"] = _conclude(rec, 0.05)
    return rec


def adjust(records: list[dict], method="holm") -> list[dict]:
    ps = [r["p"] for r in records]
    if not ps:
        return records
    for m in ("holm", "fdr_bh", "bonferroni"):
        rej, q, _, _ = multipletests(ps, method=m)
        for r, qq, rj in zip(records, q, rej):
            r.setdefault("adjusted", {})[m] = dict(p_adj=float(qq), reject=bool(rj))
    for r in records:
        r["conclusion_adjusted"] = ("significant after Holm correction" if r["adjusted"]["holm"]["reject"]
                                    else "not significant after Holm correction for the family of tests")
    return records


def _why(rec):
    a = rec.get("assumptions", {})
    t = rec.get("test", "")
    if "Mann-Whitney" in t or "Kruskal" in t or "Wilcoxon" in t:
        return f"{t} chosen because normality was rejected (Shapiro-Wilk p <= 0.05) in at least one group; rank-based test makes no distributional assumption. Assumption checks: {a}"
    if "Welch" in t:
        return f"{t} chosen: data compatible with normality but Levene's test rejected equal variances. Checks: {a}"
    return f"{t} chosen: normality not rejected and variances homogeneous. Checks: {a}"


def _conclude(rec, alpha):
    p = rec.get("p")
    es = rec.get("effect_size", {})
    if p is None:
        return "test not performed"
    sig = p < alpha
    s = (f"Reject H0 at alpha={alpha} (p={p:.3g})." if sig else f"Fail to reject H0 at alpha={alpha} (p={p:.3g}).")
    if es:
        s += f" Effect size {es.get('name')} = {es.get('value'):.3f} ({es.get('magnitude')})."
    s += " This is evidence of statistical association/difference only, not of causation."
    return s
