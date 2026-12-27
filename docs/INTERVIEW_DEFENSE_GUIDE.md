# Interview defence guide

How to explain and defend every choice in this project. Part 1 is the ten hardest questions an Axis My India hiring manager is likely to ask. Part 2 is a decision log, phase by phase: what was chosen, why, and what was rejected.

---

## Part 1: Top 10 tough questions

**1. "You scraped numbers from a PDF. Why should I trust them?"**
I don't ask you to trust the scraper; I check its output against MoSPI's own arithmetic. 61 automated checks run on every extraction:
- items against subtotals, and subtotals against totals;
- Statement 3 totals against Statement 1;
- fractile "all" values against Statement 1, exactly, on all 74 rows;
- shares against rupees;
- each confidence interval centred on its MPCE;
- my gap formula against MoSPI's printed urban–rural differences.

Tolerances are set by rounding maths: half a paisa per printed number. The checks caught a ₹0.10 typo in MoSPI's All-India rural food subtotal, which shows they are strict enough to matter. Every row also carries its PDF page number, and the PDF's SHA-256 is recorded.

**2. "Why not use the unit-level microdata?"**
The published tables are MoSPI's official estimates, already weighted with survey multipliers. Recomputing them from 2.6 lakh households risks numbers that differ from what a client will quote. The microdata also needs registration and agreement to MoSPI's terms, and its files run to 12.7 million rows. For state-level go-to-market decisions, the official tables are the right grain. Microdata is the next step for household-level targeting.

**3. "How did you build the headroom score, and why those weights?"**
The score is, per sector, the average of three percentile ranks: non-food share, discretionary share (durables, conveyance, consumer services, entertainment) and MPCE.
- **Why percentile ranks, not min–max:** Sikkim and Chandigarh are real outliers and would squash everyone else on a min–max scale.
- **Why equal weights:** there is no sales outcome to learn weights from, so equal is the transparent default.
- **It holds up:** I tested three alternative weightings and the ranking barely moves (Spearman ρ ≥ 0.97; 7–9 of the 9 Tier-1 States/UTs unchanged).

**4. "Why quartile tiers instead of K-means?"**
I set the rule before looking at results: use K-means only if it shows clear structure (silhouette ≥ 0.50, Kaufman & Rousseeuw) with no cluster under 3 States/UTs.
- **What K-means found:** at best 0.32 (k = 2), which is weak structure. Its k = 4 clusters agree only loosely with the tiers (adjusted Rand index 0.30).
- **What the quartile rule gives:** four equal tiers of nine, explained in one sentence, comparable across survey rounds.
- **How I keep it honest:** K-means is still stored (`kmeans_cluster`, `segmentation_diagnostics`) so the choice is auditable.

**5. "Why does Sikkim, the richest State/UT, land in Tier 3?"**
Headroom is about how much of the wallet is free, not how big it is. Sikkim's rural MPCE is the highest (₹9,377), but food still takes 50.2% of it. Hill-state prices inflate rupee spend without freeing the budget. That's a finding, not a bug: a premium launch should look at the share left after essentials.

**6. "Why NUMERIC and not FLOAT for money?"**
FLOAT is binary floating point: 0.1 + 0.2 ≠ 0.3, and sums drift. My reconciliation compares sums to the paisa, so it needs exact decimals. NUMERIC(10,2) stores money exactly and holds up to ₹9.9 crore per person, far above any MPCE. Shares are NUMERIC(5,2) because they are bounded at 100.00.

**7. "What does the database itself enforce?"**
76 CHECK constraints, 137 NOT NULL, 18 primary keys, 7 foreign keys and 3 unique keys. Some examples:
- sector must be Rural/Urban; shares 0–100; MPCE inside its confidence interval;
- `is_no_sample` must match a NULL value; villages surveyed ≤ villages allotted;
- component weights must sum to 1.

`growth_pct` is a generated column, so it can never drift from its inputs. Python validates too, but the database is the last line of defence: a bad row is rejected on load.

**8. "How do you handle missing values and outliers?"**
- **Missing:** a "-" in the report means no sample. I store NULL and set `is_no_sample`; it counts as 0 only inside sums. Imputing would invent data. All 23 such cells are item 2, cereal substitutes, which is negligible.
- **Outliers:** flagged, never deleted. I use a robust z-score (median and MAD, because the mean and SD are themselves pulled by outliers). Sikkim and Chandigarh urban are flagged; they are real places, not errors.

