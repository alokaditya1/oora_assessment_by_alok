"""Task 7: automated research-methodology document for every generated data point.

Each document covers the 16 required elements and is reproducible: it stores the input
data-point IDs, the symbolic formula, the substituted calculation, parameters, engine version and the
command that regenerates it. `render_markdown` turns a document into a readable report (used by the API
and the CLI `oora explain <id>`).
"""
from __future__ import annotations

import datetime as dt

from config.settings import ENGINE_VERSION

DEFAULT_VALIDATION = ("Independent recomputation: the validation engine re-evaluates the formula from the stored "
                      "input values and checks it matches the stored output (tolerance 1e-9 relative), checks value "
                      "range for the unit, and verifies lineage is acyclic and traces to original sources.")


def fmt(v):
    if v is None:
        return "NA"
    if isinstance(v, (int,)) or (isinstance(v, float) and v.is_integer() and abs(v) < 1e15):
        return f"{int(v):,}"
    return f"{v:,.6g}"


def build_methodology(w, dp, var, parents, method: dict, unc_note=None) -> dict:
    geo = w.geos.get(dp.geography_id)
    inputs = []
    for pid, role in parents:
        p = w.dps[pid]
        pv = w.vars_by_id(p.variable_id)
        inputs.append(dict(datapoint_id=pid, role=role, variable=pv.label, variable_key=pv.key, value=p.value,
                           unit=p.unit, geography=w.geos[p.geography_id].name if p.geography_id else None,
                           period=p.period, origin=p.origin, quality_status=p.quality_status))
    sources = []
    seen = set()
    for pid, _ in parents:
        for s in w.original_sources(pid):
            if s["datapoint_id"] not in seen:
                seen.add(s["datapoint_id"])
                sources.append(s)
    docs_pages = sorted({f'{s["document"]} p.{s["page"]}' for s in sources})
    n_sources = len(sources)
    MAX_EMBED = 25
    sources_embedded = sources[:MAX_EMBED]
    limitations = list(method.get("limitations", []))
    if unc_note:
        limitations.append(unc_note)
    flagged = [i for i in inputs if i["quality_status"] not in ("ok",)]
    if flagged:
        limitations.append("inputs with quality flags: " + ", ".join(f'{i["datapoint_id"]} ({i["quality_status"]})' for i in flagged))
    periods = sorted({i["period"] for i in inputs if i["period"]})
    if len(periods) > 1 and method.get("period_alignment_note", True):
        limitations.append(f"inputs come from different periods ({', '.join(periods)}); see assumptions on period alignment")
    unc = method.get("uncertainty") or {}
    if dp.lower is not None or dp.upper is not None:
        unc = {**unc, "lower": dp.lower, "upper": dp.upper}
    if not unc:
        unc = {"type": "deterministic transformation",
               "note": "No sampling uncertainty is introduced by the calculation itself; the result inherits the "
                       "measurement error of its inputs, which the source documents do not quantify."}
    return {
        "data_point_id": dp.id,
        "data_point_name": var.label,
        "variable_key": var.key,
        "category": var.category,
        "research_objective": method.get("objective"),
        "input_variables": inputs,
        "original_data_sources": sources_embedded,
        "original_data_sources_total": n_sources,
        "original_data_sources_note": (None if n_sources <= MAX_EMBED else
                                       f"{n_sources} original observations in total; first {MAX_EMBED} embedded. "
                                       f"Full list: GET /datapoints/{dp.id}/lineage or `python -m oora lineage {dp.id}`"),
        "source_documents_and_pages": docs_pages,
        "statistical_methodology": method.get("methodology"),
        "mathematical_formula": method.get("formula"),
        "calculation_process": method.get("calculation"),
        "model_parameters": method.get("parameters", {}),
        "assumptions": method.get("assumptions", []),
        "data_limitations": limitations,
        "validation_methodology": method.get("validation", DEFAULT_VALIDATION),
        "accuracy_metrics": method.get("accuracy", "not applicable: deterministic calculation with no ground truth to score against"),
        "uncertainty": unc,
        "final_output": {"value": dp.value, "unit": var.unit, "geography": geo.name if geo else None,
                         "geography_level": geo.level if geo else None, "period": dp.period},
        "evidence_level": method.get("evidence_level", "arithmetic identity on reported data"),
        "model_version": f"oora-engine {ENGINE_VERSION} / rule {method.get('rule', var.rule)} v{method.get('rule_version', '1')}",
        "execution_timestamp": dt.datetime.utcnow().isoformat(timespec="seconds") + "Z",
        "reproducibility": {"rule": method.get("rule", var.rule), "signature": dp.signature,
                            "input_ids": [p for p, _ in parents],
                            "recompute": method.get("recompute"),
                            "command": f"python -m oora explain {dp.id}"},
    }


def render_markdown(doc: dict) -> str:
    L = [f"# {doc['data_point_name']} — {doc['data_point_id']}", ""]
    fo = doc["final_output"]
    L += [f"**Final output:** {fmt(fo['value'])} {fo.get('unit') or ''} — {fo.get('geography')} ({fo.get('geography_level')}), period {fo.get('period')}",
          f"**Evidence level:** {doc.get('evidence_level')}", ""]
    L += ["## 1. Research objective", str(doc.get("research_objective")), ""]
    L += ["## 2. Input variables", "| ID | Role | Variable | Value | Unit | Geography | Period | Quality |", "|---|---|---|---|---|---|---|---|"]
    for i in doc["input_variables"]:
        L.append(f"| {i['datapoint_id']} | {i['role']} | {i['variable']} | {fmt(i['value'])} | {i['unit'] or ''} | {i['geography']} | {i['period']} | {i['quality_status']} |")
    L += ["", "## 3. Original data sources (document and page)"]
    for s in doc["original_data_sources"][:40]:
        L.append(f"- {s['datapoint_id']}: *{s['variable']}* = {fmt(s['value'])} {s['unit'] or ''} ({s['geography']}, {s['period']}) — {s['document']}, page {s['page']}")
    if doc.get("original_data_sources_note"):
        L.append(f"- {doc['original_data_sources_note']}")
    L += ["", "## 4. Statistical methodology", str(doc.get("statistical_methodology")), "",
          "## 5. Mathematical formula", f"`{doc.get('mathematical_formula')}`", "",
          "## 6. Calculation process", f"`{doc.get('calculation_process')}`", "",
          "## 7. Model parameters", "```", str(doc.get("model_parameters")), "```", "",
          "## 8. Assumptions"] + [f"- {a}" for a in doc.get("assumptions", [])] + ["",
          "## 9. Data limitations"] + [f"- {a}" for a in doc.get("data_limitations", [])] + ["",
          "## 10. Validation methodology", str(doc.get("validation_methodology")), "",
          "## 11. Accuracy metrics", str(doc.get("accuracy_metrics")), "",
          "## 12. Uncertainty", str(doc.get("uncertainty")), "",
          "## 13. Version and reproducibility",
          f"- Model version: {doc.get('model_version')}",
          f"- Executed: {doc.get('execution_timestamp')}",
          f"- Reproduce: `{doc['reproducibility'].get('command')}` (inputs: {', '.join(doc['reproducibility']['input_ids'][:12])}{' …' if len(doc['reproducibility']['input_ids']) > 12 else ''})"]
    return "\n".join(L)
