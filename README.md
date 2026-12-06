# OORA: AI-Powered Statistical Research & Automated Data Intelligence Engine

This system reads a set of statistical PDF documents about one geographical area and does the following:

- extracts every observation with its document and page reference;
- classifies the observations with a **local open-source LLM** (Qwen2.5-3B via Ollama);
- stores them in a structured repository;
- **discovers derived indicators automatically**, without indicators programmed by name;
- formulates research questions and selects statistical methods for each one, rejecting the unsuitable ones;
- runs descriptive, inferential, econometric, time-series, advanced and geospatial models;
- validates everything it produced.

Every generated value carries complete lineage and a reproducible methodology record.

![architecture](docs/architecture.png)

## Results on the development corpus

| Minimum required (brief section 13) | Target | Achieved |
|---|---|---|
| Original extracted data points | 50 | **2,467** (13 PDFs, 40 pages, 30 tables, incl. 1 OCR'd scanned table) |
| Derived / engineered variables | 100 | **250** variables, **12,265** generated data points |
| Statistical methodologies demonstrated | 10 | **35** model families evaluated (see `outputs/reports/04_model_selection_report.md`) |
| Predictive or inferential models | 5 | **24** selected models + 17 hypothesis tests |
| Advanced modelling demonstrations | 3 | **14** applied, 2 rejected with reasons |
| Composite infrastructure index | 1 | Adequacy index (equal and PCA weights) + Pressure index, with sensitivity analysis |
| Infrastructure demand forecasting model | 1 | Block-level demand for beds, doctors, schools, teachers and water at 5 and 10 years, plus 15 years where the history supports it, with 95% intervals |
| Methodology for every generated point | 100% | **100%** (12,265 / 12,265) |

The validation engine passes 19 of 19 checks:

- Lineage is complete and acyclic, and every generated point traces back to original observations.
- There are no duplicate indicators.
- 502 of 502 sampled derived values are reproduced exactly from their stored inputs.
- Extraction accuracy against the corpus ground truth is **100%** on canonical values.
- No look-ahead leakage was found in forecasting.
- No model shows a gap between in-sample and out-of-sample R² larger than 0.25.

Details are in `outputs/reports/05_validation_report.md`.

> **About the data.** Only the assignment brief was available, so `corpus_generator/` builds a realistic **synthetic** corpus for a fictional district ("Navgarh": 6 tehsils, 36 blocks). The 13 PDFs it produces contain Indian digit grouping, lakh/crore units, fiscal years, tables that span pages, wide/long/edge-list layouts, NA cells, a scanned page, duplicated values, contradictions between documents and planted causal effects. Every page is stamped *"SYNTHETIC DEVELOPMENT CORPUS"*. Because the true values are known, extraction accuracy and the recovery of planted effects can be measured. For example, the difference-in-differences estimate is 0.236 against a planted effect of 0.24.
>
> The engine contains no knowledge of these documents. To run it on the evaluation PDFs: `python -m oora run --reset --pdfs /path/to/pdfs`. With non-synthetic documents, the ground-truth check reports *"no ground truth: accuracy not claimed"*.

## Installation

Requirements: Python 3.10+, about 3 GB of disk for the model, and 8 GB RAM is enough (developed on an M1 MacBook Air).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# OCR for scanned pages
brew install tesseract            # macOS   (Ubuntu: sudo apt install tesseract-ocr)

# Local open-source LLM
brew install ollama               # or https://ollama.com/download
ollama serve &                    # if not already running as a service
ollama pull qwen2.5:3b
```

Configuration is through environment variables, with defaults in `config/settings.py`:

| Variable | Default | Purpose |
|---|---|---|
| `OORA_DB_URL` | `sqlite:///outputs/oora.db` | Any SQLAlchemy URL, e.g. `postgresql+psycopg://user:pw@host/oora` |
| `OORA_LLM` | `1` | Set to `0` to run with the rule-based classifier only |
| `OORA_LLM_URL`, `OORA_LLM_MODEL` | `http://localhost:11434`, `qwen2.5:3b` | Use any Ollama model (e.g. `llama3.1:8b`) |

LLM responses are cached in `outputs/llm_cache.json`, which is committed on purpose: the pipeline is reproducible even without Ollama running.

## Running

```bash
python -m corpus_generator.generate_corpus     # (optional) regenerate the synthetic PDFs -> data/raw, data/new_upload
python -m oora run --reset                     # full 15-step pipeline on data/raw (about 10 minutes with the LLM cache)
python -m oora run --reset --pdfs /some/dir    # ... on any folder of PDFs, Excel workbooks and CSV files
python -m oora upload data/samples/15_financial_inclusion_services.xlsx data/samples/16_public_amenities.csv
                                               # incremental upload of spreadsheet inputs
python -m oora status                          # repository summary
pytest -q                                      # unit tests (14)
python -m oora serve                           # REST API -> http://127.0.0.1:8000/docs
```

### Input formats

| Format | Extractor | Notes |
|---|---|---|
| PDF (text layer or scanned) | `oora/extraction/pdf_extract.py` | ruled and unruled tables, tables that span pages, OCR for scanned pages, narrative sentences |
| Excel `.xlsx` / `.xlsm` | `oora/extraction/tabular_extract.py` | every visible sheet; several tables per sheet (split at blank rows); title rows become captions; merged two-row headers are flattened (`Bank branches (no.)` over `2018 / 2020` becomes `Bank branches 2018 (no.)`); single-cell notes become narrative sentences; formulas are read as their cached values |
| CSV / TSV | `oora/extraction/tabular_extract.py` | delimiter (`,` `;` tab `|`) and encoding detected; the file name is the caption when there is no title row |

Every extractor returns the same intermediate structure (tables with captions, headers and rows, plus sentences and a page or sheet reference). Interpretation, LLM classification, storage, feature discovery, statistics and lineage are therefore the same for every format. For a spreadsheet, the "page" of an observation is the sheet number, and its table reference names the sheet (`15_financial_inclusion_services!Banking#T1`). Lineage therefore still reaches the exact row and column. Legacy `.xls` files should be saved as `.xlsx` first.

`data/samples/` holds a synthetic workbook and CSV (`python -m corpus_generator.make_tabular_samples`). When they are uploaded onto the delivered database, they add 6 variables, 20 derived indicators (per-capita, density, growth, CAGR, logs, z-scores) and 1,595 points, and validation still passes 19 of 19. The same bank-branch value appears on two sheets; it is recognised as a duplicate, not stored twice.

## Demonstration script (brief section 16)

The data point IDs below refer to the committed `outputs/oora.db`.

| # | Demonstration | How |
|---|---|---|
| 1 | Upload multiple PDFs and extract structured data | `python -m oora run --reset` (log: `outputs/reports/pipeline_run_log.txt`), or `POST /upload`. Output: `outputs/datasets/original_dataset.csv`, `outputs/reports/01_extraction_report.md` |
| 2 | LLM understands and classifies information | Classification table in report 01 (LLM category vs rule category, with agreement). Narrative sentences are labelled by the LLM under the verbatim-token guard. `GET /variables` |
| 3 | Relationships between variables | `GET /relationships`, `outputs/datasets/relationships.csv`. Each relationship is labelled: definitional (subset/same), correlation (BH-adjusted), partial association, elasticity, or causal estimate (DiD, with stated assumptions) |
| 4 | New data points generated by statistical methods | `outputs/reports/02_feature_engineering_report.md`, `derived_dataset.csv`. Example: `python -m oora explain DP-D-010137` (adequacy index for Piparia) |
| 5 | Automated model selection | `outputs/reports/04_model_selection_report.md`. Each objective has candidates, rejected models (with reasons) and the selection rationale; `GET /models?status=rejected` |
| 6 | Run a predictive model and show validation | `python -m oora explain DP-M-000169` (population 2033: ARIMA selected by rolling-origin backtest against baselines, 95% prediction interval). Forecast table and charts in report 03; accuracy in report 05 |
| 7 | Open any generated point: full methodology | `python -m oora explain DP-M-000791` (projected hospital-bed gap, Piparia 2033) and `python -m oora lineage DP-M-000791` (tree down to document and page). API: `GET /datapoints/DP-M-000791/methodology?format=markdown` |
| 8 | Upload a new dataset; derived indicators appear automatically | `python -m oora upload data/new_upload/14_public_safety_social_infrastructure.pdf`. The new variables (police stations, fire stations, crimes, …) are classified, and per-capita, density, crime rates, growth, normalised scores and more are generated without any code naming them. A recorded run is in `outputs/reports/demo_incremental_upload.txt` |

## Repository layout

```
config/            settings.py (env-driven), norms.json (planning norms; explicit, editable assumptions)
corpus_generator/  world.py (seeded latent world = ground truth), generate_corpus.py (renders the messy PDFs)
data/raw/          13 development PDFs          data/new_upload/  1 PDF for the incremental-upload demo
data/samples/      Excel workbook + CSV for the spreadsheet extractor (synthetic)
oora/
  extraction/      pdf_extract.py (PyMuPDF, pdfplumber, Tesseract OCR), tabular_extract.py (Excel, CSV/TSV),
                   interpret.py (layouts, captions, narrative tokens)
  llm/             client.py (Ollama JSON mode, cache), classifier.py (classification, narrative labelling, relations, suggestions)
  ingest.py        documents -> raw records -> variables -> geographies -> original data points; quality issues
  units.py         Indian number formats, lakh/crore, unit normalisation, fiscal-year periods
  db.py            SQLAlchemy schema (15 tables)
  store.py         DerivedWriter: the only way to write generated values (lineage, DAG, duplicates, valid inputs, depth, methodology)
  features/        engine.py (metadata-driven feature discovery), composite.py (composite indices + sensitivity)
  stats/           descriptive, inferential, regression, timeseries, advanced, spatial
  selection/       model_selection.py (11-step selection with rejection)
  research/        studies_core.py, studies_advanced.py (research questions -> methods -> stored results), methodology.py
  validation/      engine.py (lineage, duplicates, recomputation, ranges, overfitting, leakage, ground truth, success criteria)
  reports/         export.py (datasets, methodology records, figures, reports)
  pipeline.py      15-step workflow + incremental upload          api.py  FastAPI          __main__.py  CLI
outputs/           oora.db (structured database), datasets/, methodology/, reports/, figures/, llm_cache.json
docs/              architecture.png, presentation.pptx, make_architecture.py, make_presentation.py
tests/             unit tests for parsing, lineage guards, model rejection, forecast refusal, anti-hallucination
```

## Deliverables (brief section 15)

| # | Deliverable | Location |
|---|---|---|
| 1 | Complete working source code | `oora/`, `config/`, `corpus_generator/` |
| 2 | System architecture diagram | `docs/architecture.png` |
| 3 | PDF extraction pipeline (plus Excel and CSV) | `oora/extraction/`, `oora/ingest.py`, `oora/units.py` |
| 4 | Open-source LLM integration | `oora/llm/` (Qwen2.5-3B, Ollama) |
| 5 | Structured database | `outputs/oora.db` (SQLite; PostgreSQL-ready schema in `oora/db.py`) |
| 6 | Original extracted dataset | `outputs/datasets/original_dataset.csv` |
| 7 | Derived dataset | `outputs/datasets/derived_dataset.csv` (+ `variables.csv`, `lineage.csv`) |
| 8 | Statistical modelling modules | `oora/stats/` |
| 9 | Automated feature engineering engine | `oora/features/` |
| 10 | Automated model selection mechanism | `oora/selection/model_selection.py`, `oora/stats/timeseries.py` (forecast selection), `oora/stats/advanced.py` (method catalogue) |
| 11 | Predictive modelling demonstrations | `outputs/reports/03_statistical_analysis_report.md` §3.3–3.7, `outputs/figures/` |
| 12 | Research methodology reports | `outputs/reports/06_research_methodology_report.md`, `outputs/methodology/*.md`, `outputs/datasets/methodology.jsonl.gz` |
| 13 | Model validation and accuracy report | `outputs/reports/05_validation_report.md` |
| 14 | Data lineage implementation | `oora/store.py`, `lineage` table, `python -m oora lineage <id>`, `GET /datapoints/{id}/lineage` |
| 15 | README | this file |
| 16 | Final technical presentation | `docs/presentation.pptx` |

## Key design decisions

**The LLM never produces numbers.**
- Every value comes from a table cell, an OCR cell or a regex token in a sentence.
- The LLM only labels: variable name, category, polarity, unit and period of a token. Any label whose token does not appear verbatim in the sentence is discarded.
- Units stated in the document override the LLM.
- A rule base cross-checks the LLM's categories, and agreement is recorded per variable.

**Original and generated data are separated.**
- `origin` takes the values `original`, `derived` or `model`.
- `basis` takes the values `reported`, `reported_inferred_metadata`, `derived` or `model_estimate`.
- IDs carry the same distinction: `DP-O-…`, `DP-D-…`, `DP-M-…`.

**Feature discovery is metadata-driven.**
- Rules are triggered by unit kind, entity, category, geography level, available periods, subset relations and configurable norms.
- Examples:
  - every count of a non-person entity gets a per-capita rate on a sensible scale and an areal density;
  - ratio-scale series get CAGR and YoY growth;
  - percentages get percentage-point change;
  - intensive measures are normalised in the direction of their polarity.
- Meaningless constructs are refused: density of people-type entities, growth of interval-scale or percentage values, ratios of unrelated variables.

**One writer enforces the guarantees.**
- No circular derivations: a variable-level DAG is checked before every new variable.
- No duplicate indicators: each signature is unique per (variable, geography, period).
- No unsupported estimates: every parent must be an existing, non-missing canonical value.
- A depth cap applies.
- A 16-element methodology record is written for every point, plus a machine-readable recompute spec.

**Methods are selected, not sprayed.**
- Each objective goes through screening (collinearity and events-per-variable), a data profile (variable type, skewness, normality, n), eligible candidates, cross-validated comparison, assumption diagnostics, parsimony and rejection.
- If nothing beats the benchmark, no model is selected.
- Forecasts must beat naive, drift or seasonal-naive baselines in rolling-origin backtests and have white-noise residuals. Horizons longer than the history are refused.

**Uncertainty is always reported.**
- Confidence intervals for regression, credible intervals for Bayesian models, prediction intervals for forecasts and kriging, and propagated intervals for demand.
- Monte Carlo is used for compound uncertainty.

**Correlation is distinguished from causation.**
- Every relationship carries an evidence level.
- Causal language is used only for DiD and PSM, alongside their identifying assumptions: the pre-trend test and covariate balance are reported.

**Missing data and conflicts are visible.**
- Duplicates, cross-document conflicts (all values kept, one canonical by a documented rule), aggregate mismatches, missing and unparseable cells are all stored as quality issues and shown in the reports.
- Nothing is imputed silently. Geometric population interpolation is an explicit derived rule with its own methodology.

## Statistical coverage (brief Task 4)

**Descriptive**
- Mean, median, mode, variance, SD, CV, percentiles, quartiles, skewness and kurtosis.
- Distribution fitting by AIC; outliers by IQR, z-score and MAD.
- Correlation (Pearson, Spearman, partial) with Benjamini–Hochberg control; missing-value analysis.

**Inferential**
- One-sample and two-proportion z-tests; t-tests (paired, independent, Welch); Mann-Whitney and Wilcoxon.
- ANOVA, Welch ANOVA and Kruskal–Wallis with Tukey post-hoc; MANOVA; chi-square and Fisher.
- Bootstrap and permutation tests; confidence intervals and effect sizes; Holm, BH and Bonferroni correction.

**Regression and econometrics**
- Simple, multiple and polynomial regression; logistic, Poisson and negative binomial (with an overdispersion test).
- Ridge, lasso and elastic net; quantile regression; Gamma GLM.
- Panel models: pooled, fixed effects and random effects, with the Hausman test.
- Diagnostics: VIF, Breusch–Pagan, White, Durbin–Watson, Breusch–Godfrey, Jarque–Bera, Shapiro, Cook's distance, HC3 standard errors.

**Time series**
- Trend models; simple, Holt, damped and Holt–Winters exponential smoothing; AR, MA, ARMA and ARIMA; SARIMAX with temperature as an exogenous input.
- Multivariate: VAR or VECM chosen by the Johansen test, with Granger causality.
- Stationarity (ADF and KPSS); change-point detection (PELT); rolling-origin backtests; 5/10/15-year forecasts with 80% and 95% prediction intervals.

**Advanced (applied)**
- Bayesian conjugate regression and Beta-Binomial inference.
- Monte Carlo simulation; Markov chain on AQI bands.
- PCA and factor analysis (KMO and Bartlett tests).
- K-means, Ward hierarchical clustering and GMM; Isolation Forest with MCD anomaly detection.
- Path analysis (SEM with observed variables); DiD with event study; propensity score matching.

**Advanced (rejected with reasons)**
- Regression discontinuity: no running variable with a cut-off.
- Survival analysis: no time-to-event data.
- Latent-variable SEM: n = 36 is too small.

**Geospatial**
- Global Moran's I, LISA and Getis–Ord Gi* hot spots.
- OLS with LM tests, choosing between spatial lag and spatial error models (ML).
- GWR rejected for n < 50.
- Kernel density of hospital beds; IDW vs ordinary kriging chosen by leave-one-out CV.
- Road-network shortest paths, betweenness and 2SFCA accessibility; underserved-area detection.
- Spatially constrained clustering.

## Limitations

- The development corpus is synthetic. The engine is generic, but the table-layout heuristics have so far only been tested on that corpus's layouts; complex real-world layouts may need additional layout handlers.
- The local 3B model sometimes picks a weak category for a variable outside its examples (in the spreadsheet sample, bank branches and ATMs were filed under `government_expenditure`). The choice and the rule-base alternative are both stored in `variables.classification`, so they can be audited. A larger local model (`OORA_LLM_MODEL`) or one more keyword list in `classifier.CATEGORIES` fixes this without code changes elsewhere.
- n = 36 blocks limits cross-sectional power. Local models (GWR, latent SEM) are refused for that reason rather than run.
- Long-horizon forecasts (15 years from 24 years of history) are flagged as low reliability. Future values have no ground truth, so accuracy is stated for backtests only.
- Planning norms (`config/norms.json`) are configurable assumptions, not facts. Demand estimates are scenario-conditional.
- The SQLite file is the delivered database. For multi-user or production use, set `OORA_DB_URL` to PostgreSQL; the schema is the same.
