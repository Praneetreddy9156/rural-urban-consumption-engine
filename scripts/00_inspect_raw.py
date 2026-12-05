r"""
00_inspect_raw.py

Checks the four extracted CSVs before anything else touches them.

Part A - file contract: encoding, columns, row counts, data types, blanks.
Part B - reconciliation: do the numbers agree with the report's own totals?
         If they do, the extraction copied MoSPI's figures correctly.

Every check ends as PASS, FAIL, or WAIVED (failed only on a documented
problem in the source report itself, listed in SOURCE_ISSUES below).
Exit code 0 = nothing FAILED, 1 = something did.

Run from the project root:
    .\.venv\Scripts\python.exe scripts\00_inspect_raw.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "extracted"

CONTRACTS = {   # file -> (expected columns, expected rows)
    "hces_s1_mpce_state_sector.csv": (
        ["state_ut", "sector", "avg_mpce_rs", "avg_mpce_with_imputation_rs",
         "source_statement", "source_page"], 37 * 2),
    "hces_s2_mpce_fractile.csv": (
        ["state_ut", "sector", "fractile_class", "avg_mpce_rs",
         "source_statement", "source_page"], 37 * 2 * 13),
    "hces_s3_item_value.csv": (
        ["state_ut", "sector", "item_no", "item_category", "value_rs_30d",
         "source_statement", "source_page"], 37 * 2 * 32),
    "hces_s4_item_share.csv": (
        ["state_ut", "sector", "item_no", "item_category", "share_pct",
         "source_statement", "source_page"], 37 * 2 * 32),
    "hces_t11_sample_size.csv": (
        ["state_ut", "sector", "fsu_allotted", "fsu_surveyed", "sample_households",
         "source_statement", "source_page"], 37 * 2),
    "hces_c1_mpce_rse_ci.csv": (
        ["state_ut", "sector", "rse_pct", "ci95_lower_rs", "ci95_upper_rs",
         "source_statement", "source_page"], 37 * 2),
    "hces_t32_mpce_trend_major_states.csv": (   # one row per major state, kept wide as printed
        ["state_ut", "rural_2022_23_rs", "urban_2022_23_rs", "urban_rural_diff_2022_23_pct",
         "rural_2023_24_rs", "urban_2023_24_rs", "urban_rural_diff_2023_24_pct",
         "source_statement", "source_page"], 18 + 1),
}
TEXT_COLS = {"state_ut", "sector", "fractile_class", "item_category", "source_statement"}
KEYS = ["state_ut", "sector"]
FOOD = list(range(1, 15))         # items 1-14 add up to item 15 (food total)
NON_FOOD = list(range(16, 31))    # items 16-30 add up to item 31 (non-food total)
FRACTILE_ORDER = ["0-5", "5-10", "10-20", "20-30", "30-40", "40-50", "50-60",
                  "60-70", "70-80", "80-90", "90-95", "95-100"]

# Problems found in the published report itself, not in our extraction.
# A check that fails ONLY on these rows is shown as WAIVED, not FAIL.
# Phase 2 decides how to treat them and records that in the audit log.
SOURCE_ISSUES = {
    ("All-India", "Rural"): {
        "checks": {"food_sum", "grand_total", "share_vs_value"},
        "evidence": ("Statement 3R prints the food total as Rs 1938.50, but items 1-14 sum to "
                     "Rs 1938.40, and only 1938.40 + 2183.38 matches the printed total of "
                     "Rs 4121.78. Statement 4R's non-food share is off by ~0.01 points. "
                     "A Rs 0.10 inconsistency in the report's All-India rural column."),
    },
}

results: list[tuple[str, str, str]] = []      # (status, check, detail)


def half_paisa(n: int) -> float:
    """Most that rounding can explain when n printed 2-decimal numbers are compared.

    Each printed value is off from the true value by at most Rs 0.005, so a sum of
    n_items compared with a printed total can drift by (n_items + 1) * 0.005.
    """
    return n * 0.005


def reconcile(check_id: str, label: str, gaps: pd.Series, tolerance: float) -> None:
    gaps = gaps.round(4)
    over = gaps[gaps.abs() > tolerance]
    waived = [i for i in over.index if check_id in SOURCE_ISSUES.get(i[:2], {}).get("checks", ())]
    unexplained = over.drop(index=waived)
    status = "PASS" if over.empty else ("WAIVED" if unexplained.empty else "FAIL")
    detail = f"worst gap {gaps.abs().max():g} (allowed {tolerance:g})"
    if not over.empty:
        detail += "; rows over: " + ", ".join(f"{i}={over[i]:+g}" for i in over.index[:5])
    results.append((status, label, detail))


def contract(label: str, passed: bool, detail: str = "") -> None:
    results.append(("PASS" if passed else "FAIL", label, detail))


# ---------- Part A: file contract -----------------------------------------------

def load(name: str) -> pd.DataFrame:
    path = RAW / name
    data = path.read_bytes()
    contract(f"{name}: no BOM", not data.startswith(b"\xef\xbb\xbf"))
    try:
        data.decode("utf-8")                   # strict: fails on any bad byte
        contract(f"{name}: valid UTF-8", True)
    except UnicodeDecodeError as e:
        contract(f"{name}: valid UTF-8", False, str(e))

    df = pd.read_csv(path, dtype={c: "string" for c in TEXT_COLS}, encoding="utf-8")
    columns, rows = CONTRACTS[name]
    key = [c for c in ("state_ut", "sector", "fractile_class", "item_no") if c in df]
    contract(f"{name}: columns as expected", list(df.columns) == columns, ", ".join(df.columns))
    contract(f"{name}: row count", len(df) == rows, f"{len(df)} (expected {rows})")
    if "sector" in df:                         # every table except the major-state trend table
        contract(f"{name}: 37 States/UTs incl. All-India", df["state_ut"].nunique() == 37,
                 f"{df['state_ut'].nunique()} distinct")
        contract(f"{name}: sectors are Rural/Urban", set(df["sector"]) == {"Rural", "Urban"})
    contract(f"{name}: one row per {' x '.join(key)}", not df.duplicated(key).any())

    print(f"\n{name}  ->  {df.shape[0]} rows x {df.shape[1]} columns")
    print(pd.DataFrame({"dtype": df.dtypes.astype(str), "blank": df.isna().sum()}).to_string())
    return df


s1 = load("hces_s1_mpce_state_sector.csv")
s2 = load("hces_s2_mpce_fractile.csv")
s3 = load("hces_s3_item_value.csv")
s4 = load("hces_s4_item_share.csv")
t11 = load("hces_t11_sample_size.csv")
c1 = load("hces_c1_mpce_rse_ci.csv")
t32 = load("hces_t32_mpce_trend_major_states.csv")

blanks = s3[s3["value_rs_30d"].isna()]
print(f"\nBlank cells ('-' in the report = no sample): {len(blanks)} in S3 (same cells in S4)")
print(blanks.groupby(["item_no", "item_category"]).size().rename("cells").to_string())

print("\nSame area, different spelling (vs Statement 1):")
for label, df in (("S2", s2), ("S3/S4", s3), ("T1.1", t11), ("C1", c1)):
    extra = sorted(set(df["state_ut"]) - set(s1["state_ut"]))
    if extra:
        print(f"  {label:<6} {extra}  vs S1 {sorted(set(s1['state_ut']) - set(df['state_ut']))}")

# ---------- Part B: reconciliation against the report's own totals ------------

value = s3.pivot_table(index=KEYS, columns="item_no", values="value_rs_30d", aggfunc="first")
value0 = value.fillna(0)                      # "no sample" adds nothing to a sum
share = s4.pivot_table(index=KEYS, columns="item_no", values="share_pct", aggfunc="first")

reconcile("food_sum", "S3: items 1-14 add up to the food total (item 15)",
          value0[FOOD].sum(axis=1) - value[15], half_paisa(len(FOOD) + 1))
reconcile("non_food_sum", "S3: items 16-30 add up to the non-food total (item 31)",
          value0[NON_FOOD].sum(axis=1) - value[31], half_paisa(len(NON_FOOD) + 1))
reconcile("grand_total", "S3: food + non-food = total expenditure (item 32)",
          value[15] + value[31] - value[32], half_paisa(3))

# Statement 1 spells one UT differently, so pair areas by the report's column
# order, which is the same in every statement (Andhra Pradesh ... All-India).
same_area = dict(zip(dict.fromkeys(s3["state_ut"]), dict.fromkeys(s1["state_ut"])))
mpce = s1.set_index(KEYS)["avg_mpce_rs"]
total = value[32].rename(index=same_area, level="state_ut")
reconcile("s3_vs_s1", "S3 total rounds to the Statement 1 MPCE (whole rupees)",
          total - mpce.reindex(total.index), 0.5 + half_paisa(1))

all_class = s2[s2["fractile_class"] == "all"].set_index(KEYS)["avg_mpce_rs"]
reconcile("s2_all_vs_s1", "S2 'all' class equals the Statement 1 MPCE",
          all_class - mpce.reindex(all_class.index), 0)

classes = s2[s2["fractile_class"] != "all"].pivot_table(
    index=KEYS, columns="fractile_class", values="avg_mpce_rs")[FRACTILE_ORDER]
not_rising = (classes.diff(axis=1).iloc[:, 1:] <= 0).sum(axis=1)
reconcile("s2_rising", "S2: MPCE rises from the poorest to the richest class", not_rising, 0)

reconcile("share_sum", "S4: the 29 item shares add up to 100%",
          share.fillna(0)[FOOD + NON_FOOD].sum(axis=1) - 100, half_paisa(len(FOOD + NON_FOOD)))
recomputed = value0.div(value[32], axis=0) * 100
reconcile("share_vs_value", "S4 shares match S3 rupees / total (worst item per row)",
          (recomputed - share.fillna(0)).abs().max(axis=1), 0.01)


def aligned(df: pd.DataFrame, col: str) -> pd.Series:
    """Index a per-area table by Statement 1's names (same row order in every table)."""
    names = dict(zip(dict.fromkeys(df["state_ut"]), dict.fromkeys(s1["state_ut"])))
    return df.assign(state_ut=df["state_ut"].map(names)).set_index(KEYS)[col]


