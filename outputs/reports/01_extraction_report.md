# 1. PDF extraction & data understanding report

_Engine 1.0.0 · LLM qwen2.5:3b (local, Ollama) · generated from `outputs/oora.db`_

## Documents

| Document | Pages | Tables | OCR pages | Observations | Missing | Mean confidence |
|---|---|---|---|---|---|---|
| 01_census_demographic_profile.pdf | 4 | 5 | 0 | 294 | 0 | 0.912 |
| 02_district_health_infrastructure.pdf | 8 | 8 | 0 | 472 | 0 | 0.922 |
| 03_education_statistics.pdf | 2 | 2 | 0 | 222 | 0 | 0.918 |
| 04_road_infrastructure.pdf | 4 | 4 | 0 | 97 | 0 | 0.926 |
| 05_transport_mobility.pdf | 2 | 3 | 0 | 60 | 0 | 0.932 |
| 06_water_supply_sewerage.pdf | 2 | 2 | 1 | 120 | 20 | 0.9 |
| 07_electricity_energy.pdf | 4 | 4 | 0 | 288 | 0 | 0.943 |
| 08_real_estate_development.pdf | 1 | 1 | 0 | 324 | 0 | 0.95 |
| 09_employment_economy.pdf | 3 | 4 | 0 | 168 | 0 | 0.931 |
| 10_environmental_indicators.pdf | 4 | 5 | 0 | 125 | 1 | 0.933 |
| 11_urban_development.pdf | 2 | 2 | 0 | 144 | 20 | 0.935 |
| 12_infrastructure_expenditure.pdf | 2 | 3 | 0 | 120 | 0 | 0.941 |
| 13_district_statistical_abstract.pdf | 2 | 2 | 0 | 33 | 0 | 0.945 |

**Total:** 2,467 original observations from 13 documents.

## Observation status

| Classification | Quality status | n |
|---|---|---|
| reported | conflict | 6 |
| reported | duplicate | 7 |
| reported | incomplete | 39 |
| reported | missing | 40 |
| reported | ok | 2,125 |
| reported | unparseable | 1 |
| reported_inferred_metadata | duplicate | 72 |
| reported_inferred_metadata | ok | 177 |

## Data-quality issues (never silently resolved)

- Duplicate reports of the same value across documents: **79** (kept, linked, one canonical).
- **conflict**: value 230 differs from canonical 171 (DP-O-000377) by 34.5%
- **conflict**: value 3860 differs from canonical 3740 (DP-O-002453) by 3.2%
- **conflict**: value 15937.1 differs from canonical 7206.7 (DP-O-001075) by 121.1%
- **conflict**: value 10194 differs from canonical 10601 (DP-O-002451) by 3.8%
- **aggregate_mismatch**: reported district value 10601 vs sum of 36 block-level values 10194 (3.8% difference)
- **aggregate_mismatch**: reported district value 7206.7 vs sum of 36 block-level values 15937.1 (121.1% difference)

## Variable classification (LLM + rules)

Each new variable is classified by the local LLM (structured JSON, temperature 0) and by a keyword rule base. The rule category is authoritative when it is specific; agreement is recorded. Units stated in the document always override the LLM. Numbers are never produced by the LLM.

| Variable | Category | Unit | Unit kind | LLM category | Agree |
|---|---|---|---|---|---|
| Area | geography | sq km | area | urban_development | no |
| Population | population_demographics | persons | population | population_demographics | yes |
| Households | population_demographics | no. | count | population_demographics | yes |
| Urban population | population_demographics | persons | population | population_demographics | yes |
| Literacy rate | population_demographics | % | percent | population_demographics | yes |
| Sex ratio | population_demographics | per 1000 | ratio | population_demographics | yes |
| Hospitals | healthcare | no. | count | healthcare | yes |
| Hospital beds | healthcare | no. | count | healthcare | yes |
| Doctors | healthcare | no. | count | healthcare | yes |
| Primary Health Centres | healthcare | no. | count | healthcare | yes |
| Schools | education | no. | count | education | yes |
| Enrolment | education | students | count | education | yes |
| Teachers | education | no. | count | education | yes |
| Road length | roads | km | length | roads | yes |
| Surfaced road length | roads | km | length | roads | yes |
| Registered motor vehicles | transport_mobility | no. | count | transport_mobility | yes |
| Bus stops | transport_mobility | no. | count | transport_mobility | yes |
| Households with tap connection | water_sewage | % | percent | water_sewage | yes |
| Water supply | water_sewage | LPCD | per_capita_rate | water_sewage | yes |
| Sewer network length | water_sewage | km | length | water_sewage | yes |
| Treatment plants | water_sewage | no. | count | water_sewage | yes |
| Capacity | water_sewage | MLD | volume_rate | water_sewage | yes |
| Electricity connections | electricity_energy | no. | count | electricity_energy | yes |
| Electricity consumption | electricity_energy | MU | energy | electricity_energy | yes |
| Mean temperature | environment | °C | temperature | environment | yes |
| Residential building approvals | real_estate | dwelling units | count | real_estate | yes |
| Main workers | employment_economy | persons | count | employment_economy | yes |
| Marginal workers | employment_economy | persons | count | employment_economy | yes |
| Unemployment rate | employment_economy | % | percent | employment_economy | yes |
| GDDP | employment_economy | INR crore | currency | government_expenditure | no |
| PM2.5 | environment | µg/m³ | concentration | environment | yes |
| NO2 | environment | µg/m³ | concentration | environment | yes |
| Green cover | environment | % | percent | environment | yes |
| Air Quality Index | environment | index | index | environment | yes |
| Built-up area | urban_development | % | percent | urban_development | yes |
| Covered under mission | urban_development | None | categorical | urban_development | yes |
| Mission outlay | government_expenditure | INR crore | currency | government_expenditure | yes |
| Capital expenditure on infrastructure - Health | government_expenditure | INR crore | currency | government_expenditure | yes |
| Capital expenditure on infrastructure - Education | government_expenditure | INR crore | currency | government_expenditure | yes |
| Capital expenditure on infrastructure - Roads and Bridges | government_expenditure | INR crore | currency | government_expenditure | yes |
| Capital expenditure on infrastructure - Water Supply and Sanitation | government_expenditure | INR crore | currency | government_expenditure | yes |
| Capital expenditure on infrastructure - Power | government_expenditure | INR crore | currency | government_expenditure | yes |
| Capital expenditure on infrastructure - Urban Development | government_expenditure | INR crore | currency | government_expenditure | yes |
| Capital expenditure | government_expenditure | INR crore | currency | government_expenditure | yes |
| Estimated population | population_demographics | persons | population | population_demographics | yes |
| Geographical area | geography | sq km | area | urban_development | no |

LLM/rule agreement: 43/46.

## Narrative facts not matched to a known variable (reported, not stored as data)

- Navgarh district comprises 6 tehsils and 36 community development blocks spread over 11,667.2 sq km.
- Navgarh district comprises 6 tehsils and 36 community development blocks spread over 11,667.2 sq km.
- The 2021 enumeration recorded 77.62 lakh persons, implying a decadal growth of 18.99 per cent between 2011 and 2021.
- The Urban Renewal Mission was sanctioned in 2017 for 16 blocks with a combined outlay of Rs 461.2 crore.