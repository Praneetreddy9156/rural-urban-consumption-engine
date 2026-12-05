# Rural vs Urban Household Consumption & Affluence Segmentation Engine

Which Indian States/UTs have household wallets with room for non-essential spending, and how should an FMCG brand enter each one?

This project answers that from **MoSPI's Household Consumption Expenditure Survey 2023-24** (NSS Report No. 592, 2,61,953 households). The pipeline runs PDF → PostgreSQL → KPIs and market tiers → an executive dashboard. Every number traces back to a page of the official report.

> **Live dashboard:** [rural-urban-consumption-engine.vercel.app](https://rural-urban-consumption-engine.vercel.app) · **Executive brief:** [docs/EXECUTIVE_BRIEF.md](docs/EXECUTIVE_BRIEF.md)

![Executive overview](docs/images/dashboard-overview.png)

## Key findings

- **Rural is catching up, slowly.** Rural MPCE is ₹4,122 per person per month (+9.3% on 2022-23), urban ₹6,996 (+8.3%). The urban premium narrowed from 1.71× to 1.70×.
- **The gap is in services and packaged food, not staples.** Urban households spend 19.9× more on rent, but only 1.1× more on edible oil. Beverages & processed food (1.9×) is the widest FMCG gap. The rural FMCG basket is 61% of the urban one.
- **Four market tiers.**
  - **Premium-ready:** Kerala, Delhi, Chandigarh lead.
  - **Essentials-first:** Bihar, West Bengal, Assam, where food still takes half the rural wallet.
- **High spend ≠ headroom.** Sikkim has the highest rural MPCE but sits in Tier 3, because food still takes 50% of its wallet.
- **Data quality is shown, not claimed.**
  - 61 extraction checks: 58 pass, 3 are waived for a ₹0.10 typo found in MoSPI's own table.
  - 76 PostgreSQL CHECK constraints.
  - Five estimates with low statistical precision are flagged in the UI.

## What's inside

| Layer | Files | Highlights |
|---|---|---|
| Extraction | `scripts/00_extract_hces_tables.py` | 7 tables, 6,404 values from a 225-page PDF; tables found by printed title, column headers read by word position |
| Validation | `scripts/00_inspect_raw.py` | File contracts + reconciliation against the report's own totals; tolerances from rounding maths |
| Database | `sql/01_schema_ddl.sql` | `raw` (as printed) and `analytics` (clean) schemas; NUMERIC money, CHECK/FK/PK constraints, a generated column, B-tree indexes |
| Cleaning & governance | `scripts/01_profile_and_clean.py` | Profiling, one ISO code per State/UT, source-issue fix, outlier and precision flags, before/after audit log |
| Analytics SQL | `sql/02_analytics_queries.sql` | 11 views; six FMCG business questions with CTEs, `RANK`, `DENSE_RANK`, `PERCENT_RANK`, `FILTER`, `NULLIF` |
| KPIs & segmentation | `scripts/02_kpi_and_segmentation.py` | Engel ratio, gap index, headroom score; quartile tiers vs K-means (silhouette), weight sensitivity |
| Export | `scripts/03_export_dashboard_json.py` | Validated static JSON (~88 KB) with data-generated takeaways |
| Dashboard | `dashboard/` | React 19 + Vite 8 + Tailwind 4 + Recharts + Lucide, IBM Plex Sans; 3 tabs, table view on every chart, governance drawer. Colours checked for colour-blind safety; layout checked against the ui-ux-pro-max design checklist |

## The six business questions

1. Where is the urban premium over rural spending largest? (`v_q1_rural_urban_gap`)
2. Which rural markets spend most, and is the difference from India statistically real? (`v_q2_rural_spending_power`)
3. Who spends the smallest share on food (Engel ratio)? (`v_q3_engel_ratio`)
4. Which categories are most under-indexed in rural India? (`v_q4_category_rural_urban_mix`)
5. How big is the FMCG wallet, and how far has rural caught up with urban? (`v_q5_fmcg_wallet`)
6. How much do Value, Mass and Premium households spend? (`v_q6_affluence_tiers`)

## Run it yourself

Prerequisites: PostgreSQL 18, Python 3.11, Node 20+.

```powershell
git clone <this repo>; cd 01-rural-urban-consumption-engine
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

1. Create the role and database once, as the postgres admin:
   ```powershell
   & "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h localhost -U postgres -d postgres -f sql/00_create_role_and_db.sql
   ```
2. Copy `.env.example` to `.env` and paste the password you set for `ami_analyst`. Then check the connection:
   ```powershell
   python scripts\db_connection.py
   ```
3. Download the source PDF (11.7 MB) and confirm its SHA-256 matches `data/raw/extracted/_manifest.json`:
   ```powershell
   curl.exe -L -o data\raw\mospi_hces_2023_24_final_report_nss592.pdf "https://mospi.gov.in/sites/default/files/publication_reports/Final_Report_HCES_2023-24L.pdf"
   ```
4. Rebuild everything (about one minute):
   ```powershell
   python scripts\run_pipeline.py
   ```
5. Run the dashboard:
   ```powershell
   cd dashboard; npm install; npm run dev
   ```

## Project structure

```text
01-rural-urban-consumption-engine/
├── .env.example                 # connection settings template (.env is git-ignored)
├── requirements.txt             # pinned Python packages
├── data/
│   ├── raw/                     # MoSPI PDF (not committed) + extracted/ CSVs, manifest, inspection report
│   └── processed/               # clean tables, segments, audit log, pipeline log
├── sql/
│   ├── 00_create_role_and_db.sql
│   ├── 01_schema_ddl.sql
│   └── 02_analytics_queries.sql
├── scripts/
│   ├── db_connection.py         # SQLAlchemy + psycopg2 helper
│   ├── 00_extract_hces_tables.py
│   ├── 00_inspect_raw.py
│   ├── 01_profile_and_clean.py
│   ├── 02_kpi_and_segmentation.py
│   ├── 03_export_dashboard_json.py
│   └── run_pipeline.py
├── docs/
│   ├── DATA_DICTIONARY.md
│   ├── DATA_GOVERNANCE_POLICY.md
│   ├── EXECUTIVE_BRIEF.md
│   ├── INTERVIEW_DEFENSE_GUIDE.md
│   └── images/
└── dashboard/                   # React + Vite app (Vercel root directory)
```

## Deploying to Vercel

Import the GitHub repository in Vercel with:
- **Root Directory:** `dashboard`
- **Framework:** Vite
- **Build Command:** `npm run build`
- **Output Directory:** `dist`

`dashboard/vercel.json` rewrites every path to `index.html`, so `/category-mix` and `/market-tiers` load directly.

## More screenshots

| Discretionary & category mix | Market tiers & governance |
|---|---|
| ![Category mix](docs/images/dashboard-category-mix.png) | ![Market tiers](docs/images/dashboard-market-tiers.png) |

## Limitations

- State averages, not households.
- No rural/urban population split, so markets are ranked within each sector and no ₹-crore market size is claimed.
- Nominal rupees with no price adjustment between states.
- The FMCG basket is a proxy built from MoSPI categories.
- A 2022-23 comparison exists only for the 18 major states.

See the [executive brief](docs/EXECUTIVE_BRIEF.md#data-limitations) for details.

## Source and citation

National Statistics Office, Ministry of Statistics & Programme Implementation, Government of India. *Survey on Household Consumption Expenditure: 2023-24*, NSS Report No. 592. Public government publication; figures are reproduced with attribution.

This is an independent portfolio analysis. It is not affiliated with or endorsed by MoSPI or any company.
