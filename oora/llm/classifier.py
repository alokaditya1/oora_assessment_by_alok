"""Task 2 - LLM understanding & classification, with deterministic guards.

The LLM is used ONLY for semantics (names, categories, units *as words*, geography/period
references, relationships, indicator suggestions). It never supplies numbers:
  * numeric values always come from the regex/table parser;
  * every narrative token the LLM labels must exist verbatim in the source sentence;
  * units parsed from the document override any LLM unit guess;
  * suggested indicators are accepted only when every referenced variable exists in the catalogue
    and the operation is one the Python engine implements.
"""
from __future__ import annotations

import json
import re

from oora.llm import client
from oora.units import parse_unit

CATEGORIES = {
    "population_demographics": ["population", "household", "literacy", "sex ratio", "census", "demograph"],
    "healthcare": ["hospital", "bed", "doctor", "health", "phc", "clinic", "nurse"],
    "education": ["school", "enrol", "teacher", "student", "college"],
    "roads": ["road", "highway", "bridge", "pavement"],
    "transport_mobility": ["vehicle", "bus", "transport", "traffic", "rail", "metro"],
    "water_sewage": ["water", "tap", "sewer", "sewage", "lpcd", "treatment plant", "sanitation", "mld"],
    "electricity_energy": ["electric", "power", "energy", "consumption (mu)", "connections"],
    "real_estate": ["housing", "dwelling", "building approval", "real estate", "residential"],
    "employment_economy": ["worker", "unemploy", "employment", "gddp", "gdp", "income", "domestic product"],
    "environment": ["pm2.5", "pm10", "no2", "air quality", "aqi", "green cover", "temperature", "pollut", "forest"],
    "urban_development": ["built-up", "urban renewal", "mission", "built up"],
    "government_expenditure": ["expenditure", "capex", "outlay", "budget", "spending"],
}
CAT_DEFS = {
    "population_demographics": "people, households, literacy, sex ratio",
    "healthcare": "hospitals, beds, doctors, health centres",
    "education": "schools, teachers, enrolment",
    "roads": "road length and condition only",
    "transport_mobility": "vehicles, buses, public transport",
    "water_sewage": "drinking water supply, taps, sewers, treatment plants",
    "electricity_energy": "power connections and consumption",
    "real_estate": "housing and building approvals",
    "employment_economy": "workers, unemployment, district GDP/GDDP, income",
    "environment": "air pollution, green cover, climate",
    "urban_development": "built-up area, urban schemes",
    "government_expenditure": "public spending, budgets, capital outlay",
}
UNIT_KINDS = ["count", "population", "area", "length", "currency", "percent", "energy", "volume_rate",
              "per_capita_rate", "concentration", "temperature", "ratio", "index", "categorical", "other"]
POS_WORDS = ["hospital", "bed", "doctor", "school", "teacher", "road", "tap", "water supply", "sewer", "electricity conn",
             "bus stop", "green cover", "literacy", "phc", "primary health", "police", "fire station", "anganwadi",
             "treatment plant", "capacity"]
NEG_WORDS = ["pm2.5", "no2", "air quality index", "aqi", "unemploy", "pollut"]

STOP = {"number", "of", "no", "total", "the", "nos", "count"}


def make_key(label: str) -> str:
    s = label.lower().replace("&", "and").replace("pm2.5", "pm25")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    toks = [t for t in s.split() if t not in STOP]
    return "_".join(toks) or "unnamed"


