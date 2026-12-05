r"""
01_profile_and_clean.py  -  Phase 2: profile, standardise, validate, load

1. Rebuild the raw and analytics schemas (sql/01_schema_ddl.sql).
2. Load the six extracted CSVs into raw.* exactly as they are.
3. Profile them: completeness, uniqueness, consistency, validity,
   accuracy, reliability, outliers.
4. Clean: one code per State/UT, clean item labels, fix the one
   inconsistency in the report, flag outliers and weak estimates.
5. Load analytics.* (PostgreSQL CHECK constraints validate every row),
   save processed CSVs, and write the before/after audit log.

Run from the project root:
    .\.venv\Scripts\python.exe scripts\01_profile_and_clean.py
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import text

from db_connection import get_engine, run_sql_file

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw" / "extracted"
OUT_DIR = ROOT / "data" / "processed"
RUN_ID = datetime.now().strftime("%Y%m%dT%H%M%S")

# ---------------------------------------------------------------------------
# Reference data (governed in code, documented in docs/DATA_DICTIONARY.md)
# ---------------------------------------------------------------------------
# (code, canonical name, area type, region, MoSPI major state) in report order.
STATES = [
    ("AP", "Andhra Pradesh", "State", "South", True),
    ("AR", "Arunachal Pradesh", "State", "North-East", False),
    ("AS", "Assam", "State", "North-East", True),
    ("BR", "Bihar", "State", "East", True),
    ("CG", "Chhattisgarh", "State", "Central", True),
    ("DL", "Delhi", "UT", "North", False),
    ("GA", "Goa", "State", "West", False),
    ("GJ", "Gujarat", "State", "West", True),
    ("HR", "Haryana", "State", "North", True),
    ("HP", "Himachal Pradesh", "State", "North", False),
    ("JH", "Jharkhand", "State", "East", True),
    ("KA", "Karnataka", "State", "South", True),
    ("KL", "Kerala", "State", "South", True),
    ("MP", "Madhya Pradesh", "State", "Central", True),
    ("MH", "Maharashtra", "State", "West", True),
    ("MN", "Manipur", "State", "North-East", False),
    ("ML", "Meghalaya", "State", "North-East", False),
    ("MZ", "Mizoram", "State", "North-East", False),
    ("NL", "Nagaland", "State", "North-East", False),
    ("OD", "Odisha", "State", "East", True),
    ("PB", "Punjab", "State", "North", True),
    ("RJ", "Rajasthan", "State", "North", True),
    ("SK", "Sikkim", "State", "North-East", False),
    ("TN", "Tamil Nadu", "State", "South", True),
    ("TS", "Telangana", "State", "South", True),
    ("TR", "Tripura", "State", "North-East", False),
    ("UP", "Uttar Pradesh", "State", "Central", True),
    ("UK", "Uttarakhand", "State", "North", False),
    ("WB", "West Bengal", "State", "East", True),
    ("AN", "Andaman & Nicobar Islands", "UT", "East", False),
    ("CH", "Chandigarh", "UT", "North", False),
    ("DH", "Dadra & Nagar Haveli and Daman & Diu", "UT", "West", False),
    ("JK", "Jammu & Kashmir", "UT", "North", False),
    ("LA", "Ladakh", "UT", "North", False),
    ("LD", "Lakshadweep", "UT", "South", False),
    ("PY", "Puducherry", "UT", "South", False),
    ("IN", "All-India", "All-India", "All-India", False),
]
# Spellings in the report that differ from the canonical name.
KNOWN_ALIASES = {
    "Andaman & N. Island": "AN",          # Statements 1-2
    "A & N Island": "AN",                 # Statements 3-4
    "All - India*": "IN",                 # Table 1.1 (asterisk = footnote)
}

# item_no: (clean label, level, group, display group, FMCG basket, discretionary, footnote)
ITEMS = {
    1: ("Cereals", "Item", "Food", "Cereals & staples", False, False, None),
    2: ("Cereal substitutes", "Item", "Food", "Cereals & staples", False, False, None),
    3: ("Gram", "Item", "Food", "Cereals & staples", False, False, None),
    4: ("Pulses & pulse products", "Item", "Food", "Cereals & staples", False, False, "excludes gram"),
    5: ("Sugar", "Item", "Food", "Cereals & staples", False, False, None),
    6: ("Salt", "Item", "Food", "Cereals & staples", False, False, None),
    7: ("Milk & milk products", "Item", "Food", "Dairy", False, False, None),
    8: ("Vegetables", "Item", "Food", "Fruits & vegetables", False, False, None),
    9: ("Fruits (fresh)", "Item", "Food", "Fruits & vegetables", False, False, None),
    10: ("Fruits (dry)", "Item", "Food", "Fruits & vegetables", False, False, None),
    11: ("Egg, fish & meat", "Item", "Food", "Egg, fish & meat", False, False, None),
    12: ("Edible oil", "Item", "Food", "Packaged food & beverages", True, False, None),
    13: ("Spices", "Item", "Food", "Packaged food & beverages", True, False, None),
    14: ("Beverages & processed food", "Item", "Food", "Packaged food & beverages", True, False,
         "includes purchased cooked meals"),
    15: ("Food total", "Subtotal", "Food", "Food total", False, False, "items 1-14"),
    16: ("Pan, tobacco & intoxicants", "Item", "Non-food", "Tobacco & intoxicants", False, False, None),
    17: ("Fuel & light", "Item", "Non-food", "Fuel & light", False, False, None),
    18: ("Toilet articles", "Item", "Non-food", "Personal & home care", True, False, None),
    19: ("Other household consumables", "Item", "Non-food", "Personal & home care", True, False, None),
    20: ("Education", "Item", "Non-food", "Health & education", False, False, None),
    21: ("Medical (hospitalisation)", "Item", "Non-food", "Health & education", False, False, None),
    22: ("Medical (non-hospitalisation)", "Item", "Non-food", "Health & education", False, False, None),
    23: ("Conveyance", "Item", "Non-food", "Transport & services", False, True, None),
    24: ("Consumer services (excl. conveyance)", "Item", "Non-food", "Transport & services", False, True,
         "includes tailoring charges"),
    25: ("Entertainment", "Item", "Non-food", "Transport & services", False, True, None),
    26: ("Rent", "Item", "Non-food", "Rent & taxes", False, False, None),
    27: ("Other taxes & cesses", "Item", "Non-food", "Rent & taxes", False, False, None),
    28: ("Clothing & bedding", "Item", "Non-food", "Clothing & footwear", False, False,
         "excludes tailoring charges"),
    29: ("Footwear", "Item", "Non-food", "Clothing & footwear", False, False, None),
    30: ("Durable goods", "Item", "Non-food", "Durable goods", False, True, None),
    31: ("Non-food total", "Subtotal", "Non-food", "Non-food total", False, False, "items 16-30"),
    32: ("Total expenditure", "Total", "All", "Total", False, False, "items 15 + 31"),
}
FOOD_ITEMS, NON_FOOD_ITEMS = list(range(1, 15)), list(range(16, 31))
FRACTILES = ["0-5", "5-10", "10-20", "20-30", "30-40", "40-50", "50-60",
             "60-70", "70-80", "80-90", "90-95", "95-100", "all"]
FRACTILE_POP = {"0-5": 5, "5-10": 5, "90-95": 5, "95-100": 5, "all": 100}   # others are 10%


def reliability(rse: float) -> str:
    """Precision bands for an estimate's relative standard error (RSE)."""
    return "High" if rse <= 5 else ("Moderate" if rse <= 10 else "Low")


