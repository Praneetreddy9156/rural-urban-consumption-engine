-- =====================================================================
-- 02_analytics_queries.sql  -  views answering six FMCG / market-research
-- questions from the clean analytics tables.
-- ---------------------------------------------------------------------
-- Conventions
--   * Shares are computed from rupee values (item / total x 100), so every
--     share adds up exactly. Published % shares stay in fct_item_spend.
--   * "-" in the report (no sample) is NULL; COALESCE(value, 0) only inside sums.
--   * NULLIF(denominator, 0) on every division: no divide-by-zero errors.
--   * All-India rows are kept as a benchmark but never ranked.
--   * Rural and urban markets are ranked separately: HCES does not publish
--     the rural/urban population split needed to merge them per state.
-- =====================================================================

-- ---------------------------------------------------------------------
-- Base view: one row per State/UT x sector with every KPI input.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.v_state_sector_kpis AS
WITH spend AS (
    SELECT f.state_code,
           f.sector,
           SUM(f.value_rs_30d) FILTER (WHERE f.item_no = 15)                       AS food_rs,
           SUM(f.value_rs_30d) FILTER (WHERE f.item_no = 31)                       AS non_food_rs,
           SUM(f.value_rs_30d) FILTER (WHERE f.item_no = 32)                       AS total_rs,
           SUM(COALESCE(f.value_rs_30d, 0)) FILTER (WHERE c.is_fmcg_basket)        AS fmcg_basket_rs,
           SUM(COALESCE(f.value_rs_30d, 0)) FILTER (WHERE c.is_discretionary)      AS discretionary_rs
    FROM analytics.fct_item_spend f
    JOIN analytics.dim_item_category c USING (item_no)
    GROUP BY f.state_code, f.sector
),
india AS (
    SELECT sector, avg_mpce_rs AS india_mpce_rs
    FROM analytics.fct_mpce
    WHERE state_code = 'IN'
)
SELECT s.state_code,
       s.state_name,
       s.area_type,
       s.region,
       s.is_major_state,
       m.sector,
       m.avg_mpce_rs,
       m.avg_mpce_with_imputation_rs,
       m.rse_pct,
       m.reliability,
       m.ci95_lower_rs,
       m.ci95_upper_rs,
       m.sample_households,
       m.is_mpce_outlier,
       sp.food_rs,
       sp.non_food_rs,
       sp.total_rs,
       ROUND(100 * sp.food_rs        / NULLIF(sp.total_rs, 0), 2)  AS food_share_pct,     -- Engel ratio
       ROUND(100 * sp.non_food_rs    / NULLIF(sp.total_rs, 0), 2)  AS non_food_share_pct,
       ROUND(sp.fmcg_basket_rs, 2)                                 AS fmcg_basket_rs,
       ROUND(100 * sp.fmcg_basket_rs / NULLIF(sp.total_rs, 0), 2)  AS fmcg_share_pct,
       ROUND(sp.discretionary_rs, 2)                               AS discretionary_rs,
       ROUND(100 * sp.discretionary_rs / NULLIF(sp.total_rs, 0), 2) AS discretionary_share_pct,
       ROUND(100 * m.avg_mpce_rs / NULLIF(i.india_mpce_rs, 0), 1)  AS mpce_index_vs_india
FROM analytics.fct_mpce m
JOIN analytics.dim_state s USING (state_code)
JOIN spend sp USING (state_code, sector)
JOIN india i  USING (sector);

COMMENT ON VIEW analytics.v_state_sector_kpis IS
    'One row per State/UT x sector: MPCE, precision, Engel ratio, FMCG and discretionary shares.';