def _singular(w: str) -> str:
    if w.endswith("ies"):
        return w[:-3] + "y"
    if w.endswith("ses") or w.endswith("xes"):
        return w[:-2]
    if w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def rule_classify(label: str, unit_raw: str | None, context: str = "") -> dict:
    low = f"{label} ({unit_raw or ''})".lower()
    cat = "other"
    order = ["government_expenditure", "urban_development"] + [c for c in CATEGORIES if c not in (
        "government_expenditure", "urban_development", "population_demographics")] + ["population_demographics"]
    name_low = label.lower()
    for c in order:
        if any(k in name_low for k in CATEGORIES[c]):
            cat = c
            break
    if cat == "other":
        for c in order:
            if any(k in low for k in CATEGORIES[c]):
                cat = c
                break
    if cat == "other" and re.search(r"\barea\b", name_low) and "sq" in low:
        cat = "geography"
    if "urban population" in low:
        cat = "population_demographics"
    pu = parse_unit(unit_raw) if unit_raw else None
    kind = pu["unit_kind"] if pu else "other"
    if "population" in label.lower() and kind in ("count", "other"):
        kind = "population"
    if kind == "other" and ("latitude" in low or "longitude" in low):
        kind = "coordinate"
    words = re.sub(r"[^a-z ]", " ", label.lower()).split()
    entity = (pu or {}).get("entity") or (_singular(words[-1]) if words else None)
    pol = 1 if any(w in low for w in POS_WORDS) else (-1 if any(w in low for w in NEG_WORDS) else 0)
    return dict(key=make_key(label), label=label.strip(), category=cat, subcategory=None, unit_kind=kind,
                entity=entity, polarity=pol, description=None, classified_by="rules", confidence=0.6)


SYS_CLASSIFY = (
    "You are a data librarian for an infrastructure statistics platform. You classify variable names "
    "extracted from Indian government reports. Return ONLY JSON. Never output numbers that are data values."
)


def llm_classify_batch(items: list[dict]) -> dict[str, dict]:
    """items: [{label, unit_raw, context}] -> {label: classification}. Falls back to rules per item."""
    out = {it["label"]: rule_classify(it["label"], it.get("unit_raw"), it.get("context", "")) for it in items}
    if not client.available():
        return out
    cats = "; ".join(f"{c} ({CAT_DEFS[c]})" for c in CATEGORIES)
    lines = "\n".join(f'{i + 1}. name="{it["label"]}" unit="{it.get("unit_raw") or ""}" table="{(it.get("context") or "")[:90]}"'
                      for i, it in enumerate(items))
    user = (
        f"Classify the variable(s) by what the variable NAME measures (the table title is only context).\nAllowed categories: {cats}. If none fits, propose a short new snake_case category.\n"
        f"Allowed unit_kind: {', '.join(UNIT_KINDS)}.\n"
        "polarity: 1 if a higher value means better services for residents (more hospitals, more coverage), -1 if a higher value is harmful (pollution, unemployment), 0 if neutral (population, area).\n"
        "If the variable is not about any listed category (e.g. police or fire services), invent a new category such as public_safety.\n"
        "entity: singular noun of what is measured (e.g. hospital, bed, person, km of road).\n"
        'Return {"items":[{"n":1,"category":"...","subcategory":"...","unit_kind":"...","entity":"...","polarity":0,'
        '"description":"one short sentence"}]}\n\nVariables:\n' + lines
    )
    res = client.chat_json(SYS_CLASSIFY, user)
    if not res or not isinstance(res.get("items"), list):
        return out
    for r in res["items"]:
        try:
            i = int(r.get("n")) - 1
            it = items[i]
        except (TypeError, ValueError, IndexError):
            continue
        base = out[it["label"]]
        rule_cat, rule_pol = base["category"], base["polarity"]
        cat = str(r.get("category") or "").strip().lower().replace(" ", "_")
        base["llm_category"] = cat
        base["rule_category"] = rule_cat
        base["llm_rule_agree"] = (cat == rule_cat) if rule_cat != "other" else None
        if rule_cat == "other" and cat and re.fullmatch(r"[a-z_]{3,40}", cat):
            base["category"] = cat
        sub = r.get("subcategory")
        if isinstance(sub, str) and sub.strip():
            base["subcategory"] = sub.strip()[:80]
        uk = str(r.get("unit_kind") or "")
        pu = parse_unit(it.get("unit_raw")) if it.get("unit_raw") else None
        if pu:
            pass
        elif uk in UNIT_KINDS:
            base["unit_kind"] = uk
            base["unit_inferred_by_llm"] = True
        ent = r.get("entity")
        if isinstance(ent, str) and 0 < len(ent) < 40 and not pu:
            base["entity"] = ent.strip().lower()
        try:
            pol = int(r.get("polarity", base["polarity"]))
            if rule_pol == 0 and pol in (-1, 0, 1):
                base["polarity"] = pol
        except (TypeError, ValueError):
            pass
        if isinstance(r.get("description"), str):
            base["description"] = r["description"][:240]
        base["classified_by"] = "llm"
        base["confidence"] = 0.85
        base["llm_raw"] = r
    return out


