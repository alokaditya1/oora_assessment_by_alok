# 5. Model validation & accuracy report

_Engine 1.0.0 · LLM qwen2.5:3b (local, Ollama) · generated from `outputs/oora.db`_

Summary: {'pass': 19}

| Check | Status | Detail |
|---|---|---|
| every derived/model point has lineage | **pass** | 12,265/12,265 generated points have >=1 parent |
| every generated point has a methodology record | **pass** | 12,265/12,265 have a methodology document |
| lineage references existing points | **pass** | 0 dangling parent references |
| no circular derivations (point-level DAG) | **pass** | lineage graph: 14,375 nodes, 33,917 edges, acyclic=True |
| every generated point traces back to original observations | **pass** | all generated points have an original ancestor |
| derivation depth within cap | **pass** | max depth 5 (cap 6) |
| no duplicate generated indicators | **pass** | 0 duplicate signatures |
| one canonical value per (variable, geography, period) | **pass** | 0 keys with conflicting canonical values; 1 reported values independently confirmed by aggregation |
| values within physical ranges (percent 0-100, counts/levels >= 0) | **pass** | 0 out-of-range values |
| min-max scores within [0,100] | **pass** | 827 values checked |
| overfitting: in-sample vs out-of-sample R2 gap <= 0.25 | **pass** | 0 of 10 cross-validated regression models exceed the gap |
| every selected model has validation evidence or a documented reason | **pass** | 39/39 selected models |
| every rejected model has a documented reason | **pass** | 18 rejected models, 18 with reasons |
| forecasting: no look-ahead leakage (rolling-origin evaluation, horizons after history) | **pass** | 0 issues |
| methodology records complete (16 required fields + reproducibility block) | **pass** | 12,265 records; empty optional fields: {'data_limitations': 3019, 'model_parameters': 164, 'assumptions': 86} |
| independent recomputation of derived values | **pass** | 504/504 sampled derived values reproduced from stored parents + parameters (sample 600; not recomputed by this generic checker: {'dilution': 22, 'difference': 10, 'geometric_interp': 35, 'proportion': 14, 'norm': 9, 'norm_gap': 1, 'weighted_sum': 4, 'pressure': 1}) |
| extraction accuracy vs ground truth (synthetic corpus) | **pass** | 1,205/1,205 canonical block values equal the generator's truth (100.00%); all observations incl. non-canonical duplicates: 99.92% |
| data-quality issues detected and reported (not hidden) | **pass** | aggregate_mismatch: 2; conflict: 4; duplicate: 79 |
| minimum success criteria (Section 13) | **pass** | original_points=2,467, derived_variables=250, derived_points=12,265, statistical_methods=35, predictive_models_selected=24, advanced_methods_applied=14, composite_indices=3, demand_forecasts=9, methodology_coverage=1.00 |

## Extraction accuracy by variable (synthetic corpus ground truth)

| Variable | Accuracy |
|---|---|
| area | 100.00% |
| built_up_area | 100.00% |
| bus_stops | 100.00% |
| doctors | 100.00% |
| electricity_connections | 100.00% |
| electricity_consumption | 100.00% |
| enrolment | 100.00% |
| green_cover | 100.00% |
| hospital_beds | 100.00% |
| hospitals | 100.00% |
| households | 100.00% |
| households_with_tap_connection | 100.00% |
| literacy_rate | 100.00% |
| main_workers | 100.00% |
| marginal_workers | 100.00% |
| population | 100.00% |
| primary_health_centres | 100.00% |
| road_length | 100.00% |
| schools | 100.00% |
| sewer_network_length | 100.00% |
| sex_ratio | 100.00% |
| surfaced_road_length | 100.00% |
| teachers | 100.00% |
| unemployment_rate | 100.00% |
| urban_population | 100.00% |
| water_supply | 100.00% |

## Predictive accuracy

- Cross-sectional models: k-fold / leave-one-out out-of-sample RMSE, MAE, R2_oos (or AUC for binary outcomes).
- Forecasts: rolling-origin backtests vs naive / drift / seasonal-naive baselines (RMSE, MAE, MAPE, MASE); prediction intervals reported for every horizon.
- Spatial interpolation: leave-one-station-out cross-validation.
- Demand model: temporal backtest of block apportionment (2001+2011 -> 2021).
- **Limitation:** future values (2028-2038) have no ground truth; accuracy statements refer to backtests, not realised outcomes.

- Road length: ARIMA (AIC-selected, log scale) – backtest RMSE 42.081, MAPE 0.541%, MASE 0.268 (8 origins)
- Registered motor vehicles: Exponential (log-linear) trend – backtest RMSE 46,930, MAPE 8.683%, MASE 1.243 (8 origins)
- Electricity consumption: SARIMAX (temperature exogenous) – backtest RMSE 9.897, MAPE 1.946%, MASE 0.317 (6 origins)
- GDDP: Exponential (log-linear) trend – backtest RMSE 1,870.429, MAPE 4.051%, MASE 0.891 (8 origins)
- Air Quality Index: Holt-Winters additive – backtest RMSE 11.467, MAPE 6.614%, MASE 0.242 (3 origins)
- Capital expenditure on infrastructure - Health: Exponential (log-linear) trend – backtest RMSE 7.772, MAPE 6.653%, MASE 0.95 (2 origins)
- Capital expenditure on infrastructure - Education: Holt linear trend – backtest RMSE 2.572, MAPE 1.48%, MASE 0.248 (2 origins)
- Capital expenditure on infrastructure - Roads and Bridges: Exponential (log-linear) trend – backtest RMSE 43.95, MAPE 10.416%, MASE 1 (2 origins)
- Capital expenditure on infrastructure - Water Supply and Sanitation: Exponential (log-linear) trend – backtest RMSE 12.411, MAPE 6.065%, MASE 0.918 (2 origins)
- Capital expenditure on infrastructure - Power: Holt damped trend – backtest RMSE 13.949, MAPE 7.82%, MASE 0.914 (2 origins)
- Capital expenditure on infrastructure - Urban Development: naive – backtest RMSE 6.442, MAPE 4.648%, MASE 0.572 (2 origins)
- Estimated population: ARIMA (AIC-selected, log scale) – backtest RMSE 23,649, MAPE 0.267%, MASE 0.169 (8 origins)