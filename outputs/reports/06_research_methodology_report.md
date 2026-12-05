# 6. Research methodology report

_Engine 1.0.0 · LLM qwen2.5:3b (local, Ollama) · generated from `outputs/oora.db`_

## Principles

1. **Numbers come from documents or from statistics, never from the LLM.** The LLM labels and classifies; every token it labels must appear verbatim in the source.
2. **Original vs generated** are separated in the schema (`origin`, `basis`), and every generated value carries lineage to the original observations and a methodology record.
3. **Methods are selected, not sprayed.** Each method has eligibility rules (variable type, n, distribution, structure); failing methods are recorded as rejected with reasons.
4. **Uncertainty is always reported**: confidence intervals (regression), credible intervals (Bayesian), prediction intervals (forecasts, kriging), propagated intervals (demand).
5. **Correlation is not causation.** Relationships are labelled by evidence level; causal language is used only for DiD / PSM estimates, with their identifying assumptions.
6. **Missing data and conflicts are reported**, never imputed silently. Conflicts keep all values; one canonical value is chosen by a documented rule.

## Research questions formulated automatically

**compare_groups** (3)

- Does Infrastructure Adequacy Index (equal weights, 0-100) differ between Covered under mission: yes and Covered under mission: no blocks?
- Does Infrastructure Pressure Index (0-100, higher = more pressure) differ between Covered under mission: yes and Covered under mission: no blocks?
- Does Residential building approvals per 100,000 population differ between Covered under mission: yes and Covered under mission: no blocks?

**compare_k_groups** (4)

- Does Infrastructure Adequacy Index (equal weights, 0-100) differ across tehsils?
- Does log population density differ across tehsils?
- Does Unemployment rate differ across tehsils?
- Does Green cover differ across tehsils?

**compare_paired** (5)

- Did Enrolment per 1,000 population change between 2018 and 2022 across blocks?
- Did Hospital beds per 100,000 population change between 2018 and 2022 across blocks?
- Did Hospitals per 100,000 population change between 2018 and 2022 across blocks?
- Did Schools per 100,000 population change between 2018 and 2022 across blocks?
- Did Teachers per 1,000 population change between 2018 and 2022 across blocks?

**contingency** (1)

- Is falling below the bed norm associated with covered under mission?

**demand_forecast** (1)

- How much hospital, school, teacher, doctor and water capacity will each block need in 5, 10 and 15 years?

**explain_cross_section** (4)

- What structural factors are associated with infrastructure adequacy across blocks?
- What explains electricity consumption per capita across blocks?
- Which blocks are likely to fall below the hospital-bed planning norm?
- How does the number of hospitals scale with urbanisation and density?

**forecast_series** (12)

- What will road length be in 5, 10 and 15 years?
- What will registered motor vehicles be in 5, 10 and 15 years?
- What will electricity consumption be in 5, 10 and 15 years?
- What will gddp be in 5, 10 and 15 years?
- What will air quality index be in 5, 10 and 15 years?
- What will capital expenditure on infrastructure - health be in 5, 10 and 15 years?
- What will capital expenditure on infrastructure - education be in 5, 10 and 15 years?
- What will capital expenditure on infrastructure - roads and bridges be in 5, 10 and 15 years?

**manova** (1)

- Do health service levels (jointly) differ by degree of urbanisation?

**panel** (1)

- How does residential building approvals respond to population within blocks over time?

**proportion_test** (1)

- Is the share of blocks below the bed norm different in urban and rural halves?

## Methodology record (16 required elements)

Every generated data point has: research objective; input variables (IDs, values); original data sources (document + page); statistical methodology; mathematical formula; calculation process (substituted numbers); model parameters; assumptions; data limitations; validation methodology; accuracy metrics; uncertainty; final output; evidence level; model version; execution timestamp – plus a reproducibility block (rule, signature, ordered input IDs, machine-readable recompute spec, CLI command).

See `outputs/methodology/` for rendered examples and `datasets/methodology.jsonl.gz` for all records.

## Example: projected hospital-bed gap

# Projected hospital beds gap vs current capacity — DP-M-000208

**Final output:** 217.021 no. — Navgarh Central (block), period 2028
**Evidence level:** model-based projection x planning norm (scenario)

## 1. Research objective
Future infrastructure requirement (additional capacity) in Navgarh Central by 2028.