**9. "Some of your estimates are statistically weak. How do you deal with that?"**
MoSPI publishes relative standard errors; I carry them through to the dashboard. Five estimates have RSE above 10%, led by Telangana urban (16.9%, so its 95% interval spans ₹6,010–₹11,946). They carry a "Low precision" badge, and my brief recommends primary research before acting on them. For rural spending power, I only call a state above or below India when its 95% interval excludes the national figure.

**10. "Why a static JSON dashboard instead of connecting to the database?"**
- **Practical:** the data changes only when MoSPI publishes a new survey, so a live connection adds cost, cold starts and credentials for no benefit. The export script validates every file (counts, totals, no NaN) before writing, and Vercel serves it from a CDN.
- **Secure:** the public site holds no database credentials and makes no database calls.

---

## Part 2: Decision log

### Phase 1: Environment and data acquisition

| Decision | Why | Rejected alternative |
|---|---|---|
| Python 3.11 venv, pinned versions | Tested combination; the PC's default `py` is 3.15, newer than some library wheels; pins make results reproducible | Global install; loose `>=` versions |
| Dedicated role `ami_analyst`, DB owned by it, `REVOKE ALL FROM PUBLIC` | Least privilege: a leaked `.env` exposes one database, not the server | Connecting as `postgres` |
| `\password` to set the role password | Hashed client-side; never in shell history or logs | `CREATE ROLE ... PASSWORD 'x'` |
| `TEMPLATE template0`, `ENCODING 'UTF8'` | Clean, empty database with a guaranteed encoding (₹, Indian-language text) | `template1` (may carry objects someone added) |
| `URL.create()` + `pool_pre_ping` + `connect_timeout` | Escapes special characters; survives laptop sleep; fails in 5 s instead of hanging | f-string URLs |
| MoSPI Final Report, not the factsheet | Only the report has state × sector × 32 items, fractiles, RSEs and sample sizes | Factsheet (headline numbers only) |
| PyMuPDF; tables found by printed title | One pip wheel, gives word positions; title search survives reprints with shifted pages | tabula (needs Java), camelot (Ghostscript), hard-coded page numbers |
| State names read by word position | The table detector dropped "All-India" on one page; positions above each numbered column are reliable | Trusting detected header cells |
| Long (tidy) CSVs with `source_page` | Loads straight into keyed tables; every value traces to its page | Wide tables with 37 state columns |
| Names kept as printed in raw | Fixing spellings is a documented cleaning rule, not a silent edit during extraction | Renaming during extraction |

### Phase 2: Schema, profiling, cleaning, governance

| Decision | Why | Rejected alternative |
|---|---|---|
| Two schemas: `raw` and `analytics` | Separates "what MoSPI printed" from "what we use"; always comparable | One schema with cleaned data only |
| `DROP SCHEMA ... CASCADE` then rebuild | Fully repeatable pipeline; no leftover state | Incremental `ALTER` scripts (no history needed here) |
| ISO 3166-2:IN codes as keys | Short, stable, standard; joins don't depend on spelling | Joining on names |
| Alias table for spellings | The report spells Andaman 3 ways, All-India 2 ways; an unmapped name stops the pipeline | Fuzzy matching (silent mistakes) |
| Item values authoritative over subtotals | Items reconcile with the grand total and Statement 1; the printed food subtotal doesn't | Trusting the printed subtotal |
| Shares recomputed from rupees for KPIs | Every share then adds up exactly; published shares kept | Mixing published shares with recomputed totals |
| Index `(item_no, sector)` on item spend | Category questions filter by item first; the PK leads with state | Relying on the PK index alone |
| Audit log with before/after/status/action | Data quality becomes a table you can show, not a terminal printout | Print statements |
| Source-issue register (WAIVED status) | Documents real source problems without loosening the rule for every other row | A looser tolerance for everyone |
| RANK vs DENSE_RANK | RANK shows ties honestly (Kerala and Delhi share rank 1 on food share); DENSE_RANK suits within-region ranks with no gaps | ROW_NUMBER (breaks ties arbitrarily) |
| PERCENT_RANK | Position on a 0–1 scale that is comparable across sectors of different size | Raw rank |
| NULLIF on every division | A zero denominator returns NULL instead of crashing the view | CASE blocks everywhere |

### Phase 3: KPIs and segmentation