-- ---------------------------------------------------------------------
-- Q1. Where is the urban premium over rural spending largest?
--     gap_index = Urban MPCE / Rural MPCE (MoSPI reports (U-R)/R as %).
--     High gap -> premium SKUs launch urban-first; low gap -> one national range.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.v_q1_rural_urban_gap AS
WITH paired AS (
    SELECT state_code, state_name, region, is_major_state,
           MAX(avg_mpce_rs) FILTER (WHERE sector = 'Rural')      AS rural_mpce_rs,
           MAX(avg_mpce_rs) FILTER (WHERE sector = 'Urban')      AS urban_mpce_rs,
           BOOL_OR(reliability = 'Low')                          AS has_low_reliability
    FROM analytics.v_state_sector_kpis
    GROUP BY state_code, state_name, region, is_major_state
),
gaps AS (
    SELECT *,
           ROUND(urban_mpce_rs / NULLIF(rural_mpce_rs, 0), 3)               AS gap_index,
           ROUND(100 * (urban_mpce_rs - rural_mpce_rs) / NULLIF(rural_mpce_rs, 0), 1) AS urban_premium_pct,
           urban_mpce_rs - rural_mpce_rs                                    AS gap_rs
    FROM paired
)
SELECT g.*,
       CASE WHEN state_code <> 'IN' THEN
            RANK() OVER (PARTITION BY (state_code = 'IN') ORDER BY gap_index DESC) END            AS gap_rank,
       CASE WHEN state_code <> 'IN' THEN
            ROUND(PERCENT_RANK() OVER (PARTITION BY (state_code = 'IN') ORDER BY gap_index)::NUMERIC, 3) END
                                                                                                   AS gap_percentile,
       CASE WHEN gap_index >= 1.75 THEN 'Urban-led: launch premium SKUs urban-first'
            WHEN gap_index <= 1.30 THEN 'Converged: one national range works'
            ELSE 'Bridging: rural is catching up' END                                              AS reading
FROM gaps g;

-- ---------------------------------------------------------------------
-- Q2. Which rural markets have the most spending power, and is the
--     difference from the national average statistically real?
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.v_q2_rural_spending_power AS
WITH rural AS (
    SELECT k.*,
           (SELECT avg_mpce_rs FROM analytics.fct_mpce WHERE state_code = 'IN' AND sector = 'Rural')
               AS india_rural_mpce_rs
    FROM analytics.v_state_sector_kpis k
    WHERE k.sector = 'Rural' AND k.state_code <> 'IN'
)
SELECT state_code, state_name, region, is_major_state,
       avg_mpce_rs                                                   AS rural_mpce_rs,
       ci95_lower_rs, ci95_upper_rs, rse_pct, reliability,
       mpce_index_vs_india,
       RANK()       OVER (ORDER BY avg_mpce_rs DESC)                 AS rural_mpce_rank,
       DENSE_RANK() OVER (PARTITION BY region ORDER BY avg_mpce_rs DESC) AS rank_in_region,
       ROUND(PERCENT_RANK() OVER (ORDER BY avg_mpce_rs)::NUMERIC, 3) AS rural_mpce_percentile,
       CASE WHEN ci95_lower_rs > india_rural_mpce_rs THEN 'Above India (95% confident)'
            WHEN ci95_upper_rs < india_rural_mpce_rs THEN 'Below India (95% confident)'
            ELSE 'Not distinguishable from India' END                AS vs_india
FROM rural;

-- ---------------------------------------------------------------------
-- Q3. Engel ratio: how much of the wallet goes to food? A lower food share
--     leaves more room for non-food and discretionary categories.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.v_q3_engel_ratio AS
WITH ranked AS (
    SELECT state_code, state_name, region, sector, avg_mpce_rs,
           food_share_pct, non_food_share_pct, reliability,
           CASE WHEN state_code <> 'IN' THEN
                RANK() OVER (PARTITION BY sector, (state_code = 'IN') ORDER BY food_share_pct ASC) END
                                                                       AS lowest_food_share_rank,
           CASE WHEN state_code <> 'IN' THEN
                ROUND(PERCENT_RANK() OVER (PARTITION BY sector, (state_code = 'IN')
                                           ORDER BY non_food_share_pct)::NUMERIC, 3) END
                                                                       AS non_food_percentile
    FROM analytics.v_state_sector_kpis
)
SELECT r.*,
       r.food_share_pct - MAX(r.food_share_pct) FILTER (WHERE r.state_code = 'IN')
                          OVER (PARTITION BY r.sector)                 AS food_share_vs_india_pts
FROM ranked r;