def classify_variables(items: list[dict], batch: int = 1) -> dict[str, dict]:
    out = {}
    for i in range(0, len(items), batch):
        out.update(llm_classify_batch(items[i:i + batch]))
    return out


SYS_NARR = (
    "You extract statistical facts from one sentence of a government report. You may only label numbers "
    "that appear in the sentence; copy each number token exactly as written. Return ONLY JSON."
)


def label_narrative(sentence: str, tokens: list[str], geos: list[str]) -> list[dict]:
    """Return [{token, variable, unit, period, geography, is_statistic}] for tokens found in sentence."""
    if not client.available() or not tokens:
        return []
    user = (
        f'Sentence: "{sentence}"\nNumber tokens: {json.dumps(tokens)}\nKnown places: {", ".join(geos[:60])}\n'
        "For each token give: variable (short noun phrase naming the quantity, e.g. 'Hospital beds'), "
        "unit as written (e.g. 'lakh persons', 'km', '%', 'no.'), period (year like 2011 or 2022-23, or null), "
        "geography (one known place or 'district'), is_statistic (false for years, page or table numbers).\n"
        'Return {"facts":[{"token":"...","variable":"...","unit":"...","period":null,"geography":"...","is_statistic":true}]}'
    )
    res = client.chat_json(SYS_NARR, user, max_tokens=800)
    facts = []
    for f in (res or {}).get("facts", []) if isinstance(res, dict) else []:
        tok = str(f.get("token", ""))
        if tok and tok in sentence and tok in tokens:
            facts.append(f)
    return facts


SYS_REL = "You are a statistician deciding how two measured variables relate. Return ONLY JSON."


def relation(label_a: str, ctx_a: str, label_b: str, ctx_b: str) -> str | None:
    """'same' (identical quantity, maybe different geography level), 'subset' (a is part of b), 'superset', 'different'."""
    if not client.available():
        return None
    user = (f'A: "{label_a}" (from: {ctx_a[:100]})\nB: "{label_b}" (from: {ctx_b[:100]})\n'
            "Is A the same quantity as B, a subset/part of B, a superset of B, or different?\n"
            'Return {"relation":"same|subset|superset|different","reason":"short"}')
    res = client.chat_json(SYS_REL, user, max_tokens=120)
    r = (res or {}).get("relation") if isinstance(res, dict) else None
    return r if r in ("same", "subset", "superset", "different") else None


SYS_SUGGEST = (
    "You are an infrastructure economist. Suggest derived indicators that can be computed from the listed "
    "variables. Do NOT compute anything and do NOT output numbers other than scaling constants. Return ONLY JSON."
)
ALLOWED_OPS = {"ratio", "per_capita", "density", "share", "growth", "difference"}


def suggest_indicators(catalog: list[dict]) -> list[dict]:
    """catalog: [{key,label,category,unit_kind}] -> validated suggestions."""
    if not client.available():
        return []
    keys = {c["key"] for c in catalog}
    listing = "\n".join(f'- {c["key"]}: {c["label"]} [{c["category"]}, {c["unit_kind"]}]' for c in catalog[:70])
    user = ("Variables:\n" + listing + "\n\nSuggest up to 12 meaningful cross-variable ratio indicators for infrastructure "
            "planning (e.g. students per teacher). Use only keys above.\n"
            'Return {"suggestions":[{"name":"...","operation":"ratio","numerator":"key","denominator":"key","rationale":"..."}]}')
    res = client.chat_json(SYS_SUGGEST, user, max_tokens=1200)
    out = []
    for s in (res or {}).get("suggestions", []) if isinstance(res, dict) else []:
        if s.get("operation") in ALLOWED_OPS and s.get("numerator") in keys and s.get("denominator") in keys \
                and s.get("numerator") != s.get("denominator"):
            out.append(s)
    return out