| Decision | Why | Rejected alternative |
|---|---|---|
| Rural and urban ranked separately | HCES gives no rural/urban population split per state; averaging rural and urban MPCE would be wrong | A "combined state MPCE" |
| Median for quadrant splits; MAD for outliers | Robust to Sikkim/Chandigarh; the mean is pulled by them | Mean and SD |
| Population-weighted fractile tiers | Each class holds a fixed 5% or 10% of persons, so the weighted mean is exact; it rebuilds the published MPCE within ₹9 (0.12%) | Simple average of classes |
| `StandardScaler` before K-means | K-means uses distance; unscaled log-MPCE and percentage features would dominate unevenly | Raw features |
| log(MPCE) as a feature | MPCE is right-skewed; log makes ₹3,000 → ₹4,000 comparable to ₹6,000 → ₹8,000 | Raw rupees |
| k = 2–6, `n_init = 50`, `random_state = 42` | Small n (36) makes k > 6 meaningless; 50 restarts avoid a bad local optimum; a fixed seed reproduces results | Single run, unseeded |
| Silhouette bar 0.50 fixed in advance | Literature threshold for "reasonable structure"; deciding before seeing results avoids cherry-picking | Picking whichever k looked nicest |
| Weight-sensitivity test stored in a table | Shows the ranking is not an artefact of equal weights | Asserting robustness without evidence |

### Phase 4: Dashboard

| Decision | Why | Rejected alternative |
|---|---|---|
| React + Vite + Tailwind + Recharts, custom SVG for the dumbbell | Specified stack; the dumbbell shows two values and their gap in one row | A grouped bar per state (twice the ink) |
| Colours checked with a colour-blind validator | Teal (rural) and indigo (urban) pass all-pairs CVD checks; the tier ramp is one hue, light → dark (ordinal) | Rainbow or default palettes |
| Colour follows the entity | Teal is always rural, indigo always urban, amber shade always tier | Reusing colours for different meanings |
| Table view on every chart | Accessibility and exact numbers | Tooltip-only values |
| Takeaways generated from data | The text can't drift from the numbers after a refresh | Hand-written captions |
| Precision badges beside numbers | Weak estimates are visible where decisions are made | A footnote nobody reads |
| Style checked against the ui-ux-pro-max design add-on | It recommends "Minimalism & Swiss" for analytics dashboards (light neutral surfaces, 1px borders, amber accents), which the design already followed, so no restyle | Restyling just to use a template |
| IBM Plex Sans, self-hosted | The add-on's "Financial Trust" pairing: professional, clear figures, includes the ₹ sign; bundled with the site, so no call to Google Fonts | Its "Dashboard Data" pairing (Fira Code headings): a coding font reads as technical, not executive |
| Interaction polish from the add-on's checklist | Pointer cursor on everything clickable, 200 ms hover transitions, controls at least 32–36 px tall, no text below 12 px | Instant hover changes; 11 px captions |
| Header shows "Data quality & sources" without counts | The checks live in the drawer and the governance card, with full context | A pass-count badge that reads like a sales claim |

### Phase 5: Deployment

| Decision | Why | Rejected alternative |
|---|---|---|
| Static JSON on Vercel, SPA rewrite | No credentials in the browser, no cold starts, each tab has its own URL | Live API to PostgreSQL |
| PDF not committed, checksum committed | Keeps the repo small; anyone can re-download and verify | Committing an 11.7 MB binary |

---

## Numbers to know by heart

| Figure | Value |
|---|---|
| Rural / urban MPCE 2023-24 | ₹4,122 / ₹6,996 (+9.3% / +8.3% on 2022-23) |
| Urban ÷ rural | 1.70× (1.71× in 2022-23) |
| Food share rural / urban | 47.0% / 39.7% |
| FMCG basket rural / urban | ₹869 / ₹1,423 (rural = 61% of urban) |
| Widest category gaps | Rent 19.9×, education 3.1×; FMCG: beverages & processed food 1.9× |
| Top / bottom headroom | Kerala 88.6, Delhi 85.2, Chandigarh 84.2 / Bihar 9.0, West Bengal 11.4, Assam 15.7 |
| Checks | 61 extraction checks (58 pass, 3 waived), 16 audit entries, 76 CHECK constraints |
| Weakest estimate | Telangana urban, RSE 16.9% |
| Segmentation | K-means best silhouette 0.32 (< 0.50) → quartile tiers; Spearman ρ ≥ 0.97 under other weights |

**Borderline cases to mention before you're asked:** Madhya Pradesh (52.4, Tier 2) sits just above Arunachal Pradesh and Sikkim (49.0, Tier 3), and Jammu & Kashmir (33.4, Tier 3) just above Odisha (32.0, Tier 4). Tier edges are cut-offs, not cliffs, so the dashboard shows each score next to its tier.
