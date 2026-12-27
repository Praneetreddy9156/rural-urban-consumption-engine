# Data governance policy

**Scope:** every dataset, table, view and export in the Rural–Urban Consumption & Affluence Engine.
**Version:** 1.0 (December 2026), covering MoSPI HCES 2023-24 (NSS Report No. 592).

## 1. Principles

1. **One source of truth.** All figures come from MoSPI's published report. Nothing is typed in by hand, estimated or blended from other sources.
2. **Raw stays raw.** The `raw` schema holds values exactly as printed, including MoSPI's own spellings. All cleaning happens in one place (`scripts/01_profile_and_clean.py`) and is logged.
3. **Every change is visible.** Each check and fix is written to `analytics.dq_audit_log` with before and after values.
4. **Unknown is not zero.** A "-" in the report (no sample) is stored as NULL. It is never imputed.
5. **Precision travels with the number.** Each MPCE estimate carries its RSE, 95% confidence interval and sample size, and weak estimates are flagged wherever they appear.
6. **Reproducible from scratch.** `scripts/run_pipeline.py` rebuilds everything, from the PDF to the dashboard JSON, in about one minute.

## 2. Naming standards

| Object | Standard | Example |
|---|---|---|
| Schemas | `raw` (as received), `analytics` (clean) | `analytics.fct_mpce` |
| Tables | `dim_` dimensions, `fct_` facts, `dq_` data quality, `v_` views, `v_qN_` business questions | `v_q5_fmcg_wallet` |
| Columns | `snake_case`; unit suffix `_rs` (rupees), `_pct` (0–100), `_30d` (per 30 days) | `value_rs_30d` |
| Printed names | Suffix `_printed` | `state_ut_printed` |
| Codes | `state_code` = two-letter ISO 3166-2:IN letters; `IN` = All-India | `TS` |
| Files | `<source>_<survey>_<years>_<content>` | `mospi_hces_2023_24_final_report_nss592.pdf` |

## 3. Validation layers

A number reaches the dashboard only after passing five gates. Any failure stops the pipeline.

| # | Gate | Where | What it checks |
|---|---|---|---|
| 1 | Extraction asserts | `00_extract_hces_tables.py` | Each table found by its printed title and the expected page count; 37 areas (or 19) each exactly once; items 1–32; values per row = columns; rural + urban households = printed total |
| 2 | File contract + reconciliation | `00_inspect_raw.py` (61 checks) | UTF-8, no BOM, columns, row counts, unique keys. Reconciliation against the report's own arithmetic: items vs subtotals, subtotals vs totals, Statement 3 vs Statement 1, fractiles vs Statement 1, shares vs rupees, confidence-interval centre and width, Table 3.2 vs Statement 1 |
| 3 | PostgreSQL constraints | `sql/01_schema_ddl.sql` | 76 CHECK, 137 NOT NULL, 18 primary keys, 7 foreign keys, 3 unique. A row that breaks a rule is rejected on load |
| 4 | Profiling & cleaning audit | `01_profile_and_clean.py` | 16 logged checks across completeness, uniqueness, consistency, validity, accuracy and reliability; row counts verified in the database after load |
| 5 | Export validation | `03_export_dashboard_json.py` | 36 States/UTs; MPCE inside its CI; shares add to 100; category groups add back to MPCE; tiers are 4 × 9; no NaN/Infinity; JSON re-read after writing |

**Tolerances come from rounding arithmetic, not guesswork.** A value printed to 2 decimals can be off by at most ₹0.005. So a sum of *n* printed items compared with a printed total can drift by at most (*n* + 1) × ₹0.005. A gap beyond that is a real discrepancy.

## 4. Issue handling

