"""Parsing of numbers, units and reporting periods found in Indian government documents."""
from __future__ import annotations

import datetime as dt
import re

MISSING_TOKENS = {"na", "n.a.", "n.a", "nil", "-", "--", "–", "—", "", "not available", "nr", "..", "…"}

_MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_number(text) -> tuple[float | None, str]:
    """Return (value, status). status: ok | missing | zero_dash | not_numeric.

    Handles Indian grouping (12,34,567), thousands separators, %, brackets, currency
    symbols and the words lakh / crore.
    """
    if text is None:
        return None, "missing"
    s = str(text).strip().replace("\n", " ")
    low = s.lower()
    if low in MISSING_TOKENS:
        return (None, "zero_dash") if low in {"-", "–", "—"} else (None, "missing")
    mult = 1.0
    if re.search(r"\blakh?s?\b", low):
        mult = 1e5
    elif re.search(r"\bcrores?\b|\bcr\b", low):
        mult = 1e7
    s2 = re.sub(r"(rs\.?|inr|₹|%|\blakhs?\b|\bcrores?\b|\bcr\b)", "", low).strip()
    neg = s2.startswith("(") and s2.endswith(")")
    s2 = s2.strip("()").replace(",", "").replace(" ", "")
    if re.fullmatch(r"[-+]?\d+(\.\d+)?", s2):
        v = float(s2) * mult
        return (-v if neg else v), "ok"
    return None, "not_numeric"


UNIT_RULES = [
    (r"sq\.?\s*km|km2|km²|square kilomet", "sq km", "area", None, 1.0),
    (r"^km$|kilomet|\(km\)|\bkm\b", "km", "length", None, 1.0),
    (r"rs\.?\s*lakh|₹\s*lakh|inr lakh", "INR crore", "currency", "rupee", 0.01),
    (r"rs\.?\s*crore|₹\s*crore|inr crore|rs crore", "INR crore", "currency", "rupee", 1.0),
    (r"\bmu\b|million units|gwh", "MU", "energy", "electricity", 1.0),
    (r"\bmld\b", "MLD", "volume_rate", "water", 1.0),
    (r"lpcd|litres per capita", "LPCD", "per_capita_rate", "water", 1.0),
    (r"µg/m|ug/m|μg/m", "µg/m³", "concentration", "pollutant", 1.0),
    (r"°c|deg c|celsius", "°C", "temperature", None, 1.0),
    (r"per 1000|per 1,000", "per 1000", "ratio", None, 1.0),
    (r"%|per cent|percent", "%", "percent", None, 1.0),
    (r"index", "index", "index", None, 1.0),
    (r"persons|population|people", "persons", "count", "person", 1.0),
    (r"students", "students", "count", "student", 1.0),
    (r"dwelling units|units", "dwelling units", "count", "dwelling_unit", 1.0),
    (r"no\.|number|nos|count", "no.", "count", None, 1.0),
]


def parse_unit(text: str | None) -> dict | None:
    if not text:
        return None
    low = text.lower().strip()
    for pat, unit, kind, entity, scale in UNIT_RULES:
        if re.search(pat, low):
            return dict(unit=unit, unit_kind=kind, entity=entity, scale=scale, raw=text)
    return None


def split_header(header: str) -> tuple[str, str | None, str | None]:
    """'Hospital beds (no.)' -> ('Hospital beds', 'no.', None);
    'Population 2011' -> ('Population', None, '2011'); 'Built-up area 2015 (%)' -> ('Built-up area', '%', '2015')."""
    h = re.sub(r"\s+", " ", (header or "").replace("\n", " ")).strip()
    unit = None
    m = re.search(r"\(([^)]*)\)\s*$", h)
    if m:
        unit = m.group(1).strip()
        h = h[: m.start()].strip()
    period = None
    m = re.search(r"\b((?:19|20)\d{2}(?:-\d{2,4})?)\s*$", h)
    if m:
        period = m.group(1)
        h = h[: m.start()].strip()
    return h, unit, period


def parse_period(text) -> dict | None:
    """Return dict(label, start, end, type) or None.

    '2011' -> calendar year; '2015-16' -> fiscal year Apr 2015 - Mar 2016;
    'Jan-2015' / '2015-01' -> month; '2001-2021' -> range (caption scope).
    """
    if text is None:
        return None
    s = str(text).strip()
    m = re.fullmatch(r"((?:19|20)\d{2})", s)
    if m:
        y = int(m.group(1))
        return dict(label=str(y), start=dt.datetime(y, 1, 1), end=dt.datetime(y, 12, 31), type="year")
    m = re.fullmatch(r"((?:19|20)\d{2})\s*[-–/]\s*(\d{2})", s)
    if m:
        y = int(m.group(1))
        y2 = int(str(y)[:2] + m.group(2))
        if y2 == y + 1:
            return dict(label=f"{y}-{m.group(2)}", start=dt.datetime(y, 4, 1), end=dt.datetime(y + 1, 3, 31), type="fiscal_year")
    m = re.fullmatch(r"([A-Za-z]{3})[a-z]*[-\s/]((?:19|20)\d{2})", s)
    if m and m.group(1).lower() in _MONTHS:
        mo, y = _MONTHS[m.group(1).lower()], int(m.group(2))
        end = (dt.datetime(y + (mo == 12), mo % 12 + 1, 1) - dt.timedelta(days=1))
        return dict(label=f"{y}-{mo:02d}", start=dt.datetime(y, mo, 1), end=end, type="month")
    m = re.fullmatch(r"((?:19|20)\d{2})-(\d{2})", s)
    if m and 1 <= int(m.group(2)) <= 12:
        y, mo = int(m.group(1)), int(m.group(2))
        end = (dt.datetime(y + (mo == 12), mo % 12 + 1, 1) - dt.timedelta(days=1))
        return dict(label=f"{y}-{mo:02d}", start=dt.datetime(y, mo, 1), end=end, type="month")
    m = re.fullmatch(r"((?:19|20)\d{2})\s*[-–]\s*((?:19|20)\d{4}|(?:19|20)\d{2})", s)
    if m:
        y1, y2 = int(m.group(1)), int(m.group(2))
        return dict(label=f"{y1}-{y2}", start=dt.datetime(y1, 1, 1), end=dt.datetime(y2, 12, 31), type="range")
    return None


def years_in(text: str) -> list[str]:
    """All period tokens in free text, fiscal years first."""
    if not text:
        return []
    out = re.findall(r"\b((?:19|20)\d{2}-\d{2})\b(?!\d)", text)
    rest = re.sub(r"\b(?:19|20)\d{2}-\d{2}\b", " ", text)
    rest = re.sub(r"\b(?:19|20)\d{2}\s*[-–]\s*(?:19|20)\d{2}\b", " ", rest)
    out += re.findall(r"\b((?:19|20)\d{2})\b", rest)
    return out


def caption_period(caption: str) -> dict | None:
    """Single reporting period of a caption: the last explicit year that is not part of a range."""
    ys = years_in(caption or "")
    if not ys:
        return None
    return parse_period(ys[-1])


def period_year(label: str | None) -> float | None:
    """Mid-point decimal year of a period label (for alignment and growth maths)."""
    p = parse_period(label) if label else None
    if not p:
        return None
    mid = p["start"] + (p["end"] - p["start"]) / 2
    return mid.year + (mid.timetuple().tm_yday - 1) / 365.25
