"""Build docs/presentation.pptx from the delivered database and figures (numbers are never typed by hand).
Run: python docs/make_presentation.py"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "outputs" / "oora.db"
FIG = ROOT / "outputs" / "figures"
OUT = ROOT / "docs" / "presentation.pptx"
NAVY, GREY, ACCENT, LIGHT = RGBColor(0x1F, 0x3B, 0x57), RGBColor(0x55, 0x5F, 0x6B), RGBColor(0xD1, 0x49, 0x5B), RGBColor(0xF3, 0xF5, 0xF8)

con = sqlite3.connect(DB)
q = lambda sql, *a: con.execute(sql, a).fetchall()
one = lambda sql, *a: q(sql, *a)[0][0]


def payloads(kind):
    return [(n, json.loads(p)) for n, p in q("select name, payload from analysis_results where analysis_type=? order by id", kind)]


prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def slide(title, subtitle=None):
    s = prs.slides.add_slide(BLANK)
    bar = s.shapes.add_shape(1, 0, 0, prs.slide_width, Inches(0.12))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()
    tb = s.shapes.add_textbox(Inches(0.6), Inches(0.35), Inches(12.2), Inches(0.8))
    p = tb.text_frame.paragraphs[0]
    p.text = title
    p.font.size, p.font.bold, p.font.color.rgb = Pt(28), True, NAVY
    if subtitle:
        p2 = tb.text_frame.add_paragraph()
        p2.text = subtitle
        p2.font.size, p2.font.color.rgb = Pt(14), GREY
    ft = s.shapes.add_textbox(Inches(0.6), Inches(7.05), Inches(12.2), Inches(0.3))
    fp = ft.text_frame.paragraphs[0]
    fp.text = f"OORA technical assignment · {len(prs.slides)}"
    fp.font.size, fp.font.color.rgb = Pt(9), GREY
    fp.alignment = PP_ALIGN.RIGHT
    return s


def bullets(s, items, x=0.6, y=1.5, w=12.2, h=5.3, size=16):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, it in enumerate(items):
        lvl = 1 if it.startswith("  ") else 0
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = ("• " if lvl == 0 else "– ") + it.strip()
        p.level = lvl
        p.font.size = Pt(size - 2 * lvl)
        p.font.color.rgb = RGBColor(0x22, 0x2B, 0x35)
        p.space_after = Pt(6)
    return tb


def table(s, rows, x, y, w, col_w=None, size=11, h_row=0.32):
    nr, nc = len(rows), len(rows[0])
    t = s.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w), Inches(h_row * nr)).table
    for j in range(nc):
        if col_w:
            t.columns[j].width = Inches(col_w[j])
    for i, r in enumerate(rows):
        for j, v in enumerate(r):
            c = t.cell(i, j)
            c.text = str(v)
            for p in c.text_frame.paragraphs:
                p.font.size = Pt(size)
                p.font.bold = i == 0
                p.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF) if i == 0 else RGBColor(0x22, 0x2B, 0x35)
            c.fill.solid()
            c.fill.fore_color.rgb = NAVY if i == 0 else (LIGHT if i % 2 else RGBColor(0xFF, 0xFF, 0xFF))
    return t


def image(s, path, x, y, w=None, h=None):
    if Path(path).exists():
        s.shapes.add_picture(str(path), Inches(x), Inches(y), width=Inches(w) if w else None, height=Inches(h) if h else None)


def fmt(x, nd=1):
    return f"{x:,.{nd}f}" if isinstance(x, float) else f"{x:,}"


N = dict(docs=one("select count(*) from documents"), pages=one("select count(*) from pages"),
         orig=one("select count(*) from data_points where origin='original'"),
         der=one("select count(*) from data_points where origin!='original'"),
         dvars=one("select count(*) from variables where origin in ('derived','model')"),
         ovars=one("select count(*) from variables where origin='original'"),
         runs=one("select count(*) from model_runs"), sel=one("select count(*) from model_runs where status='selected'"),
         rej=one("select count(*) from model_runs where status='rejected'"),
         fams=one("select count(distinct family) from model_runs"), lin=one("select count(*) from lineage"),
         rq=one("select count(*) from research_questions"), tables=one("select coalesce(sum(n_tables),0) from pages"))
val = payloads("validation")[-1][1]

s = prs.slides.add_slide(BLANK)
bg = s.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height)
bg.fill.solid()
bg.fill.fore_color.rgb = NAVY
bg.line.fill.background()
tb = s.shapes.add_textbox(Inches(0.9), Inches(2.3), Inches(11.5), Inches(3))
p = tb.text_frame.paragraphs[0]
p.text = "AI-Powered Statistical Research & Automated Data Intelligence Engine"
p.font.size, p.font.bold, p.font.color.rgb = Pt(36), True, RGBColor(0xFF, 0xFF, 0xFF)
for line, sz in ((f"From {N['docs']} PDFs to {N['orig']:,} original observations, {N['der']:,} generated data points and "
                  f"{N['runs']} model evaluations, each traceable to document and page", 18),
                 ("OORA technical assignment · local open-source stack (Qwen2.5 via Ollama · statsmodels · PySAL · FastAPI)", 14)):
    pp = tb.text_frame.add_paragraph()
    pp.text, pp.font.size, pp.font.color.rgb = line, Pt(sz), RGBColor(0xD6, 0xE2, 0xEE)
    pp.space_before = Pt(14)

s = slide("What the engine does", "A research workflow, not a PDF-to-Excel converter")
bullets(s, ["Reads statistical PDFs (text, multi-page tables, scanned pages) and stores every number with document, page and the verbatim cell",
            "Uses a local open-source LLM to understand the information (variable meaning, category, polarity, units of narrative numbers); never to produce numbers",
            "Discovers derived indicators from metadata (unit kind, entity, geography level, periods, subset relations, norms), with no indicator programmed by name",
            "Formulates research questions, selects suitable methods and rejects unsuitable ones, with reasons",
            "Runs descriptive, inferential, econometric, time-series, advanced, causal and geospatial models, and reports uncertainty everywhere",
            "Validates its own output: lineage, cycles, duplicates, recomputation, ranges, overfitting, leakage, ground truth",
            "Writes a reproducible 16-element methodology record for every generated value; CLI + REST API to inspect any point"], size=17)

s = slide("System architecture", "15-step workflow · SQLite / PostgreSQL · every arrow preserves lineage")
image(s, ROOT / "docs" / "architecture.png", 0.9, 1.25, w=11.5)

s = slide("PDF extraction & data understanding", f"{N['docs']} documents · {N['pages']} pages · {N['tables']} tables · {N['orig']:,} original observations")
st = dict(q("select quality_status, count(*) from data_points where origin='original' group by 1"))
qi = dict(q("select issue_type, count(*) from quality_issues group by 1"))
gt = next((c for c in val["checks"] if c["check"].startswith("extraction accuracy")), {})
bullets(s, ["Synthetic development corpus (only the brief was provided): realistic messiness, with known ground truth",
            "  Indian digit grouping, lakh/crore, fiscal years, tables spanning pages, wide / long / series / point / edge layouts",
            "  NA and '-' cells, a scanned page (OCR via Tesseract), cross-document duplicates and contradictions, typos",
            "Six table layouts recognised automatically; captions supply variable, unit and period when headers do not",
            f"Quality issues reported, never hidden: duplicates {qi.get('duplicate', 0)}, conflicts {qi.get('conflict', 0)}, "
            f"aggregate mismatches {qi.get('aggregate_mismatch', 0)}, missing {st.get('missing', 0)}, unparseable {st.get('unparseable', 0)}",
            "Truncation guard: tables clipped at the page edge are flagged and excluded from derivations",
            f"Extraction accuracy vs ground truth: {gt.get('detail', 'n/a')}"], w=12.2, size=16)

s = slide("Open-source LLM: understanding, not calculating", "Qwen2.5-3B (Ollama, JSON mode, temperature 0, seed 42, cached)")
agree = sum(1 for (c,) in q("select classification from variables where origin='original'") if c and json.loads(c).get("llm_rule_agree"))
bullets(s, ["Classifies each new variable: category, sub-category, unit kind, entity, polarity (is more better?)",
            "Labels numbers found in narrative sentences; every label must refer to a token that appears verbatim (anti-hallucination guard)",
            "Judges whether two differently-worded variables are the same, a subset or different",
            "Suggests derived indicators: accepted only if they use existing variables and allowed operations",
            f"Cross-checked by a rule base: agreement on {agree}/{N['ovars']} variables; specific rule categories and document-stated units always win",
            "Swap models with OORA_LLM_MODEL (e.g. llama3.1:8b); OORA_LLM=0 runs the rules only. Responses are cached, so runs are reproducible"], size=17)

s = slide("Automated feature engineering", f"{N['dvars']} derived/model variables · {N['der']:,} generated data points · no indicator programmed by name")
bullets(s, ["Rules fire on metadata, e.g.:", "  count of a non-person entity -> per-capita rate (scale chosen automatically) + areal density",
            "  ratio-scale series -> CAGR, YoY growth; percentages -> percentage-point change", "  people / capacity per facility; best co-scaling denominator only",
            "  coverage % -> covered / uncovered counts; LPCD -> MLD; configurable norms -> requirement and gap",
            "  intensive measures -> polarity-oriented 0-100 scores, z-scores; skewed -> log", "  composite indices: equal vs PCA weights, leave-one-out sensitivity",
            "Refused automatically: density of people, growth of interval scales, facility / facility ratios, unrelated ratios",
            "One writer enforces: lineage · acyclic variable DAG · unique signature · valid inputs · depth cap · methodology"], w=6.6, size=14)
image(s, FIG / "features_by_rule.png", 7.3, 1.4, w=5.6)

ex = q("select d.id, m.doc from data_points d join variables v on v.id=d.variable_id join methodologies m on m.datapoint_id=d.id "
       "where v.key='hospital_beds_future_gap_projected' order by d.id limit 1")
s = slide("Every generated value is explainable", "python -m oora explain <id>  ·  python -m oora lineage <id>  ·  GET /datapoints/{id}/methodology")
if ex:
    dpid, doc = ex[0][0], json.loads(ex[0][1])
    fo = doc.get("final_output") or {}
    rows = [["Element", "Content"], ["Data point", f"{dpid}: {doc['data_point_name']} ({fo.get('geography')}, {fo.get('period')})"],
            ["Objective", doc["research_objective"][:110]], ["Formula", str(doc["mathematical_formula"])[:110]],
            ["Calculation", str(doc["calculation_process"])[:110]], ["Inputs", ", ".join(f"{i['datapoint_id']} ({i['role']})" for i in doc["input_variables"])[:110]],
            ["Original sources", ", ".join(doc["source_documents_and_pages"])[:110]], ["Assumptions", "; ".join(doc["assumptions"])[:110]],
            ["Uncertainty", json.dumps(doc["uncertainty"])[:110]], ["Evidence level", doc["evidence_level"]],
            ["Reproducibility", json.dumps(doc["reproducibility"].get("recompute")) + " · " + doc["reproducibility"]["command"]]]
    table(s, rows, 0.6, 1.4, 12.2, col_w=[2.2, 10.0], size=11)

s = slide("Statistical methodology coverage", f"{N['fams']} model families evaluated · {N['rq']} research questions formulated from metadata")
cols = [("Descriptive", ["mean/median/mode, variance, SD, CV", "percentiles, skewness, kurtosis", "distribution fit (AIC)", "IQR / z / MAD outliers",
                         "Pearson, Spearman, partial r (BH)", "missing-value analysis"]),
        ("Inferential", ["z, t (paired/Welch), Mann-Whitney", "Wilcoxon, ANOVA, Welch, Kruskal", "Tukey post-hoc, MANOVA", "chi-square, Fisher",
                         "bootstrap, permutation", "effect sizes, Holm/BH"]),
        ("Regression & econometrics", ["simple, multiple, polynomial", "logistic, Poisson, NB", "ridge, lasso, elastic net", "quantile, Gamma GLM",
                                       "panel FE/RE + Hausman", "full diagnostics, HC3 SE"]),
        ("Time series", ["trend, SES, Holt, Holt-Winters", "AR, MA, ARMA, ARIMA, SARIMAX", "VAR / VECM, Granger", "ADF/KPSS, change points",
                         "rolling-origin backtests", "5/10/15-yr PIs"]),
        ("Advanced & spatial", ["Bayesian, Monte Carlo, Markov", "PCA / FA, clustering, GMM", "anomaly detection, path SEM", "DiD, event study, PSM",
                                "Moran, LISA, Gi*, spatial lag/err", "kriging, KDE, 2SFCA network"])]
for i, (h, items) in enumerate(cols):
    x = 0.6 + i * 2.48
    box = s.shapes.add_shape(1, Inches(x), Inches(1.5), Inches(2.35), Inches(5.0))
    box.fill.solid()
    box.fill.fore_color.rgb = LIGHT
    box.line.color.rgb = RGBColor(0xC9, 0xD3, 0xDE)
    tb = s.shapes.add_textbox(Inches(x + 0.1), Inches(1.6), Inches(2.15), Inches(4.8))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.paragraphs[0].text = h
    tf.paragraphs[0].font.bold, tf.paragraphs[0].font.size, tf.paragraphs[0].font.color.rgb = True, Pt(14), NAVY
    for it in items:
        pp = tf.add_paragraph()
        pp.text, pp.font.size = it, Pt(12)
        pp.space_before = Pt(6)

s = slide("Automated model selection, including refusal", f"{N['runs']} evaluations · {N['sel']} selected · {N['rej']} rejected with documented reasons")
ms = payloads("model_selection")
rows = [["Objective", "Outcome type", "Selected", "Validation", "Rejected (examples)"]]
for n, p in ms[:5]:
    sel = p.get("selected") or {}
    oos = sel.get("out_of_sample") or {}
    metric = f"AUC {oos.get('auc'):.2f}" if oos.get("auc") is not None else (f"R²oos {oos.get('r2_oos'):.2f}" if oos.get("r2_oos") is not None else "")
    rows.append([n[:58], p["data_profile"]["variable_type"], sel.get("family", p.get("status")), metric,
                 "; ".join(r["model"] for r in p.get("rejected", []))[:60]])
table(s, rows, 0.6, 1.4, 8.2, col_w=[3.0, 1.2, 1.4, 0.9, 1.7], size=10, h_row=0.55)
bullets(s, ["Screen: collinearity, events-per-variable", "Profile: type, skew, normality, n", "Eligible methods by rule; fit and cross-validate",
            "Diagnostics: BP, White, DW, BG, JB, VIF, Cook", "Parsimony within 2% of best", "No model beats the mean? No prediction",
            "Forecasts must beat naive / drift / seasonal-naive and pass Ljung-Box; horizons longer than history refused"], x=9.0, y=1.4, w=4.0, size=13)

s = slide("Time series, forecasting & infrastructure demand", "Selected by rolling-origin backtest against baselines · 80% / 95% prediction intervals")
image(s, FIG / "forecast_electricity_consumption.png", 0.5, 1.35, w=6.2)
image(s, FIG / "forecast_estimated_population.png", 6.8, 1.35, w=6.2)
dem = payloads("demand_forecast")
sc = payloads("scenario_analysis")
mc = payloads("monte_carlo")
txt = []
if dem:
    bt = dem[0][1]["backtest"]
    txt.append(f"Demand model: district forecast -> block share-trend apportionment (backtest MAPE {bt['mape']:.2f}% vs {bt['naive_constant_share_mape']:.2f}% constant shares) "
               "-> requirements under configurable norms and status quo -> gaps with propagated intervals (beds, doctors, schools, teachers, water)")
if mc:
    qq = mc[0][1]["quantiles"]
    txt.append(f"Monte Carlo, additional district beds in 10 years: median {qq['p50']:,.0f} (90% interval {qq['p5']:,.0f}-{qq['p95']:,.0f}), propagating population and norm uncertainty")
bullets(s, txt, y=4.75, h=2.2, size=14)

s = slide("Advanced & causal modelling", "Applied only where the data support it; assumptions stated, causal language only with identification")
image(s, FIG / "did_event_study.png", 0.5, 1.35, w=6.3)
did = payloads("difference_in_differences")
psm = payloads("propensity_score_matching")
cat = payloads("method_catalog")
items = []
if did:
    d = did[0][1]
    items.append(f"DiD (TWFE, clustered SE): ATT {d['att']['estimate']:.3f} [{d['att']['ci95'][0]:.3f}, {d['att']['ci95'][1]:.3f}] "
                 f"≈ {d.get('att_pct_effect', 0):.0f}% more approvals; pre-trend p = {d['pre_trend_test'].get('p', float('nan')):.2f} (planted truth: 0.24)")
if psm:
    pp_ = psm[0][1]
    items.append(f"PSM (caliper 0.2 SD): ATT {pp_['att']:.3f}, bootstrap CI [{pp_['att_bootstrap_ci95'][0]:.3f}, {pp_['att_bootstrap_ci95'][1]:.3f}]")
if cat:
    c = cat[0][1]
    items.append("Applied: " + ", ".join(m for m, v in c.items() if v["decision"] == "applied"))
    items.append("Rejected: " + "; ".join(f"{m} ({v['reason']})" for m, v in c.items() if v["decision"] != "applied"))
bullets(s, items, x=7.0, y=1.35, w=5.9, h=5.5, size=13)

s = slide("Geospatial analysis", "Autocorrelation · hot spots · spatial econometrics · interpolation · network accessibility")
image(s, FIG / "map_adequacy_underserved.png", 0.5, 1.3, h=5.6)
items = []
for n, p in payloads("spatial_autocorrelation")[:3]:
    g = p["global_moran"]
    items.append(f"{n[:45]}: Moran's I = {g['I']:.2f} (p = {g['p_permutation']:.4f})")
for n, p in payloads("spatial_regression"):
    items.append(f"Spatial regression: {p['selected']} ({p['selection_rule']})")
for n, p in payloads("spatial_interpolation"):
    items.append(f"{n}: {p['selected']} selected by leave-one-out CV")
for n, p in payloads("gwr_decision"):
    items.append(f"GWR {p.get('status')}: n too small for local coefficients")
for n, p in payloads("underserved_areas"):
    items.append(f"Underserved for hospital beds ({len(p['blocks'])} blocks): 2SFCA bottom quartile and below norm")
bullets(s, items, x=7.0, y=1.4, w=5.9, size=13)

s = slide("Validation engine", f"{val['summary']}")
rows = [["Check", "Status", "Detail"]] + [[c["check"][:60], c["status"].upper(), c["detail"][:95]] for c in val["checks"]]
table(s, rows, 0.4, 1.3, 12.5, col_w=[4.2, 0.8, 7.5], size=8, h_row=0.27)

inc = ROOT / "outputs" / "reports" / "demo_incremental_upload.txt"
s = slide("Demo: upload a new dataset; new indicators appear automatically", "python -m oora upload data/new_upload/14_public_safety_social_infrastructure.pdf")
if inc.exists():
    lines = [l for l in inc.read_text().splitlines() if l.startswith(("New original", "   +", "Derived indicators", "   [", "New data points"))]
    tb = s.shapes.add_textbox(Inches(0.6), Inches(1.4), Inches(12.2), Inches(5.5))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, l in enumerate(lines[:22]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = l if len(l) < 150 else l[:147] + "..."
        p.font.size, p.font.name = Pt(12), "Menlo"
bullets(s, ["New category (public safety) classified by the LLM; per-capita, density, growth, scores and projections generated by the same metadata rules"],
        y=6.3, h=0.6, size=13)

s = slide("Limitations & next steps")
bullets(s, ["Development corpus is synthetic (only the brief was available); layout heuristics should be hardened on the evaluation PDFs",
            "36 blocks limit cross-sectional power: GWR and latent SEM are refused rather than over-fitted",
            "15-year horizons flagged low-reliability; future accuracy is not observable, so only backtest accuracy is claimed",
            "Planning norms are configurable assumptions; demand estimates are scenario-conditional",
            "Next: chart digitisation, cohort-component population projection (needs age data), PostgreSQL + Prefect deployment, "
            "active-learning loop for LLM/rule disagreements"], size=17)

prs.save(OUT)
print(OUT, len(prs.slides), "slides")
