# 2. Automated feature engineering report

_Engine 1.0.0 · LLM qwen2.5:3b (local, Ollama) · generated from `outputs/oora.db`_

Derived indicators are discovered from metadata (unit kind, entity, category, geography level, period structure, subset relationships, configurable norms) - no indicator is programmed by name. Every value is written through a single writer that enforces lineage, a variable-level DAG (no circular derivations), unique signatures (no duplicates), valid inputs (no unsupported estimates) and a depth cap.

| Rule | Variables | Data points |
|---|---|---|
| model | 38 | 2,036 |
| per_capita | 28 | 1,394 |
| zscore | 35 | 1,203 |
| minmax | 24 | 827 |
| lag | 14 | 755 |
| geometric_interpolation | 1 | 740 |
| rolling_mean | 14 | 705 |
| yoy_growth | 13 | 659 |
| density | 12 | 612 |
| log_transform | 17 | 594 |
| ratio | 8 | 432 |
| abs_change | 7 | 387 |
| constant_capacity_projection | 11 | 378 |
| cagr | 6 | 344 |
| aggregate_sum | 21 | 235 |
| norm_gap | 5 | 212 |
| norm_requirement | 4 | 172 |
| coverage_gap | 3 | 129 |
| coverage_count | 3 | 129 |
| composite_index | 3 | 108 |
| share | 2 | 85 |
| aggregate_weighted_mean | 6 | 46 |
| interaction | 1 | 43 |
| rate_to_total | 1 | 40 |

**Total:** 250 new derived/model variables and 12,265 generated data points. Aggregation rules (aggregate_sum / aggregate_weighted_mean) write higher-level values of existing variables, so their variables are not new.

![](../figures/features_by_rule.png)

## Composite index sensitivity

```json
{
 "components": [
  "Doctors per 100,000 population (normalised 0-100, higher = better)",
  "Schools per 100,000 population (normalised 0-100, higher = better)",
  "Road length per 1,000 population (normalised 0-100, higher = better)",
  "Bus stops per 100,000 population (normalised 0-100, higher = better)",
  "Households with tap connection (normalised 0-100, higher = better)",
  "Electricity connections per 1,000 population (normalised 0-100, higher = better)"
 ],
 "keys": [
  "doctors_per_100k_norm100",
  "schools_per_100k_norm100",
  "road_length_per_1000_norm100",
  "bus_stops_per_100k_norm100",
  "households_with_tap_connection_norm100",
  "electricity_connections_per_1000_norm100"
 ],
 "weights_equal": [
  0.16666666666666666,
  0.16666666666666666,
  0.16666666666666666,
  0.16666666666666666,
  0.16666666666666666,
  0.16666666666666666
 ],
 "weights_pca": [
  0.1613293143934613,
  0.13786098338924108,
  0.17676321969776398,
  0.16552500214458032,
  0.17516335619181908,
  0.1833581241831343
 ],
 "pca_explained_variance_ratio": [
  0.7327615416707906,
  0.10228967706817335,
  0.06335196881827239,
  0.04521651723103412,
  0.035021759001777494,
  0.021358536209952195
 ],
 "spearman_equal_vs_pca": 0.9925353925353926,
 "leave_one_out_spearman": {
  "Doctors per 100,000 population (normalised 0-100, higher = better)": 0.8133848133848134,
  "Schools per 100,000 population (normalised 0-100, higher = better)": 0.8864864864864865,
  "Road length per 1,000 population (normalised 0-100, higher = better)": 0.9495495495495495,
  "Bus stops per 100,000 population (normalised 0-100, higher = better)": 0.8985842985842986,
  "Households with tap connection (normalised 0-100, higher = better)": 0.8692406692406692,
  "Electricity connections per 1,000 population (normalised 0-100, higher = better)": 0.9451737451737452
 },
 "n_blocks": 36,
 "component_years": [
  "2022"
 ]
}
```