audit: list[dict] = []


def log(area, name, table, before, after, status, action):
    audit.append(dict(run_id=RUN_ID, check_area=area, check_name=name, table_name=table,
                      before_value=before, after_value=after, status=status, action=action))
    print(f"  [{status:<7}] {name}: {before} -> {after}")


# ---------------------------------------------------------------------------
# 1-2. Rebuild schemas, load raw tables as extracted
# ---------------------------------------------------------------------------
def read_raw() -> dict[str, pd.DataFrame]:
    files = {
        "hces_mpce_state_sector": "hces_s1_mpce_state_sector.csv",
        "hces_mpce_fractile": "hces_s2_mpce_fractile.csv",
        "hces_item_value": "hces_s3_item_value.csv",
        "hces_item_share": "hces_s4_item_share.csv",
        "hces_sample_size": "hces_t11_sample_size.csv",
        "hces_mpce_rse_ci": "hces_c1_mpce_rse_ci.csv",
        "hces_mpce_trend_major_states": "hces_t32_mpce_trend_major_states.csv",
    }
    raw = {}
    for table, name in files.items():
        df = pd.read_csv(RAW_DIR / name, encoding="utf-8",
                         dtype={"state_ut": "string", "sector": "string", "fractile_class": "string",
                                "item_category": "string", "source_statement": "string"})
        raw[table] = df.rename(columns={"state_ut": "state_ut_printed",
                                        "item_category": "item_category_printed"})
    return raw