reconcile("t11_surveyed", "T1.1: villages/blocks surveyed never exceed those allotted",
          (aligned(t11, "fsu_surveyed") - aligned(t11, "fsu_allotted")).clip(lower=0), 0)
lo, hi = aligned(c1, "ci95_lower_rs"), aligned(c1, "ci95_upper_rs")
reconcile("c1_centre", "C1: each 95% interval is centred on the Statement 1 MPCE",
          (lo + hi) / 2 - mpce.reindex(lo.index), 1.0)
half_width = 1.96 * aligned(c1, "rse_pct") / 100 * mpce.reindex(lo.index)
reconcile("c1_width", "C1: interval half-width = 1.96 x RSE x MPCE (relative gap)",
          ((hi - lo) / 2 - half_width) / half_width, 0.02)

# Table 3.2 names match Statement 1 exactly (major states + All-India).
trend = t32.set_index("state_ut")
s1_wide = s1.pivot(index="state_ut", columns="sector", values="avg_mpce_rs").reindex(trend.index)
reconcile("t32_vs_s1", "T3.2: 2023-24 MPCE equals Statement 1 (rural and urban)",
          pd.concat([trend["rural_2023_24_rs"] - s1_wide["Rural"],
                     trend["urban_2023_24_rs"] - s1_wide["Urban"]]).abs(), 0)
