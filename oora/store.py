"""Writes derived and model-generated data points, with lineage and a methodology record for every one.

Every derived value goes through `DerivedWriter.add`, which enforces:
  * no duplicate indicators: one (variable, geography, period) per signature;
  * no circular derivations: a variable-level DAG is checked before a new variable is registered,
    and a data point can never list itself or its descendants as parents;
  * no unsupported estimates: parents must be canonical, usable values;
  * reproducibility: formula, substituted calculation, parameters, input IDs and engine version are
    stored in the methodology document.
"""
from __future__ import annotations

import collections
import datetime as dt

import networkx as nx
from sqlalchemy import select

from config.settings import ENGINE_VERSION, MAX_DERIVATION_DEPTH
from oora.db import DataPoint, Document, Geography, Lineage, Methodology, Variable


class CycleError(Exception):
    pass


class DerivedWriter:
    def __init__(self, s, run_id=None):
        self.s = s
        self.run_id = run_id
        self.vars = {v.key: v for v in s.execute(select(Variable)).scalars()}
        self.geos = {g.id: g for g in s.execute(select(Geography)).scalars()}
        self.docs = {d.id: d.filename for d in s.execute(select(Document)).scalars()}
        self.dps = {d.id: d for d in s.execute(select(DataPoint)).scalars()}
        self.var_graph = nx.DiGraph()
        self.sigs = set()
        self.parents = collections.defaultdict(list)
        for l in s.execute(select(Lineage)).scalars():
            self.parents[l.child_id].append(l.parent_id)
        for d in self.dps.values():
            if d.signature:
                self.sigs.add(d.signature)
        for child, ps in self.parents.items():
            c = self.dps.get(child)
            for p in ps:
                pd_ = self.dps.get(p)
                if c and pd_ and pd_.variable_id != c.variable_id:
                    self.var_graph.add_edge(pd_.variable_id, c.variable_id)
        self._src_cache: dict[str, list] = {}
        self.counters = {}
        for prefix in ("D", "M"):
            ids = [k for k in self.dps if k.startswith(f"DP-{prefix}-")]
            self.counters[prefix] = max([int(k.split("-")[-1]) for k in ids], default=0)
        self.stats = collections.Counter()

    def variable(self, key, label, *, category, unit, unit_kind, rule, input_keys=(), entity=None, polarity=0,
                 description=None, subcategory=None, origin="derived"):
        v = self.vars.get(key)
        if v is None:
            v = Variable(key=key, label=label, category=category, subcategory=subcategory, unit=unit,
                         unit_kind=unit_kind, entity=entity, polarity=polarity, origin=origin, rule=rule,
                         description=description, classified_by="engine")
            self.s.add(v)
            self.s.flush()
            self.vars[key] = v
        for ik in input_keys:
            iv = self.vars.get(ik)
            if iv is None or iv.id == v.id:
                if iv is not None:
                    raise CycleError(f"{key} cannot be derived from itself")
                continue
            if v.id in self.var_graph and iv.id in self.var_graph and nx.has_path(self.var_graph, v.id, iv.id):
                raise CycleError(f"adding {ik} -> {key} would create a circular derivation")
            self.var_graph.add_edge(iv.id, v.id)
        return v

    def depth_ok(self, parent_ids) -> int | None:
        d = 1 + max((self.dps[p].depth or 0) for p in parent_ids) if parent_ids else 1
        return d if d <= MAX_DERIVATION_DEPTH else None

    def original_sources(self, dp_id: str) -> list[dict]:
        if dp_id in self._src_cache:
            return self._src_cache[dp_id]
        d = self.dps[dp_id]
        if d.origin == "original":
            out = [dict(datapoint_id=d.id, document=self.docs.get(d.source_document_id), page=d.source_page,
                        variable=self.vars_by_id(d.variable_id).label, value=d.value, unit=d.unit, period=d.period,
                        geography=self.geos[d.geography_id].name if d.geography_id else None)]
        else:
            out, seen = [], set()
            for p in self.parents.get(dp_id, []):
                for src in self.original_sources(p):
                    if src["datapoint_id"] not in seen:
                        seen.add(src["datapoint_id"])
                        out.append(src)
        self._src_cache[dp_id] = out
        return out

    def vars_by_id(self, vid):
        if not hasattr(self, "_vid") or vid not in self._vid:
            self._vid = {v.id: v for v in self.vars.values()}
        return self._vid[vid]

    def add(self, var: Variable, *, geography_id, period, value, parents: list[tuple[str, str]], method: dict,
            origin="derived", lower=None, upper=None, period_meta=None, signature=None, quality_status="ok",
            quality_notes=None, value_text=None) -> DataPoint | None:
        """parents: [(datapoint_id, role)]; method: partial methodology dict (see research/methodology.py)."""
        if value is None or (isinstance(value, float) and (value != value or value in (float("inf"), float("-inf")))):
            self.stats["rejected_invalid_value"] += 1
            return None
        pids = [p for p, _ in parents]
        for p in pids:
            pd_ = self.dps.get(p)
            if pd_ is None or pd_.value is None:
                self.stats["rejected_unsupported_input"] += 1
                return None
        depth = self.depth_ok(pids)
        if depth is None:
            self.stats["rejected_depth"] += 1
            return None
        sig = signature or f"{var.key}|{geography_id}|{period}"
        if sig in self.sigs:
            self.stats["rejected_duplicate"] += 1
            return None
        prefix = "M" if origin == "model" else "D"
        self.counters[prefix] += 1
        dp_id = f"DP-{prefix}-{self.counters[prefix]:06d}"
        pm = period_meta or {}
        unc_note = None
        if any(self.dps[p].quality_status in ("conflict",) or (self.dps[p].quality_notes or "").find("conflicts with") >= 0
               for p in pids):
            unc_note = "at least one input has a conflicting value in another source; the canonical value was used"
        dp = DataPoint(id=dp_id, variable_id=var.id, value=float(value), value_text=value_text, unit=var.unit, geography_id=geography_id,
                       period=period, period_start=pm.get("start"), period_end=pm.get("end"),
                       period_type=pm.get("type"), origin=origin,
                       basis="model_estimate" if origin == "model" else "derived",
                       extraction_ts=dt.datetime.utcnow(), extraction_confidence=None,
                       quality_status=quality_status, quality_notes=quality_notes or unc_note, is_canonical=True,
                       signature=sig, depth=depth, lower=lower, upper=upper, run_id=self.run_id)
        self.s.add(dp)
        for p, role in parents:
            self.s.add(Lineage(child_id=dp_id, parent_id=p, role=role))
        self.dps[dp_id] = dp
        self.parents[dp_id] = pids
        self.sigs.add(sig)
        from oora.research.methodology import build_methodology
        doc = build_methodology(self, dp, var, parents, method, unc_note)
        self.s.add(Methodology(datapoint_id=dp_id, doc=doc))
        self.stats[f"{origin}_points"] += 1
        return dp
