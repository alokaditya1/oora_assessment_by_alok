# 3. Statistical analysis report

_Engine 1.0.0 · LLM qwen2.5:3b (local, Ollama) · generated from `outputs/oora.db`_

## 3.1 Descriptive statistics

101 statistical profiles generated automatically (central tendency, dispersion, shape, best-fitting distribution by AIC, outliers by IQR / z-score / MAD). Standardised transforms (z-scores, 0-100 scores, logs, lags) are not profiled.

| Variable | n | Mean | Median | SD | CV | Skew | Best distribution | Outliers (IQR) |
|---|---|---|---|---|---|---|---|---|
| Area | 36 | 324.089 | 328.25 | 85.153 | 0.263 | -0.281 | normal | 0 |
| Built-up area | 36 | 14.289 | 9.6 | 12.911 | 0.904 | 1.839 | lognormal | 6 |
| Bus stops | 36 | 55.083 | 30.5 | 69.695 | 1.265 | 2.849 | lognormal | 6 |
| Bus stops density (per sq km) | 36 | 0.247 | 0.103 | 0.457 | 1.848 | 3.715 | lognormal | 6 |
| Bus stops per 100,000 population | 36 | 20.871 | 20.54 | 6.606 | 0.317 | 0.561 | gamma | 1 |
| Capital expenditure | 36 | 2.163 | 1.204 | 2.699 | 1.248 | 3.235 | lognormal | 6 |
| Capital expenditure per capita | 36 | 84.789 | 77.985 | 25.122 | 0.296 | 0.794 | lognormal | 0 |
| Doctors | 36 | 77.639 | 32.5 | 121.642 | 1.567 | 2.821 | lognormal | 6 |
| Doctors shortfall vs norm | 36 | 141.812 | 123.149 | 69.524 | 0.49 | 1.576 | lognormal | 3 |
| Doctors per 100,000 population | 36 | 26.23 | 25.239 | 15.005 | 0.572 | 0.685 | gamma | 0 |
| Doctors per hospital | 36 | 10.914 | 9.875 | 3.961 | 0.363 | 0.938 | gamma | 3 |
| Doctors required at 1 per 1,000 norm | 36 | 219.451 | 151.426 | 185.35 | 0.845 | 2.554 | lognormal | 6 |
| Electricity connections | 36 | 43,322 | 27,850 | 42,044 | 0.97 | 2.735 | lognormal | 6 |
| Electricity connections per 1,000 population | 36 | 188.235 | 186.611 | 12.334 | 0.0655 | 1.426 | lognormal | 4 |
| Electricity consumption | 36 | 177.867 | 93.045 | 232.716 | 1.308 | 2.771 | lognormal | 6 |
| Electricity consumption per capita | 36 | 659.94 | 599.767 | 207.706 | 0.315 | 1.377 | lognormal | 5 |
| Enrolment | 36 | 40,128 | 26,652 | 34,462 | 0.859 | 2.576 | lognormal | 6 |
| Enrolment per 1,000 population | 36 | 182.008 | 182.686 | 7.132 | 0.0392 | -0.211 | normal | 0 |
| Enrolment per school | 36 | 367.114 | 353.153 | 45.502 | 0.124 | 0.952 | lognormal | 1 |
| Enrolment per teacher | 36 | 36.328 | 36.682 | 3.345 | 0.0921 | -0.521 | normal | 0 |
| Green cover | 36 | 27.389 | 28.15 | 5.696 | 0.208 | -1.228 | normal | 5 |
| Area with green cover (estimated) | 36 | 92.315 | 94.072 | 36.052 | 0.391 | -0.3 | normal | 0 |
| Area without green cover (estimated) | 36 | 231.774 | 228.266 | 51.51 | 0.222 | -0.204 | normal | 0 |
| Hospital beds | 36 | 283.167 | 133 | 429.876 | 1.518 | 2.667 | lognormal | 6 |
| Hospital beds shortfall vs norm | 36 | 155.735 | 161.065 | 99.032 | – | -0.309 | normal | 1 |
| Hospital beds per 100,000 population | 36 | 96.771 | 87.957 | 57.603 | 0.595 | 0.539 | gamma | 0 |
| Hospital beds per doctor | 36 | 3.781 | 3.64 | 1.277 | 0.338 | 3.326 | lognormal | 1 |
| Hospital beds per hospital | 36 | 38.791 | 37.75 | 11.864 | 0.306 | 0.826 | lognormal | 0 |
| Hospital beds required at 2 per 1,000 norm | 36 | 438.902 | 302.853 | 370.701 | 0.845 | 2.554 | lognormal | 6 |
| Hospitals | 36 | 6.028 | 3.5 | 7.041 | 1.168 | 2.228 | lognormal | 6 |
| Hospitals density (per sq km) | 36 | 0.0263 | 0.0109 | 0.0425 | 1.616 | 2.735 | lognormal | 6 |
| Hospitals per 100,000 population | 36 | 2.428 | 2.252 | 1.169 | 0.481 | 0.403 | gamma | 0 |
| Households | 36 | 38,919 | 27,838 | 31,869 | 0.819 | 2.576 | lognormal | 6 |
| Households with tap connection | 36 | 55.775 | 54.1 | 10.897 | 0.195 | 0.665 | lognormal | 1 |
| Population with tap connection (estimated) | 36 | 138,310 | 81,889 | 158,503 | 1.146 | 2.887 | lognormal | 6 |
| Population without tap connection (estimated) | 36 | 81,141 | 71,697 | 32,836 | 0.405 | 1.756 | lognormal | 3 |
| Infrastructure Adequacy Index (equal weights, 0-100) | 36 | 42.169 | 40.832 | 8.733 | 0.207 | 0.865 | lognormal | 3 |
| Infrastructure Adequacy Index (PCA weights, 0-100) | 36 | 41.626 | 40.264 | 9.105 | 0.219 | 1.02 | lognormal | 4 |
| Infrastructure Pressure Index (0-100, higher = more pressure) | 36 | 39.213 | 36.532 | 12.107 | 0.309 | 1.144 | lognormal | 2 |
| Literacy rate | 36 | 64.097 | 61.5 | 6.761 | 0.105 | 1.224 | lognormal | 1 |
| Population with literacy (estimated) | 36 | 123,592 | 83,670 | 114,622 | 0.927 | 2.79 | lognormal | 6 |
| Population without literacy (estimated) | 36 | 57,617 | 51,664 | 23,872 | 0.414 | 1.481 | lognormal | 4 |
| Main workers | 36 | 55,167 | 40,838 | 42,991 | 0.779 | 2.655 | lognormal | 6 |
| Main workers per 1,000 population | 36 | 302.822 | 304.745 | 19.076 | 0.063 | -0.168 | normal | 0 |
| Main workers per marginal worker | 36 | 3.385 | 3.271 | 0.736 | 0.217 | 2.298 | lognormal | 3 |
| Marginal workers | 36 | 15,171 | 13,384 | 7,326.18 | 0.483 | 1.807 | lognormal | 5 |
| Marginal workers per 1,000 population | 36 | 92.287 | 93.598 | 15.002 | 0.163 | -0.536 | normal | 1 |
| Mission outlay | 16 | 28.825 | 27.8 | 9.959 | 0.345 | 0.0438 | normal | 0 |
| Mission outlay per capita | 16 | 1,490.179 | 1,442.179 | 885.541 | 0.594 | 0.248 | gamma | 0 |
| Population | 36 | 215,615 | 150,106 | 180,125 | 0.835 | 2.545 | lognormal | 6 |
| Population (annual estimate, geometric interpolation) | 36 | 223,366 | 152,759 | 190,729 | 0.854 | 2.563 | lognormal | 6 |
| Population density (per sq km) | 36 | 880.464 | 470.584 | 1,205.597 | 1.369 | 3.284 | lognormal | 6 |
| Annual population increment per sq km | 36 | 17.208 | 6.217 | 32.243 | 1.874 | 3.337 | lognormal | 6 |
| Population per household | 36 | 4.783 | 4.826 | 0.168 | 0.0352 | -1.58 | normal | 6 |
| Primary Health Centres | 36 | 6.139 | 5.5 | 2.86 | 0.466 | 0.442 | gamma | 0 |
| Primary Health Centres density (per sq km) | 36 | 0.0215 | 0.0195 | 0.0133 | 0.616 | 0.733 | gamma | 0 |
| Primary Health Centres per 100,000 population | 36 | 3.456 | 3.3 | 1.615 | 0.467 | 0.66 | gamma | 2 |
| Residential building approvals | 36 | 282.361 | 126.5 | 419.868 | 1.487 | 3.024 | lognormal | 6 |
| Residential building approvals per 100,000 population | 36 | 95.064 | 84.231 | 43.404 | 0.457 | 1.17 | lognormal | 1 |
| Residential building approvals year-on-year growth (%) | 36 | 4.903 | 2.067 | 13.369 | – | 0.753 | normal | 3 |
| Road length | 36 | 442.697 | 436.65 | 82.611 | 0.187 | 0.772 | lognormal | 2 |
| Road length density (per sq km) | 36 | 1.446 | 1.345 | 0.404 | 0.279 | 1.053 | lognormal | 1 |
| Road length per 1,000 population | 36 | 2.789 | 2.849 | 1.172 | 0.42 | -0.28 | normal | 5 |
| Schools | 36 | 103.889 | 80.5 | 71.267 | 0.686 | 2.244 | lognormal | 6 |
| Schools density (per sq km) | 36 | 0.41 | 0.244 | 0.478 | 1.164 | 2.824 | lognormal | 6 |
| Schools shortfall vs norm | 36 | 5.837 | -0.0393 | 24.165 | – | 3.582 | normal | 5 |
| Schools per 100,000 population | 36 | 50.208 | 50.026 | 5.615 | 0.112 | -0.255 | normal | 1 |
| Schools required at 50 per 100,000 norm | 36 | 109.726 | 75.713 | 92.675 | 0.845 | 2.554 | lognormal | 6 |
| Sewer network length | 18 | 143.844 | 99.8 | 86.2 | 0.599 | 1.217 | lognormal | 1 |
| Sewer network length density (per sq km) | 18 | 0.651 | 0.358 | 0.602 | 0.925 | 2.045 | lognormal | 1 |
| Sewer network length per 100,000 population | 18 | 50.614 | 46.739 | 11.5 | 0.227 | 0.276 | lognormal | 0 |
| Sex ratio | 36 | 920.556 | 919 | 16.203 | 0.0176 | 0.399 | lognormal | 2 |
| Surfaced road length | 36 | 274.644 | 267.25 | 64.038 | 0.233 | 0.513 | lognormal | 0 |
| Surfaced road length density (per sq km) | 36 | 0.928 | 0.798 | 0.402 | 0.433 | 1.44 | lognormal | 1 |
| Surfaced road length per 1,000 population | 36 | 1.646 | 1.734 | 0.6 | 0.365 | -0.458 | normal | 0 |
| Surfaced road length as share of road length (%) | 36 | 62.09 | 61.772 | 9.303 | 0.15 | 0.506 | lognormal | 3 |
| Teachers | 36 | 1,189.694 | 715.5 | 1,213.174 | 1.02 | 2.71 | lognormal | 6 |
| Teachers shortfall vs norm | 36 | 127.012 | 140.645 | 135.395 | – | -2.759 | normal | 3 |
| Teachers per 1,000 population | 36 | 5.058 | 4.976 | 0.57 | 0.113 | 0.869 | lognormal | 0 |
| Teachers per school | 36 | 10.264 | 9.675 | 2.127 | 0.207 | 1.543 | lognormal | 3 |
| Teachers required at 6 per 1,000 norm | 36 | 1,316.706 | 908.559 | 1,112.102 | 0.845 | 2.554 | lognormal | 6 |
| Unemployment rate | 36 | 7.336 | 7.7 | 1.35 | 0.184 | -0.626 | normal | 0 |
| Urban population | 36 | 67,213 | 27,293 | 117,218 | 1.744 | 3.159 | lognormal | 6 |
| Urban population density (per sq km) | 36 | 332.524 | 79.376 | 766.566 | 2.305 | 4.029 | lognormal | 6 |
| Urban population as share of population (%) | 36 | 24.283 | 20.973 | 18.885 | 0.778 | 1.533 | gamma | 6 |
| Water supply | 35 | 74.674 | 69.8 | 17.81 | 0.238 | 1.598 | lognormal | 3 |
| Water supply - shortfall vs 135 LPCD norm (MLD) | 35 | 10.354 | 10.092 | 4.032 | – | 0.91 | normal | 3 |
| Water supply - total volume (MLD) | 35 | 19.28 | 10.681 | 24.592 | 1.276 | 3.107 | lognormal | 6 |
| Road length | 24 | 5,770.871 | 5,722.55 | 922.177 | 0.16 | 0.117 | gamma | 0 |
| Registered motor vehicles | 24 | 325,074 | 269,195 | 177,885 | 0.547 | 0.694 | lognormal | 0 |
| Electricity consumption | 109 | 388.1 | 336.5 | 584.346 | 1.506 | 10.284 | lognormal | 1 |
| Mean temperature | 108 | 25.513 | 26.2 | 5.549 | 0.218 | -0.117 | normal | 0 |
| GDDP | 24 | 22,245 | 20,642 | 9,251.66 | 0.416 | 0.415 | gamma | 0 |
| Air Quality Index | 60 | 147.433 | 142.5 | 67.434 | 0.457 | 0.259 | gamma | 0 |
| Capital expenditure on infrastructure - Health | 14 | 73.5 | 68.35 | 24.491 | 0.333 | 0.736 | lognormal | 0 |
| Capital expenditure on infrastructure - Education | 14 | 114.136 | 105.2 | 35.229 | 0.309 | 0.217 | gamma | 0 |
| Capital expenditure on infrastructure - Roads and Bridges | 14 | 190.779 | 179.35 | 72.668 | 0.381 | 1.175 | lognormal | 0 |
| Capital expenditure on infrastructure - Water Supply and Sanitation | 14 | 103.607 | 94.05 | 38.406 | 0.371 | 0.553 | lognormal | 0 |
| Capital expenditure on infrastructure - Power | 14 | 120.121 | 123 | 38.689 | 0.322 | -0.0169 | normal | 0 |
| Capital expenditure on infrastructure - Urban Development | 14 | 77.329 | 77.25 | 33.584 | 0.434 | -0.0194 | gamma | 0 |
| Estimated population | 24 | 6,620,846 | 6,592,978 | 823,810 | 0.124 | 0.125 | gamma | 0 |

