"""Analysis-ready views over the repository (originals + derived + model values are all eligible)."""
from __future__ import annotations

import pandas as pd
from sqlalchemy import select

from oora.db import DataPoint, Geography, Variable
from oora.units import parse_period


class Repo:
    def __init__(self, s):
        self.s = s
        self.reload()

    def reload(self):
        s = self.s
        self.vars = {v.id: v for v in s.execute(select(Variable)).scalars()}
        self.vkey = {v.key: v for v in self.vars.values()}
        self.geos = {g.id: g for g in s.execute(select(Geography)).scalars()}
        rows = []
        for d in s.execute(select(DataPoint).where(DataPoint.is_canonical.is_(True), DataPoint.value.is_not(None))).scalars():
            if d.quality_status in ("missing", "unparseable", "duplicate"):
                continue
            v = self.vars[d.variable_id]
            g = self.geos.get(d.geography_id)
            p = parse_period(d.period) if d.period else None
            rows.append(dict(id=d.id, key=v.key, geo=d.geography_id, geo_name=g.name if g else None,
                             level=g.level if g else None, period=d.period, ptype=p["type"] if p else None,
                             t=p["start"] if p else None, value=d.value, origin=d.origin, lower=d.lower, upper=d.upper))
        self.df = pd.DataFrame(rows)

    def label(self, key):
        v = self.vkey.get(key)
        return v.label if v else key

    def cross_section(self, keys=None, level="block", latest=True) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Wide table geo x variable (latest period of each variable). Returns (values, ids)."""
        D = self.df[(self.df.level == level) & self.df.ptype.isin(["year", "fiscal_year", None]) | ((self.df.level == level) & self.df.ptype.isna())]
        if keys is not None:
            D = D[D.key.isin(keys)]
        if latest:
            D = D.assign(_t=D.t.fillna(pd.Timestamp("1900-01-01"))).sort_values("_t").groupby(["key", "geo"]).tail(1)
        vals = D.pivot_table(index="geo", columns="key", values="value", aggfunc="first")
        ids = D.pivot_table(index="geo", columns="key", values="id", aggfunc="first")
        return vals, ids

    def at_period(self, key, level="block", period=None) -> pd.DataFrame:
        D = self.df[(self.df.key == key) & (self.df.level == level)]
        if period is not None:
            D = D[D.period == period]
        return D

    def periods(self, key, level="block") -> list[str]:
        D = self.df[(self.df.key == key) & (self.df.level == level)]
        return sorted(D.period.dropna().unique())

    def series(self, key, geo=None, level="district") -> pd.DataFrame:
        D = self.df[(self.df.key == key) & (self.df.level == level) & self.df.ptype.isin(["year", "fiscal_year", "month"])]
        if geo is not None:
            D = D[D.geo == geo]
        if D.empty:
            return D
        geo0 = D.geo.mode().iloc[0]
        D = D[D.geo == geo0].sort_values("t").drop_duplicates("period")
        return D

    def panel(self, key, level="block") -> pd.DataFrame:
        D = self.df[(self.df.key == key) & (self.df.level == level) & (self.df.ptype == "year")]
        return D.assign(year=D.t.dt.year)[["geo", "geo_name", "year", "value", "id"]]

    def coords(self, level="block") -> pd.DataFrame:
        return pd.DataFrame([dict(geo=g.id, name=g.name, lat=g.lat, lon=g.lon, parent=g.parent_id)
                             for g in self.geos.values() if g.level == level and g.lat is not None]).set_index("geo")

    def parent_of(self, geo_id):
        g = self.geos.get(geo_id)
        return g.parent_id if g else None
