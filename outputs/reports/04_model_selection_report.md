# 4. Automated model selection report

_Engine 1.0.0 · LLM qwen2.5:3b (local, Ollama) · generated from `outputs/oora.db`_

178 model evaluations across 44 objectives: 39 selected, 121 compared and not selected, 18 rejected with documented reasons.

![](../figures/model_selection_outcomes.png)

### How does the number of hospitals scale with urbanisation and density?

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Poisson GLM (log link) | Poisson GLM (log link) | **selected** | RMSE_oos 4.755, R2_oos 0.531 |  |
| OLS | OLS | **rejected** |  | count outcome: OLS ignores the mean-variance relationship and can predict negative counts |
| Negative Binomial (NB2) | Negative Binomial (NB2) | **candidate** | RMSE_oos 4.755, R2_oos 0.531 |  |

### What explains electricity consumption per capita across blocks?

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| OLS electricity_consumption_per_capita ~ log_pop_density + capex_per_capita + unemployment_rate | OLS | **selected** | RMSE_oos 54.936, R2_oos 0.928 |  |
| Polynomial (degree 2) in log_pop_density | Polynomial (degree 2) in log_pop_density | **rejected** |  | quadratic term not significant (p >= 0.05): no evidence of curvature |
| Ridge | Ridge | **candidate** | RMSE_oos 55.139, R2_oos 0.928 |  |
| Lasso | Lasso | **candidate** | RMSE_oos 54.808, R2_oos 0.928 |  |
| Elastic Net | Elastic Net | **candidate** | RMSE_oos 54.477, R2_oos 0.929 |  |
| Gamma GLM (log link) | Gamma GLM (log link) | **candidate** | RMSE_oos 79.999, R2_oos 0.847 |  |
| Log-linear OLS log(electricity_consumption_per_capita) | OLS | **candidate** | RMSE_oos 0.09, R2_oos 0.895 |  |

### What structural factors are associated with infrastructure adequacy across blocks?

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| OLS infrastructure_adequacy_index ~ urban_share + capex_per_capita + unemployment_rate | OLS | **selected** | RMSE_oos 5.347, R2_oos 0.614 |  |
| Polynomial (degree 2) in urban_share | Polynomial (degree 2) in urban_share | **rejected** |  | quadratic term not significant (p >= 0.05): no evidence of curvature |
| Gamma GLM / log-linear | Gamma GLM / log-linear | **rejected** |  | outcome not strictly positive and right-skewed (skew <= 1) |
| Ridge | Ridge | **candidate** | RMSE_oos 5.405, R2_oos 0.606 |  |
| Lasso | Lasso | **candidate** | RMSE_oos 5.347, R2_oos 0.614 |  |
| Elastic Net | Elastic Net | **candidate** | RMSE_oos 5.346, R2_oos 0.615 |  |

### Which blocks are likely to fall below the hospital-bed planning norm?

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Logistic regression | Logistic regression | **selected** | AUC 0.941 |  |
| OLS (linear probability model) | OLS (linear probability model) | **rejected** |  | binary outcome: predictions outside [0,1] and heteroscedastic by construction |
| Poisson / Negative Binomial | Poisson / Negative Binomial | **rejected** |  | outcome is not a count |

### adequacy drivers with posterior uncertainty

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Bayesian linear regression (conjugate) | Bayesian regression | **selected** |  |  |

### adequacy with spatial dependence

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| OLS | spatial econometrics | **selected** |  | neither LM-lag nor LM-error significant: no spatial dependence in residuals |
| Spatial lag (ML) | spatial econometrics | **candidate** |  | neither LM-lag nor LM-error significant: no spatial dependence in residuals |
| Spatial error (ML) | spatial econometrics | **candidate** |  | neither LM-lag nor LM-error significant: no spatial dependence in residuals |

### bivariate association

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Simple linear regression: log density ~ urban share | Simple linear regression | **candidate** | RMSE_oos 0.213, R2_oos 0.931 |  |

### block population projection

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Share-trend small-area population projection | demographic projection | **selected** | backtest RMSE –, MASE – | apportionment backtest MAPE 1.54% < constant-share 5.37% |

