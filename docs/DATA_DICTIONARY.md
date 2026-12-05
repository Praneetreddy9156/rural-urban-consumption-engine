# Data dictionary

Database `ami_consumption_db` (PostgreSQL 18), two schemas:

| Schema | Holds | Rule |
|---|---|---|
| `raw` | The seven tables extracted from MoSPI's report, values and names **exactly as printed** | Typed and constrained, never edited |
| `analytics` | Standardised dimensions, clean facts, the audit log, model output and 11 views | Built only from `raw` by the pipeline |

Every table has `created_at TIMESTAMPTZ DEFAULT NOW()` (shown in IST; stored in UTC).
Row counts are from the current run.

---

## Source

| | |
|---|---|
| Publisher | National Statistics Office (NSO), Ministry of Statistics & Programme Implementation (MoSPI) |
| Report | *Survey on Household Consumption Expenditure: 2023-24*, NSS Report No. 592 |
| Fieldwork | August 2023 – July 2024; 2,61,953 households (1,54,357 rural, 1,07,596 urban) |
| File | `data/raw/mospi_hces_2023_24_final_report_nss592.pdf`, SHA-256 `368deb9c858dcc71c3bf0e6cad096a31b5b337a724cf92a113637f3302ea268e` |
| URL | https://mospi.gov.in/sites/default/files/publication_reports/Final_Report_HCES_2023-24L.pdf |

| Table in report | PDF pages | What it gives |
|---|---|---|
| Statement 1 | 80 | Average MPCE by State/UT × sector, with and without imputation |
| Statement 2R / 2U | 81 / 82 | Average MPCE in 12 fractile classes (poorest 5% … richest 5%) |
| Statement 3R / 3U | 83–88 / 89–94 | Rupees per person per 30 days in 32 item categories |
| Statement 4R / 4U | 95–100 / 101–106 | The same 32 categories as % of total spending |
| Table 1.1 | 30 | Villages/blocks allotted and surveyed; sample households |
| Table C1 | 169 | Relative standard error (RSE) and 95% confidence interval of MPCE |
| Table 3.2 | 42 | MPCE 2022-23 and 2023-24, 18 major states + All-India |

---

## Key definitions

| Term | Definition |
|---|---|
| **MPCE** | Monthly per capita consumption expenditure: a household's monthly consumption of goods and services ÷ household size (Rs per person per month). We use MoSPI's *usual NSS practice* figure, which excludes the value of free items received through welfare schemes. |
| **Sector** | `Rural` or `Urban`, as classified by the survey. |
| **Engel ratio / food share** | Food total (item 15) ÷ total expenditure (item 32) × 100. Lower = more of the wallet free for non-food. |
| **Gap index** | Urban MPCE ÷ Rural MPCE for the same State/UT. MoSPI prints the same idea as `(Urban − Rural) ÷ Rural` in %; our formula reproduces all 38 printed values within rounding. |
| **FMCG basket** | Items 12 edible oil, 13 spices, 14 beverages & processed food, 18 toilet articles, 19 other household consumables. An analyst definition (packaged food, personal care, home care), not MoSPI's. |
| **Discretionary share** | Items 23 conveyance, 24 consumer services, 25 entertainment, 30 durable goods, as % of total. |
| **Headroom score** | 0–100, per sector: the average of three percentile ranks within that sector (non-food share, discretionary share, MPCE) × 100. State/UT score = average of its rural and urban scores. |
| **Market tier** | Quartile of the State/UT headroom score: Tier 1 *Premium-ready* (top 9) … Tier 4 *Essentials-first* (bottom 9). |
| **Household affluence tier** | From Statement 2: *Value* = poorest 40% of persons (classes 0–40), *Mass* = middle 40% (40–80), *Premium* = richest 20% (80–100). Tier MPCE = population-weighted mean of the class averages. |
| **Reliability** | From the RSE in Table C1: High ≤ 5%, Moderate > 5–10%, Low > 10%. |
| **"-" in the report** | "No sample reported". Stored as `NULL`, never as 0. |