for year in ("2022_23", "2023_24"):
    diff = 100 * (trend[f"urban_{year}_rs"] - trend[f"rural_{year}_rs"]) / trend[f"rural_{year}_rs"]
    reconcile(f"t32_gap_{year}", f"T3.2: (urban - rural) / rural reproduces the printed {year} difference %",
              diff - trend[f"urban_rural_diff_{year}_pct"], 0.5)   # printed as whole numbers

# ---------- report ---------------------------------------------------------------

print("\n" + "=" * 80)
for status, label, detail in results:
    show = detail if status != "PASS" or label.startswith("S") else ""
    print(f"{status:<7}{label}" + (f"\n         {show}" if show else ""))
print("=" * 80)
for area, issue in SOURCE_ISSUES.items():
    print(f"Documented source issue {area}: {issue['evidence']}")
counts = {s: sum(r[0] == s for r in results) for s in ("PASS", "WAIVED", "FAIL")}
print(f"\n{counts['PASS']} passed, {counts['WAIVED']} waived, {counts['FAIL']} failed")

# Machine-readable copy for the dashboard's governance panel.
summary = {
    "counts": counts,
    "reconciliation_checks": [{"status": s, "check": c, "detail": d}
                              for s, c, d in results if not c.startswith("hces_")],
    "source_issues": [{"area": f"{a[0]} {a[1]}", "evidence": i["evidence"]}
                      for a, i in SOURCE_ISSUES.items()],
}
(RAW / "_inspection_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
sys.exit(1 if counts["FAIL"] else 0)