### count rate model

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Poisson GLM hospitals (exposure population) | Poisson | **selected** | LOO RMSE 3.266 | Pearson dispersion 0.85, Cameron-Trivedi p=0.279; AIC Poisson 150.5 vs NB 152.5 -> poisson |
| Negative binomial hospitals (exposure population) | Negative Binomial | **candidate** | LOO RMSE 3.268 | Pearson dispersion 0.85, Cameron-Trivedi p=0.279; AIC Poisson 150.5 vs NB 152.5 -> poisson |

### estimating effects of an intervention under explicit identification assumptions

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Causal Inference | advanced method | **selected** |  | identification via DiD (parallel trends) and PSM (selection on observables); assumptions stated |

### flagging units whose multivariate profile is unusual (data errors or genuinely exceptional areas)

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Anomaly Detection | advanced method | **selected** |  | Isolation Forest + MCD; 5 blocks flagged by both |

### forecast air_quality_index

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Holt-Winters additive | exponential smoothing | **selected** | backtest RMSE 11.467, MASE 0.242 |  |
| Holt-Winters damped additive | exponential smoothing | **candidate** | backtest RMSE 13.31, MASE 0.297 |  |
| SARIMA (AIC-selected) | SARIMA | **candidate** | backtest RMSE 11.569, MASE 0.257 |  |
| baseline: seasonal naive | baseline | **candidate** | backtest RMSE 17.21, MASE 0.389 |  |
| baseline: naive | baseline | **candidate** | backtest RMSE 112.921, MASE 2.67 |  |

### forecast capital_expenditure_on_infrastructure_education

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Holt linear trend | exponential smoothing | **selected** | backtest RMSE 2.572, MASE 0.248 |  |
| ARIMA (AIC-selected, log scale) | time series | **rejected** |  | requires at least 15 observations, series has 14 |
| Linear trend | regression | **candidate** | backtest RMSE 2.572, MASE 0.248 |  |
| Exponential (log-linear) trend | regression | **candidate** | backtest RMSE 13.747, MASE 1.408 |  |
| Simple exponential smoothing | exponential smoothing | **candidate** | backtest RMSE 12.48, MASE 1.071 |  |
| Holt damped trend | exponential smoothing | **candidate** | backtest RMSE 4.865, MASE 0.455 |  |
| baseline: naive | baseline | **candidate** | backtest RMSE 12.48, MASE 1.072 |  |
| baseline: drift | baseline | **candidate** | backtest RMSE 14.606, MASE 1.25 |  |
| baseline: moving average (3) | baseline | **candidate** | backtest RMSE 24.266, MASE 2.5 |  |
| baseline: weighted moving average (3,2,1) | baseline | **candidate** | backtest RMSE 18.751, MASE 1.861 |  |

### forecast capital_expenditure_on_infrastructure_health

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Exponential (log-linear) trend | regression | **selected** | backtest RMSE 7.772, MASE 0.95 |  |
| ARIMA (AIC-selected, log scale) | time series | **rejected** |  | requires at least 15 observations, series has 14 |
| Linear trend | regression | **candidate** | backtest RMSE 13.107, MASE 1.409 |  |
| Simple exponential smoothing | exponential smoothing | **candidate** | backtest RMSE 18.22, MASE 1.882 |  |
| Holt linear trend | exponential smoothing | **candidate** | backtest RMSE 13.107, MASE 1.409 |  |
| Holt damped trend | exponential smoothing | **candidate** | backtest RMSE 14.639, MASE 1.553 |  |
| baseline: naive | baseline | **candidate** | backtest RMSE 18.219, MASE 1.882 |  |
| baseline: drift | baseline | **candidate** | backtest RMSE 10.434, MASE 1.172 |  |
| baseline: moving average (3) | baseline | **candidate** | backtest RMSE 26.221, MASE 3.15 |  |
| baseline: weighted moving average (3,2,1) | baseline | **candidate** | backtest RMSE 23.415, MASE 2.711 |  |

