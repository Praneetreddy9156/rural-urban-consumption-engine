-- =====================================================================
-- 01_schema_ddl.sql  -  schemas, tables, constraints and indexes
-- ---------------------------------------------------------------------
-- raw        values exactly as extracted from MoSPI's PDF (names as printed)
-- analytics  standardised dimensions, clean facts, audit log, model output
--
-- Rebuilds from scratch on every run (DROP ... CASCADE), so the pipeline
-- is repeatable. Run by scripts/01_profile_and_clean.py as ami_analyst.
--
-- Type rules used everywhere:
--   money (Rs per person per month)  NUMERIC(10,2)  exact decimal, never FLOAT
--   percentages                      NUMERIC(5,2)   0.00 - 100.00
--   counts                           INTEGER
--   sector                           VARCHAR(5) CHECK IN ('Rural','Urban')
-- =====================================================================

DROP SCHEMA IF EXISTS analytics CASCADE;
DROP SCHEMA IF EXISTS raw CASCADE;

CREATE SCHEMA raw;
CREATE SCHEMA analytics;
COMMENT ON SCHEMA raw IS
    'Untouched copies of MoSPI HCES 2023-24 tables (NSS Report 592). Names and labels as printed.';
COMMENT ON SCHEMA analytics IS
    'Standardised, validated tables and views used for KPIs, segmentation and the dashboard.';

-- =====================================================================
-- RAW LAYER: one table per extracted CSV. Typed, constrained, with lineage
-- (source_statement + source_page point back to the PDF).
-- =====================================================================

CREATE TABLE raw.hces_mpce_state_sector (
    state_ut_printed             TEXT          NOT NULL,
    sector                       VARCHAR(5)    NOT NULL CHECK (sector IN ('Rural', 'Urban')),
    avg_mpce_rs                  NUMERIC(10,2) NOT NULL CHECK (avg_mpce_rs >= 0),
    avg_mpce_with_imputation_rs  NUMERIC(10,2) NOT NULL CHECK (avg_mpce_with_imputation_rs >= 0),
    source_statement             VARCHAR(8)    NOT NULL,
    source_page                  SMALLINT      NOT NULL CHECK (source_page > 0),
    created_at                   TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    PRIMARY KEY (state_ut_printed, sector)
);

CREATE TABLE raw.hces_mpce_fractile (
    state_ut_printed  TEXT          NOT NULL,
    sector            VARCHAR(5)    NOT NULL CHECK (sector IN ('Rural', 'Urban')),
    fractile_class    VARCHAR(6)    NOT NULL CHECK (fractile_class IN
                          ('0-5','5-10','10-20','20-30','30-40','40-50','50-60',
                           '60-70','70-80','80-90','90-95','95-100','all')),
    avg_mpce_rs       NUMERIC(10,2) NOT NULL CHECK (avg_mpce_rs >= 0),
    source_statement  VARCHAR(8)    NOT NULL,
    source_page       SMALLINT      NOT NULL CHECK (source_page > 0),
    created_at        TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    PRIMARY KEY (state_ut_printed, sector, fractile_class)
);

CREATE TABLE raw.hces_item_value (
    state_ut_printed       TEXT          NOT NULL,
    sector                 VARCHAR(5)    NOT NULL CHECK (sector IN ('Rural', 'Urban')),
    item_no                SMALLINT      NOT NULL CHECK (item_no BETWEEN 1 AND 32),
    item_category_printed  TEXT          NOT NULL,
    value_rs_30d           NUMERIC(10,2)          CHECK (value_rs_30d >= 0),   -- NULL = "-" (no sample)
    source_statement       VARCHAR(8)    NOT NULL,
    source_page            SMALLINT      NOT NULL CHECK (source_page > 0),
    created_at             TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    PRIMARY KEY (state_ut_printed, sector, item_no)
);

CREATE TABLE raw.hces_item_share (
    state_ut_printed       TEXT          NOT NULL,
    sector                 VARCHAR(5)    NOT NULL CHECK (sector IN ('Rural', 'Urban')),
    item_no                SMALLINT      NOT NULL CHECK (item_no BETWEEN 1 AND 32),
    item_category_printed  TEXT          NOT NULL,
    share_pct              NUMERIC(5,2)           CHECK (share_pct BETWEEN 0 AND 100),
    source_statement       VARCHAR(8)    NOT NULL,
    source_page            SMALLINT      NOT NULL CHECK (source_page > 0),
    created_at             TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    PRIMARY KEY (state_ut_printed, sector, item_no)
);