## 3.2 Inferential statistics (hypothesis tests with multiple-testing correction)

| Test | Outcome | Method (auto-selected) | Statistic | p | Holm-adjusted p | Effect size | Conclusion |
|---|---|---|---|---|---|---|---|
| paired | Enrolment per 1,000 population | paired t-test | 2.518 | 0.017 | 0.050 | Cohen's d_z = 0.42 (small) | significant after Holm correction |
| paired | Hospital beds per 100,000 population | Wilcoxon signed-rank test | 20 | <0.001 | <0.001 | matched-pairs rank-biserial r = 0.94 (large) | significant after Holm correction |
| paired | Hospitals per 100,000 population | Wilcoxon signed-rank test | 192 | 0.026 | 0.052 | matched-pairs rank-biserial r = 0.423 (medium) | not significant after Holm correction for the family of tests |
| paired | Schools per 100,000 population | paired t-test | 0.726 | 0.473 | 0.473 | Cohen's d_z = 0.121 (negligible) | not significant after Holm correction for the family of tests |
| paired | Teachers per 1,000 population | paired t-test | 3.339 | 0.002 | 0.008 | Cohen's d_z = 0.556 (medium) | significant after Holm correction |
| two-group | Infrastructure Adequacy Index (equal weights, 0-100) | Student t-test | 2.72 | 0.010 | 0.010 | Hedges' g = 0.892 (large) | significant after Holm correction |
| two-group | Infrastructure Pressure Index (0-100, higher = more pressure) | Student t-test | 3.586 | 0.001 | 0.002 | Hedges' g = 1.176 (large) | significant after Holm correction |
| two-group | Residential building approvals per 100,000 population | Mann-Whitney U test | 294 | <0.001 | <0.001 | rank-biserial r = 0.837 (large) | significant after Holm correction |
| k-group | Infrastructure Adequacy Index (equal weights, 0-100) | one-way ANOVA | 10.729 | <0.001 | <0.001 | eta squared = 0.641 (large) | significant after Holm correction |
| k-group | log population density | one-way ANOVA | 23.711 | <0.001 | <0.001 | eta squared = 0.798 (large) | significant after Holm correction |
| k-group | Unemployment rate | one-way ANOVA | 3.309 | 0.017 | 0.017 | eta squared = 0.355 (large) | significant after Holm correction |
| k-group | Green cover | one-way ANOVA | 24.818 | <0.001 | <0.001 | eta squared = 0.805 (large) | significant after Holm correction |
| MANOVA |  | MANOVA (Pillai's trace) | 0.621 | <0.001 | – |  | Reject H0 at alpha=0.05 (p=0.000421). This is evidence of statistical association/differen |
| contingency |  | Fisher's exact test | 0 | 0.190 | – | Cramer's V = 0.149 (small) | Fail to reject H0 at alpha=0.05 (p=0.19). Effect size Cramer's V = 0.149 (small). This is  |
| chi-square |  | Pearson chi-square test | 4.235 | 0.120 | – | Cramer's V = 0.343 (medium) | Fail to reject H0 at alpha=0.05 (p=0.12). Effect size Cramer's V = 0.343 (medium). This is |
| two-proportion z | beds below norm | two-proportion z-test | -1.455 | 0.146 | – | Cohen's h = -0.68 (medium) | Fail to reject H0 at alpha=0.05 (p=0.146). Effect size Cohen's h = -0.680 (medium). This i |
| one-sample z | Air Quality Index | one-sample z-test | -0.295 | 0.768 | – |  | Fail to reject H0 at alpha=0.05 (p=0.768). This is evidence of statistical association/dif |

## 3.3 Regression & econometrics

### What structural factors are associated with infrastructure adequacy across blocks?

- Outcome: **Infrastructure Adequacy Index (equal weights, 0-100)** (continuous_positive, n=36)
- Predictors after screening: urban_share, capex_per_capita, unemployment_rate
- Decision: **selected** – OLS selected for a continuous_positive outcome: best out-of-sample RMSE 5.347 (R2_oos 0.614) among 4 validated candidates. No major assumption violations detected.

| Term | Estimate | SE | p | 95% CI |
|---|---|---|---|---|
| const | 30.955 | 7.883 | <0.001 | [14.898, 47.012] |
| urban_share | 0.285 | 0.0795 | 0.001 | [0.123, 0.447] |
| capex_per_capita | 0.0778 | 0.0516 | 0.142 | [-0.0274, 0.183] |
| unemployment_rate | -0.315 | 0.842 | 0.711 | [-2.03, 1.401] |

Diagnostics: vif={"urban_share": 3.0456234456108495, "capex_per_capita": 2.2754224758129924, "une, breusch_pagan_p=0.86, white_p=0.993, durbin_watson=2.289, jarque_bera_p=0.618, shapiro_resid_p=0.688, max_cooks_distance=0.214

Rejected: Polynomial (degree 2) in urban_share (quadratic term not significant (p >= 0.05): no evidence of curvature); Gamma GLM / log-linear (outcome not strictly positive and right-skewed (skew <= 1))

### What explains electricity consumption per capita across blocks?

- Outcome: **Electricity consumption per capita** (continuous_positive, n=36)
- Predictors after screening: log_pop_density, capex_per_capita, unemployment_rate
- Decision: **selected** – OLS selected for a continuous_positive outcome: best out-of-sample RMSE 54.94 (R2_oos 0.928) among 5 validated candidates. Assumption issues handled: non-normal residuals (Jarque-Bera p<0.05): inference relies on large-sample approximation.

| Term | Estimate | SE | p | 95% CI |
|---|---|---|---|---|
| const | -832.155 | 138.548 | <0.001 | [-1,114.369, -549.941] |
| log_pop_density | 215.096 | 17.852 | <0.001 | [178.733, 251.459] |
| capex_per_capita | 1.392 | 0.496 | 0.008 | [0.381, 2.403] |
| unemployment_rate | 1.54 | 8.26 | 0.853 | [-15.285, 18.365] |

Diagnostics: vif={"log_pop_density": 3.098117650768599, "capex_per_capita": 2.2484519233069147, ", breusch_pagan_p=0.313, white_p=0.685, durbin_watson=2.267, jarque_bera_p=0.00926, shapiro_resid_p=0.0957, max_cooks_distance=0.489

Rejected: Polynomial (degree 2) in log_pop_density (quadratic term not significant (p >= 0.05): no evidence of curvature)

### Which blocks are likely to fall below the hospital-bed planning norm?

- Outcome: **block below hospital-bed norm (1/0)** (binary, n=36)
- Predictors after screening: urban_share, unemployment_rate, capex_per_capita
- Decision: **selected** – Logistic regression selected for a binary outcome: best cross-validated AUC 0.941 among 1 validated candidates. No major assumption violations detected.

| Term | Estimate | SE | p | 95% CI |
|---|---|---|---|---|
| const | -114.91 | 3,598,015,848,197 | 1.000 | [-7,051,981,478,386, 7,051,981,478,156] |
| urban_share | -3.01 | 64,329,379,192 | 1.000 | [-126,083,266,367, 126,083,266,361] |
| unemployment_rate | 28.649 | 264,882,627,186 | 1.000 | [-519,160,409,385, 519,160,409,443] |
| capex_per_capita | 1.364 | 18,925,295,047 | 1.000 | [-37,092,896,688, 37,092,896,691] |

Rejected: OLS (linear probability model) (binary outcome: predictions outside [0,1] and heteroscedastic by construction); Poisson / Negative Binomial (outcome is not a count)

### How does the number of hospitals scale with urbanisation and density?

- Outcome: **Hospitals** (count, n=36)
- Predictors after screening: log_pop_density, capex_per_capita, unemployment_rate
- Decision: **selected** – Poisson GLM (log link) selected for a count outcome: best out-of-sample RMSE 4.755 (R2_oos 0.531) among 2 validated candidates. No major assumption violations detected.

| Term | Estimate | SE | p | 95% CI |
|---|---|---|---|---|
| const | -4.128 | 1.223 | <0.001 | [-6.524, -1.731] |
| log_pop_density | 0.925 | 0.143 | <0.001 | [0.645, 1.204] |
| capex_per_capita | -0.00235 | 0.00404 | 0.561 | [-0.0103, 0.00557] |
| unemployment_rate | -0.00947 | 0.0775 | 0.903 | [-0.161, 0.142] |

Rejected: OLS (count outcome: OLS ignores the mean-variance relationship and can predict negative counts)

### Panel Regression: residential_building_approvals block-year panel

```json
{
 "family": "Panel data regression",
 "dependent": "log_y",
 "independents": [
  "log_pop"
 ],
 "n_obs": 324,
 "n_entities": 36,
 "n_periods": 9,
 "pooled_ols": {
  "coefficients": {
   "const": {
    "estimate": -14.974871841423893,
    "se": 0.4604708740623755,
    "p": 9.320941032251857e-104,
    "ci95": [
     -15.880783168801448,
     -14.068960514046337
    ]
   },
   "log_pop": {
    "estimate": 1.6385411151369171,
    "se": 0.03743010093984868,
    "p": 1.281916718710641e-137,
    "ci95": [
     1.5649026847034193,
     1.712179545570415
    ]
   }
  },
  "r2": 0.9349925472271073
 },
 "fixed_effects": {
  "coefficients": {
   "log_pop": {
    "estimate": 2.324581634484689,
    "se": 0.6570484291172454,
    "p": 0.00047220346745794164,
    "ci95": [
     1.031179747473937,
     3.6179835214954412
    ]
   }
  },
  "r2_within": 0.389813092471618,
  "effects": "entity + time",
  "cov": "clustered by entity",
  "f_poolability_p": 1.6632449896155773e-62
 },
 "random_effects": {
  "coefficients": {
   "const": {
    "estimate": -15.783971425552958,
    "se": 0.615890935479375,
    "p": 9.945009191556193e-80,
    "ci95": [
     -16.995649745090592,
     -14.572293106015323
    ]
   },
   "log_pop": {
    "estimate": 1.7056863311778012,
    "se": 0.05105428660760872,
    "p": 1.1461245529742758e-106,
    "ci95": [
     1.6052442421028084,
     1.806128420252794
    ]
   }
  },
  "r2": 0.7761057826968382,
  "theta": 0.618721693848626
 },
 "hausman": {
  "statistic": 94.5926625237634,
  "p": 2.338836691166099e-22,
  "df": 1
 },
 "preferred": "fixed_effects",
 "rationale": "Hausman p=2.34e-22: reject consistency of RE -> fixed effects",
 "dependent_label": "log Residential building approvals"
}
```

### Count Models: Hospitals with population exposure

```json
{
 "dependent": "hospitals",
 "independents": [
  "urban_share",
  "log_pop_density"
 ],
 "exposure": "population",
 "n": 36,
 "poisson": {
  "family": "Poisson GLM (log link)",
  "coefficients": {
   "const": {
    "estimate": -12.395141247877753,
    "se": 2.1857596491480935,
    "p": 1.420808461438356e-08,
    "ci95": [
     -16.67915143906892,
     -8.111131056686585
    ]
   },
   "urban_share": {
    "estimate": -0.0045205662832668025,
    "se": 0.016990916720736632,
    "p": 0.7901946783239024,
    "ci95": [
     -0.03782215112023,
     0.028781018553696393
    ]
   },
   "log_pop_density": {
    "estimate": 0.2965462363876643,
    "se": 0.4058259448569256,
    "p": 0.464948537908228,
    "ci95": [
     -0.4988579995238478,
     1.0919504722991764
    ]
   }
  },
  "aic": 150.53426657036127,
  "deviance": 28.0966995651176,
  "pearson_dispersion": 0.8474194159192048,
  "out_of_sample": {
   "mae": 1.9737682361194757,
   "rmse": 3.2663317282839324,
   "mape": 56.60091472424814,
   "r2_oos": 0.7786239908561486
  },
  "incidence_rate_ratios": {
   "const": 4.13864860272467e-06,
   "urban_share": 0.9954896360971919,
   "log_pop_density": 1.345204755967967
  }
 },
 "negative_binomial": {
  "family": "Negative Binomial (NB2)",
  "coefficients": {
   "const": {
    "estimate": -12.322094842777341,
    "se": 2.184321834452021,
    "p": 1.6891464975113796e-08,
    "ci95": [
     -16.603286968947764,
     -8.040902716606919
    ]
   },
   "urban_share": {
    "estimate": -0.00396482721119521,
    "se": 0.016985002535584624,
    "p": 0.8154266938902578,
    "ci95": [
     -0.037254820458262575,
     0.029325166035872152
    ]
   },
   "log_pop_density": {
    "estimate": 0.2830058056679619,
    "se": 0.40561110010999496,
    "p": 0.48534795549579046,
    "ci95": [
     -0.5119773422772986,
     1.0779889536132223
    ]
   },
   "alpha": {
    "estimate": 2.06846814413677e-08,
    "se": 1.3909687360252892e-05,
    "p": 0.998813490090971,
    "ci95": [
     -2.7241801580866315e-05,
     2.728317094374905e-05
    ]
   }
  },
  "aic": 152.5353843792797,
  "alpha": 2.06846814413677e-08,
  "out_of_sample": {
   "mae": 1.97423678684348,
   "rmse": 3.268229945711717,
   "mape": 56.62030357861402,
   "r2_oos": 0.7783666122808776
  }
 },
 "overdispersion": {
  "pearson_chi2_over_df": 0.8474194159192048,
  "cameron_trivedi_p": 0.27881334032650845,
  "overdispersed": false
 },
 "preferred": "poisson",
 "rationale": "Pearson dispersion 0.85, Cameron-Trivedi p=0.279; AIC Poi
```

### Quantile Regression: Hospital beds per 100,000 population ~ urban share

```json
{
 "family": "Quantile regression",
 "dependent": "hospital_beds_per_100k",
 "independents": [
  "urban_share"
 ],
 "n": 36,
 "quantiles": {
  "0.25": {
   "coefficients": {
    "Intercept": {
     "estimate": 13.065331087881418,
     "se": 15.672748005597324,
     "p": 0.41030593478281263,
     "ci95": [
      -18.78552499241396,
      44.9161871681768
     ]
    },
    "urban_share": {
     "estimate": 2.1711943197702244,
     "se": 0.4916012631530036,
     "p": 9.668613620574392e-05,
     "ci95": [
      1.1721403519538782,
      3.1702482875865705
     ]
    }
   },
   "pseudo_r2": 0.24697181629220366
  },
  "0.5": {
   "coefficients": {
    "Intercept": {
     "estimate": 42.64128084645381,
     "se": 18.018812556502734,
     "p": 0.023795809134724087,
     "ci95": [
      6.022647964075972,
      79.25991372883165
     ]
    },
    "urban_share": {
     "estimate": 2.3526599806288857,
     "se": 0.5888295519537026,
     "p": 0.0003280390023714909,
     "ci95": [
      1.1560143567469616,
      3.54930560451081
     ]
    }
   },
   "pseudo_r2": 0.3244392869479683
  },
  "0.75": {
   "coefficients": {
    "Intercept": {
     "estimate": 85.59019946857836,
     "se": 20.065364883410084,
     "p": 0.0001503147099561646,
     "ci95": [
      44.81247185681166,
      126.36792708034505
     ]
    },
    "urban_share": {
     "estimate": 1.890394486730667,
     "se": 0.6418486259675374,
     "p": 0.005786885234560541,
     "ci95": [
      0.5860011407950172,
      3.194787832666317
     ]
    }
   },
   "pseudo_r2": 0.3640101324250289
  }
 },
 "note": "coefficients that differ across quantiles indicate heterogeneous effects across the distribution"
}
```

### Simple Linear Regression: Simple linear regression: log density ~ urban share

```json
{
 "family": "OLS",
 "name": "Simple linear regression: log density ~ urban share",
 "dependent": "log_pop_density",
 "independents": [
  "urban_share"
 ],
 "n": 36,
 "status": "fitted",
 "formula": "log_pop_density ~ urban_share",
 "coefficients": {
  "const": {
   "estimate": 5.315501445712836,
   "se": 0.05712797027044204,
   "p": 1.600920602514784e-42,
   "ci95": [
    5.199403441802264,
    5.431599449623407
   ]
  },
  "urban_share": {
   "estimate": 0.04201089061693629,
   "se": 0.001866862038377184,
   "p": 5.31132678145346e-22,
   "ci95": [
    0.03821697048979057,
    0.045804810744082006
   ]
  }
 },
 "robust_coefficients_hc3": null,
 "r2": 0.9370844061488521,
 "adj_r2": 0.9352339475061713,
 "aic": -8.749620489824935,
 "bic": -5.582582612912715,
 "f_p": 5.311326781453353e-22,
 "in_sample": {
  "mae": 0.16128334330262703,
  "rmse": 0.20270235740676856,
  "mape": 2.633271445037884,
  "r2_oos": 0.9370844061488521
 },
 "out_of_sample": {
  "mae": 0.1702761649147307,
  "rmse": 0.21277552697537414,
  "mape": 2.7703996041509327,
  "r2_oos": 0.9306759302186773
 },
 "cv": "leave-one-out",
 "diagnostics": {
  "vif": {},
  "breusch_pagan_p": 0.23763325183858997,
  "white_p": 0.477652762490525,
  "durbin_watson": 2.2785015269918993,
  "jarque_bera_p": 0.5673012353909259,
  "shapiro_resid_p": 0.6205813507892146,
  "max_cooks_distance": 0.15030039550675703,
  "influential_obs": [
   "19"
  ]
 },
 "violations": []
}
```

### Spatial Regression: adequacy index

```json
{
 "method": "Spatial econometrics (PySAL spreg): OLS + LM diagnostics, ML spatial lag and spatial error models",
 "dependent": "infrastructure_adequacy_index",
 "independents": [
  "urban_share"
 ],
 "n": 36,
 "lm_tests": {
  "lm_lag": [
   0.16047742811651644,
   0.6887173403011163
  ],
  "lm_error": [
   0.016563993766979576,
   0.8975941015685565
  ],
  "rlm_lag": [
   0.19425950160045907,
   0.6593948660509812
  ],
  "rlm_error": [
   0.050346067250922256,
   0.8224621815192708
  ],
  "moran_residuals": [
   0.014794330570229889,
   0.509084564251041
  ]
 },
 "selected": "OLS",
 "selection_rule": "neither LM-lag nor LM-error significant: no spatial dependence in residuals",
 "ols": {
  "r2": 0.666324372071496,
  "aic": 221.6685515154979,
  "coefficients": {
   "CONSTANT": {
    "estimate": 33.00301285931006,
    "p": 1.25252878969835e-22
   },
   "urban_share": {
    "estimate": 0.37747156571324814,
    "p": 1.29367652759169e-09
   }
  }
 },
 "spatial_lag": {
  "rho": 0.06288208247798947,
  "pseudo_r2": 0.6679862838646905,
  "aic": 223.521762194221,
  "logll": -108.7608810971105,
  "coefficients": {
   "CONSTANT": {
    "estimate": 30.77931782846372,
    "se": 6.071633804156623,
    "p": 3.9914860881171427e-07
   },
   "urban_share": {
    "estimate": 0.3583748369412473,
    "se": 0.06789111902240344,
    "p": 1.3012466062597013e-07
   },
   "W_infrastructure_adequacy_index": {
    "estimate": 0.06288208247798947,
    "se": 0.16899020133860065,
    "p": 0.7098147459725748
   }
  }
 },
 "spatial_error": {
  "lambda_": 0.03215404478070482,
  "pseudo_r2": 0.6663243720714964,
  "aic": 221.65136819444524,
  "logll": -108.82568409722262,
  "coefficients": {
   "CONSTANT": {
    "estimate": 33.00403737902704,
    "se": 1.400098147573116,
    "p": 7.353305174484478e-123
   },
   "urban_share": {
    "estimate": 0.3770171536418756,
    "se": 0.04566222607274085,
    "p": 1.498142137065546e-16
   },
   "lambda": {
    "estimate": 0.03215404478070482,
    "se": 0.23729236776199886,
    "p": 0.8922134692537524
   }
  }
 }
}
```

### Bayesian Regression: adequacy index ~ structural drivers

```json
{
 "method": "Bayesian linear regression (conjugate Normal-Inverse-Gamma, exact posterior sampling)",
 "dependent": "infrastructure_adequacy_index",
 "predictors": [
  "log_pop_density",
  "urban_share"
 ],
 "n": 36,
 "scale": "standardised outcome and predictors",
 "prior": {
  "beta": "N(0, 10.0^2 sigma^2)",
  "sigma2": "InvGamma(2.0, 1.0)"
 },
 "posterior": {
  "intercept": {
   "mean": -0.0007185989242943356,
   "sd": 0.1000941450663051,
   "ci95": [
    -0.2002173610124654,
    0.19704484727578211
   ],
   "p_positive": 0.49575
  },
  "log_pop_density": {
   "mean": 0.27086758273671957,
   "sd": 0.3932144149242546,
   "ci95": [
    -0.5085086884216264,
    1.0309520582346834
   ],
   "p_positive": 0.75875
  },
  "urban_share": {
   "mean": 0.539139609739018,
   "sd": 0.3921328268567222,
   "ci95": [
    -0.22570288742737146,
    1.323075917591163
   ],
   "p_positive": 0.9165
  }
 },
 "bayesian_r2": {
  "mean": 0.6479819506157788,
  "ci95": [
   0.4687114938670902,
   0.7724564680561121
  ]
 },
 "ols_comparison": {
  "intercept": 6.957941037020926e-16,
  "log_pop_density": 0.27300483253204677,
  "urban_share": 0.540592583445342
 },
 "interpretation": "credible intervals are direct probability statements about coefficients given the data and prior; the weak prior gives estimates close to OLS"
}
```

## 3.4 Time series & forecasting

Candidates (linear/exponential trend, SES, Holt, damped Holt, Holt-Winters, (S)ARIMA(X)) are compared with naive / drift / seasonal-naive / moving-average baselines by rolling-origin backtesting; models with autocorrelated residuals (Ljung-Box p<0.01) are rejected; horizons longer than the history are refused.

| Series | Frequency | n | Selected | 5-yr (95% PI) | 10-yr (95% PI) | 15-yr (95% PI) |
|---|---|---|---|---|---|---|
| Road length | year | 24 | ARIMA (AIC-selected, log scale) | 8,274.583 [8,060.732, 8,494.108] | 9,308.439 [8,955.879, 9,674.879] | 10,471 [9,981.526, 10,986] |
| Registered motor vehicles | year | 24 | Exponential (log-linear) trend | 1,021,444 [897,912, 1,161,970] | 1,510,206 [1,316,885, 1,731,906] | 2,232,841 [1,928,479, 2,585,239] |
| Electricity consumption | month | 108 | SARIMAX (temperature exogenous) | 436.312 [418.808, 453.816] | refused: horizon of 120 steps exceeds the 108 observations of history | refused: horizon of 180 steps exceeds the 108 observations of history |
| GDDP | fiscal_year | 24 | Exponential (log-linear) trend | 55,756 [51,986, 59,800] | 75,618 [70,196, 81,458] | 102,555 [94,708, 111,051] |
| Air Quality Index | month | 60 | Holt-Winters additive | 229.215 [210.203, 248.227] | refused: horizon of 120 steps exceeds the 60 observations of history | refused: horizon of 180 steps exceeds the 60 observations of history |
| Capital expenditure on infrastructure - Health | fiscal_year | 14 | Exponential (log-linear) trend | 167.852 [135.293, 208.247] | 245.636 [190.801, 316.229] | refused: horizon of 15 steps exceeds the 14 observations of history |
| Capital expenditure on infrastructure - Education | fiscal_year | 14 | Holt linear trend | 209.242 [196.685, 221.799] | 250.593 [238.036, 263.149] | refused: horizon of 15 steps exceeds the 14 observations of history |
| Capital expenditure on infrastructure - Roads and Bridges | fiscal_year | 14 | Exponential (log-linear) trend | 455.221 [334.525, 619.465] | 682.188 [475.52, 978.678] | refused: horizon of 15 steps exceeds the 14 observations of history |
| Capital expenditure on infrastructure - Water Supply and Sanitation | fiscal_year | 14 | Exponential (log-linear) trend | 259.698 [195.161, 345.576] | 398.084 [284.856, 556.321] | refused: horizon of 15 steps exceeds the 14 observations of history |
| Capital expenditure on infrastructure - Power | fiscal_year | 14 | Holt damped trend | 208.052 [189.15, 226.954] | 237.066 [218.163, 255.968] | refused: horizon of 15 steps exceeds the 14 observations of history |
| Capital expenditure on infrastructure - Urban Development | fiscal_year | 14 | naive | 118.8 [68.13, 169.47] | 118.8 [47.142, 190.458] | refused: horizon of 15 steps exceeds the 14 observations of history |
| Estimated population | year | 24 | ARIMA (AIC-selected, log scale) | 8,773,957 [8,627,181, 8,923,231] | 9,576,313 [9,288,405, 9,873,145] | 10,452,043 [9,984,939, 10,940,998] |

![](../figures/forecast_air_quality_index.png)
![](../figures/forecast_capital_expenditure_on_infrastructure_education.png)
![](../figures/forecast_capital_expenditure_on_infrastructure_health.png)
![](../figures/forecast_capital_expenditure_on_infrastructure_power.png)
![](../figures/forecast_capital_expenditure_on_infrastructure_roads_and_bridges.png)
![](../figures/forecast_capital_expenditure_on_infrastructure_urban_development.png)

### Multivariate: road_length / registered_motor_vehicles / estimated_population

```json
{
 "variables": [
  "road_length",
  "registered_motor_vehicles",
  "estimated_population"
 ],
 "n": 24,
 "transform": "natural log",
 "integration": {
  "road_length": 1,
  "registered_motor_vehicles": 1,
  "estimated_population": 2
 },
 "engle_granger": {
  "road_length~registered_motor_vehicles": {
   "statistic": -2.262156374972778,
   "p": 0.39258049685596164
  },
  "road_length~estimated_population": {
   "statistic": -3.1778331107936193,
   "p": 0.07371372808091843
  },
  "registered_motor_vehicles~estimated_population": {
   "statistic": -2.946139071674935,
   "p": 0.12356975602697234
  }
 },
 "johansen": {
  "trace_stats": [
   42.7340293061134,
   10.191395411618277,
   0.4806326815240116
  ],
  "crit_95": [
   29.7961,
   15.4943,
   3.8415
  ],
  "selected_rank": 1
 },
 "model": "VECM",
 "alpha_loadings": [
  [
   -0.6186654951179335
  ],
  [
   2.618147408058216
  ],
  [
   -0.04176969303258677
  ]
 ],
 "beta": [
  [
   1.0
  ],
  [
   -0.05423976731506251
  ],
  [
   -1.011415893380355
  ]
 ],
 "forecast": {
  "road_length": {
   "point": 8224.368365456025,
   "pi95": [
    8131.804265667176,
    8317.98611979555
   ]
  },
  "registered_motor_vehicles": {
   "point": 1033041.6180550898,
   "pi95": [
    843136.4842795299,
    1265720.324682417
   ]
  },
  "estimated_population": {
   "point": 8778223.448133174,
   "pi95": [
    8689738.517356131,
    8867609.393705884
   ]
  }
 },
 "rationale": "Johansen trace test indicates 1 cointegrating relation(s) among I(1) series -> VECM preserves the long-run equilibrium"
}
```

## 3.5 Infrastructure demand forecasting model

District population forecast (selected time-series model) -> block apportionment by census share trend -> requirements under configurable norms and under status-quo provision -> gap vs current capacity, with propagated 95% intervals.

Apportionment backtest: shares fitted on [np.int32(2001), np.int32(2011)], predicted 2021 with the actual district total: MAPE **1.54%** (constant-share baseline 5.37%).

Monte Carlo (10-year bed demand): p5=5,601.055, p25=7,909.648, p50=9,864.209, p75=12,299, p95=15,521

| Scenario | Population | Norm (beds/1000) | Beds required | Additional |
|---|---|---|---|---|
| low growth / low norm | 9,288,405 | 1.5 | 13,933 | 3,331.608 |
| central | 9,576,313 | 2.0 | 19,153 | 8,551.626 |
| high growth / high norm | 9,873,145 | 3.0 | 29,619 | 19,018 |

## 3.6 Advanced statistical modelling

| Method | When appropriate | Decision | Reason |
|---|---|---|---|
| Bayesian regression | small samples where prior information or full posterior uncertainty matters; coefficients reported as credible intervals | **applied** | n=36 is small; posterior credible intervals reported |
| Bayesian inference | updating beliefs about a parameter (rate, proportion) with data; posterior probability statements | **applied** | Beta-Binomial posterior for the proportion of blocks below norm (34/36) |
| Monte Carlo simulation | propagating uncertainty of several uncertain inputs through a model to an output distribution | **applied** | uncertainty propagation for 10-year bed demand (see cross-functional scenarios) |
| Markov chains | systems moving between discrete states over time; transition probabilities and long-run shares | **applied** | 60 monthly AQI observations discretised into CPCB-style bands |
| Survival analysis | time-to-event data with censoring (e.g. time until a facility reaches capacity) | **rejected** | no suitable data structure in the repository |
| Principal Component Analysis | reducing many correlated indicators to a few orthogonal components; deriving index weights | **applied** | 6 correlated service indicators, n=36; PC1 explains 67% |
| Factor Analysis | identifying latent constructs behind observed indicators | **applied** | KMO=0.88, 1 factor(s) |
| K-Means Clustering | partitioning units into k compact groups (typologies) | **applied** | k=2 chosen by silhouette |
| Hierarchical Clustering | nested typologies; no need to fix k in advance | **applied** | Ward linkage, cophenetic r=0.85 |
| Gaussian Mixture Models | soft (probabilistic) clustering with elliptical clusters; BIC chooses k | **applied** | k=6 chosen by BIC |
| Anomaly Detection | flagging units whose multivariate profile is unusual (data errors or genuinely exceptional areas) | **applied** | Isolation Forest + MCD; 5 blocks flagged by both |
| Structural Equation Modelling | testing a hypothesised network of direct and indirect effects among (latent) variables | **applied** | path analysis with observed variables (recursive); latent SEM rejected for n=36 |
| Causal Inference | estimating effects of an intervention under explicit identification assumptions | **applied** | identification via DiD (parallel trends) and PSM (selection on observables); assumptions stated |
| Difference-in-Differences | policy applied to some units at a known time, outcome observed before and after for treated and control units | **applied** | block panel 2015-2023, treatment 2017; parallel pre-trends not rejected |
| Propensity Score Matching | non-random treatment where selection depends on observed covariates | **applied** | 11 of 16 treated blocks matched within caliper |
| Regression Discontinuity | treatment assigned by a threshold on a running variable | **rejected** | no treatment in the repository is assigned by a cut-off on a continuous running variable |

### Difference-in-differences: Covered under mission -> Residential building approvals

ATT = **0.236** (SE 0.0368, 95% CI [0.164, 0.308], p <0.001) ≈ 26.7% on the outcome. Pre-trend joint test p = 0.644. Causal interpretation requires parallel trends in the absence of treatment and no anticipation or spillovers; pre-period event-study coefficients test the first assumption.

![](../figures/did_event_study.png)

### Propensity Score Matching: Covered under mission -> Residential building approvals growth

```json
{
 "method": "Propensity score matching (logit PS, 1:1 nearest neighbour with replacement, caliper 0.2 SD of logit PS)",
 "treatment": "treated",
 "outcome": "post_growth",
 "covariates": [
  "log_pop_density",
  "urban_share",
  "pre_mean"
 ],
 "n_treated": 16,
 "n_control": 20,
 "n_matched": 11,
 "att": 0.20381295274218056,
 "att_bootstrap_ci95": [
  0.14239125857899376,
  0.26430020894362516
 ],
 "balance": {
  "log_pop_density": {
   "smd_before": 1.1309415952243524,
   "smd_after": 0.2128371182561624
  },
  "urban_share": {
   "smd_before": 1.1026941114966855,
   "smd_after": -0.1609784089761968
  },
  "pre_mean": {
   "smd_before": 0.8191550513509983,
   "smd_after": 0.6604756202598501
  }
 },
 "common_support": {
  "treated_ps_range": [
   0.2200521168107833,
   0.9858339331402903
  ],
  "control_ps_range": [
   0.15271382558635857,
   0.8464043628938311
  ]
 },
 "note": "valid only if selection into treatment depends on the listed observed covariates (conditional independence)",
 "outcome_label": "log growth of Residential building approvals after 2017 vs before"
}
```

### Pca Factor Analysis: service indicators

```json
{
 "variables": [
  "enrolment_per_1000",
  "electricity_connections_per_1000",
  "doctors_per_100k",
  "road_length_per_1000",
  "bus_stops_per_100k",
  "households_with_tap_connection"
 ],
 "n": 36,
 "pca": {
  "explained_variance_ratio": [
   0.6693,
   0.1604,
   0.0689,
   0.0471,
   0.0338,
   0.0205
  ],
  "eigenvalues": [
   4.1307,
   0.9896,
   0.4252,
   0.2907,
   0.2085,
   0.1266
  ],
  "kaiser_components": 1,
  "loadings_pc1": {
   "enrolment_per_1000": 0.1308,
   "electricity_connections_per_1000": 0.4677,
   "doctors_per_100k": 0.4087,
   "road_length_per_1000": -0.4596,
   "bus_stops_per_100k": 0.4314,
   "households_with_tap_connection": 0.447
  },
  "loadings_pc2": {
   "enrolment_per_1000": 0.9823,
   "electricity_connections_per_1000": -0.1264,
   "doctors_per_100k": -0.0674,
   "road_length_per_1000": -0.0532,
   "bus_stops_per_100k": -0.0881,
   "households_with_tap_connection": -0.0631
  }
 },
 "factor_analysis_suitability": {
  "kmo": 0.8811339361562437,
  "bartlett_chi2": 144.3012565682306,
  "bartlett_p": 3.252189062304324e-23
 },
 "factor_analysis": {
  "n_factors": 1,
  "rotation": "none",
  "loadings": {
   "0": {
    "enrolment_per_1000": -0.206,
    "electricity_connections_per_1000": -0.943,
    "doctors_per_100k": -0.757,
    "road_length_per_1000": 0.91,
    "bus_stops_per_100k": -0.822,
    "households_with_tap_connection": -0.87
   }
  },
  "communalities": {
   "enrolment_per_1000": 0.043,
   "electricity_connections_per_1000": 0.888,
   "doctors_per_100k": 0.572,
   "road_length_per_1000": 0.828,
   "bus_stops_per_100k": 0.676,
   "households_with_tap_connection": 0.756
  },
  "variance": [
   [
    3.7639
   ],
   [
    0.6273
   ],
   [
    0.6273
   ]
  ]
 },
 "labels": {
  "enrolment_per_1000": "Enrolment per 1,000 population"
```

### Clustering: block typologies

```json
{
 "variables": [
  "enrolment_per_1000",
  "electricity_connections_per_1000",
  "doctors_per_100k",
  "road_length_per_1000",
  "bus_stops_per_100k",
  "households_with_tap_connection",
  "log_pop_density",
  "urban_share"
 ],
 "n": 36,
 "kmeans": {
  "k_selected": 2,
  "silhouette_by_k": {
   "2": 0.5682174095525484,
   "3": 0.3029019128520078,
   "4": 0.2990664868907151,
   "5": 0.29757539472426525,
   "6": 0.2742246762363868
  },
  "labels": {
   "Navgarh Central": 0,
   "Navgarh East": 0,
   "Navgarh West": 0,
   "Kotwali": 0,
   "Chandmari": 0,
   "Ratanpur": 0,
   "Devgaon": 1,
   "Bhimtal Khurd": 1,
   "Sonpura": 1,
   "Harigarh": 1,
   "Malkheda": 1,
   "Jhirniya": 1,
   "Kesharpur": 1,
   "Amloda": 1,
   "Barkhedi": 1,
   "Piparia": 1,
   "Sihora": 1,
   "Takhatpur": 1,
   "Mohanpura": 1,
   "Gondikhera": 1,
   "Lalpur": 1,
   "Raipura": 1,
   "Semrikalan": 1,
   "Dhanora": 1,
   "Sundarnagar": 1,
   "Kanera": 1,
   "Bamhori": 1,
   "Udaipura Khas": 1,
   "Chirgaon": 1,
   "Basoda Kalan": 1,
   "Tilakwadi": 1,
   "Khajuri": 1,
   "Panwari": 1,
   "Dongargaon": 1,
   "Bichhiya": 1,
   "Ramnagar Khurd": 1
  },
  "centroids": [
   {
    "enrolment_per_1000": 184.15,
    "electricity_connections_per_1000": 211.192,
    "doctors_per_100k": 51.735,
    "road_length_per_1000": 0.761,
    "bus_stops_per_100k": 31.506,
    "households_with_tap_connection": 73.783,
    "log_pop_density": 7.938,
    "urban_share": 61.21
   },
   {
    "enrolment_per_1000": 181.579,
    "electricity_connections_per_1000": 183.644,
    "doctors_per_100k": 21.129,
    "road_length_per_1000": 3.195,
    "bus_stops_per_100k": 18.744,
    "households_with_tap_connection": 52.173,
    "log_pop_density": 6.015,
    "urban_share": 16.898
   }
  ]
 },
 "hierarchical": {
  "linkage": "ward",
  "co
```

### Anomaly Detection: multivariate block profiles

```json
{
 "method": "Isolation Forest + robust Mahalanobis distance (MCD)",
 "chi2_cutoff_97_5": 17.534546139484647,
 "units": {
  "Navgarh Central": {
   "isolation_score": 0.7130561626266188,
   "robust_mahalanobis2": 32.92605729049412,
   "iso_flag": true,
   "mcd_flag": true
  },
  "Navgarh East": {
   "isolation_score": 0.5691974702177266,
   "robust_mahalanobis2": 31.612287044362102,
   "iso_flag": true,
   "mcd_flag": true
  },
  "Navgarh West": {
   "isolation_score": 0.5673982863064129,
   "robust_mahalanobis2": 8.806752203026448,
   "iso_flag": true,
   "mcd_flag": false
  },
  "Kotwali": {
   "isolation_score": 0.5412753553739942,
   "robust_mahalanobis2": 6.654560015688844,
   "iso_flag": true,
   "mcd_flag": false
  },
  "Chandmari": {
   "isolation_score": 0.5920014271878142,
   "robust_mahalanobis2": 9.284620848230539,
   "iso_flag": true,
   "mcd_flag": false
  },
  "Ratanpur": {
   "isolation_score": 0.5338161407560049,
   "robust_mahalanobis2": 7.166165012660079,
   "iso_flag": true,
   "mcd_flag": false
  },
  "Devgaon": {
   "isolation_score": 0.4406676976468954,
   "robust_mahalanobis2": 7.7152566543741905,
   "iso_flag": false,
   "mcd_flag": false
  },
  "Bhimtal Khurd": {
   "isolation_score": 0.4559463809641963,
   "robust_mahalanobis2": 8.498568827283995,
   "iso_flag": false,
   "mcd_flag": false
  },
  "Sonpura": {
   "isolation_score": 0.5436752318892646,
   "robust_mahalanobis2": 32.667439140956255,
   "iso_flag": true,
   "mcd_flag": true
  },
  "Harigarh": {
   "isolation_score": 0.4286254333090431,
   "robust_mahalanobis2": 4.091977271192367,
   "iso_flag": false,
   "mcd_flag": false
  },
  "Malkheda": {
   "isolation_score": 0.47189626074850716,
   "robust_mahalanobis2": 27.577382562580258,
   "iso_flag": false,
   "mcd_flag": true
  },
  "Jh
```

### Markov Chain: Air Quality Index monthly categories

```json
{
 "method": "first-order discrete-time Markov chain (MLE transition matrix)",
 "states": [
  "satisfactory",
  "moderate",
  "poor"
 ],
 "transition_counts": [
  [
   17,
   5,
   0
  ],
  [
   5,
   11,
   5
  ],
  [
   0,
   5,
   11
  ]
 ],
 "transition_matrix": [
  [
   0.7727,
   0.2273,
   0.0
  ],
  [
   0.2381,
   0.5238,
   0.2381
  ],
  [
   0.0,
   0.3125,
   0.6875
  ]
 ],
 "stationary_distribution": {
  "satisfactory": 0.3729,
  "moderate": 0.3559,
  "poor": 0.2712
 },
 "expected_persistence_periods": {
  "satisfactory": 4.3999999999999995,
  "moderate": 2.1,
  "poor": 3.2
 },
 "category_bins": {
  "satisfactory": "0-100",
  "moderate": "100-200",
  "poor": "200-300",
  "very poor": "300-1000000000.0"
 }
}
```

### Bayesian Inference: share of blocks below bed norm

```json
{
 "method": "Bayesian inference: Beta-Binomial conjugate update",
 "parameter": "share of blocks below hospital-bed norm",
 "prior": "Beta(1,1)",
 "data": {
  "successes": 34,
  "n": 36
 },
 "posterior": "Beta(35,3)",
 "posterior_mean": 0.9210526315789473,
 "ci95": [
  0.8180508816222507,
  0.9829564693041812
 ],
 "prob_above_threshold": {
  "threshold": 0.5,
  "p": 0.9999999948777258
 }
}
```

### Path Analysis: urbanisation -> spending -> adequacy

```json
{
 "method": "Path analysis (structural equation model with observed variables, recursive, OLS per equation, standardised)",
 "n": 36,
 "paths": {
  "urban_share -> capex_pc": {
   "beta": 0.7486413311324127,
   "p": 1.5157348430026456e-07,
   "ci95": [
    0.5175765242320611,
    0.9797061380327643
   ]
  },
  "urban_share -> infrastructure_adequacy_index": {
   "beta": 0.6493052144927046,
   "p": 9.825668423717052e-05,
   "ci95": [
    0.3510068302409074,
    0.9476035987445018
   ]
  },
  "capex_pc -> infrastructure_adequacy_index": {
   "beta": 0.22304636519960064,
   "p": 0.13771830094246681,
   "ci95": [
    -0.07525201905219653,
    0.5213447494513979
   ]
  }
 },
 "r2": {
  "capex_pc": 0.5604638426797108,
  "infrastructure_adequacy_index": 0.6881911556987845
 },
 "indirect_effects": {
  "urban_share -> capex_pc -> infrastructure_adequacy_index": 0.16698172774727527
 },
 "note": "full latent-variable SEM rejected: n is far below the ~100-200 needed for stable estimation"
}
```

## 3.7 Geospatial analysis

- **Infrastructure Adequacy Index (equal weights, 0-100)**: Moran's I = 0.558 (p = <0.001) – positive spatial autocorrelation (similar values cluster); LISA HH: Navgarh Central, Navgarh East, Navgarh West, Kotwali, Chandmari, Ratanpur; LL: Gondikhera, Raipura
- **Infrastructure Pressure Index (0-100, higher = more pressure)**: Moran's I = 0.728 (p = <0.001) – positive spatial autocorrelation (similar values cluster); LISA HH: Navgarh Central, Navgarh East, Navgarh West, Kotwali, Chandmari, Ratanpur; LL: Devgaon, Bhimtal Khurd, Jhirniya, Piparia
- **log_pop_density**: Moran's I = 0.787 (p = <0.001) – positive spatial autocorrelation (similar values cluster); LISA HH: Navgarh Central, Navgarh East, Navgarh West, Kotwali, Chandmari, Ratanpur; LL: Devgaon
- **Hospital beds per 100,000 population**: Moran's I = 0.380 (p = 0.001) – positive spatial autocorrelation (similar values cluster); LISA HH: Navgarh Central, Navgarh East, Navgarh West, Kotwali, Chandmari, Ratanpur; LL: –
- **Interpolation of PM2.5**: selected Kriging spherical by LOO-CV (RMSE IDW p=1 5.859, IDW p=2 5.638, IDW p=3 5.78, Kriging linear 6.123, Kriging spherical 5.324, Kriging exponential 5.676, Kriging gaussian 5.415)
- **Interpolation of NO2**: selected Kriging gaussian by LOO-CV (RMSE IDW p=1 4.757, IDW p=2 4.732, IDW p=3 4.815, Kriging linear 4.798, Kriging spherical 4.865, Kriging exponential 4.85, Kriging gaussian 4.716)
- **GWR**: rejected – n=36 spatial units; GWR estimates a separate regression at every location with an adaptive bandwidth and needs roughly >= 50 units for stable local coefficients and bandwidth selection. Local coefficients at this n would be dominated by noise; the global spatial lag/error model is used instead.
- **Underserved (hospital beds)**: Kesharpur, Amloda, Barkhedi, Piparia, Chirgaon, Basoda Kalan, Tilakwadi, Khajuri, Panwari, Dongargaon (rule: bottom-quartile 2SFCA accessibility and below bed norm)

![](../figures/map_adequacy_underserved.png)

## 3.8 Cross-functional analysis

| Outcome | Elasticity to population | 95% CI | Reading |
|---|---|---|---|
| Bus stops | 1.432 | [1.336, 1.528] | scales more than proportionally with population (agglomeration) |
| Doctors | 1.646 | [1.363, 1.928] | scales more than proportionally with population (agglomeration) |
| Electricity connections | 1.105 | [1.084, 1.126] | scales more than proportionally with population (agglomeration) |
| Electricity consumption | 1.450 | [1.380, 1.520] | scales more than proportionally with population (agglomeration) |
| Enrolment | 1.017 | [1.002, 1.032] | scales more than proportionally with population (agglomeration) |
| Hospital beds | 1.624 | [1.436, 1.812] | scales more than proportionally with population (agglomeration) |
| Hospitals | 1.330 | [1.127, 1.532] | scales more than proportionally with population (agglomeration) |
| Main workers | 0.931 | [0.887, 0.975] | scales less than proportionally (economies of scale / under-provision) |
| Marginal workers | 0.670 | [0.598, 0.741] | scales less than proportionally (economies of scale / under-provision) |
| Primary Health Centres | 0.460 | [0.078, 0.842] | scales less than proportionally (economies of scale / under-provision) |
| Residential building approvals | 1.661 | [1.537, 1.785] | scales more than proportionally with population (agglomeration) |
| Schools | 0.888 | [0.814, 0.962] | scales less than proportionally (economies of scale / under-provision) |
| Teachers | 1.153 | [1.124, 1.182] | scales more than proportionally with population (agglomeration) |

Evidence levels of recorded relationships: definitional: 14, correlation: 229, statistical association (controlled for urbanisation): 42, statistical association: 13

- **correlation** – co-movement measured by a correlation coefficient; no control for confounders
- **statistical association (controlled for urbanisation)** – association persisting after conditioning on a confounder; still not causal
- **statistical association** – regression / elasticity estimate with controls; not causal
- **model-based estimate** – value produced by a fitted model, with stated uncertainty
- **causal estimate (under stated assumptions)** – DiD / PSM effects - causal only if parallel trends / conditional independence hold
- **definitional** – relation by definition (subset, same quantity) from metadata