### forecast capital_expenditure_on_infrastructure_power

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Holt damped trend | exponential smoothing | **selected** | backtest RMSE 13.949, MASE 0.914 |  |
| ARIMA (AIC-selected, log scale) | time series | **rejected** |  | requires at least 15 observations, series has 14 |
| Linear trend | regression | **candidate** | backtest RMSE 15.173, MASE 1.028 |  |
| Exponential (log-linear) trend | regression | **candidate** | backtest RMSE 32.422, MASE 1.881 |  |
| Simple exponential smoothing | exponential smoothing | **candidate** | backtest RMSE 19.387, MASE 1.176 |  |
| Holt linear trend | exponential smoothing | **candidate** | backtest RMSE 15.173, MASE 1.028 |  |
| baseline: naive | baseline | **candidate** | backtest RMSE 19.927, MASE 1.21 |  |
| baseline: drift | baseline | **candidate** | backtest RMSE 19.947, MASE 1.094 |  |
| baseline: moving average (3) | baseline | **candidate** | backtest RMSE 26.902, MASE 1.673 |  |
| baseline: weighted moving average (3,2,1) | baseline | **candidate** | backtest RMSE 22.955, MASE 1.363 |  |

### forecast capital_expenditure_on_infrastructure_roads_and_bridges

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Exponential (log-linear) trend | regression | **selected** | backtest RMSE 43.95, MASE 1 |  |
| ARIMA (AIC-selected, log scale) | time series | **rejected** |  | requires at least 15 observations, series has 14 |
| Linear trend | regression | **candidate** | backtest RMSE 54.858, MASE 1.403 |  |
| Simple exponential smoothing | exponential smoothing | **candidate** | backtest RMSE 79.57, MASE 2.142 |  |
| Holt linear trend | exponential smoothing | **candidate** | backtest RMSE 54.858, MASE 1.403 |  |
| Holt damped trend | exponential smoothing | **candidate** | backtest RMSE 58.337, MASE 1.521 |  |
| baseline: naive | baseline | **candidate** | backtest RMSE 83.153, MASE 2.215 |  |
| baseline: drift | baseline | **candidate** | backtest RMSE 70.293, MASE 1.737 |  |
| baseline: moving average (3) | baseline | **candidate** | backtest RMSE 81.501, MASE 2.223 |  |
| baseline: weighted moving average (3,2,1) | baseline | **candidate** | backtest RMSE 79.235, MASE 2.159 |  |

### forecast capital_expenditure_on_infrastructure_urban_development

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| baseline: naive | baseline | **selected** | backtest RMSE 6.442, MASE 0.572 |  |
| ARIMA (AIC-selected, log scale) | time series | **rejected** |  | requires at least 15 observations, series has 14 |
| Linear trend | regression | **candidate** | backtest RMSE 14.246, MASE 1.355 |  |
| Exponential (log-linear) trend | regression | **candidate** | backtest RMSE 38.286, MASE 3.587 |  |
| Simple exponential smoothing | exponential smoothing | **candidate** | backtest RMSE 6.442, MASE 0.572 |  |
| Holt linear trend | exponential smoothing | **candidate** | backtest RMSE 14.247, MASE 1.355 |  |
| Holt damped trend | exponential smoothing | **candidate** | backtest RMSE 14.323, MASE 1.351 |  |
| baseline: drift | baseline | **candidate** | backtest RMSE 18.164, MASE 1.726 |  |
| baseline: moving average (3) | baseline | **candidate** | backtest RMSE 11.101, MASE 1.067 |  |
| baseline: weighted moving average (3,2,1) | baseline | **candidate** | backtest RMSE 9.271, MASE 0.871 |  |

