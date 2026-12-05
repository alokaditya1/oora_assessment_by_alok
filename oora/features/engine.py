"""Task 5: automated feature engineering, driven by metadata rather than a list of indicators.

Rules fire on *metadata* (unit kind, category, entity, polarity, label relationships, geography level,
period structure), never on specific variable names. A new variable such as "Fire stations (no.)"
therefore gets per-capita, density, growth, normalised and composite treatment automatically.

Passes (each pass can use the outputs of earlier ones; lineage depth is capped):
  1  population interpolation, statistical aggregates (block -> tehsil / district)
  2  per-capita, density, shares, co-scaling ratios (+ validated LLM suggestions), coverage counts,
     per-capita-rate totals, norm requirements/gaps, growth (CAGR, change), time-series features
  3  normalised indicators, log transforms, constant-capacity projections, interaction (increment density)
  4  composite indices (adequacy: equal and PCA weights; pressure)
"""
from __future__ import annotations

import collections
import json
import math
import re

import numpy as np
import pandas as pd
from scipy import stats

from config.settings import NORMS_FILE, PERIOD_ALIGN_TOLERANCE_YEARS
from oora.db import AnalysisResult, Relationship
from oora.llm import classifier
from oora.store import CycleError, DerivedWriter
from oora.units import parse_period, period_year

ADDITIVE = {"count", "population", "area", "length", "currency", "energy", "volume_rate"}
PC_NUMERATOR = {"count", "length", "currency", "energy", "volume_rate"}
INFRA_CATS = {"healthcare", "education", "roads", "transport_mobility", "water_sewage", "electricity_energy",
              "public_safety", "social_infrastructure"}
CROSS_LEVELS = ("block", "tehsil", "district")
PERSON_ENTITIES = {"person", "student", "teacher", "doctor", "worker", "nurse", "staff", "employee", "resident",
                   "patient", "pupil"}
CAPACITY_ENTITIES = {"bed", "seat", "connection", "dwelling_unit"}
RATIO_SCALE = {"count", "population", "currency", "energy", "length", "volume_rate", "concentration", "area"}