## 2. Input variables
| ID | Role | Variable | Value | Unit | Geography | Period | Quality |
|---|---|---|---|---|---|---|---|
| DP-M-000207 | requirement | Projected hospital beds requirement at norm (2 per 1,000) | 2,144.02 | no. | Navgarh Central | 2028 | ok |
| DP-O-000361 | current_level | Hospital beds | 1,927 | no. | Navgarh Central | 2022 | ok |

## 3. Original data sources (document and page)
- DP-O-000035: *Population* = 531,755 persons (Navgarh Central, 2001) — 01_census_demographic_profile.pdf, page 1
- DP-O-000069: *Population* = 701,507 persons (Navgarh Central, 2011) — 01_census_demographic_profile.pdf, page 1
- DP-O-000103: *Population* = 897,402 persons (Navgarh Central, 2021) — 01_census_demographic_profile.pdf, page 1
- DP-O-002425: *Estimated population* = 5,357,282 persons (Navgarh, 2000) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002426: *Estimated population* = 5,442,348 persons (Navgarh, 2001) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002427: *Estimated population* = 5,553,324 persons (Navgarh, 2002) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002428: *Estimated population* = 5,639,800 persons (Navgarh, 2003) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002429: *Estimated population* = 5,755,533 persons (Navgarh, 2004) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002430: *Estimated population* = 5,876,380 persons (Navgarh, 2005) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002431: *Estimated population* = 5,952,446 persons (Navgarh, 2006) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002432: *Estimated population* = 6,053,685 persons (Navgarh, 2007) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002433: *Estimated population* = 6,188,468 persons (Navgarh, 2008) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002434: *Estimated population* = 6,317,095 persons (Navgarh, 2009) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002435: *Estimated population* = 6,419,171 persons (Navgarh, 2010) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002436: *Estimated population* = 6,547,331 persons (Navgarh, 2011) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002437: *Estimated population* = 6,638,625 persons (Navgarh, 2012) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002438: *Estimated population* = 6,743,446 persons (Navgarh, 2013) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002439: *Estimated population* = 6,871,073 persons (Navgarh, 2014) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002440: *Estimated population* = 7,015,382 persons (Navgarh, 2015) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002441: *Estimated population* = 7,116,050 persons (Navgarh, 2016) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002442: *Estimated population* = 7,222,481 persons (Navgarh, 2017) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002443: *Estimated population* = 7,353,013 persons (Navgarh, 2018) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002444: *Estimated population* = 7,510,822 persons (Navgarh, 2019) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002445: *Estimated population* = 7,624,287 persons (Navgarh, 2020) — 13_district_statistical_abstract.pdf, page 1
- DP-O-002446: *Estimated population* = 7,776,430 persons (Navgarh, 2021) — 13_district_statistical_abstract.pdf, page 1
- 28 original observations in total; first 25 embedded. Full list: GET /datapoints/DP-M-000208/lineage or `python -m oora lineage DP-M-000208`

## 4. Statistical methodology
Gap = projected requirement - current capacity.

## 5. Mathematical formula
`gap = requirement(T) - capacity(now)`

## 6. Calculation process
`2,144.02 - 1,927.00 = 217.02`

## 7. Model parameters
```
{'norm': 2.0, 'per': 1000, 'target_year': 2028, 'norm_source': 'config/norms.json'}
```

## 8. Assumptions
- Hospital beds per 1,000 population (planning target, assumption)
- current capacity unchanged unless stated

## 9. Data limitations
- norm is a configurable planning assumption
- population uncertainty propagated; norm uncertainty not
- inputs come from different periods (2022, 2028); see assumptions on period alignment

## 10. Validation methodology
population component temporally backtested; requirement is an arithmetic function of it

## 11. Accuracy metrics
{'method': 'shares fitted on [np.int32(2001), np.int32(2011)], predicted 2021 with the actual district total', 'mape': 1.5411456066910705, 'max_ape': 3.464608790291696, 'naive_constant_share_mape': 5.372793056999839}

## 12. Uncertainty
{'type': 'propagated from population 95% interval', 'lower': 125.9217043108547, 'upper': 310.6255333975996}

## 13. Version and reproducibility
- Model version: oora-engine 1.0.0 / rule model v1
- Executed: 2026-12-04T16:49:47Z
- Reproduce: `python -m oora explain DP-M-000208` (inputs: DP-M-000207, DP-O-000361)