### forecast capital_expenditure_on_infrastructure_water_supply_and_sanitation

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Exponential (log-linear) trend | regression | **selected** | backtest RMSE 12.411, MASE 0.918 |  |
| ARIMA (AIC-selected, log scale) | time series | **rejected** |  | requires at least 15 observations, series has 14 |
| Linear trend | regression | **candidate** | backtest RMSE 21.943, MASE 1.81 |  |
| Simple exponential smoothing | exponential smoothing | **candidate** | backtest RMSE 28.97, MASE 2.308 |  |
| Holt linear trend | exponential smoothing | **candidate** | backtest RMSE 21.943, MASE 1.81 |  |
| Holt damped trend | exponential smoothing | **candidate** | backtest RMSE 24.85, MASE 2.089 |  |
| baseline: naive | baseline | **candidate** | backtest RMSE 28.97, MASE 2.308 |  |
| baseline: drift | baseline | **candidate** | backtest RMSE 17.165, MASE 1.289 |  |
| baseline: moving average (3) | baseline | **candidate** | backtest RMSE 39.391, MASE 3.41 |  |
| baseline: weighted moving average (3,2,1) | baseline | **candidate** | backtest RMSE 35.556, MASE 3.015 |  |

### forecast electricity_consumption

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| SARIMAX (temperature exogenous) | SARIMAX | **selected** | backtest RMSE 9.897, MASE 0.317 |  |
| SARIMA (AIC-selected) | time series | **rejected** |  | residuals autocorrelated (Ljung-Box p=0.00827) |
| Holt-Winters additive | exponential smoothing | **candidate** | backtest RMSE 12.994, MASE 0.457 |  |
| Holt-Winters damped additive | exponential smoothing | **candidate** | backtest RMSE 16.104, MASE 0.581 |  |
| SARIMA (AIC-selected) | SARIMA | **candidate** | backtest RMSE 13.197, MASE 0.446 |  |
| baseline: seasonal naive | baseline | **candidate** | backtest RMSE 24.662, MASE 0.888 |  |
| baseline: naive | baseline | **candidate** | backtest RMSE 45.056, MASE 1.612 |  |

### forecast estimated_population

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| ARIMA (AIC-selected, log scale) | ARIMA | **selected** | backtest RMSE 23,649, MASE 0.169 |  |
| Linear trend | time series | **rejected** |  | residuals autocorrelated (Ljung-Box p=0.00297) |
| Linear trend | regression | **candidate** | backtest RMSE 70,232, MASE 0.547 |  |
| Exponential (log-linear) trend | regression | **candidate** | backtest RMSE 26,746, MASE 0.191 |  |
| Simple exponential smoothing | exponential smoothing | **candidate** | backtest RMSE 277,807, MASE 2.2 |  |
| Holt linear trend | exponential smoothing | **candidate** | backtest RMSE 40,215, MASE 0.294 |  |
| Holt damped trend | exponential smoothing | **candidate** | backtest RMSE 47,386, MASE 0.346 |  |
| baseline: naive | baseline | **candidate** | backtest RMSE 277,795, MASE 2.199 |  |
| baseline: drift | baseline | **candidate** | backtest RMSE 45,147, MASE 0.327 |  |
| baseline: moving average (3) | baseline | **candidate** | backtest RMSE 393,500, MASE 3.248 |  |
| baseline: weighted moving average (3,2,1) | baseline | **candidate** | backtest RMSE 354,513, MASE 2.9 |  |

### forecast gddp

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Exponential (log-linear) trend | regression | **selected** | backtest RMSE 1,870.429, MASE 0.891 |  |
| Linear trend | regression | **candidate** | backtest RMSE 2,830.271, MASE 1.671 |  |
| Simple exponential smoothing | exponential smoothing | **candidate** | backtest RMSE 4,038.603, MASE 2.328 |  |
| Holt linear trend | exponential smoothing | **candidate** | backtest RMSE 2,576.964, MASE 1.339 |  |
| Holt damped trend | exponential smoothing | **candidate** | backtest RMSE 3,967.496, MASE 1.77 |  |
| ARIMA (AIC-selected, log scale) | ARIMA | **candidate** | backtest RMSE 2,157.313, MASE 0.982 |  |
| baseline: naive | baseline | **candidate** | backtest RMSE 4,038.536, MASE 2.328 |  |
| baseline: drift | baseline | **candidate** | backtest RMSE 2,252.554, MASE 1.249 |  |
| baseline: moving average (3) | baseline | **candidate** | backtest RMSE 5,152.92, MASE 3.144 |  |
| baseline: weighted moving average (3,2,1) | baseline | **candidate** | backtest RMSE 4,713.119, MASE 2.852 |  |