---

## `raw` schema

All raw tables carry `source_statement` (e.g. `3R`) and `source_page` (PDF page), so every value traces to the page it came from.

| Table | Rows | Primary key | Columns (type) | Constraints |
|---|---|---|---|---|
| `hces_mpce_state_sector` | 74 | state_ut_printed, sector | `avg_mpce_rs`, `avg_mpce_with_imputation_rs` NUMERIC(10,2) | sector ∈ {Rural, Urban}; values ≥ 0 |
| `hces_mpce_fractile` | 962 | + fractile_class | `fractile_class` VARCHAR(6); `avg_mpce_rs` NUMERIC(10,2) | class ∈ the 13 printed labels |
| `hces_item_value` | 2,368 | + item_no | `item_no` SMALLINT 1–32; `item_category_printed` TEXT; `value_rs_30d` NUMERIC(10,2) NULL | value ≥ 0 or NULL |
| `hces_item_share` | 2,368 | + item_no | `share_pct` NUMERIC(5,2) NULL | 0–100 or NULL |
| `hces_sample_size` | 74 | state_ut_printed, sector | `fsu_allotted`, `fsu_surveyed`, `sample_households` INTEGER | surveyed ≤ allotted; households > 0 |
| `hces_mpce_rse_ci` | 74 | state_ut_printed, sector | `rse_pct` NUMERIC(5,2); `ci95_lower_rs`, `ci95_upper_rs` NUMERIC(10,2) | lower ≤ upper |
| `hces_mpce_trend_major_states` | 19 | state_ut_printed | rural/urban MPCE for 2022-23 and 2023-24; printed urban-rural difference % for both years | MPCE > 0 |

`state_ut_printed` keeps the report's own spelling. The report spells Andaman & Nicobar three ways and All-India two ways; the `analytics` layer resolves them.

---

## `analytics` schema: dimensions

### `dim_state` (37 rows)
| Column | Type | Meaning |
|---|---|---|
| `state_code` | CHAR(2) PK | ISO 3166-2:IN letters (2023 revision: CG, OD, TS, UK); `IN` = All-India |
| `state_name` | VARCHAR(60) UNIQUE | Canonical name |
| `area_type` | VARCHAR(9) | `State`, `UT` or `All-India` |
| `region` | VARCHAR(10) | Reporting region (project convention): North, Central, East, North-East, West, South |
| `is_major_state` | BOOLEAN | One of MoSPI's 18 major states (report para 1.13) |
| `report_order` | SMALLINT UNIQUE | Column order in the report (1 = Andhra Pradesh … 37 = All-India) |

### `dim_state_alias` (40 rows)
Every spelling seen in the source → one `state_code` (FK), plus `seen_in` (which raw tables used it).

### `dim_item_category` (32 rows)
| Column | Type | Meaning |
|---|---|---|
| `item_no` | SMALLINT PK | 1–32, as in Statements 3/4 |
| `item_category` | VARCHAR(60) UNIQUE | Clean label (footnote symbols removed) |
| `item_category_printed` | TEXT | Label as printed |
| `item_level` | VARCHAR(8) | `Item`, `Subtotal` (15 food, 31 non-food) or `Total` (32) |
| `item_group` | VARCHAR(8) | `Food`, `Non-food`, `All` |
| `display_group` | VARCHAR(30) | One of 13 groups used in the dashboard |
| `is_fmcg_basket`, `is_discretionary` | BOOLEAN | KPI groupings (only on `Item` rows, enforced by CHECK) |
| `footnote` | TEXT | e.g. "excludes gram", "includes purchased cooked meals" |

---

## `analytics` schema: facts