CREATE TABLE raw.hces_sample_size (
    state_ut_printed   TEXT        NOT NULL,
    sector             VARCHAR(5)  NOT NULL CHECK (sector IN ('Rural', 'Urban')),
    fsu_allotted       INTEGER     NOT NULL CHECK (fsu_allotted >= 0),
    fsu_surveyed       INTEGER     NOT NULL CHECK (fsu_surveyed >= 0),
    sample_households  INTEGER     NOT NULL CHECK (sample_households > 0),
    source_statement   VARCHAR(8)  NOT NULL,
    source_page        SMALLINT    NOT NULL CHECK (source_page > 0),
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (state_ut_printed, sector),
    CHECK (fsu_surveyed <= fsu_allotted)
);

CREATE TABLE raw.hces_mpce_rse_ci (
    state_ut_printed  TEXT          NOT NULL,
    sector            VARCHAR(5)    NOT NULL CHECK (sector IN ('Rural', 'Urban')),
    rse_pct           NUMERIC(5,2)  NOT NULL CHECK (rse_pct >= 0),
    ci95_lower_rs     NUMERIC(10,2) NOT NULL CHECK (ci95_lower_rs >= 0),
    ci95_upper_rs     NUMERIC(10,2) NOT NULL,
    source_statement  VARCHAR(8)    NOT NULL,
    source_page       SMALLINT      NOT NULL CHECK (source_page > 0),
    created_at        TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    PRIMARY KEY (state_ut_printed, sector),
    CHECK (ci95_lower_rs <= ci95_upper_rs)
);

-- Table 3.2, kept wide exactly as printed (one row per major state).
CREATE TABLE raw.hces_mpce_trend_major_states (
    state_ut_printed               TEXT          PRIMARY KEY,
    rural_2022_23_rs               NUMERIC(10,2) NOT NULL CHECK (rural_2022_23_rs > 0),
    urban_2022_23_rs               NUMERIC(10,2) NOT NULL CHECK (urban_2022_23_rs > 0),
    urban_rural_diff_2022_23_pct   NUMERIC(6,2)  NOT NULL,
    rural_2023_24_rs               NUMERIC(10,2) NOT NULL CHECK (rural_2023_24_rs > 0),
    urban_2023_24_rs               NUMERIC(10,2) NOT NULL CHECK (urban_2023_24_rs > 0),
    urban_rural_diff_2023_24_pct   NUMERIC(6,2)  NOT NULL,
    source_statement               VARCHAR(8)    NOT NULL,
    source_page                    SMALLINT      NOT NULL CHECK (source_page > 0),
    created_at                     TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);

-- =====================================================================
-- ANALYTICS LAYER: conformed dimensions
-- =====================================================================