### forecast registered_motor_vehicles

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Exponential (log-linear) trend | regression | **selected** | backtest RMSE 46,930, MASE 1.243 |  |
| Linear trend | regression | **candidate** | backtest RMSE 87,606, MASE 2.39 |  |
| Simple exponential smoothing | exponential smoothing | **candidate** | backtest RMSE 96,386, MASE 2.428 |  |
| Holt linear trend | exponential smoothing | **candidate** | backtest RMSE 78,089, MASE 1.553 |  |
| Holt damped trend | exponential smoothing | **candidate** | backtest RMSE 65,389, MASE 1.336 |  |
| ARIMA (AIC-selected, log scale) | ARIMA | **candidate** | backtest RMSE 73,927, MASE 1.534 |  |
| baseline: naive | baseline | **candidate** | backtest RMSE 96,386, MASE 2.428 |  |
| baseline: drift | baseline | **candidate** | backtest RMSE 70,240, MASE 1.667 |  |
| baseline: moving average (3) | baseline | **candidate** | backtest RMSE 111,405, MASE 3.05 |  |
| baseline: weighted moving average (3,2,1) | baseline | **candidate** | backtest RMSE 103,782, MASE 2.802 |  |

### forecast road_length

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| ARIMA (AIC-selected, log scale) | ARIMA | **selected** | backtest RMSE 42.081, MASE 0.268 |  |
| Linear trend | time series | **rejected** |  | residuals autocorrelated (Ljung-Box p=0.000139) |
| Linear trend | regression | **candidate** | backtest RMSE 80.236, MASE 0.558 |  |
| Exponential (log-linear) trend | regression | **candidate** | backtest RMSE 60.534, MASE 0.435 |  |
| Simple exponential smoothing | exponential smoothing | **candidate** | backtest RMSE 315.449, MASE 2.181 |  |
| Holt linear trend | exponential smoothing | **candidate** | backtest RMSE 58.361, MASE 0.406 |  |
| Holt damped trend | exponential smoothing | **candidate** | backtest RMSE 63.104, MASE 0.381 |  |
| baseline: naive | baseline | **candidate** | backtest RMSE 315.436, MASE 2.181 |  |
| baseline: drift | baseline | **candidate** | backtest RMSE 45.926, MASE 0.289 |  |
| baseline: moving average (3) | baseline | **candidate** | backtest RMSE 444.958, MASE 3.206 |  |
| baseline: weighted moving average (3,2,1) | baseline | **candidate** | backtest RMSE 401.299, MASE 2.865 |  |

### heterogeneous association across distribution

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Quantile regression hospital_beds_per_100k | Quantile regression | **candidate** |  |  |

### identifying latent constructs behind observed indicators

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Factor Analysis | advanced method | **selected** |  | KMO=0.88, 1 factor(s) |

### interpolate no2

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Kriging gaussian | spatial interpolation | **selected** | LOO RMSE 4.716 | lowest LOO-CV RMSE |
| IDW p=1 | spatial interpolation | **candidate** | LOO RMSE 4.757 |  |
| IDW p=2 | spatial interpolation | **candidate** | LOO RMSE 4.732 |  |
| IDW p=3 | spatial interpolation | **candidate** | LOO RMSE 4.815 |  |
| Kriging linear | spatial interpolation | **candidate** | LOO RMSE 4.798 |  |
| Kriging spherical | spatial interpolation | **candidate** | LOO RMSE 4.865 |  |
| Kriging exponential | spatial interpolation | **candidate** | LOO RMSE 4.85 |  |

