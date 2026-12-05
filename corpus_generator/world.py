"""Synthetic 'world' for the development corpus.

Everything here is SYNTHETIC. It exists only so the engine can be developed and
tested before the real 10-15 PDFs are supplied. Values are generated from a
seeded latent model (urbanisation gradient around a district centre) so that the
statistics have real structure to discover: co-scaling infrastructure, a seasonal
electricity series, a structural break in vehicle registrations, a policy
intervention for difference-in-differences and spatial clustering.

The engine never reads this module. It only sees the rendered PDFs.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.spatial import Delaunay

SEED = 20261204
DISTRICT = "Navgarh"
CENTRE = (23.40, 77.60)

TEHSILS = ["Navgarh", "Devgaon", "Kesharpur", "Mohanpura", "Sundarnagar", "Tilakwadi"]
BLOCK_NAMES = [
    "Navgarh Central", "Navgarh East", "Navgarh West", "Kotwali", "Chandmari", "Ratanpur",
    "Devgaon", "Bhimtal Khurd", "Sonpura", "Harigarh", "Malkheda", "Jhirniya",
    "Kesharpur", "Amloda", "Barkhedi", "Piparia", "Sihora", "Takhatpur",
    "Mohanpura", "Gondikhera", "Lalpur", "Raipura", "Semrikalan", "Dhanora",
    "Sundarnagar", "Kanera", "Bamhori", "Udaipura Khas", "Chirgaon", "Basoda Kalan",
    "Tilakwadi", "Khajuri", "Panwari", "Dongargaon", "Bichhiya", "Ramnagar Khurd",
]
TEHSIL_OFFSETS = [(0.0, 0.0), (0.30, 0.18), (0.22, -0.30), (-0.05, 0.38), (-0.30, -0.12), (-0.18, -0.38)]


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


@dataclass
class World:
    blocks: pd.DataFrame
    hospitals: pd.DataFrame
    stations: pd.DataFrame
    road_edges: pd.DataFrame
    housing_panel: pd.DataFrame
    district_annual: pd.DataFrame
    elec_monthly: pd.DataFrame
    aqi_monthly: pd.DataFrame
    capex: pd.DataFrame
    wtp: pd.DataFrame
    safety: pd.DataFrame
    notes: dict = field(default_factory=dict)


def build_world(seed: int = SEED) -> World:
    rng = np.random.default_rng(seed)
    rows = []
    for ti, teh in enumerate(TEHSILS):
        clat = CENTRE[0] + TEHSIL_OFFSETS[ti][0]
        clon = CENTRE[1] + TEHSIL_OFFSETS[ti][1]
        for bi in range(6):
            name = BLOCK_NAMES[ti * 6 + bi]
            if bi == 0:
                lat, lon = clat + rng.normal(0, 0.01), clon + rng.normal(0, 0.01)
            else:
                ang = 2 * math.pi * bi / 5 + rng.normal(0, 0.2)
                rad = 0.07 + rng.uniform(0, 0.05)
                lat, lon = clat + rad * math.sin(ang), clon + rad * math.cos(ang)
            rows.append(dict(block=name, tehsil=teh, is_hq=(bi == 0), lat=round(lat, 4), lon=round(lon, 4)))
    b = pd.DataFrame(rows)
    d = np.array([haversine_km(CENTRE[0], CENTRE[1], la, lo) for la, lo in zip(b.lat, b.lon)])
    b["dist_centre_km"] = d
    u = 0.92 * np.exp(-d / 22.0) + 0.10 * b.is_hq + rng.normal(0, 0.04, len(b))
    b["urban_share"] = np.clip(u, 0.04, 0.95)
    u = b.urban_share.values
    b["area_sqkm"] = np.round((60 + 340 * (1 - u)) * rng.uniform(0.75, 1.25, len(b)), 1)
    dens = (190 + 3800 * u ** 2) * rng.lognormal(0, 0.15, len(b))
    b["pop2001"] = np.round(b.area_sqkm * dens).astype(int)
    r1 = 0.008 + 0.026 * u + rng.normal(0, 0.003, len(b))
    r2 = r1 * rng.uniform(0.85, 1.12, len(b))
    b["pop2011"] = np.round(b.pop2001 * (1 + r1) ** 10 * rng.normal(1, 0.01, len(b))).astype(int)
    b["pop2021"] = np.round(b.pop2011 * (1 + r2) ** 10 * rng.normal(1, 0.01, len(b))).astype(int)
    b["households2011"] = np.round(b.pop2011 / (4.1 + 0.9 * (1 - u))).astype(int)
    b["urban_pop2011"] = np.round(b.pop2011 * np.clip(u + rng.normal(0, 0.03, len(b)), 0, 0.99)).astype(int)
    b["literacy2011"] = np.round(np.clip(57 + 31 * u + rng.normal(0, 3, len(b)), 40, 97), 1)
    b["sex_ratio2011"] = np.round(925 + rng.normal(0, 14, len(b)) - 15 * u).astype(int)

    lam = b.pop2021 / 42000 * (0.45 + 1.3 * u)
    b["hospitals2022"] = rng.poisson(lam) + 1
    b["hospitals2018"] = np.maximum(1, b.hospitals2022 - rng.binomial(b.hospitals2022, 0.15))
    b["phc2022"] = rng.poisson(b.pop2021 * (1 - u) / 28000) + (u < 0.6).astype(int)
    b["schools2022"] = rng.poisson(b.pop2021 / 2300 * (1.25 - 0.45 * u))
    b["schools2018"] = np.round(b.schools2022 * rng.uniform(0.9, 0.99, len(b))).astype(int)
    b["enrolment2022"] = np.round(b.pop2021 * 0.185 * rng.uniform(0.92, 1.06, len(b))).astype(int)
    b["enrolment2018"] = np.round(b.enrolment2022 * rng.uniform(0.9, 0.97, len(b))).astype(int)
    b["teachers2022"] = np.round(b.enrolment2022 / (24 + 16 * (1 - u)) * rng.normal(1, 0.06, len(b))).astype(int)
    b["teachers2018"] = np.round(b.teachers2022 * rng.uniform(0.88, 0.98, len(b))).astype(int)
    b["road_km2022"] = np.round(b.area_sqkm * (0.85 + 2.3 * u) * rng.lognormal(0, 0.12, len(b)), 1)
    b["surfaced_road_km2022"] = np.round(b.road_km2022 * np.clip(0.52 + 0.42 * u + rng.normal(0, 0.04, len(b)), 0.3, 0.99), 1)
    b["bus_stops2022"] = rng.poisson(b.pop2021 / 3200 * (0.45 + u))
    b["tap_cov2022"] = np.round(np.clip(44 + 50 * u + rng.normal(0, 5, len(b)), 18, 99.5), 1)
    b["lpcd2022"] = np.round(52 + 92 * u + rng.normal(0, 7, len(b)), 1)
    sew = b.area_sqkm * (u ** 1.6) * 2.8 * rng.lognormal(0, 0.2, len(b))
    b["sewer_km2022"] = np.where(u < 0.18, 0.0, np.round(sew, 1))
    hh21 = b.pop2021 / (4.0 + 0.9 * (1 - u))
    b["elec_conn2022"] = np.round(hh21 * np.clip(0.86 + 0.13 * u + rng.normal(0, 0.02, len(b)), 0.6, 1.0)).astype(int)
    b["elec_mu2022"] = np.round(b.pop2021 * (420 + 980 * u) * rng.lognormal(0, 0.08, len(b)) / 1e6, 2)
    b["main_workers2011"] = np.round(b.pop2011 * rng.uniform(0.27, 0.33, len(b))).astype(int)
    b["marginal_workers2011"] = np.round(b.pop2011 * (0.04 + 0.07 * (1 - u)) * rng.uniform(0.85, 1.15, len(b))).astype(int)
    b["unemp2022"] = np.round(np.clip(4.5 + 4.0 * (1 - u) + rng.normal(0, 0.9, len(b)), 1.5, 14), 1)
    b["green_cover2022"] = np.round(np.clip(7 + 27 * (1 - u) + rng.normal(0, 3, len(b)), 2, 45), 1)
    b["builtup2015"] = np.round(np.clip(3 + 48 * u ** 1.3 + rng.normal(0, 2, len(b)), 1, 80), 1)
    b["builtup2023"] = np.round(b.builtup2015 * (1 + 0.15 + 0.35 * u) * rng.uniform(0.95, 1.05, len(b)), 1)
    b["capex2022_lakh"] = np.round(b.pop2021 * (55 + 120 * u) * rng.lognormal(0, 0.2, len(b)) / 1e5, 1)

    p = 1 / (1 + np.exp(-(u - 0.35) * 8))
    treated = rng.random(len(b)) < p
    b["urm_treated"] = treated
    b["urm_outlay_cr"] = np.where(treated, np.round(rng.uniform(12, 60, len(b)) * (0.5 + u), 1), 0.0)

    hosp = []
    hid = 1
    for _, r in b.iterrows():
        n = int(r.hospitals2022)
        for k in range(n):
            if k == 0 and r.is_hq:
                kind, beds = ("District Hospital" if r.tehsil == DISTRICT else "Sub-District Hospital"), int(rng.integers(150, 320) if r.tehsil == DISTRICT else rng.integers(80, 160))
            elif k == 0:
                kind, beds = "Community Health Centre", int(rng.integers(25, 45))
            else:
                kind = rng.choice(["Community Health Centre", "Civil Hospital", "Maternity Home"], p=[0.45, 0.35, 0.2])
                beds = int(max(6, rng.lognormal(math.log(18 + 55 * r.urban_share), 0.35)))
            hosp.append(dict(hid=f"H{hid:03d}", name=f"{kind} {r.block}" + (f" {k + 1}" if k >= 1 else ""),
                             kind=kind, block=r.block, lat=round(r.lat + rng.normal(0, 0.018), 4),
                             lon=round(r.lon + rng.normal(0, 0.018), 4), beds=beds))
            hid += 1
    hosp = pd.DataFrame(hosp)
    beds = hosp.groupby("block").beds.sum()
    b["beds2022"] = b.block.map(beds).astype(int)
    b["beds2018"] = np.round(b.beds2022 * rng.uniform(0.8, 0.95, len(b))).astype(int)
    b["doctors2022"] = rng.poisson(b.beds2022 * 0.27) + 1

    st = []
    for i in range(14):
        la = CENTRE[0] + rng.uniform(-0.5, 0.5)
        lo = CENTRE[1] + rng.uniform(-0.55, 0.5)
        dd = haversine_km(CENTRE[0], CENTRE[1], la, lo)
        uu = 0.92 * math.exp(-dd / 22.0)
        st.append(dict(station=f"CAAQMS-{i + 1:02d}", lat=round(la, 4), lon=round(lo, 4),
                       pm25=round(34 + 52 * uu + rng.normal(0, 4), 1), no2=round(14 + 30 * uu + rng.normal(0, 3), 1)))
    st = pd.DataFrame(st)

    pts = b[["lat", "lon"]].values
    tri = Delaunay(pts)
    edges = set()
    for s in tri.simplices:
        for i in range(3):
            a, c = sorted((s[i], s[(i + 1) % 3]))
            edges.add((a, c))
    er = []
    for a, c in sorted(edges):
        dk = haversine_km(*pts[a], *pts[c])
        if dk > 45:
            continue
        er.append(dict(origin=b.block[a], destination=b.block[c], road_km=round(dk * rng.uniform(1.18, 1.38), 1)))
    road_edges = pd.DataFrame(er)

    years = list(range(2015, 2024))
    alpha = np.log(b.pop2021 / 900 * (0.25 + u))
    hp = []
    for i, r in b.iterrows():
        for y in years:
            ye = 0.06 * (y - 2015) - (0.35 if y == 2020 else 0) - (0.1 if y == 2021 else 0)
            eff = 0.24 if (r.urm_treated and y >= 2018) else 0.0
            mu = math.exp(alpha[i] + ye + eff + rng.normal(0, 0.05))
            hp.append(dict(block=r.block, year=y, approvals=int(rng.poisson(mu))))
    housing = pd.DataFrame(hp)

    yrs = np.arange(2000, 2024)
    P01, P11, P21 = b.pop2001.sum(), b.pop2011.sum(), b.pop2021.sum()
    g1 = (P11 / P01) ** 0.1 - 1
    g2 = (P21 / P11) ** 0.1 - 1
    pop = []
    for y in yrs:
        if y <= 2011:
            pop.append(P01 * (1 + g1) ** (y - 2001))
        else:
            pop.append(P11 * (1 + g2) ** (y - 2011))
    pop = np.round(np.array(pop) * rng.normal(1, 0.002, len(yrs))).astype(int)
    veh = [118000.0]
    for y in yrs[1:]:
        g = 0.068 if y < 2012 else 0.104
        if y == 2020:
            g = -0.17
        if y == 2021:
            g = 0.24
        veh.append(veh[-1] * (1 + g + rng.normal(0, 0.012)))
    gddp = [9800.0]
    for y in yrs[1:]:
        g = 0.072 + rng.normal(0, 0.012)
        if y == 2020:
            g = -0.064
        if y == 2021:
            g = 0.105
        gddp.append(gddp[-1] * (1 + g))
    road_len = np.round(4200 + np.cumsum(rng.uniform(60, 140, len(yrs))) + 25 * (yrs - 2000), 1)
    elec_annual = None
    district_annual = pd.DataFrame(dict(year=yrs, population=pop, vehicles=np.round(veh).astype(int),
                                        gddp_cr=np.round(gddp, 1), road_km=road_len))

    months = pd.date_range("2015-01-01", "2023-12-01", freq="MS")
    clim = np.array([16.5, 19.5, 25.0, 30.5, 34.0, 32.0, 28.0, 27.0, 27.5, 25.5, 21.0, 17.5])
    temp = np.round(clim[months.month - 1] + rng.normal(0, 1.0, len(months)), 1)
    t = np.arange(len(months))
    cons = 255 + 1.35 * t + 7.8 * (temp - 25) + 10 * np.isin(months.month, [12, 1]) + rng.normal(0, 6, len(months))
    cons[(months.year == 2020) & np.isin(months.month, [4, 5])] -= 45
    elec = pd.DataFrame(dict(month=months, consumption_mu=np.round(cons, 1), temp_c=temp))
    district_annual["elec_mu"] = district_annual.year.map(elec.groupby(elec.month.dt.year).consumption_mu.sum().round(1))

    m2 = pd.date_range("2019-01-01", "2023-12-01", freq="MS")
    seas = np.array([248, 205, 160, 135, 125, 98, 72, 68, 85, 152, 232, 262])
    aqi = np.round(seas[m2.month - 1] * (1 - 0.02 * (m2.year - 2019)) + rng.normal(0, 12, len(m2))).astype(int)
    aqi_monthly = pd.DataFrame(dict(month=m2, aqi=aqi))

    sectors = ["Health", "Education", "Roads and Bridges", "Water Supply and Sanitation", "Power", "Urban Development"]
    base = [42, 65, 110, 58, 70, 35]
    cx = []
    for y in range(2010, 2024):
        row = dict(year=y)
        for s, bs in zip(sectors, base):
            row[s] = round(bs * (1.085 ** (y - 2010)) * rng.lognormal(0, 0.08) * (1.35 if (s == "Urban Development" and y >= 2017) else 1), 1)
        cx.append(row)
    capex = pd.DataFrame(cx)

    wtp = pd.DataFrame(dict(tehsil=TEHSILS,
                            plants=[4, 2, 2, 1, 2, 1],
                            capacity_mld=[186.0, 41.5, 38.0, 17.5, 35.0, 14.0]))

    sf = pd.DataFrame(dict(block=b.block))
    sf["police2023"] = rng.poisson(b.pop2021 / 60000 * (0.6 + u)) + 1
    sf["police2019"] = np.maximum(1, sf.police2023 - rng.binomial(sf.police2023, 0.12))
    sf["fire2023"] = rng.poisson(b.pop2021 / 180000 * (0.3 + 1.5 * u))
    sf["fire2019"] = np.maximum(0, sf.fire2023 - rng.binomial(sf.fire2023, 0.2))
    sf["anganwadi2023"] = rng.poisson(b.pop2021 / 1100 * (1.2 - 0.5 * u))
    sf["anganwadi2019"] = np.round(sf.anganwadi2023 * rng.uniform(0.88, 0.98, len(sf))).astype(int)

    notes = dict(
        contradiction_beds_block="Sihora",
        contradiction_pop_block="Lalpur",
        education_total_offset=120,
    )
    return World(b, hosp, st, road_edges, housing, district_annual, elec, aqi_monthly, capex, wtp, sf, notes)