-- ---------------------------------------------------------------------
-- Q4. Which categories are most under-indexed in rural India?
--     All-India rupees per person per month, rural vs urban, by item.
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.v_q4_category_rural_urban_mix AS
WITH totals AS (
    SELECT sector, value_rs_30d AS total_rs
    FROM analytics.fct_item_spend
    WHERE state_code = 'IN' AND item_no = 32
),
items AS (
    SELECT c.item_no, c.item_category, c.item_group, c.display_group,
           c.is_fmcg_basket, c.is_discretionary,
           MAX(f.value_rs_30d) FILTER (WHERE f.sector = 'Rural') AS rural_rs,
           MAX(f.value_rs_30d) FILTER (WHERE f.sector = 'Urban') AS urban_rs
    FROM analytics.fct_item_spend f
    JOIN analytics.dim_item_category c USING (item_no)
    WHERE f.state_code = 'IN' AND c.item_level = 'Item'
    GROUP BY c.item_no, c.item_category, c.item_group, c.display_group,
             c.is_fmcg_basket, c.is_discretionary
)
SELECT i.*,
       ROUND(100 * i.rural_rs / NULLIF(tr.total_rs, 0), 2)              AS rural_share_pct,
       ROUND(100 * i.urban_rs / NULLIF(tu.total_rs, 0), 2)              AS urban_share_pct,
       ROUND(i.urban_rs / NULLIF(i.rural_rs, 0), 2)                     AS urban_to_rural_ratio,
       ROUND(100 * i.rural_rs / NULLIF(tr.total_rs, 0)
           - 100 * i.urban_rs / NULLIF(tu.total_rs, 0), 2)              AS share_gap_pts,  -- + = bigger slice of rural wallet
       RANK()       OVER (ORDER BY i.urban_rs / NULLIF(i.rural_rs, 0) DESC) AS under_index_rank,
       DENSE_RANK() OVER (ORDER BY i.rural_rs DESC)                     AS rural_spend_rank
FROM items i
CROSS JOIN (SELECT total_rs FROM totals WHERE sector = 'Rural') tr
CROSS JOIN (SELECT total_rs FROM totals WHERE sector = 'Urban') tu;

-- State x sector x display group (13 groups) for the dashboard's state selector.
CREATE OR REPLACE VIEW analytics.v_q4_state_category_groups AS
SELECT f.state_code, f.sector, c.display_group, c.item_group,
       ROUND(SUM(COALESCE(f.value_rs_30d, 0)), 2)                       AS value_rs,
       ROUND(100 * SUM(COALESCE(f.value_rs_30d, 0)) / NULLIF(MAX(t.value_rs_30d), 0), 2) AS share_pct
FROM analytics.fct_item_spend f
JOIN analytics.dim_item_category c USING (item_no)
JOIN analytics.fct_item_spend t
  ON t.state_code = f.state_code AND t.sector = f.sector AND t.item_no = 32
WHERE c.item_level = 'Item'
GROUP BY f.state_code, f.sector, c.display_group, c.item_group;

-- ---------------------------------------------------------------------
-- Q5. How big is the FMCG wallet (packaged food, personal care, home care)
--     per person, and how far has rural caught up with urban in each state?
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.v_q5_fmcg_wallet AS
WITH w AS (
    SELECT state_code, state_name, region, is_major_state, reliability, sector,
           fmcg_basket_rs, fmcg_share_pct,
           MAX(fmcg_basket_rs) FILTER (WHERE sector = 'Rural') OVER (PARTITION BY state_code) AS rural_fmcg_rs,
           MAX(fmcg_basket_rs) FILTER (WHERE sector = 'Urban') OVER (PARTITION BY state_code) AS urban_fmcg_rs
    FROM analytics.v_state_sector_kpis
)
SELECT state_code, state_name, region, is_major_state, reliability, sector,
       fmcg_basket_rs, fmcg_share_pct,
       ROUND(100 * rural_fmcg_rs / NULLIF(urban_fmcg_rs, 0), 1)                   AS rural_catch_up_pct,
       CASE WHEN state_code <> 'IN' THEN
            DENSE_RANK() OVER (PARTITION BY sector, (state_code = 'IN') ORDER BY fmcg_basket_rs DESC) END
                                                                                   AS fmcg_wallet_rank,
       CASE WHEN state_code <> 'IN' THEN
            ROUND(PERCENT_RANK() OVER (PARTITION BY sector, (state_code = 'IN')
                                       ORDER BY fmcg_basket_rs)::NUMERIC, 3) END   AS fmcg_wallet_percentile
