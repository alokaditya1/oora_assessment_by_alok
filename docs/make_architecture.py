"""Render docs/architecture.png (system architecture diagram). Run: python docs/make_architecture.py"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).with_name("architecture.png")
C = dict(ing="#dbe9f6", llm="#fde2c8", db="#e3f1df", feat="#efe2f5", stat="#fbe0e3", val="#fff4c2", out="#e6e6e6", edge="#33475b")

fig, ax = plt.subplots(figsize=(16, 10))
ax.set_xlim(0, 160)
ax.set_ylim(0, 100)
ax.axis("off")


def box(x, y, w, h, title, lines, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.5", fc=color, ec=C["edge"], lw=1.1))
    ax.text(x + w / 2, y + h - 2.2, title, ha="center", va="top", fontsize=10.5, weight="bold", color="#1b2a38")
    ax.text(x + 1.5, y + h - 6.0, "\n".join(lines), ha="left", va="top", fontsize=7.6, color="#1b2a38", linespacing=1.35)
    return (x, y, w, h)


def arrow(a, b, text="", side="r", rad=0.0):
    (x1, y1, w1, h1), (x2, y2, w2, h2) = a, b
    if side == "r":
        p, q = (x1 + w1, y1 + h1 / 2), (x2, y2 + h2 / 2)
    elif side == "d":
        p, q = (x1 + w1 / 2, y1), (x2 + w2 / 2, y2 + h2)
    else:
        p, q = (x1 + w1 / 2, y1 + h1), (x2 + w2 / 2, y2)
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=13, lw=1.3, color=C["edge"], connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + 1.2, text, ha="center", fontsize=7, style="italic", color="#33475b")


ax.text(80, 98, "OORA - AI-Powered Statistical Research & Automated Data Intelligence Engine", ha="center", fontsize=15, weight="bold")
ax.text(80, 94.6, "Local, open-source stack · every generated value is traceable to document + page · numbers never come from the LLM",
        ha="center", fontsize=9, color="#555")

pdf = box(2, 66, 24, 24, "1  PDF documents", ["data/raw (corpus)", "data/new_upload, POST /upload", "SHA-256 de-duplication", "", "text · tables · scanned pages"], C["out"])
ext = box(31, 62, 30, 28, "2  Extraction", ["oora/extraction", "PyMuPDF text + layout", "pdfplumber tables (multi-page join)", "Tesseract OCR for image regions",
                                                              "caption -> variable, unit, period", "6 table layouts: wide / long / series /", "  points / edges / standard",
                                                              "Indian digits, lakh/crore, FY, NA, '-'", "verbatim RawRecord for every cell"], C["ing"])
llm = box(66, 66, 28, 24, "3  Open-source LLM", ["oora/llm", "Qwen2.5-3B via Ollama, JSON mode, T=0", "variable classification + polarity", "narrative fact labelling",
                                                            "synonym / subset relations", "indicator suggestions (validated)", "guard: tokens must appear verbatim", "rule base cross-check + disk cache"], C["llm"])
dbx = box(99, 60, 30, 30, "4  Structured repository", ["oora/db.py", "SQLite (dev) / PostgreSQL via OORA_DB_URL", "documents · pages · raw_records", "variables · categories · geographies",
                                                                     "data_points (original | derived | model)", "lineage (DAG) · methodologies", "quality_issues (dup / conflict / mismatch)",
                                                                     "relationships · research_questions", "model_runs · analysis_results"], C["db"])
qa = box(134, 66, 24, 24, "Quality engine", ["duplicates across sources", "conflicts: canonical by rule", "aggregate consistency", "missing / unparseable", "(reported, never hidden)"], C["val"])

feat = box(2, 22, 36, 34, "7  Feature engine", ["oora/features", "metadata-driven rules - no named indicators:", " population interpolation, aggregation", " per-capita, density, shares, ratios",
                                                                 " coverage counts, norm requirements & gaps", " CAGR / change / YoY / rolling / lags", " z-score, min-max, log transforms",
                                                                 " capacity projections, interactions", " composite indices (equal / PCA weights)", "DerivedWriter: lineage + DAG + signature +",
                                                                 "  valid inputs + depth cap + methodology"], C["feat"])
res = box(43, 22, 40, 34, "5-11  Research engine", ["oora/research · stats · selection", "profiles · correlations (BH) · hypothesis tests", "auto research questions from metadata",
                                                                           "model selection (oora/selection): screen, test", "  assumptions, CV-compare, reject, select",
                                                                           "OLS/ridge/lasso/GLM/logit/Poisson/NB/quantile", "panel FE/RE + Hausman · VAR/VECM",
                                                                           "ETS/ARIMA/SARIMAX vs baselines, backtests", "Bayesian · PCA/FA · clustering · anomalies",
                                                                           "DiD + event study · PSM · Markov · path", "Moran/LISA/Gi* · spatial lag/error · kriging",
                                                                           "2SFCA · demand forecast · Monte Carlo"], C["stat"])
val = box(88, 22, 30, 34, "12  Validation engine", ["lineage complete, acyclic, rooted in", "  original observations", "no duplicate indicators",
                                                    "independent recomputation (sample)", "range checks", "overfitting (in vs out-of-sample)", "forecast leakage checks",
                                                    "methodology completeness", "accuracy vs ground truth (if any)", "success criteria"], C["val"])
outp = box(123, 22, 35, 34, "13-15  Outputs & access", ["methodology record per generated point", "  (16 elements + reproducibility block)", "datasets/*.csv, methodology.jsonl.gz",
                                                        "reports/*.md · figures/*.png", "CLI: python -m oora run | upload |", "  explain | lineage | validate | serve",
                                                        "FastAPI: /datapoints/{id}/methodology,", "  /lineage, /models, /upload, /validation", "new derived data feed back into the repo"], C["out"])

arrow(pdf, ext)
arrow(ext, llm, "labels only")
arrow(llm, dbx, "classified")
arrow(dbx, qa)
ax.add_patch(FancyArrowPatch((106, 59.6), (20, 56.6), arrowstyle="-|>", mutation_scale=13, lw=1.3, color=C["edge"]))
ax.text(62, 59.2, "original observations + metadata", ha="center", fontsize=7, style="italic", color="#33475b")
arrow(feat, res)
arrow(res, val)
arrow(val, outp)
ax.add_patch(FancyArrowPatch((140, 56), (124, 60), arrowstyle="-|>", mutation_scale=13, lw=1.3, color=C["edge"], connectionstyle="arc3,rad=0.3"))
ax.text(141, 58.5, "derived & model points\nstored with lineage", fontsize=7, style="italic", color="#33475b")
ax.text(80, 14, "Pipeline orchestration: oora/pipeline.py (15 steps, run log in pipeline_runs) · incremental upload re-runs extraction + feature discovery "
        "on the whole repository, so new documents automatically combine with existing variables", ha="center", fontsize=8.2, color="#333")
ax.text(80, 10.5, "Scalability: stateless steps over a relational store; PostgreSQL by config; LLM calls cached and batched; "
        "per-document ingestion is idempotent (hash), derived writes are idempotent (signatures)", ha="center", fontsize=8.2, color="#333")
fig.savefig(OUT, dpi=150, bbox_inches="tight")
print(OUT)