-- One row per State/UT plus All-India. state_code = ISO 3166-2:IN letters
-- (2023 revision: CG, OD, TS, UK), 'IN' for All-India.
CREATE TABLE analytics.dim_state (
    state_code      CHAR(2)      PRIMARY KEY CHECK (state_code ~ '^[A-Z]{2}$'),
    state_name      VARCHAR(60)  NOT NULL UNIQUE,
    area_type       VARCHAR(9)   NOT NULL CHECK (area_type IN ('State', 'UT', 'All-India')),
    region          VARCHAR(10)  NOT NULL CHECK (region IN
                        ('North', 'Central', 'East', 'North-East', 'West', 'South', 'All-India')),
    is_major_state  BOOLEAN      NOT NULL,   -- MoSPI's 18 "major states" (para 1.13 of the report)
    report_order    SMALLINT     NOT NULL UNIQUE CHECK (report_order BETWEEN 1 AND 37),
    created_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_dim_state_region ON analytics.dim_state (region);

-- Every spelling of a State/UT seen in the source, mapped to one code.
-- The report spells Andaman & Nicobar three ways; this table is the fix.
CREATE TABLE analytics.dim_state_alias (
    alias_name     TEXT        PRIMARY KEY,
    state_code     CHAR(2)     NOT NULL REFERENCES analytics.dim_state (state_code),
    seen_in        TEXT        NOT NULL,         -- which source tables used this spelling
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_dim_state_alias_code ON analytics.dim_state_alias (state_code);

-- The 32 item categories of Statements 3 and 4 with a clean label and the
-- groupings used by the KPIs.
CREATE TABLE analytics.dim_item_category (
    item_no             SMALLINT     PRIMARY KEY CHECK (item_no BETWEEN 1 AND 32),
    item_category       VARCHAR(60)  NOT NULL UNIQUE,
    item_category_printed TEXT       NOT NULL,
    item_level          VARCHAR(8)   NOT NULL CHECK (item_level IN ('Item', 'Subtotal', 'Total')),
    item_group          VARCHAR(8)   NOT NULL CHECK (item_group IN ('Food', 'Non-food', 'All')),
    display_group       VARCHAR(30)  NOT NULL,   -- 13 groups shown in the dashboard
    is_fmcg_basket      BOOLEAN      NOT NULL,   -- packaged food, personal care, home care
    is_discretionary    BOOLEAN      NOT NULL,   -- durables and discretionary services
    footnote            TEXT,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    CHECK (NOT (is_fmcg_basket AND item_level <> 'Item')),
    CHECK (NOT (is_discretionary AND item_level <> 'Item'))
);

-- =====================================================================
-- ANALYTICS LAYER: clean facts
-- =====================================================================

-- One row per State/UT x sector: MPCE plus its precision and sample size.
CREATE TABLE analytics.fct_mpce (
    state_code                   CHAR(2)       NOT NULL REFERENCES analytics.dim_state (state_code),
    sector                       VARCHAR(5)    NOT NULL CHECK (sector IN ('Rural', 'Urban')),
    avg_mpce_rs                  NUMERIC(10,2) NOT NULL CHECK (avg_mpce_rs > 0),
    avg_mpce_with_imputation_rs  NUMERIC(10,2) NOT NULL CHECK (avg_mpce_with_imputation_rs > 0),
    rse_pct                      NUMERIC(5,2)  NOT NULL CHECK (rse_pct >= 0),
    ci95_lower_rs                NUMERIC(10,2) NOT NULL,
    ci95_upper_rs                NUMERIC(10,2) NOT NULL,
    sample_households            INTEGER       NOT NULL CHECK (sample_households > 0),
    reliability                  VARCHAR(8)    NOT NULL CHECK (reliability IN ('High', 'Moderate', 'Low')),
    is_mpce_outlier              BOOLEAN       NOT NULL,   -- robust z-score > 3.5 within sector (flag only)
    created_at                   TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    PRIMARY KEY (state_code, sector),
    CHECK (ci95_lower_rs <= avg_mpce_rs AND avg_mpce_rs <= ci95_upper_rs),
    CHECK (avg_mpce_with_imputation_rs >= avg_mpce_rs - 1)
);
CREATE INDEX ix_fct_mpce_sector ON analytics.fct_mpce (sector);

-- One row per State/UT x sector x item: rupees per person per 30 days and
-- the published % share. value_source says whether a value was recomputed.
CREATE TABLE analytics.fct_item_spend (
    state_code     CHAR(2)       NOT NULL REFERENCES analytics.dim_state (state_code),
    sector         VARCHAR(5)    NOT NULL CHECK (sector IN ('Rural', 'Urban')),
    item_no        SMALLINT      NOT NULL REFERENCES analytics.dim_item_category (item_no),
    value_rs_30d   NUMERIC(10,2)          CHECK (value_rs_30d >= 0),
    share_pct      NUMERIC(5,2)           CHECK (share_pct BETWEEN 0 AND 100),
    is_no_sample   BOOLEAN       NOT NULL,          -- "-" in the report
    value_source   VARCHAR(10)   NOT NULL CHECK (value_source IN ('published', 'recomputed')),
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    PRIMARY KEY (state_code, sector, item_no),
    CHECK (is_no_sample = (value_rs_30d IS NULL))
);
-- Category questions filter by item first, so they need item_no leading.
CREATE INDEX ix_fct_item_spend_item ON analytics.fct_item_spend (item_no, sector);

-- One row per State/UT x sector x fractile class (12 classes + 'all').
CREATE TABLE analytics.fct_mpce_fractile (
    state_code      CHAR(2)       NOT NULL REFERENCES analytics.dim_state (state_code),
    sector          VARCHAR(5)    NOT NULL CHECK (sector IN ('Rural', 'Urban')),
    fractile_class  VARCHAR(6)    NOT NULL,
    fractile_order  SMALLINT      NOT NULL CHECK (fractile_order BETWEEN 1 AND 13),
    pop_share_pct   NUMERIC(5,2)  NOT NULL CHECK (pop_share_pct IN (5, 10, 100)),
    avg_mpce_rs     NUMERIC(10,2) NOT NULL CHECK (avg_mpce_rs > 0),
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    PRIMARY KEY (state_code, sector, fractile_class)
);

-- Year-on-year MPCE for the 18 major states + All-India (Table 3.2).
-- growth_pct is a GENERATED column: PostgreSQL computes it, so it can never
-- drift from the two values it is built from.
CREATE TABLE analytics.fct_mpce_trend (
    state_code         CHAR(2)       NOT NULL REFERENCES analytics.dim_state (state_code),
    sector             VARCHAR(5)    NOT NULL CHECK (sector IN ('Rural', 'Urban')),
    mpce_2022_23_rs    NUMERIC(10,2) NOT NULL CHECK (mpce_2022_23_rs > 0),
    mpce_2023_24_rs    NUMERIC(10,2) NOT NULL CHECK (mpce_2023_24_rs > 0),
    growth_pct         NUMERIC(6,2)  GENERATED ALWAYS AS
                           (ROUND(100 * (mpce_2023_24_rs - mpce_2022_23_rs) / mpce_2022_23_rs, 2)) STORED,
    created_at         TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    PRIMARY KEY (state_code, sector)
);

-- =====================================================================
-- GOVERNANCE: every profiling check and cleaning action, before vs after
-- =====================================================================
CREATE TABLE analytics.dq_audit_log (
    audit_id      BIGINT       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_id        VARCHAR(32)  NOT NULL,
    check_area    VARCHAR(20)  NOT NULL CHECK (check_area IN
                      ('Completeness', 'Uniqueness', 'Consistency', 'Validity', 'Accuracy', 'Reliability')),
    check_name    TEXT         NOT NULL,
    table_name    TEXT         NOT NULL,
    before_value  NUMERIC(12,4),
    after_value   NUMERIC(12,4),
    status        VARCHAR(8)   NOT NULL CHECK (status IN ('PASS', 'FIXED', 'FLAGGED', 'WAIVED', 'FAIL')),
    action        TEXT         NOT NULL,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_dq_audit_log_run ON analytics.dq_audit_log (run_id);

-- =====================================================================
-- MODEL OUTPUT (written by scripts/02_kpi_and_segmentation.py)
-- =====================================================================
CREATE TABLE analytics.state_market_segments (
    state_code              CHAR(2)       PRIMARY KEY REFERENCES analytics.dim_state (state_code),
    rural_mpce_rs           NUMERIC(10,2) NOT NULL CHECK (rural_mpce_rs > 0),
    urban_mpce_rs           NUMERIC(10,2) NOT NULL CHECK (urban_mpce_rs > 0),
    gap_index               NUMERIC(6,3)  NOT NULL CHECK (gap_index > 0),
    rural_food_share_pct    NUMERIC(5,2)  NOT NULL CHECK (rural_food_share_pct BETWEEN 0 AND 100),
    urban_food_share_pct    NUMERIC(5,2)  NOT NULL CHECK (urban_food_share_pct BETWEEN 0 AND 100),
    rural_headroom_score    NUMERIC(5,1)  NOT NULL CHECK (rural_headroom_score BETWEEN 0 AND 100),
    urban_headroom_score    NUMERIC(5,1)  NOT NULL CHECK (urban_headroom_score BETWEEN 0 AND 100),
    headroom_score          NUMERIC(5,1)  NOT NULL CHECK (headroom_score BETWEEN 0 AND 100),
    quartile_tier           SMALLINT      NOT NULL CHECK (quartile_tier BETWEEN 1 AND 4),
    kmeans_cluster          SMALLINT      NOT NULL CHECK (kmeans_cluster >= 0),
    segment_name            VARCHAR(40)   NOT NULL,
    segment_method          VARCHAR(20)   NOT NULL,
    gtm_strategy            TEXT          NOT NULL,
    low_reliability_note    TEXT,
    model_version           VARCHAR(20)   NOT NULL,
    created_at              TIMESTAMPTZ   NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_segments_tier ON analytics.state_market_segments (quartile_tier);

-- Does the headroom ranking survive different component weights?
CREATE TABLE analytics.headroom_weight_sensitivity (
    weight_non_food       NUMERIC(4,2) NOT NULL,
    weight_discretionary  NUMERIC(4,2) NOT NULL,
    weight_mpce           NUMERIC(4,2) NOT NULL,
    spearman_rho          NUMERIC(5,3) NOT NULL CHECK (spearman_rho BETWEEN -1 AND 1),
    top_tier_overlap      SMALLINT     NOT NULL,   -- of the 9 Tier-1 States/UTs, how many stay top-9
    created_at            TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    PRIMARY KEY (weight_non_food, weight_discretionary, weight_mpce),
    CHECK (ROUND(weight_non_food + weight_discretionary + weight_mpce, 2) = 1.00)
);

-- How each candidate model scored, so the choice of segmentation is auditable.
CREATE TABLE analytics.segmentation_diagnostics (
    model          VARCHAR(20)   NOT NULL,     -- 'kmeans' or 'quartile_rule'
    n_segments     SMALLINT      NOT NULL CHECK (n_segments >= 2),
    silhouette     NUMERIC(6,4),
    inertia        NUMERIC(12,4),
    min_segment_size SMALLINT,
    is_chosen      BOOLEAN       NOT NULL,
    note           TEXT,
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    PRIMARY KEY (model, n_segments)
);