### `fct_mpce` (74 rows, PK state_code + sector)
MPCE plus precision: `avg_mpce_rs`, `avg_mpce_with_imputation_rs`, `rse_pct`, `ci95_lower_rs`, `ci95_upper_rs`, `sample_households`, `reliability`, `is_mpce_outlier`.
CHECKs: lower ≤ MPCE ≤ upper; imputed MPCE ≥ plain MPCE − 1.

### `fct_item_spend` (2,368 rows, PK state_code + sector + item_no)
`value_rs_30d` (NULL = no sample), `share_pct` (as published), `is_no_sample`, `value_source` (`published` or `recomputed`).
CHECK: `is_no_sample = (value_rs_30d IS NULL)`. Index `(item_no, sector)` for category queries.

### `fct_mpce_fractile` (962 rows)
`fractile_class`, `fractile_order` (1–13), `pop_share_pct` (5, 10 or 100), `avg_mpce_rs`.

### `fct_mpce_trend` (38 rows)
`mpce_2022_23_rs`, `mpce_2023_24_rs`, and `growth_pct`, a **generated column** computed by PostgreSQL from the two values.

---

## Governance and model tables

| Table | Rows | Purpose |
|---|---|---|
| `dq_audit_log` | 16 per run | Every profiling check and cleaning action: `run_id`, `check_area` (Completeness, Uniqueness, Consistency, Validity, Accuracy, Reliability), `before_value`, `after_value`, `status` (PASS, FIXED, FLAGGED, WAIVED, FAIL), `action` |
| `state_market_segments` | 36 | One row per State/UT: KPIs, rural/urban/state headroom, `quartile_tier`, `kmeans_cluster` (k=4, for comparison), `segment_name`, `gtm_strategy`, `low_reliability_note`, `model_version` |
| `segmentation_diagnostics` | 6 | Silhouette, inertia and smallest group for K-means k=2–6 and the quartile rule; `is_chosen`, `note` |
| `headroom_weight_sensitivity` | 3 | Spearman rho and Tier-1 overlap under alternative weights (weights must sum to 1, CHECK) |

---

## Views (`sql/02_analytics_queries.sql`)

| View | Business question |
|---|---|
| `v_state_sector_kpis` | Base: one row per State/UT × sector with every KPI input |
| `v_q1_rural_urban_gap` | Q1. Where is the urban premium largest? (`RANK`, `PERCENT_RANK`) |
| `v_q2_rural_spending_power` | Q2. Which rural markets spend most, and is the difference from India statistically real? (CI vs national) |
| `v_q3_engel_ratio` | Q3. Who spends the least share on food? |
| `v_q4_category_rural_urban_mix` | Q4. Which categories are most under-indexed in rural India? |
| `v_q4_state_category_groups` | 13 display groups per State/UT × sector (dashboard) |
| `v_q5_fmcg_wallet` | Q5. How big is the FMCG wallet, and how far has rural caught up? (`DENSE_RANK`) |
| `v_q6_affluence_tiers` | Q6. How much do Value, Mass and Premium households spend? |
| `v_dq_latest_run`, `v_reliability_summary` | Governance |
| `v_state_market_segments` | Segments joined to names |

---

## Dashboard JSON (`dashboard/public/data/`)

| File | Contents |
|---|---|
| `overview.json` | 4 KPI cards (value, subtitle, delta) and two takeaways |
| `states.json` | 36 States/UTs + All-India: rural/urban MPCE, CI, RSE, reliability, food/FMCG/discretionary shares, headroom, 2022-23 MPCE, affluence tiers, tier and GTM |
| `categories.json` | 29 All-India items rural vs urban; 13 groups per State/UT × sector |
| `segments.json` | Tier definitions, members, GTM, model diagnostics, weight sensitivity |
| `governance.json` | Source and checksum, inspection results, audit log, constraint counts, completeness, reliability |
| `meta.json` | Generation time, file sizes, row counts |

Naming: `snake_case`; money columns end in `_rs`, percentages in `_pct`; JSON keys are camelCase for the React app.