FROM w;

-- ---------------------------------------------------------------------
-- Q6. Affluence pyramid: how much does each tier of households spend?
--     Value = poorest 40%, Mass = middle 40%, Premium = richest 20% of persons.
--     Tier MPCE = population-weighted mean of the fractile-class averages
--     (each class holds a fixed 5% or 10% of persons, so this is exact).
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.v_q6_affluence_tiers AS
WITH classes AS (
    SELECT state_code, sector, fractile_class, pop_share_pct, avg_mpce_rs,
           CASE WHEN fractile_order <= 5 THEN 'Value'
                WHEN fractile_order <= 9 THEN 'Mass'
                ELSE 'Premium' END AS tier
    FROM analytics.fct_mpce_fractile
    WHERE fractile_class <> 'all'
),
tiers AS (
    SELECT state_code, sector,
           ROUND(SUM(pop_share_pct * avg_mpce_rs) FILTER (WHERE tier = 'Value')
                 / NULLIF(SUM(pop_share_pct) FILTER (WHERE tier = 'Value'), 0), 0)   AS value_tier_mpce_rs,
           ROUND(SUM(pop_share_pct * avg_mpce_rs) FILTER (WHERE tier = 'Mass')
                 / NULLIF(SUM(pop_share_pct) FILTER (WHERE tier = 'Mass'), 0), 0)    AS mass_tier_mpce_rs,
           ROUND(SUM(pop_share_pct * avg_mpce_rs) FILTER (WHERE tier = 'Premium')
                 / NULLIF(SUM(pop_share_pct) FILTER (WHERE tier = 'Premium'), 0), 0) AS premium_tier_mpce_rs,
           ROUND(SUM(pop_share_pct * avg_mpce_rs) / NULLIF(SUM(pop_share_pct), 0), 0) AS weighted_mpce_rs,
           MAX(avg_mpce_rs) FILTER (WHERE fractile_class = '95-100')                  AS top5_mpce_rs,
           MAX(avg_mpce_rs) FILTER (WHERE fractile_class = '0-5')                     AS bottom5_mpce_rs
    FROM classes
    GROUP BY state_code, sector
)
SELECT s.state_name, s.region, t.*,
       m.avg_mpce_rs                                                        AS published_mpce_rs,
       ROUND(t.premium_tier_mpce_rs / NULLIF(t.value_tier_mpce_rs, 0), 2)   AS premium_to_value_ratio,
       ROUND(t.top5_mpce_rs / NULLIF(t.bottom5_mpce_rs, 0), 2)              AS top5_to_bottom5_ratio,
       CASE WHEN t.state_code <> 'IN' THEN
            RANK() OVER (PARTITION BY t.sector, (t.state_code = 'IN') ORDER BY t.premium_tier_mpce_rs DESC) END
                                                                            AS premium_pool_rank
FROM tiers t
JOIN analytics.dim_state s USING (state_code)
JOIN analytics.fct_mpce m USING (state_code, sector);

-- ---------------------------------------------------------------------
-- Governance views
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW analytics.v_dq_latest_run AS
SELECT *
FROM analytics.dq_audit_log
WHERE run_id = (SELECT MAX(run_id) FROM analytics.dq_audit_log);

CREATE OR REPLACE VIEW analytics.v_reliability_summary AS
SELECT sector, reliability, COUNT(*) AS estimates,
       STRING_AGG(state_code, ', ' ORDER BY state_code) AS state_codes
FROM analytics.fct_mpce
WHERE state_code <> 'IN'
GROUP BY sector, reliability;

-- Segments joined to names (filled by scripts/02_kpi_and_segmentation.py).
CREATE OR REPLACE VIEW analytics.v_state_market_segments AS
SELECT s.state_name, s.region, s.area_type, s.is_major_state, g.*
FROM analytics.state_market_segments g
JOIN analytics.dim_state s USING (state_code);