def load(engine, schema: str, table: str, df: pd.DataFrame) -> None:
    df.to_sql(table, engine, schema=schema, if_exists="append", index=False,
              method="multi", chunksize=1000)


# ---------------------------------------------------------------------------
# 3. Profiling
# ---------------------------------------------------------------------------
def robust_z(x: pd.Series) -> pd.Series:
    """Distance from the median in units of MAD (scaled to match a std dev)."""
    mad = (x - x.median()).abs().median()
    return 0.6745 * (x - x.median()) / mad


def profile_and_clean(raw: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    print("\nProfiling and cleaning (status, check: before -> after)")
    code_of = {name: code for code, name, *_ in STATES} | KNOWN_ALIASES

    # --- Completeness ------------------------------------------------------
    blanks = int(raw["hces_item_value"]["value_rs_30d"].isna().sum())
    log("Completeness", "Blank item values ('-' = no sample reported)", "raw.hces_item_value",
        blanks, blanks, "FLAGGED",
        "Kept as NULL with is_no_sample = TRUE. Never imputed; counted as 0 only inside sums.")
    other_nulls = sum(int(df.drop(columns=[c for c in ("value_rs_30d", "share_pct") if c in df])
                          .isna().sum().sum()) for df in raw.values())
    log("Completeness", "Missing values in all other fields", "raw.*", other_nulls, other_nulls,
        "PASS" if other_nulls == 0 else "FAIL", "None expected; the pipeline stops if any appear.")

    # --- Uniqueness --------------------------------------------------------
    keys = {"hces_mpce_state_sector": ["state_ut_printed", "sector"],
            "hces_mpce_fractile": ["state_ut_printed", "sector", "fractile_class"],
            "hces_item_value": ["state_ut_printed", "sector", "item_no"],
            "hces_item_share": ["state_ut_printed", "sector", "item_no"],
            "hces_sample_size": ["state_ut_printed", "sector"],
            "hces_mpce_rse_ci": ["state_ut_printed", "sector"],
            "hces_mpce_trend_major_states": ["state_ut_printed"]}
    dups = sum(int(raw[t].duplicated(k).sum()) for t, k in keys.items())
    log("Uniqueness", "Duplicate keys across the seven raw tables", "raw.*", dups, dups,
        "PASS" if dups == 0 else "FAIL", "Primary keys in PostgreSQL reject duplicates on load.")

    # --- Consistency: State/UT names ----------------------------------------
    spellings = sorted(set().union(*(set(df["state_ut_printed"]) for df in raw.values())))
    unmapped = [s for s in spellings if s not in code_of]
    if unmapped:
        raise SystemExit(f"Unmapped State/UT names: {unmapped}. Add them to KNOWN_ALIASES.")
    for df in raw.values():
        df["state_code"] = df["state_ut_printed"].map(code_of)
    log("Consistency", "Distinct State/UT spellings across source tables", "raw.*",
        len(spellings), len(STATES), "FIXED",
        "Every spelling mapped to one ISO 3166-2:IN code via analytics.dim_state_alias "
        "(Andaman & Nicobar is printed 3 ways, All-India 2 ways).")

    # --- Consistency: item labels -------------------------------------------
    printed = raw["hces_item_value"].drop_duplicates("item_no").set_index("item_no")["item_category_printed"]
    # footnote markers: * # $ anywhere, or '&' glued to the end (as in "conveyance&")
    messy = int(printed.str.contains(r"[*#$]|&$|\(non- ", regex=True).sum())
    log("Consistency", "Item labels carrying footnote symbols or broken spacing", "raw.hces_item_value",
        messy, 0, "FIXED", "Clean labels in analytics.dim_item_category; footnotes moved to their own column.")

    # --- Accuracy: subtotals vs items ---------------------------------------
    value = raw["hces_item_value"].pivot_table(index=["state_code", "sector"], columns="item_no",
                                               values="value_rs_30d", aggfunc="first")
    food_gap = (value[FOOD_ITEMS].fillna(0).sum(axis=1) - value[15]).round(2)
    nonfood_gap = (value[NON_FOOD_ITEMS].fillna(0).sum(axis=1) - value[31]).round(2)
    bad_food = food_gap[food_gap.abs() > 0.075]          # beyond what rounding explains
    bad_nonfood = nonfood_gap[nonfood_gap.abs() > 0.08]
    fixes = []
    for (code, sector), gap in bad_food.items():
        fixed = round(float(value.loc[(code, sector), FOOD_ITEMS].fillna(0).sum()), 2)
        fixes.append((code, sector, 15, float(value.loc[(code, sector), 15]), fixed))
    for (code, sector), gap in bad_nonfood.items():
        fixed = round(float(value.loc[(code, sector), NON_FOOD_ITEMS].fillna(0).sum()), 2)
        fixes.append((code, sector, 31, float(value.loc[(code, sector), 31]), fixed))
    after_fix = value.copy()
    for code, sector, item, _, fixed in fixes:
        after_fix.loc[(code, sector), item] = fixed
    total_gap_after = (after_fix[15] + after_fix[31] - after_fix[32]).abs().max()
    log("Accuracy", "Subtotals that disagree with their items beyond rounding", "raw.hces_item_value",
        len(fixes), 0 if total_gap_after <= 0.015 else len(fixes), "FIXED",
        "Item values are authoritative: the subtotal is recomputed from its items. "
        + "; ".join(f"{c} {s} item {i}: {old:.2f} -> {new:.2f}" for c, s, i, old, new in fixes)
        + f". Afterwards food + non-food = total within Rs {total_gap_after:.2f}.")

    share = raw["hces_item_share"].pivot_table(index=["state_code", "sector"], columns="item_no",
                                               values="share_pct", aggfunc="first")
    recomputed = after_fix.fillna(0).div(after_fix[32], axis=0) * 100
    share_gap = float((recomputed - share.fillna(0)).abs().max().max())
    log("Accuracy", "Largest gap between published % share and rupees / total (points)",
        "raw.hces_item_share", round(share_gap, 4), round(share_gap, 4), "FLAGGED",
        "KPIs compute shares from rupee values, so every share adds up exactly; "
        "published shares are kept beside them for reference.")

    # --- Consistency: units -------------------------------------------------
    mpce = raw["hces_mpce_state_sector"].set_index(["state_code", "sector"])["avg_mpce_rs"]
    unit_gap = float((after_fix[32] - mpce.reindex(after_fix.index)).abs().max())
    log("Consistency", "Unit check: Statement 3 total (Rs per 30 days) vs Statement 1 MPCE (Rs per month)",
        "raw.hces_item_value", round(unit_gap, 2), round(unit_gap, 2),
        "PASS" if unit_gap <= 0.505 else "FAIL",
        "Same unit (rupees per person per month); differences are only Statement 1's rounding to whole rupees.")
    share_scale = float(share.max().max())
    share_sum = float((share.fillna(0)[FOOD_ITEMS + NON_FOOD_ITEMS].sum(axis=1) - 100).abs().max())
    log("Consistency", "Unit check: shares are percentages 0-100 that sum to 100 (worst gap)",
        "raw.hces_item_share", round(share_sum, 2), round(share_sum, 2),
        "PASS" if share_scale <= 100 and share_sum <= 0.15 else "FAIL",
        "Stored as NUMERIC(5,2) percentages, never fractions.")
    frac = raw["hces_mpce_fractile"]
    all_gap = float((frac[frac.fractile_class == "all"].set_index(["state_code", "sector"])["avg_mpce_rs"]
                     - mpce).abs().max())
    log("Consistency", "Statement 2 'all' class vs Statement 1 MPCE (max gap, Rs)", "raw.hces_mpce_fractile",
        all_gap, all_gap, "PASS" if all_gap == 0 else "FAIL", "Two tables, one number: they must agree exactly.")

    trend = raw["hces_mpce_trend_major_states"].set_index("state_code")
    latest_gap = float(pd.concat([
        trend["rural_2023_24_rs"] - mpce.xs("Rural", level="sector").reindex(trend.index),
        trend["urban_2023_24_rs"] - mpce.xs("Urban", level="sector").reindex(trend.index)]).abs().max())
    log("Consistency", "Table 3.2 2023-24 MPCE vs Statement 1 (max gap, Rs)",
        "raw.hces_mpce_trend_major_states", latest_gap, latest_gap,
        "PASS" if latest_gap == 0 else "FAIL", "The year-on-year table must repeat Statement 1 exactly.")
    formula_gap = 0.0
    for year in ("2022_23", "2023_24"):
        mine = 100 * (trend[f"urban_{year}_rs"] - trend[f"rural_{year}_rs"]) / trend[f"rural_{year}_rs"]
        formula_gap = max(formula_gap, float((mine - trend[f"urban_rural_diff_{year}_pct"]).abs().max()))
    log("Accuracy", "Our gap formula vs MoSPI's printed urban-rural difference % (max gap, points)",
        "raw.hces_mpce_trend_major_states", round(formula_gap, 2), round(formula_gap, 2),
        "PASS" if formula_gap <= 0.5 else "FAIL",
        "Gap index = Urban / Rural MPCE; MoSPI prints (Urban - Rural) / Rural as a whole-number %. "
        "Matches all 38 printed values within rounding.")

    # --- Validity -----------------------------------------------------------
    order = frac[frac.fractile_class != "all"].pivot_table(
        index=["state_code", "sector"], columns="fractile_class", values="avg_mpce_rs")[FRACTILES[:-1]]
    not_rising = int((order.diff(axis=1).iloc[:, 1:] <= 0).any(axis=1).sum())
    log("Validity", "Rows where MPCE does not rise from poorest to richest class", "raw.hces_mpce_fractile",
        not_rising, not_rising, "PASS" if not_rising == 0 else "FAIL", "Ordering is required by definition.")

    # --- Reliability --------------------------------------------------------
    rse = raw["hces_mpce_rse_ci"].set_index(["state_code", "sector"])
    states_only = rse.drop(index="IN", level="state_code")
    low = states_only[states_only["rse_pct"] > 10]
    log("Reliability", "State/UT estimates with RSE above 10% (low precision)", "raw.hces_mpce_rse_ci",
        len(low), len(low), "FLAGGED",
        "Marked reliability = 'Low' and shown with a warning in the dashboard: "
        + ", ".join(f"{c} {s} ({r:.2f}%)" for (c, s), r in low["rse_pct"].items()))

    m = mpce.drop(index="IN", level="state_code")
    z = m.groupby(level="sector", group_keys=False).apply(robust_z)
    outliers = z[z.abs() > 3.5]
    log("Reliability", "MPCE outliers (robust z-score above 3.5 within sector)", "raw.hces_mpce_state_sector",
        len(outliers), len(outliers), "FLAGGED",
        "Kept: they are real small, rich areas, not errors. Scores use percentile ranks so they cannot "
        "stretch the scale. " + ", ".join(f"{c} {s} (z={v:.1f})" for (c, s), v in outliers.items()))

    item_shares = recomputed[FOOD_ITEMS + NON_FOOD_ITEMS].drop(index="IN", level="state_code")
    q1 = item_shares.groupby(level="sector").transform(lambda s: s.quantile(0.25))
    q3 = item_shares.groupby(level="sector").transform(lambda s: s.quantile(0.75))
    iqr = q3 - q1
    share_outliers = int(((item_shares < q1 - 3 * iqr) | (item_shares > q3 + 3 * iqr)).sum().sum())
    log("Reliability", "Item-share outliers (beyond 3 x IQR, per item and sector)", "analytics.fct_item_spend",
        share_outliers, share_outliers, "FLAGGED",
        "Informational only: diets and costs differ by region (e.g. fish in coastal and island areas).")

    # -----------------------------------------------------------------------
    # 4. Build the clean analytics tables
    # -----------------------------------------------------------------------
    dim_state = pd.DataFrame(STATES, columns=["state_code", "state_name", "area_type", "region",
                                              "is_major_state"])
    dim_state["report_order"] = range(1, len(STATES) + 1)

    seen = {}
    for table, df in raw.items():
        for name in df["state_ut_printed"].unique():
            seen.setdefault(name, set()).add(table)
    dim_alias = pd.DataFrame([(n, code_of[n], ", ".join(sorted(t))) for n, t in sorted(seen.items())],
                             columns=["alias_name", "state_code", "seen_in"])

    dim_item = pd.DataFrame(
        [(no, *vals[:6], printed[no], vals[6]) for no, vals in ITEMS.items()],
        columns=["item_no", "item_category", "item_level", "item_group", "display_group",
                 "is_fmcg_basket", "is_discretionary", "item_category_printed", "footnote"])

    ci = raw["hces_mpce_rse_ci"].set_index(["state_code", "sector"])
    ss = raw["hces_sample_size"].set_index(["state_code", "sector"])
    s1 = raw["hces_mpce_state_sector"].set_index(["state_code", "sector"])
    fct_mpce = pd.DataFrame({
        "avg_mpce_rs": s1["avg_mpce_rs"],
        "avg_mpce_with_imputation_rs": s1["avg_mpce_with_imputation_rs"],
        "rse_pct": ci["rse_pct"],
        "ci95_lower_rs": ci["ci95_lower_rs"],
        "ci95_upper_rs": ci["ci95_upper_rs"],
        "sample_households": ss["sample_households"],
    })
    fct_mpce["reliability"] = fct_mpce["rse_pct"].map(reliability)
    fct_mpce["is_mpce_outlier"] = fct_mpce.index.isin(outliers.index)
    fct_mpce = fct_mpce.reset_index()

    long_value = after_fix.stack(future_stack=True).rename("value_rs_30d").reset_index()
    long_share = share.stack(future_stack=True).rename("share_pct").reset_index()
    fct_item = long_value.merge(long_share, on=["state_code", "sector", "item_no"])
    fct_item["is_no_sample"] = fct_item["value_rs_30d"].isna()
    fixed_keys = {(c, s, i) for c, s, i, _, _ in fixes}
    fct_item["value_source"] = [("recomputed" if k in fixed_keys else "published")
                                for k in zip(fct_item.state_code, fct_item.sector, fct_item.item_no)]

    fct_frac = frac[["state_code", "sector", "fractile_class", "avg_mpce_rs"]].copy()
    fct_frac["fractile_order"] = fct_frac["fractile_class"].map({f: i + 1 for i, f in enumerate(FRACTILES)})
    fct_frac["pop_share_pct"] = fct_frac["fractile_class"].map(lambda f: FRACTILE_POP.get(f, 10))

    fct_trend = pd.concat([
        pd.DataFrame({"state_code": trend.index, "sector": s,
                      "mpce_2022_23_rs": trend[f"{s.lower()}_2022_23_rs"].values,
                      "mpce_2023_24_rs": trend[f"{s.lower()}_2023_24_rs"].values})
        for s in ("Rural", "Urban")], ignore_index=True)

    return {"dim_state": dim_state, "dim_state_alias": dim_alias, "dim_item_category": dim_item,
            "fct_mpce": fct_mpce, "fct_item_spend": fct_item, "fct_mpce_fractile": fct_frac,
            "fct_mpce_trend": fct_trend}


# ---------------------------------------------------------------------------
# 5. Load + verify
# ---------------------------------------------------------------------------
def main() -> None:
    engine = get_engine()
    print("Rebuilding schemas from sql/01_schema_ddl.sql")
    run_sql_file(ROOT / "sql" / "01_schema_ddl.sql")

    raw = read_raw()
    print("Loading raw tables (as extracted)")
    for table, df in raw.items():
        load(engine, "raw", table, df)
        print(f"  raw.{table:<26} {len(df):>5} rows")

    clean = profile_and_clean(raw)

    print("\nLoading analytics tables (CHECK constraints validate every row)")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for table in ("dim_state", "dim_state_alias", "dim_item_category",
                  "fct_mpce", "fct_item_spend", "fct_mpce_fractile", "fct_mpce_trend"):
        df = clean[table]
        load(engine, "analytics", table, df)
        df.to_csv(OUT_DIR / f"{table}.csv", index=False, encoding="utf-8")
        print(f"  analytics.{table:<20} {len(df):>5} rows  -> data/processed/{table}.csv")

    audit_df = pd.DataFrame(audit)
    load(engine, "analytics", "dq_audit_log", audit_df)
    audit_df.to_csv(OUT_DIR / "dq_audit_log.csv", index=False, encoding="utf-8")

    with engine.connect() as conn:
        counts = dict(conn.execute(text("""
            SELECT 'fct_mpce', COUNT(*) FROM analytics.fct_mpce
            UNION ALL SELECT 'fct_item_spend', COUNT(*) FROM analytics.fct_item_spend
            UNION ALL SELECT 'fct_mpce_fractile', COUNT(*) FROM analytics.fct_mpce_fractile
            UNION ALL SELECT 'fct_mpce_trend', COUNT(*) FROM analytics.fct_mpce_trend
            UNION ALL SELECT 'dq_audit_log', COUNT(*) FROM analytics.dq_audit_log
        """)).all())
    expected = {"fct_mpce": 74, "fct_item_spend": 2368, "fct_mpce_fractile": 962,
                "fct_mpce_trend": 38, "dq_audit_log": len(audit_df)}
    if counts != expected:
        raise SystemExit(f"Row counts in PostgreSQL {counts} differ from expected {expected}")
    statuses = audit_df["status"].value_counts().to_dict()
    print(f"\nVerified row counts in PostgreSQL: {counts}")
    print(f"Audit log run {RUN_ID}: {statuses}")
    if statuses.get("FAIL"):
        raise SystemExit("At least one data-quality check FAILED. See analytics.dq_audit_log.")


if __name__ == "__main__":
    main()