### interpolate pm25

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Kriging spherical | spatial interpolation | **selected** | LOO RMSE 5.324 | lowest LOO-CV RMSE |
| IDW p=1 | spatial interpolation | **candidate** | LOO RMSE 5.859 |  |
| IDW p=2 | spatial interpolation | **candidate** | LOO RMSE 5.638 |  |
| IDW p=3 | spatial interpolation | **candidate** | LOO RMSE 5.78 |  |
| Kriging linear | spatial interpolation | **candidate** | LOO RMSE 6.123 |  |
| Kriging exponential | spatial interpolation | **candidate** | LOO RMSE 5.676 |  |
| Kriging gaussian | spatial interpolation | **candidate** | LOO RMSE 5.415 |  |

### joint dynamics

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| VECM | VAR/VECM | **selected** |  | Johansen trace test indicates 1 cointegrating relation(s) among I(1) series -> VECM preserves the long-run equilibrium |

### local coefficients

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Geographically Weighted Regression | spatial | **rejected** |  | n=36 spatial units; GWR estimates a separate regression at every location with an adaptive bandwidth and needs roughly >= 50 units for stable local coefficients and bandwidth selec |

### nested typologies; no need to fix k in advance

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Hierarchical Clustering | advanced method | **selected** |  | Ward linkage, cophenetic r=0.85 |

### non-random treatment where selection depends on observed covariates

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Propensity Score Matching | advanced method | **selected** |  | 11 of 16 treated blocks matched within caliper |

### panel elasticity

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Panel fixed_effects log(residential_building_approvals) ~ log(pop) | fixed_effects | **selected** |  | Hausman p=2.34e-22: reject consistency of RE -> fixed effects |
| Panel pooled_ols log(residential_building_approvals) ~ log(pop) | pooled_ols | **candidate** |  | Hausman p=2.34e-22: reject consistency of RE -> fixed effects |
| Panel random_effects log(residential_building_approvals) ~ log(pop) | random_effects | **candidate** |  | Hausman p=2.34e-22: reject consistency of RE -> fixed effects |

### partitioning units into k compact groups (typologies)

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| K-Means Clustering | advanced method | **selected** |  | k=2 chosen by silhouette |

### policy applied to some units at a known time, outcome observed before and after for treated and control units

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Difference-in-Differences | advanced method | **selected** |  | block panel 2015-2023, treatment 2017; parallel pre-trends not rejected |

### policy impact

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Difference-in-differences (TWFE, event study) | DiD | **selected** |  | treatment year 2017 read from the coverage table period; pre-trend test p=0.644 |

### propagating uncertainty of several uncertain inputs through a model to an output distribution

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Monte Carlo simulation | advanced method | **selected** |  | uncertainty propagation for 10-year bed demand (see cross-functional scenarios) |

### reducing many correlated indicators to a few orthogonal components; deriving index weights

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Principal Component Analysis | advanced method | **selected** |  | 6 correlated service indicators, n=36; PC1 explains 67% |

### small samples where prior information or full posterior uncertainty matters; coefficients reported as credible intervals

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Bayesian regression | advanced method | **selected** |  | n=36 is small; posterior credible intervals reported |

### soft (probabilistic) clustering with elliptical clusters; BIC chooses k

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Gaussian Mixture Models | advanced method | **selected** |  | k=6 chosen by BIC |

### systems moving between discrete states over time; transition probabilities and long-run shares

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Markov chains | advanced method | **selected** |  | 60 monthly AQI observations discretised into CPCB-style bands |

### testing a hypothesised network of direct and indirect effects among (latent) variables

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Structural Equation Modelling | advanced method | **selected** |  | path analysis with observed variables (recursive); latent SEM rejected for n=36 |

### time-to-event data with censoring (e.g. time until a facility reaches capacity)

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Survival analysis | advanced method | **rejected** |  | not attempted: no suitable data structure |

### treatment assigned by a threshold on a running variable

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Regression Discontinuity | advanced method | **rejected** |  | no treatment in the repository is assigned by a cut-off on a continuous running variable |

### updating beliefs about a parameter (rate, proportion) with data; posterior probability statements

| Model | Family | Status | Key metric | Reason |
|---|---|---|---|---|
| Bayesian inference | advanced method | **selected** |  | Beta-Binomial posterior for the proportion of blocks below norm (34/36) |