| Situation | Rule | Example in this release |
|---|---|---|
| A subtotal disagrees with its items beyond rounding | Item values are authoritative; the subtotal is recomputed and `value_source = 'recomputed'` | All-India Rural food total printed ₹1,938.50, items sum to ₹1,938.40 → corrected |
| A known problem in the source | Listed in the **source-issue register** (`SOURCE_ISSUES` in `00_inspect_raw.py`) with evidence; matching checks show WAIVED, not FAIL. Every other row is still held to the strict rule | The same ₹0.10 inconsistency |
| The same area spelled differently | Mapped through `analytics.dim_state_alias`; an unmapped spelling stops the pipeline | "Andaman & N. Island", "A & N Island", "Andaman & Nicobar Islands" → `AN` |
| "No sample reported" | NULL + `is_no_sample = TRUE`; counted as 0 only inside sums | 23 cells, all item 2 (cereal substitutes) |
| Statistical outlier | **Flagged, never deleted.** Robust z-score (median/MAD) > 3.5 within sector. Scores use percentile ranks so outliers cannot stretch the scale | Sikkim urban, Chandigarh urban |
| Low-precision estimate (RSE > 10%) | `reliability = 'Low'`; warning shown next to the number; never the sole basis for a "top market" claim | Telangana urban (RSE 16.87%) and 4 others |
| Published % share vs share recomputed from rupees | KPIs use recomputed shares so totals add exactly; published shares kept for reference | Largest gap 0.012 points |

## 5. Access control and secrets

- The application connects as **`ami_analyst`**, a login role with no superuser, create-database or create-role rights. It owns only `ami_consumption_db`.
- `REVOKE ALL ON DATABASE ami_consumption_db FROM PUBLIC`: no other role can connect.
- The role's password was set with psql `\password` (hashed client-side with SCRAM), so it never appears in shell history or server logs.
- Credentials live only in `.env` (git-ignored). `.env.example` documents the keys with a placeholder.
- The public dashboard reads static JSON. It holds no database credentials and makes no database calls.

## 6. Lineage

`PDF page` → `data/raw/extracted/*.csv` (+ `_manifest.json` with SHA-256 and pages) → `raw.*` (with `source_statement`, `source_page`) → `analytics.*` (+ `dq_audit_log`) → views → `state_market_segments` → `dashboard/public/data/*.json` (+ `meta.json`) → dashboard.

## 7. Refresh cadence

| Trigger | Action | Owner |
|---|---|---|
| MoSPI publishes the next HCES report (not a yearly survey: after 2011-12, results came out for 2022-23 and 2023-24) | Download the new PDF, update `PDF_PATH`/`SOURCE_URL`, run `run_pipeline.py`, review every FAIL and FLAGGED row, bump `MODEL_VERSION`, redeploy | Analyst |
| MoSPI revises the current PDF (checksum changes) | Re-run; the extractor finds tables by title, and reconciliation shows whether any number moved | Analyst |
| A check fails | Pipeline stops. Investigate, then either fix the extraction or add a documented entry to the source-issue register | Analyst, reviewed by data steward |
| Quarterly | Re-run end to end on a clean database to prove reproducibility | Analyst |

## 8. Ownership (RACI)

| Activity | Responsible | Accountable | Consulted | Informed |
|---|---|---|---|---|
| Extraction & reconciliation | Data analyst | Data steward | — | Dashboard users |
| Cleaning rules & source-issue register | Data analyst | Data steward | Domain lead (consumer research) | — |
| Segmentation method & GTM wording | Data analyst | Insights lead | Client-service team | Clients |
| Access & credentials | Data analyst | Database owner | — | — |
| Publishing the dashboard | Data analyst | Insights lead | — | Stakeholders |

In this portfolio project one person holds every role. The table shows how responsibilities would split in a team.

## 9. Retention and change control

- The source PDF is not committed (11.7 MB); its checksum and URL are, so anyone can re-download and verify it.
- Extracted CSVs, processed CSVs, the inspection report and the audit log are committed with each release.
- `dq_audit_log` keeps one `run_id` per pipeline run; the dashboard shows the latest run.
- Changes to rules or thresholds go through version control with a commit message that states the reason.