class FeatureEngine:
    def __init__(self, s, run_id=None, log=print):
        self.s = s
        self.w = DerivedWriter(s, run_id)
        self.log = log
        self.counts = collections.Counter()
        self.norms = json.loads(NORMS_FILE.read_text())["norms"] if NORMS_FILE.exists() else []

    def facts(self) -> pd.DataFrame:
        rows = []
        for d in self.w.dps.values():
            if d.value is None or not d.is_canonical or d.quality_status in ("missing", "unparseable", "duplicate"):
                continue
            v = self.w.vars_by_id(d.variable_id)
            g = self.w.geos.get(d.geography_id)
            if g is None:
                continue
            ptype = d.period_type or (parse_period(d.period)["type"] if d.period and parse_period(d.period) else None)
            rows.append(dict(id=d.id, key=v.key, var_id=v.id, label=v.label, unit=v.unit, kind=v.unit_kind,
                             entity=v.entity, category=v.category, polarity=v.polarity or 0, vorigin=v.origin,
                             rule=v.rule, origin=d.origin, geo=g.id, geo_name=g.name, level=g.level,
                             parent=g.parent_id, period=d.period, ptype=ptype, year=_year_of(d.period, ptype),
                             value=d.value, depth=d.depth or 0, doc=d.source_document_id))
        return pd.DataFrame(rows)

    def var(self, key):
        return self.w.vars.get(key)

    def _add(self, var, geo, period, value, parents, method, **kw):
        if period is not None and not isinstance(period, str):
            period = None if pd.isna(period) else str(period)
        geo = int(geo)
        pm = parse_period(period) if period else None
        dp = self.w.add(var, geography_id=geo, period=period, value=value, parents=parents, method=method,
                        period_meta=pm, **kw)
        if dp is not None:
            self.counts[method["rule"]] += 1
        return dp

    def _newvar(self, key, label, **kw):
        try:
            return self.w.variable(key, label, **kw)
        except CycleError as e:
            self.counts["rejected_cycle"] += 1
            self.log(f"    cycle guard: {e}")
            return None

    def population_key(self, F):
        cand = F[(F.kind == "population") & (F.vorigin == "original")]
        if cand.empty:
            return None
        if "population" in set(cand.key):
            return "population"
        return cand.groupby("key").geo.nunique().idxmax()

    def area_key(self, F):
        cand = F[F.kind == "area"]
        return None if cand.empty else cand.groupby("key").geo.nunique().idxmax()

    def pop_lookup(self, F):
        """{geo: {year: (dp_id, value, exact)}} from reported population + annual interpolation."""
        pk = self.population_key(F)
        out = collections.defaultdict(dict)
        if pk is None:
            return out
        for r in F[(F.key.isin([pk, f"{pk}_annual_estimate"])) & F.year.notna()].itertuples():
            exact = r.key == pk
            cur = out[r.geo].get(int(r.year))
            if cur is None or (exact and not cur[2]):
                out[r.geo][int(r.year)] = (r.id, r.value, exact)
        return out

    @staticmethod
    def nearest(lookup_geo: dict, year, tol=PERIOD_ALIGN_TOLERANCE_YEARS):
        if not lookup_geo or year is None:
            return None
        y = min(lookup_geo, key=lambda k: (abs(k - year), -k))
        return (y, *lookup_geo[y]) if abs(y - year) <= tol else None

    def interpolate_population(self, F):
        pk = self.population_key(F)
        if pk is None:
            return
        base = self.var(pk)
        v = self._newvar(f"{pk}_annual_estimate", f"{base.label} (annual estimate, geometric interpolation)",
                         category=base.category, unit=base.unit, unit_kind="population", rule="geometric_interpolation",
                         input_keys=[pk], entity=base.entity)
        if v is None:
            return
        P = F[(F.key == pk) & (F.ptype == "year")]
        for geo, g in P.groupby("geo"):
            g = g.sort_values("year").drop_duplicates("year")
            if len(g) < 2:
                continue
            pts = list(g.itertuples())
            observed = set(int(y) for y in g.year)
            last = pts[-1]
            for y in range(int(pts[0].year), int(last.year) + PERIOD_ALIGN_TOLERANCE_YEARS + 1):
                if y in observed:
                    continue
                lo = max([p for p in pts if p.year <= y], key=lambda p: p.year)
                hi = min([p for p in pts if p.year >= y], key=lambda p: p.year, default=None)
                if hi is None:
                    lo, hi = pts[-2], pts[-1]
                if lo.value <= 0 or hi.value <= 0 or hi.year == lo.year:
                    continue
                r = (hi.value / lo.value) ** (1 / (hi.year - lo.year)) - 1
                val = lo.value * (1 + r) ** (y - lo.year)
                extrap = y > last.year
                self._add(v, geo, str(y), val, [(lo.id, "anchor_start"), (hi.id, "anchor_end")], dict(
                    rule="geometric_interpolation",
                    objective=f"Provide an annual population denominator for {y} so per-capita indicators can be aligned to the numerator year.",
                    methodology="Geometric (constant exponential growth) interpolation between two census counts" +
                                (" with short extrapolation beyond the last census." if extrap else "."),
                    formula="P(t) = P(t1) * (P(t2)/P(t1))^((t - t1)/(t2 - t1))",
                    calculation=f"{lo.value:,.0f} * ({hi.value:,.0f}/{lo.value:,.0f})^(({y}-{int(lo.year)})/({int(hi.year)}-{int(lo.year)})) = {val:,.0f}",
                    parameters=dict(t1=int(lo.year), t2=int(hi.year), annual_rate=round(r, 6), extrapolated=extrap),
                    assumptions=["constant annual growth rate between the anchor years",
                                 "census reference dates treated as mid-year"] + (["growth rate of the last inter-census period continues for up to 2 years"] if extrap else []),
                    limitations=["does not capture migration shocks or within-decade changes in fertility/mortality"],
                    uncertainty={"type": "interpolation", "note": "no sampling error; error grows with distance from anchor years" + (" (extrapolated)" if extrap else "")},
                    recompute=dict(op="geometric_interp", t=y, t1=int(lo.year), t2=int(hi.year))))

    def statistical_aggregates(self, F):
        geos = self.w.geos
        children = collections.defaultdict(list)
        for g in geos.values():
            if g.parent_id:
                children[g.parent_id].append(g.id)
        popl = self.pop_lookup(F)
        reported = set(zip(F[F.origin == "original"].var_id, F[F.origin == "original"].geo, F[F.origin == "original"].period))
        B = F[(F.level == "block") & (F.vorigin == "original")]
        for (key, period), g in B.groupby(["key", "period"], dropna=False):
            var = self.var(key)
            if var.unit_kind not in ADDITIVE | {"percent", "per_capita_rate"}:
                continue
            if var.unit_kind == "population" and key.endswith("annual_estimate"):
                continue
            vals = dict(zip(g.geo, zip(g.id, g.value)))
            tehsils = {geos[b].parent_id for b in vals if geos[b].parent_id}
            for t in tehsils:
                kids = [k for k in children[t] if geos[k].level == "block"]
                if not kids or any(k not in vals for k in kids):
                    continue
                self._aggregate(var, t, period, kids, vals, popl, reported)
            dist = [gid for gid, gg in geos.items() if gg.level == "district"]
            for d in dist:
                kids = [k for k, gg in geos.items() if gg.level == "block"]
                if len(kids) >= 3 and all(k in vals for k in kids):
                    self._aggregate(var, d, period, kids, vals, popl, reported)

    def _aggregate(self, var, parent, period, kids, vals, popl, reported):
        if (var.id, parent, period) in reported:
            return
        pname = self.w.geos[parent].name
        if var.unit_kind in ADDITIVE:
            total = sum(vals[k][1] for k in kids)
            self._add(var, parent, period, total, [(vals[k][0], "component") for k in kids], dict(
                rule="aggregate_sum", objective=f"Total {var.label} for {pname} from its {len(kids)} blocks.",
                methodology="Statistical aggregate: sum of an additive quantity over all child geographies.",
                formula="X(parent) = sum_i X(block_i)", calculation=f"sum of {len(kids)} block values = {total:,.4g}",
                parameters=dict(n_children=len(kids)),
                assumptions=["block boundaries partition the parent geography without overlap",
                             "all child values refer to the same reporting period"],
                limitations=[], recompute=dict(op="sum")), signature=f"{var.key}|{parent}|{period}|agg")
        else:
            year = _year_of(period, None)
            ws, parents = [], []
            for k in kids:
                p = self.nearest(popl.get(k, {}), year)
                if p is None:
                    return
                ws.append(p[2])
                parents.append((vals[k][0], "component"))
                parents.append((p[1], "weight_population"))
            x = np.array([vals[k][1] for k in kids])
            wa = float(np.average(x, weights=ws))
            self._add(var, parent, period, wa, parents, dict(
                rule="aggregate_weighted_mean",
                objective=f"Population-weighted average {var.label} for {pname}.",
                methodology="Statistical aggregate: population-weighted mean of a rate across child geographies.",
                formula="X(parent) = sum_i w_i X_i / sum_i w_i, w_i = population_i",
                calculation=f"weighted mean of {len(kids)} block values = {wa:.4g}",
                parameters=dict(n_children=len(kids)),
                assumptions=["the rate's base population is proportional to total population in each block"],
                limitations=["true denominators of the rate (e.g. households) are not reported for each block"],
                recompute=dict(op="weighted_mean")), signature=f"{var.key}|{parent}|{period}|agg")

    def per_capita(self, F):
        popl = self.pop_lookup(F)
        pk = self.population_key(F)
        if pk is None:
            return
        cand = F[F.kind.isin(PC_NUMERATOR) & (F.vorigin == "original") & F.level.isin(CROSS_LEVELS)
                 & F.ptype.isin(["year", "fiscal_year"]) & (F.category != "population_demographics")]
        for key, g in cand.groupby("key"):
            var = self.var(key)
            rows = []
            for r in g.itertuples():
                p = self.nearest(popl.get(r.geo, {}), r.year)
                if p is None or p[2] <= 0:
                    continue
                rows.append((r, p))
            if len(rows) < 1:
                continue
            raw = np.median([r.value / p[2] for r, p in rows])
            if var.unit_kind == "currency":
                scale, unit, per = 1e7, "INR per person", "per capita"
            elif var.unit_kind == "energy":
                scale, unit, per = 1e6, "kWh per person", "per capita"
            else:
                scale = 1000 if raw * 1000 >= 1 else 100000
                per = f"per {scale:,} population"
                unit = f"{var.unit or 'units'} per {scale:,} persons"
            vkey = f"{key}_per_{'capita' if per == 'per capita' else ('1000' if scale == 1000 else '100k')}"
            nv = self._newvar(vkey, f"{var.label} {per}", category=var.category, unit=unit,
                              unit_kind="ratio", rule="per_capita", input_keys=[key, pk], entity=var.entity,
                              polarity=var.polarity, description=f"{var.label} normalised by resident population")
            if nv is None:
                continue
            for r, p in rows:
                val = r.value * scale / p[2]
                self._add(nv, r.geo, r.period, val, [(r.id, "numerator"), (p[1], "denominator_population")], dict(
                    rule="per_capita",
                    objective=f"Measure {var.label.lower()} relative to the population it serves in {r.geo_name}, enabling comparison across geographies of different size.",
                    methodology="Ratio indicator (per-capita normalisation).",
                    formula=f"{nv.label} = {var.label} / Population * {scale:,.0f}",
                    calculation=f"{r.value:,.6g} / {p[2]:,.0f} * {scale:,.0f} = {val:,.6g}",
                    parameters=dict(scale=scale, population_year=p[0], population_is_interpolated=not p[3]),
                    assumptions=[f"population of {p[0]} is the relevant service population for the {r.period} value"
                                 + ("" if p[3] else " (interpolated estimate)"),
                                 "facilities serve only residents of the same geography (no cross-boundary use)"],
                    limitations=["ignores facility size/quality differences and cross-boundary patient/student flows"],
                    recompute=dict(op="ratio", scale=scale)))

    def density(self, F):
        ak = self.area_key(F)
        if ak is None:
            return
        A = {r.geo: (r.id, r.value) for r in F[F.key == ak].itertuples() if r.value and r.value > 0}
        cand = F[F.kind.isin({"count", "population", "length"}) & (F.vorigin == "original") & F.level.isin(CROSS_LEVELS)
                 & F.ptype.isin(["year", "fiscal_year"]) & F.geo.isin(A.keys())]
        cand = cand[(cand.kind == "population") | cand.category.isin(INFRA_CATS) | ~cand.category.isin(
            {"population_demographics", "employment_economy", "real_estate", "government_expenditure", "urban_development"})]
        for key, g in cand.groupby("key"):
            var = self.var(key)
            ent = (var.entity or "").lower().rstrip("s")
            if key.endswith("annual_estimate") or (var.unit_kind == "count" and (ent in PERSON_ENTITIES or ent in CAPACITY_ENTITIES)):
                continue
            unit = "km per sq km" if var.unit_kind == "length" else ("persons per sq km" if var.unit_kind == "population" else f"{var.entity or 'units'} per sq km")
            nv = self._newvar(f"{key}_density", f"{var.label} density (per sq km)", category=var.category, unit=unit,
                              unit_kind="ratio", rule="density", input_keys=[key, ak], entity=var.entity,
                              polarity=var.polarity)
            if nv is None:
                continue
            for r in g.itertuples():
                aid, av = A[r.geo]
                val = r.value / av
                self._add(nv, r.geo, r.period, val, [(r.id, "numerator"), (aid, "denominator_area")], dict(
                    rule="density", objective=f"Spatial intensity of {var.label.lower()} in {r.geo_name}.",
                    methodology="Density indicator (quantity per unit land area).",
                    formula=f"{nv.label} = {var.label} / Geographical area",
                    calculation=f"{r.value:,.6g} / {av:,.6g} sq km = {val:,.6g}",
                    parameters=dict(area_sqkm=av),
                    assumptions=["administrative area is constant over the reporting period"],
                    limitations=["uses total land area, not habitable or built-up area"],
                    recompute=dict(op="ratio", scale=1)))

    def shares(self, F):
        rels = self.s.query(Relationship).filter(Relationship.kind == "subset").all()
        for rel in rels:
            part, whole = self.var(rel.var_a), self.var(rel.var_b)
            if part is None or whole is None:
                continue
            fam = lambda k: "people" if k in ("population", "count") else k
            if fam(part.unit_kind) != fam(whole.unit_kind):
                continue
            P = F[F.key == part.key]
            W = {(r.geo, r.period): (r.id, r.value) for r in F[F.key == whole.key].itertuples()}
            nv = self._newvar(f"{part.key}_share_of_{whole.key}", f"{part.label} as share of {whole.label.lower()} (%)",
                              category=part.category, unit="%", unit_kind="percent", rule="share",
                              input_keys=[part.key, whole.key], entity=part.entity, polarity=part.polarity)
            if nv is None:
                continue
            for r in P.itertuples():
                w = W.get((r.geo, r.period))
                if w is None or w[1] <= 0 or r.value > w[1] * 1.0001:
                    continue
                val = 100 * r.value / w[1]
                self._add(nv, r.geo, r.period, val, [(r.id, "part"), (w[0], "whole")], dict(
                    rule="share", objective=f"Proportion of {whole.label.lower()} that is {part.label.lower()} in {r.geo_name}.",
                    methodology=f"Proportion (part-to-whole). Part/whole relation identified by {rel.source}.",
                    formula=f"share = {part.label} / {whole.label} * 100",
                    calculation=f"{r.value:,.6g} / {w[1]:,.6g} * 100 = {val:.4g}%",
                    parameters={}, assumptions=["part and whole use the same definition and reference date"],
                    limitations=[], recompute=dict(op="ratio", scale=100)))

    def ratios(self, F):
        """Within-category ratios between co-scaling quantities, plus validated LLM suggestions."""
        X = F[F.kind.isin({"count", "population"}) & (F.vorigin == "original") & (F.level == "block")
              & F.ptype.isin(["year", "fiscal_year"])]
        subset_pairs = {(r.var_a, r.var_b) for r in self.s.query(Relationship).filter(Relationship.kind.in_(["subset", "superset"]))}
        pairs = {}
        keys = sorted(X.key.unique())
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                va, vb = self.var(a), self.var(b)
                if va.category != vb.category or (a, b) in subset_pairs or (b, a) in subset_pairs:
                    continue
                if va.unit_kind == "population" or vb.unit_kind == "population":
                    other = vb if va.unit_kind == "population" else va
                    popv = va if va.unit_kind == "population" else vb
                    if other.unit_kind == "population" or popv.key != self.population_key(F) \
                            or (other.entity or "").lower() not in ("household", "households"):
                        continue
                if a.endswith("annual_estimate") or b.endswith("annual_estimate"):
                    continue
                pairs[(a, b)] = "rule: same category, co-scaling"
        cat = [dict(key=v.key, label=v.label, category=v.category, unit_kind=v.unit_kind)
               for v in self.w.vars.values() if v.origin == "original"]
        sugg = classifier.suggest_indicators(cat)
        accepted = []
        for sgt in sugg:
            if sgt["operation"] != "ratio":
                continue
            k = (sgt["numerator"], sgt["denominator"])
            if k in pairs or (k[1], k[0]) in pairs:
                continue
            vn_, vd_ = self.w.vars.get(k[0]), self.w.vars.get(k[1])
            if vn_ is None or vd_ is None or vn_.category != vd_.category:
                self.counts["llm_suggestion_rejected_cross_category"] += 1
                continue
            pairs[k] = f"llm suggestion: {sgt.get('rationale', '')[:120]}"
            accepted.append(sgt)
        self.s.add(AnalysisResult(analysis_type="llm_indicator_suggestions", name="validated LLM suggestions",
                                  payload=dict(raw=sugg, accepted=accepted)))
        def etype(v):
            e = (v.entity or "").lower()
            if v.unit_kind == "population" or e in PERSON_ENTITIES:
                return "person"
            if e in CAPACITY_ENTITIES:
                return "capacity"
            if e in ("household", "households"):
                return "household"
            return "facility"
        OK = {("person", "facility"), ("capacity", "facility"), ("person", "person"), ("capacity", "person"), ("person", "household")}
        scored = []
        for (a, b), why in pairs.items():
            A = X[X.key == a].set_index(["geo", "period"])
            B = X[X.key == b].set_index(["geo", "period"])
            common = A.index.intersection(B.index)
            if len(common) < 5:
                continue
            xa, xb = A.loc[common, "value"].astype(float), B.loc[common, "value"].astype(float)
            rho, pv = stats.spearmanr(xa, xb)
            if not np.isfinite(rho) or rho < 0.5:
                self.counts["ratio_rejected_not_coscaling"] += 1
                continue
            ta, tb = etype(self.var(a)), etype(self.var(b))
            if (ta, tb) in OK and not ((tb, ta) in OK and xa.median() < xb.median()):
                num, den = a, b
            elif (tb, ta) in OK:
                num, den = b, a
            else:
                self.counts["ratio_rejected_incompatible_entities"] += 1
                continue
            scored.append((num, den, why, rho, pv, A, B, common))
        docs_of = X.groupby("key")["doc"].agg(lambda x: set(x.dropna()))
        for i, t in enumerate(scored):
            same_doc = bool(docs_of.get(t[0], set()) & docs_of.get(t[1], set()))
            scored[i] = t + ((1.0 if same_doc else 0.0) + t[3],)
        best = {}
        for t in scored:
            num, den = t[0], t[1]
            if etype(self.var(den)) != "facility" or t[2].startswith("llm"):
                best[(num, den)] = t
                continue
            cur = next((k for k in best if k[0] == num and etype(self.var(k[1])) == "facility"
                        and not best[k][2].startswith("llm")), None)
            if cur is None or t[-1] > best[cur][-1]:
                if cur is not None:
                    del best[cur]
                    self.counts["ratio_rejected_weaker_denominator"] += 1
                best[(num, den)] = t
            else:
                self.counts["ratio_rejected_weaker_denominator"] += 1
        for num, den, why, rho, pv, A, B, common, _rank in best.values():
            a = num
            vn, vd = self.var(num), self.var(den)
            Nn = X[X.key == num].set_index(["geo", "period"])
            Dd = X[X.key == den].set_index(["geo", "period"])
            den_name = (vd.entity or vd.label).replace("_", " ")
            if den_name.lower() in PERSON_ENTITIES | {"unit", "no", "units"} and vd.unit_kind != "population":
                den_name = re.sub(r"s$", "", vd.label.lower())
            nv = self._newvar(f"{num}_per_{den}", f"{vn.label} per {den_name}", category=vn.category,
                              unit=f"{vn.unit or ''} per {den_name}", unit_kind="ratio", rule="ratio",
                              input_keys=[num, den], entity=vn.entity, polarity=0)
            if nv is None:
                continue
            for idx in common:
                n_, d_ = Nn.loc[idx], Dd.loc[idx]
                if d_.value <= 0:
                    continue
                val = n_.value / d_.value
                self._add(nv, idx[0], idx[1], val, [(n_.id, "numerator"), (d_.id, "denominator")], dict(
                    rule="ratio", objective=f"Intensity of {vn.label.lower()} relative to {vd.label.lower()} (e.g. capacity per unit).",
                    methodology=f"Ratio of two co-scaling quantities. Selection: {why}; Spearman rho={rho:.2f} (p={pv:.2g}, n={len(common)}) across blocks.",
                    formula=f"{nv.label} = {vn.label} / {vd.label}",
                    calculation=f"{n_.value:,.6g} / {d_.value:,.6g} = {val:,.6g}",
                    parameters=dict(selection_spearman_rho=round(float(rho), 3), n_blocks=len(common)),
                    assumptions=["both quantities refer to the same geography and period"],
                    limitations=["ratio of totals; says nothing about distribution within the geography"],
                    recompute=dict(op="ratio", scale=1)))

    def coverage_counts(self, F):
        """Percent-coverage indicators converted to (un)covered absolute quantities."""
        popl = self.pop_lookup(F)
        ak = self.area_key(F)
        A = {r.geo: (r.id, r.value) for r in F[F.key == ak].itertuples()} if ak else {}
        P = F[(F.kind == "percent") & (F.vorigin == "original") & (F.polarity == 1) & F.level.isin(CROSS_LEVELS)]
        for key, g in P.groupby("key"):
            var = self.var(key)
            raw_unit = (var.classification or {}).get("llm_raw", {}) if var.classification else {}
            area_based = "area" in (var.label + " " + str(raw_unit)).lower() or "cover" in var.label.lower()
            base_name = "area" if area_based else "population"
            short = re.sub(r"(?i)\b(households with|rate|\(%\))\b", "", var.label).strip()
            v_in = self._newvar(f"{key}_covered_{base_name}", f"{base_name.capitalize()} with {short.lower()} (estimated)",
                                category=var.category, unit="sq km" if area_based else "persons",
                                unit_kind="area" if area_based else "population", rule="coverage_count",
                                input_keys=[key, ak if area_based else self.population_key(F)], polarity=1)
            v_out = self._newvar(f"{key}_uncovered_{base_name}", f"{base_name.capitalize()} without {short.lower()} (estimated)",
                                 category=var.category, unit="sq km" if area_based else "persons",
                                 unit_kind="area" if area_based else "population", rule="coverage_gap",
                                 input_keys=[key, ak if area_based else self.population_key(F)], polarity=-1)
            if v_in is None or v_out is None:
                continue
            for r in g.itertuples():
                if area_based:
                    if r.geo not in A:
                        continue
                    bid, bval, by = A[r.geo][0], A[r.geo][1], None
                else:
                    p = self.nearest(popl.get(r.geo, {}), r.year)
                    if p is None:
                        continue
                    by, bid, bval = p[0], p[1], p[2]
                for nv, frac, rule in ((v_in, r.value / 100, "coverage_count"), (v_out, 1 - r.value / 100, "coverage_gap")):
                    val = frac * bval
                    self._add(nv, r.geo, r.period, val, [(r.id, "coverage_percent"), (bid, f"base_{base_name}")], dict(
                        rule=rule, objective=f"Translate {var.label.lower()} into the absolute {base_name} {'served' if rule == 'coverage_count' else 'not served'} in {r.geo_name}.",
                        methodology="Proportion applied to a base quantity.",
                        formula=f"{nv.label} = {'' if rule == 'coverage_count' else '(1 - '}{var.label}/100{')' if rule != 'coverage_count' else ''} * {base_name}",
                        calculation=f"{frac:.4f} * {bval:,.6g} = {val:,.6g}",
                        parameters=dict(base_year=by),
                        assumptions=([] if area_based else
                                     [f"the coverage share measured over {var.entity or 'units'} applies equally to persons"]),
                        limitations=["coverage percentages are reported to one decimal; rounding error up to 0.05 percentage points"],
                        recompute=dict(op="proportion")))

    def per_capita_rate_totals(self, F):
        popl = self.pop_lookup(F)
        R = F[(F.kind == "per_capita_rate") & (F.vorigin == "original") & F.level.isin(CROSS_LEVELS)]
        for key, g in R.groupby("key"):
            var = self.var(key)
            if (var.unit or "").upper() != "LPCD":
                continue
            nv = self._newvar(f"{key}_total_mld", f"{var.label} - total volume (MLD)", category=var.category, unit="MLD",
                              unit_kind="volume_rate", rule="rate_to_total", input_keys=[key, self.population_key(F)],
                              polarity=var.polarity)
            norm = next((n for n in self.norms if any(m in key for m in n["matches"]) and n.get("kind") == "level"), None)
            gv = None
            if norm:
                gv = self._newvar(f"{key}_shortfall_vs_norm_mld", f"{var.label} - shortfall vs {norm['value']:g} LPCD norm (MLD)",
                                  category=var.category, unit="MLD", unit_kind="volume_rate", rule="norm_gap",
                                  input_keys=[key, self.population_key(F)], polarity=-1)
            for r in g.itertuples():
                p = self.nearest(popl.get(r.geo, {}), r.year)
                if p is None or nv is None:
                    continue
                val = r.value * p[2] / 1e6
                self._add(nv, r.geo, r.period, val, [(r.id, "rate_lpcd"), (p[1], "population")], dict(
                    rule="rate_to_total", objective=f"Total daily water volume supplied in {r.geo_name}.",
                    methodology="Unit conversion of a per-capita rate to an aggregate flow.",
                    formula="MLD = LPCD * population / 1,000,000",
                    calculation=f"{r.value:g} * {p[2]:,.0f} / 1e6 = {val:.4g}", parameters=dict(population_year=p[0]),
                    assumptions=["LPCD is averaged over the whole resident population"],
                    limitations=["excludes non-domestic demand and distribution losses"], recompute=dict(op="product", scale=1e-6)))
                if gv is not None:
                    gap = max(0.0, norm["value"] - r.value) * p[2] / 1e6
                    self._add(gv, r.geo, r.period, gap, [(r.id, "rate_lpcd"), (p[1], "population")], dict(
                        rule="norm_gap", objective=f"Additional daily supply needed in {r.geo_name} to reach the planning norm.",
                        methodology="Gap analysis against a configurable planning norm (config/norms.json).",
                        formula=f"shortfall = max(0, {norm['value']:g} - LPCD) * population / 1e6",
                        calculation=f"max(0, {norm['value']:g} - {r.value:g}) * {p[2]:,.0f} / 1e6 = {gap:.4g}",
                        parameters=dict(norm_lpcd=norm["value"], norm_source="config/norms.json (assumption)"),
                        assumptions=[norm["label"]],
                        limitations=["norm value is a configurable assumption, not extracted data"],
                        evidence_level="scenario (norm-based requirement)", recompute=dict(op="norm_gap")))

    def norm_requirements(self, F):
        popl = self.pop_lookup(F)
        for n in self.norms:
            if n.get("kind") == "level":
                continue
            for key in {k for k in F.key.unique() if any(k == m for m in n["matches"])}:
                var = self.var(key)
                req = self._newvar(f"{key}_required_by_norm", f"{var.label} required at {n['value']:g} per {n['per']:,} norm",
                                   category=var.category, unit=var.unit, unit_kind="count", rule="norm_requirement",
                                   input_keys=[self.population_key(F)], polarity=0)
                gapv = self._newvar(f"{key}_gap_vs_norm", f"{var.label} shortfall vs norm",
                                    category=var.category, unit=var.unit, unit_kind="count", rule="norm_gap",
                                    input_keys=[key, f"{key}_required_by_norm"], polarity=-1)
                if req is None or gapv is None:
                    continue
                G = F[(F.key == key) & F.level.isin(CROSS_LEVELS) & (F.vorigin == "original")]
                latest = G[G.year == G.year.max()]
                for r in latest.itertuples():
                    p = self.nearest(popl.get(r.geo, {}), r.year)
                    if p is None:
                        continue
                    need = p[2] * n["value"] / n["per"]
                    common = dict(parameters=dict(norm=n["value"], per=n["per"], population_year=p[0], norm_source="config/norms.json"),
                                  assumptions=[n["label"], "norm applies uniformly to all geographies"],
                                  limitations=["norm is a configurable planning assumption, not an extracted fact"],
                                  evidence_level="scenario (norm-based requirement)")
                    rdp = self._add(req, r.geo, r.period, need, [(p[1], "population")], dict(
                        rule="norm_requirement", objective=f"{var.label} that {r.geo_name} would need under the planning norm.",
                        methodology="Norm-based requirement estimation.",
                        formula=f"required = population * {n['value']:g} / {n['per']:,}",
                        calculation=f"{p[2]:,.0f} * {n['value']:g} / {n['per']:,} = {need:,.1f}", recompute=dict(op="norm"), **common))
                    if rdp is not None:
                        gap = need - r.value
                        self._add(gapv, r.geo, r.period, gap, [(rdp.id, "requirement"), (r.id, "current_capacity")], dict(
                            rule="norm_gap", objective=f"Current shortfall (positive) or surplus (negative) of {var.label.lower()} in {r.geo_name}.",
                            methodology="Gap analysis: norm requirement minus reported capacity.",
                            formula="gap = required - current", calculation=f"{need:,.1f} - {r.value:,.0f} = {gap:,.1f}",
                            recompute=dict(op="difference"), **common))

    def growth(self, F):
        G = F[(F.vorigin == "original") & F.ptype.isin(["year", "fiscal_year"]) & F.kind.isin(ADDITIVE | {"percent", "per_capita_rate", "concentration"})
              & F.level.isin(CROSS_LEVELS + ("facility",))]
        for key, gk in G.groupby("key"):
            var = self.var(key)
            cv = self._newvar(f"{key}_cagr", f"{var.label} compound annual growth rate (%)", category=var.category,
                              unit="% per year", unit_kind="rate", rule="cagr", input_keys=[key], polarity=0)
            pp = var.unit_kind == "percent"
            ch = self._newvar(f"{key}_abs_change", f"{var.label} {'percentage-point' if pp else 'absolute'} change",
                              category=var.category, unit="percentage points" if pp else var.unit,
                              unit_kind="percentage_points" if pp else var.unit_kind, rule="abs_change", input_keys=[key], polarity=0)
            if cv is None or ch is None:
                continue
            for geo, g in gk.groupby("geo"):
                g = g.sort_values("year").drop_duplicates("year")
                if len(g) < 2 or len(g) > 6:
                    continue
                pts = list(g.itertuples())
                pairs = list(zip(pts[:-1], pts[1:]))
                if len(pts) > 2:
                    pairs.append((pts[0], pts[-1]))
                for a, b in pairs:
                    dtv = b.year - a.year
                    if dtv < 1:
                        continue
                    per = f"{int(a.year)}-{int(b.year)}"
                    meth = dict(parameters=dict(t0=int(a.year), t1=int(b.year), years=int(dtv)),
                                assumptions=["both observations use the same definition and coverage"],
                                limitations=["two-point growth rate; ignores the path between observations"],
                                period_alignment_note=False)
                    if a.value > 0 and b.value > 0 and var.unit_kind in RATIO_SCALE:
                        c = ((b.value / a.value) ** (1 / dtv) - 1) * 100
                        self._add(cv, geo, per, c, [(a.id, "start"), (b.id, "end")], dict(
                            rule="cagr", objective=f"Average annual growth of {var.label.lower()} in {a.geo_name}, {per}.",
                            methodology="Compound annual growth rate (geometric mean growth).",
                            formula="CAGR = (X_t1 / X_t0)^(1/(t1 - t0)) - 1",
                            calculation=f"({b.value:,.6g}/{a.value:,.6g})^(1/{int(dtv)}) - 1 = {c:.4f}%",
                            recompute=dict(op="cagr", years=int(dtv)), **meth), signature=f"{cv.key}|{geo}|{per}")
                    d = b.value - a.value
                    self._add(ch, geo, per, d, [(a.id, "start"), (b.id, "end")], dict(
                        rule="abs_change", objective=f"Change in {var.label.lower()} in {a.geo_name} over {per}.",
                        methodology="First difference between two observations.", formula="change = X_t1 - X_t0",
                        calculation=f"{b.value:,.6g} - {a.value:,.6g} = {d:,.6g}", recompute=dict(op="difference"), **meth),
                        signature=f"{ch.key}|{geo}|{per}")

    def timeseries_features(self, F):
        T = F[(F.vorigin == "original") & F.ptype.isin(["year", "fiscal_year", "month"])]
        for (key, geo), g in T.groupby(["key", "geo"]):
            g = g.sort_values("year" if g.ptype.iloc[0] != "month" else "period").drop_duplicates("period")
            monthly = g.ptype.iloc[0] == "month"
            n = len(g)
            if n < (24 if monthly else 6):
                continue
            var = self.var(key)
            lagn, win = (12, 12) if monthly else (1, 3)
            ratio_scale = var.unit_kind in RATIO_SCALE | {"index"}
            yoy = None if not ratio_scale else self._newvar(f"{key}_yoy_growth", f"{var.label} year-on-year growth (%)", category=var.category,
                               unit="%", unit_kind="rate", rule="yoy_growth", input_keys=[key], polarity=0)
            rm = self._newvar(f"{key}_rolling_mean_{win}", f"{var.label} {win}-{'month' if monthly else 'period'} rolling mean",
                              category=var.category, unit=var.unit, unit_kind=var.unit_kind, rule="rolling_mean",
                              input_keys=[key], polarity=var.polarity)
            lag = self._newvar(f"{key}_lag_{lagn}", f"{var.label} lagged {lagn} {'months' if monthly else 'period'}",
                               category=var.category, unit=var.unit, unit_kind=var.unit_kind, rule="lag",
                               input_keys=[key], polarity=var.polarity)
            if not (rm and lag):
                continue
            pts = list(g.itertuples())
            for i, r in enumerate(pts):
                if i >= lagn:
                    p = pts[i - lagn]
                    common = dict(assumptions=["consecutive observations are equally spaced and comparable"],
                                  limitations=[], period_alignment_note=False)
                    if yoy is not None and p.value and p.value > 0:
                        gr = (r.value / p.value - 1) * 100
                        self._add(yoy, geo, r.period, gr, [(r.id, "current"), (p.id, "previous")], dict(
                            rule="yoy_growth", objective=f"Short-run growth of {var.label.lower()} ({r.period} vs {p.period}).",
                            methodology="Year-on-year percentage change.", formula="g_t = X_t / X_{t-lag} - 1",
                            calculation=f"{r.value:,.6g}/{p.value:,.6g} - 1 = {gr:.3f}%", parameters=dict(lag=lagn),
                            recompute=dict(op="growth"), **common))
                    self._add(lag, geo, r.period, p.value, [(p.id, "lagged_value")], dict(
                        rule="lag", objective=f"Predictive feature: value of {var.label.lower()} {lagn} period(s) earlier, aligned to {r.period}.",
                        methodology="Lag operator (time-series feature for autoregressive / predictive models).",
                        formula=f"L^{lagn} X_t = X_(t-{lagn})", calculation=f"X({p.period}) = {p.value:,.6g}",
                        parameters=dict(lag=lagn), recompute=dict(op="copy"), **common))
                if i >= win - 1:
                    w = pts[i - win + 1:i + 1]
                    m = float(np.mean([x.value for x in w]))
                    self._add(rm, geo, r.period, m, [(x.id, "window_member") for x in w], dict(
                        rule="rolling_mean", objective=f"Smoothed level of {var.label.lower()} ending {r.period}.",
                        methodology=f"Trailing simple moving average over {win} periods.",
                        formula=f"MA_t = (1/{win}) * sum_(k=0..{win - 1}) X_(t-k)",
                        calculation=" + ".join(f"{x.value:,.6g}" for x in w) + f" / {win} = {m:,.6g}",
                        parameters=dict(window=win), assumptions=["equal weights within the window"], limitations=[],
                        period_alignment_note=False, recompute=dict(op="mean")))

    def normalise(self, F):
        """Min-max (0-100, oriented by polarity) and z-scores for comparable block-level indicators."""
        I = F[(F.level == "block") & ((F.rule.isin(["per_capita", "density", "share"]))
                                       | ((F.vorigin == "original") & F.kind.isin(["percent", "per_capita_rate", "concentration"])))]
        for key, g in I.groupby("key"):
            var = self.var(key)
            if g.year.isna().all():
                continue
            latest = g[g.year == g.year.max()].drop_duplicates("geo")
            if len(latest) < 8:
                continue
            x = latest.value.astype(float).values
            mu, sd, lo, hi = x.mean(), x.std(ddof=1), x.min(), x.max()
            zv = self._newvar(f"{key}_zscore", f"{var.label} (z-score across blocks)", category=var.category, unit="SD",
                              unit_kind="index", rule="zscore", input_keys=[key], polarity=var.polarity)
            mv = None
            if var.polarity != 0 and hi > lo:
                mv = self._newvar(f"{key}_norm100", f"{var.label} (normalised 0-100, higher = better)",
                                  category=var.category, unit="score 0-100", unit_kind="index", rule="minmax",
                                  input_keys=[key], polarity=1)
            all_ids = list(latest.id)
            min_id, max_id = latest.loc[latest.value.idxmin(), "id"], latest.loc[latest.value.idxmax(), "id"]
            for r in latest.itertuples():
                if zv is not None and sd > 0:
                    z = (r.value - mu) / sd
                    self._add(zv, r.geo, r.period, z, [(r.id, "value")], dict(
                        rule="zscore", objective=f"Position of {r.geo_name} relative to all blocks on {var.label.lower()}.",
                        methodology="Standardisation (z-score) across the cross-section of blocks.",
                        formula="z = (x - mean) / sd", calculation=f"({r.value:.6g} - {mu:.6g}) / {sd:.6g} = {z:.4f}",
                        parameters=dict(mean=mu, sd=sd, n=len(latest), reference_set_ids=all_ids),
                        assumptions=["blocks form the relevant comparison set"],
                        limitations=["relative measure: changes when the comparison set changes"],
                        period_alignment_note=False, recompute=dict(op="zscore")))
                if mv is not None:
                    sc = 100 * ((r.value - lo) / (hi - lo) if var.polarity > 0 else (hi - r.value) / (hi - lo))
                    ext = [(i, role) for i, role in ((min_id, "reference_minimum"), (max_id, "reference_maximum")) if i != r.id]
                    self._add(mv, r.geo, r.period, sc, [(r.id, "value")] + ext, dict(
                        rule="minmax", objective=f"Bounded 0-100 score for {var.label.lower()} (higher = better for residents).",
                        methodology="Min-max normalisation oriented by indicator polarity (+1 more is better, -1 less is better).",
                        formula="score = 100 * (x - min)/(max - min)" if var.polarity > 0 else "score = 100 * (max - x)/(max - min)",
                        calculation=f"min={lo:.6g}, max={hi:.6g}, x={r.value:.6g} -> {sc:.2f}",
                        parameters=dict(min=lo, max=hi, polarity=var.polarity, n=len(latest), min_id=min_id, max_id=max_id),
                        assumptions=["linear utility between the observed minimum and maximum"],
                        limitations=["sensitive to outliers at the extremes"], period_alignment_note=False,
                        recompute=dict(op="minmax")))

    def log_transforms(self, F):
        L = F[(F.level == "block") & (F.vorigin == "original") & F.kind.isin({"count", "population", "currency", "length", "energy"})]
        for key, g in L.groupby("key"):
            latest = g[g.year == g.year.max()].drop_duplicates("geo") if g.year.notna().any() else g
            x = latest.value.astype(float)
            if len(x) < 8 or (x <= 0).any():
                continue
            sk = float(stats.skew(x))
            if sk <= 1.0:
                continue
            var = self.var(key)
            nv = self._newvar(f"{key}_log", f"log({var.label})", category=var.category, unit="log units",
                              unit_kind="log", rule="log_transform", input_keys=[key], polarity=var.polarity)
            if nv is None:
                continue
            for r in latest.itertuples():
                val = math.log(r.value)
                self._add(nv, r.geo, r.period, val, [(r.id, "value")], dict(
                    rule="log_transform", objective=f"Variance-stabilising transform of {var.label.lower()} (cross-sectional skewness {sk:.2f}).",
                    methodology="Natural-log transformation, applied because skewness > 1; used for elasticity models.",
                    formula="y = ln(x)", calculation=f"ln({r.value:,.6g}) = {val:.5f}", parameters=dict(skewness=sk),
                    assumptions=["x > 0"], limitations=[], recompute=dict(op="log")))

    def constant_capacity_projection(self, F):
        """Per-capita service level after 10 years if capacity stays fixed and population keeps its CAGR."""
        pk = self.population_key(F)
        if pk is None:
            return
        C = F[(F.key == f"{pk}_cagr") & (F.level == "block")]
        cagr = {}
        for r in C.itertuples():
            p = parse_period(r.period)
            if p and p["type"] == "range" and p["end"].year - p["start"].year == 10:
                if r.geo not in cagr or p["end"].year > cagr[r.geo][2]:
                    cagr[r.geo] = (r.id, r.value, p["end"].year)
        S = F[(F.rule == "per_capita") & (F.polarity == 1) & (F.level == "block")]
        for key, g in S.groupby("key"):
            latest = g[g.year == g.year.max()]
            var = self.var(key)
            nv = self._newvar(f"{key}_in_10y_constant_capacity", f"{var.label} in 10 years at constant capacity",
                              category=var.category, unit=var.unit, unit_kind="ratio", rule="constant_capacity_projection",
                              input_keys=[key, f"{pk}_cagr"], polarity=var.polarity)
            if nv is None:
                continue
            for r in latest.itertuples():
                if r.geo not in cagr:
                    continue
                cid, gpct, _ = cagr[r.geo]
                val = r.value / (1 + gpct / 100) ** 10
                ty = int(r.year) + 10
                self._add(nv, r.geo, str(ty), val, [(r.id, "current_level"), (cid, "population_cagr")], dict(
                    rule="constant_capacity_projection",
                    objective=f"Projected dilution of {var.label.lower()} in {r.geo_name} by {ty} if no capacity is added.",
                    methodology="Deterministic projection: the latest decadal population CAGR continues for 10 years while capacity stays constant.",
                    formula="S_(t+10) = S_t / (1 + g)^10", calculation=f"{r.value:.6g} / (1 + {gpct:.4f}/100)^10 = {val:.6g}",
                    parameters=dict(horizon_years=10, population_cagr_pct=gpct),
                    assumptions=["population grows at the latest inter-census CAGR", "no new capacity is added"],
                    limitations=["scenario, not a forecast; see the population forecasting model for uncertainty"],
                    evidence_level="scenario projection", uncertainty={"type": "scenario", "note": "conditional on the stated assumptions; no probability attached"},
                    recompute=dict(op="dilution", years=10)), signature=f"{nv.key}|{r.geo}|{ty}")

    def interactions(self, F):
        """Density x growth of the same base quantity = annual increment per sq km (population pressure)."""
        D = F[(F.rule == "density") & (F.kind == "ratio")]
        for key, g in D.groupby("key"):
            base = key[: -len("_density")]
            if self.var(base) is None or self.var(base).unit_kind != "population":
                continue
            C = F[(F.key == f"{base}_cagr")]
            if C.empty:
                continue
            nv = self._newvar(f"{base}_increment_density", f"Annual {self.var(base).label.lower()} increment per sq km",
                              category=self.var(base).category, unit="persons per sq km per year", unit_kind="ratio",
                              rule="interaction", input_keys=[key, f"{base}_cagr"], polarity=0)
            if nv is None:
                continue
            for r in g[g.year == g.year.max()].itertuples():
                cc = C[(C.geo == r.geo)]
                cc = cc[cc.period.str.endswith(str(int(r.year)))] if not cc.empty else cc
                if cc.empty:
                    continue
                c = cc.iloc[0]
                val = r.value * c.value / 100
                self._add(nv, r.geo, r.period, val, [(r.id, "density"), (c.id, "growth_rate")], dict(
                    rule="interaction", objective=f"Rate at which new residents are added per sq km in {r.geo_name} (pressure on land and networks).",
                    methodology="Interaction (product) of level and growth: density x CAGR.",
                    formula="increment density = density * CAGR/100", calculation=f"{r.value:.6g} * {c.value:.4f}/100 = {val:.6g}",
                    parameters={}, assumptions=["growth rate of the last decade applies at the current density"],
                    limitations=[], recompute=dict(op="product", scale=0.01)))

    def composites(self, F):
        from oora.features.composite import build_composites
        build_composites(self, F)

    def run(self):
        passes = [
            ("pass 1: denominators & aggregates", [self.interpolate_population, self.statistical_aggregates]),
            ("pass 2: ratios, growth, coverage, time-series features",
             [self.per_capita, self.density, self.shares, self.ratios, self.coverage_counts, self.per_capita_rate_totals,
              self.norm_requirements, self.growth, self.timeseries_features]),
            ("pass 3: normalisation, transforms, projections, interactions",
             [self.normalise, self.log_transforms, self.constant_capacity_projection, self.interactions]),
            ("pass 4: composite indices", [self.composites]),
        ]
        for name, rules in passes:
            for rule in rules:
                F = self.facts()
                before = sum(self.counts.values())
                rule(F)
                self.s.flush()
                self.log(f"    {name} :: {rule.__name__}: +{sum(self.counts.values()) - before}")
        self.s.flush()
        self.cleanup_empty_variables()
        self.s.commit()
        return dict(self.counts) | {k: v for k, v in self.w.stats.items()}

    def cleanup_empty_variables(self):
        """Variables are registered before their first value; drop the ones no rule could populate."""
        from oora.db import DataPoint, Variable
        used = {vid for (vid,) in self.s.query(DataPoint.variable_id).distinct()}
        for v in list(self.w.vars.values()):
            if v.origin == "derived" and v.id not in used:
                self.s.delete(v)
                self.w.vars.pop(v.key, None)
                self.counts["empty_variables_removed"] += 1


def _year_of(period, ptype):
    p = parse_period(period) if period else None
    if not p or p["type"] == "range":
        return None
    if p["type"] == "fiscal_year":
        return p["start"].year
    return p["start"].year if p["type"] == "year" else p["start"].year + (p["start"].month - 0.5) / 12
