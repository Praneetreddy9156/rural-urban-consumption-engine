r"""
03_export_dashboard_json.py  -  Phase 3: PostgreSQL views -> static JSON

The dashboard is a static site on Vercel. It reads small JSON files instead of
calling a database, so there is no server to keep awake, no cold starts and
no credentials in the browser.

Writes to dashboard/public/data/:
    overview.json    4 headline KPI cards + chart takeaways
    states.json      36 States/UTs (+ All-India): KPIs, tiers, affluence, precision
    categories.json  spending by category, All-India items + 13 groups per State/UT
    segments.json    tier definitions, GTM strategy, model comparison
    governance.json  source, checks, audit log, constraints, completeness
    meta.json        generation time, row counts, file sizes

Every file is validated before it is written (counts, no NaN, totals add up).

Run from the project root:
    .\.venv\Scripts\python.exe scripts\03_export_dashboard_json.py
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
from sklearn.metrics import adjusted_rand_score

from db_connection import get_engine

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dashboard" / "public" / "data"
RAW = ROOT / "data" / "raw" / "extracted"
IST = timezone(timedelta(hours=5, minutes=30))
engine = get_engine()


def q(sql: str) -> pd.DataFrame:
    return pd.read_sql(sql, engine)


def num(x, digits: int = 2):
    """Plain JSON number (no numpy types, no NaN)."""
    if x is None or (isinstance(x, float) and math.isnan(x)) or pd.isna(x):
        return None
    return round(float(x), digits)


def inr(x) -> str:
    """Indian digit grouping for takeaway text: 261953 -> '2,61,953'."""
    s = str(int(round(float(x))))
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return ",".join(groups + [tail])


def join_and(items) -> str:
    """['A', 'B', 'C'] -> 'A, B and C'."""
    items = list(items)
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def check(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit(f"Export validation failed: {message}")


# ---------------------------------------------------------------------------
# states.json
# ---------------------------------------------------------------------------
def build_states() -> dict:
    k = q("SELECT * FROM analytics.v_state_sector_kpis")
    seg = q("SELECT * FROM analytics.v_state_market_segments")
    aff = q("SELECT * FROM analytics.v_q6_affluence_tiers")
    trend = q("SELECT * FROM analytics.fct_mpce_trend")
    gap = q("SELECT state_code, gap_index, urban_premium_pct FROM analytics.v_q1_rural_urban_gap")
    sector_headroom = {(r.state_code, "Rural"): r.rural_headroom_score for r in seg.itertuples()}
    sector_headroom |= {(r.state_code, "Urban"): r.urban_headroom_score for r in seg.itertuples()}

    def sector_block(code: str, sector: str) -> dict:
        r = k[(k.state_code == code) & (k.sector == sector)].iloc[0]
        a = aff[(aff.state_code == code) & (aff.sector == sector)].iloc[0]
        t = trend[(trend.state_code == code) & (trend.sector == sector)]
        return {
            "mpce": num(r.avg_mpce_rs, 0),
            "mpceWithImputation": num(r.avg_mpce_with_imputation_rs, 0),
            "ciLow": num(r.ci95_lower_rs, 0), "ciHigh": num(r.ci95_upper_rs, 0),
            "rse": num(r.rse_pct), "reliability": r.reliability,
            "households": int(r.sample_households),
            "foodShare": num(r.food_share_pct), "nonFoodShare": num(r.non_food_share_pct),
            "fmcgRs": num(r.fmcg_basket_rs, 0), "fmcgShare": num(r.fmcg_share_pct),
            "discretionaryShare": num(r.discretionary_share_pct),
            "indexVsIndia": num(r.mpce_index_vs_india, 1),
            "headroom": num(sector_headroom.get((code, sector)), 1),
            "mpce2022": num(t.mpce_2022_23_rs.iloc[0], 0) if len(t) else None,
            "growthPct": num(t.growth_pct.iloc[0]) if len(t) else None,
            "affluence": {"value": num(a.value_tier_mpce_rs, 0), "mass": num(a.mass_tier_mpce_rs, 0),
                          "premium": num(a.premium_tier_mpce_rs, 0),
                          "premiumToValue": num(a.premium_to_value_ratio)},
        }

    states = []
    for s in seg.sort_values("headroom_score", ascending=False).itertuples():
        g = gap[gap.state_code == s.state_code].iloc[0]
        states.append({
            "code": s.state_code, "name": s.state_name, "region": s.region,
            "areaType": s.area_type, "isMajor": bool(s.is_major_state),
            "tier": int(s.quartile_tier), "segment": s.segment_name,
            "kmeansCluster": int(s.kmeans_cluster),
            "headroom": num(s.headroom_score, 1),
            "gapIndex": num(g.gap_index, 3), "urbanPremiumPct": num(g.urban_premium_pct, 1),
            "reliabilityNote": s.low_reliability_note if isinstance(s.low_reliability_note, str) else None,
            "rural": sector_block(s.state_code, "Rural"),
            "urban": sector_block(s.state_code, "Urban"),
        })
    g = gap[gap.state_code == "IN"].iloc[0]
    india = {"code": "IN", "name": "All-India", "gapIndex": num(g.gap_index, 3),
             "urbanPremiumPct": num(g.urban_premium_pct, 1),
             "rural": sector_block("IN", "Rural"), "urban": sector_block("IN", "Urban")}

    check(len(states) == 36, f"expected 36 States/UTs, got {len(states)}")
    for st in states:
        for sec in ("rural", "urban"):
            b = st[sec]
            check(b["mpce"] and b["mpce"] > 0, f"{st['code']} {sec}: MPCE missing")
            check(b["ciLow"] <= b["mpce"] <= b["ciHigh"], f"{st['code']} {sec}: MPCE outside its CI")
            check(abs(b["foodShare"] + b["nonFoodShare"] - 100) <= 0.02, f"{st['code']} {sec}: shares")
            check(0 <= b["headroom"] <= 100, f"{st['code']} {sec}: headroom out of range")
    return {"states": states, "india": india}


# ---------------------------------------------------------------------------
# categories.json
# ---------------------------------------------------------------------------
GROUP_ORDER = ["Cereals & staples", "Dairy", "Fruits & vegetables", "Egg, fish & meat",
               "Packaged food & beverages", "Tobacco & intoxicants", "Fuel & light",
               "Personal & home care", "Health & education", "Transport & services",
               "Rent & taxes", "Clothing & footwear", "Durable goods"]


def build_categories(states: dict) -> dict:
    items = q("SELECT * FROM analytics.v_q4_category_rural_urban_mix ORDER BY under_index_rank")
    groups = q("SELECT * FROM analytics.v_q4_state_category_groups")
    check(sorted(groups.display_group.unique()) == sorted(GROUP_ORDER), "display groups changed")
    item_group = groups.drop_duplicates("display_group").set_index("display_group")["item_group"]

    by_state = {}
    for (code, sector), g in groups.groupby(["state_code", "sector"]):
        vals = g.set_index("display_group")["value_rs"].astype(float)
        by_state.setdefault(code, {})[sector] = {grp: num(vals.get(grp, 0.0), 2) for grp in GROUP_ORDER}

    # Group totals must add back to the published MPCE (Statement 1 rounds to whole rupees).
    mpce = {(s["code"], sec.title()): s[sec]["mpce"] for s in states["states"] for sec in ("rural", "urban")}
    mpce |= {("IN", "Rural"): states["india"]["rural"]["mpce"], ("IN", "Urban"): states["india"]["urban"]["mpce"]}
    for (code, sector), total in mpce.items():
        check(abs(sum(by_state[code][sector].values()) - total) <= 0.6,
              f"{code} {sector}: category groups do not add up to MPCE")

    india_items = [{
        "item": r.item_category, "group": r.display_group, "itemGroup": r.item_group,
        "rural": num(r.rural_rs), "urban": num(r.urban_rs),
        "ruralShare": num(r.rural_share_pct), "urbanShare": num(r.urban_share_pct),
        "ratio": num(r.urban_to_rural_ratio), "fmcg": bool(r.is_fmcg_basket),
        "discretionary": bool(r.is_discretionary),
    } for r in items.itertuples()]
    check(len(india_items) == 29, "expected 29 item categories")

    fmcg = items[items.is_fmcg_basket].sort_values("urban_to_rural_ratio", ascending=False).iloc[0]
    low = items.nsmallest(3, "urban_to_rural_ratio")
    top2 = items.head(2)
    takeaway = (
        f"Rural households spend {top2.iloc[0].urban_to_rural_ratio:.1f}x less on "
        f"{top2.iloc[0].item_category.lower()} and {top2.iloc[1].urban_to_rural_ratio:.1f}x less on "
        f"{top2.iloc[1].item_category.lower()} than urban ones, but nearly the same on "
        f"{join_and(low.item_category.str.lower())} (at most {low.urban_to_rural_ratio.max():.2f}x). "
        f"Among FMCG categories, {fmcg.item_category.lower()} shows the widest gap "
        f"({fmcg.urban_to_rural_ratio:.1f}x): the biggest rural catch-up opportunity for packaged goods.")
    return {"groups": [{"name": g, "itemGroup": item_group[g]} for g in GROUP_ORDER],
            "indiaItems": india_items, "byState": by_state, "takeaways": {"indiaItems": takeaway}}


# ---------------------------------------------------------------------------
# segments.json
# ---------------------------------------------------------------------------
def build_segments() -> dict:
    seg = q("SELECT * FROM analytics.v_state_market_segments")
    diag = q("SELECT * FROM analytics.segmentation_diagnostics ORDER BY model, n_segments")
    sens = q("SELECT * FROM analytics.headroom_weight_sensitivity")
    tiers = []
    for tier, g in seg.groupby("quartile_tier"):
        g = g.sort_values("headroom_score", ascending=False)
        tiers.append({
            "tier": int(tier), "name": g.segment_name.iloc[0], "gtm": g.gtm_strategy.iloc[0],
            "members": g.state_code.tolist(),
            "avgHeadroom": num(g.headroom_score.mean(), 1),
            "avgRuralMpce": num(g.rural_mpce_rs.mean(), 0), "avgUrbanMpce": num(g.urban_mpce_rs.mean(), 0),
            "avgRuralFoodShare": num(g.rural_food_share_pct.mean(), 1),
            "avgGapIndex": num(g.gap_index.mean(), 2),
            "scoreRange": [num(g.headroom_score.min(), 1), num(g.headroom_score.max(), 1)],
        })
    check(len(tiers) == 4 and all(len(t["members"]) == 9 for t in tiers), "tiers must be 4 x 9")
    chosen = diag[diag.is_chosen].iloc[0]
    km = diag[diag.model == "kmeans"]
    best = km.sort_values("silhouette", ascending=False).iloc[0]
    ari = adjusted_rand_score(seg.quartile_tier, seg.kmeans_cluster)
    t1, t4 = tiers[0], tiers[3]
    takeaway = (
        f"Tier 1 averages a headroom score of {t1['avgHeadroom']} against {t4['avgHeadroom']} for Tier 4, "
        f"where food still takes {t4['avgRuralFoodShare']}% of the rural wallet. "
        f"K-means found no strong natural clusters (best silhouette {best.silhouette:.2f}), so the tiers use a "
        f"transparent quartile rule that holds up under different weights "
        f"(Spearman rho of at least {sens.spearman_rho.min():.2f}).")
    return {
        "tiers": tiers,
        "method": {
            "chosen": chosen.model, "decision": chosen.note, "silhouetteBar": 0.5,
            "agreementAri": num(ari, 2),
            "diagnostics": [{"model": r.model, "k": int(r.n_segments), "silhouette": num(r.silhouette, 3),
                             "minSize": int(r.min_segment_size), "chosen": bool(r.is_chosen)}
                            for r in diag.itertuples()],
            "sensitivity": [{"weights": [num(r.weight_non_food), num(r.weight_discretionary),
                                         num(r.weight_mpce)],
                             "rho": num(r.spearman_rho, 3), "top9Overlap": int(r.top_tier_overlap)}
                            for r in sens.itertuples()],
        },
        "takeaways": {"tiers": takeaway},
    }


# ---------------------------------------------------------------------------
# overview.json
# ---------------------------------------------------------------------------
def build_overview(st: dict) -> dict:
    india, states = st["india"], pd.json_normalize(st["states"])
    r, u = india["rural"], india["urban"]
    gap_2022 = u["mpce2022"] / r["mpce2022"]
    kpis = [
        {"id": "rural_mpce", "label": "Rural MPCE", "value": r["mpce"], "format": "inr",
         "subtitle": "Average spend per person per month, rural India",
         "delta": {"value": r["growthPct"], "format": "pct", "direction": "up",
                   "text": f"vs 2022-23 (₹{inr(r['mpce2022'])})"}},
        {"id": "urban_mpce", "label": "Urban MPCE", "value": u["mpce"], "format": "inr",
         "subtitle": "Average spend per person per month, urban India",
         "delta": {"value": u["growthPct"], "format": "pct", "direction": "up",
                   "text": f"vs 2022-23 (₹{inr(u['mpce2022'])})"}},
        {"id": "gap_index", "label": "Urban-to-rural gap", "value": india["gapIndex"], "format": "ratio",
         "subtitle": f"Urban households spend {india['urbanPremiumPct']:.0f}% more per person",
         "delta": {"value": num(india["gapIndex"] - gap_2022, 3), "format": "ratio", "direction": "down",
                   "text": f"from {gap_2022:.2f}x in 2022-23: rural is catching up"}},
        {"id": "rural_food_share", "label": "Rural food share", "value": r["foodShare"], "format": "pct",
         "subtitle": "Share of the rural wallet spent on food (Engel ratio)",
         "delta": {"value": num(r["foodShare"] - u["foodShare"]), "format": "pts", "direction": "up",
                   "text": f"above urban ({u['foodShare']:.1f}%)"}},
    ]
    top_r = states.loc[states["rural.mpce"].idxmax()]
    low_r = states.loc[states["rural.mpce"].idxmin()]
    min_gap = states.loc[states["gapIndex"].idxmin()]
    max_gap = states.loc[states["gapIndex"].idxmax()]
    head = states.sort_values("headroom", ascending=False)
    mpce_takeaway = (
        f"{top_r['name']} leads rural spending at ₹{inr(top_r['rural.mpce'])} per person a month, "
        f"{top_r['rural.mpce'] / r['mpce']:.1f}x the national rural average; {low_r['name']} is lowest at "
        f"₹{inr(low_r['rural.mpce'])}. Urban households outspend rural ones in every State/UT, but the gap "
        f"runs from {min_gap['gapIndex']:.2f}x in {min_gap['name']} to {max_gap['gapIndex']:.2f}x in {max_gap['name']}.")
    top3, bottom3 = head.head(3), head.tail(3).iloc[::-1]
    headroom_takeaway = (
        f"{join_and(top3['name'])} have the most wallet room for non-essentials "
        f"(scores {join_and(f'{v:.0f}' for v in top3['headroom'])} out of 100): low food shares and high "
        f"discretionary spend. {join_and(bottom3['name'])} have the least, with food still taking "
        f"{bottom3['rural.foodShare'].mean():.0f}% of the rural wallet.")
    return {"kpis": kpis, "takeaways": {"mpceByState": mpce_takeaway, "headroom": headroom_takeaway}}


# ---------------------------------------------------------------------------
# governance.json
# ---------------------------------------------------------------------------
def build_governance(manifest: dict) -> dict:
    inspection = json.loads((RAW / "_inspection_summary.json").read_text(encoding="utf-8"))
    audit = q("SELECT * FROM analytics.v_dq_latest_run ORDER BY audit_id")
    cons = q("""
        SELECT c.contype, COUNT(*) AS n
        FROM pg_constraint c JOIN pg_namespace n ON n.oid = c.connamespace
        WHERE n.nspname IN ('raw', 'analytics') GROUP BY c.contype""")
    names = {"p": "primaryKeys", "f": "foreignKeys", "c": "checks", "u": "unique", "n": "notNull"}
    constraints = {names.get(t, t): int(n) for t, n in zip(cons.contype, cons.n)}
    objects = q("""
        SELECT
          (SELECT COUNT(*) FROM pg_tables  WHERE schemaname IN ('raw','analytics')) AS tables,
          (SELECT COUNT(*) FROM pg_views   WHERE schemaname IN ('raw','analytics')) AS views,
          (SELECT COUNT(*) FROM pg_indexes WHERE schemaname IN ('raw','analytics')) AS indexes""").iloc[0]
    cells = q("""
        SELECT COUNT(*) * 2 AS cells,
               COUNT(value_rs_30d) + COUNT(share_pct) AS filled
        FROM analytics.fct_item_spend""").iloc[0]
    other_cells = q("""
        SELECT (SELECT COUNT(*) FROM analytics.fct_mpce) * 8
             + (SELECT COUNT(*) FROM analytics.fct_mpce_fractile) * 2
             + (SELECT COUNT(*) FROM analytics.fct_mpce_trend) * 2 AS cells""").iloc[0].cells
    total_cells = int(cells.cells + other_cells)
    filled = int(cells.filled + other_cells)       # these tables are NOT NULL by constraint
    rel = q("""SELECT m.state_code, s.state_name, m.sector, m.rse_pct, m.reliability, m.sample_households
               FROM analytics.fct_mpce m JOIN analytics.dim_state s USING (state_code)
               WHERE m.state_code <> 'IN' ORDER BY m.rse_pct DESC""")
    rows = q("""
        SELECT 'raw' AS layer, relname AS name, n_live_tup AS approx FROM pg_stat_user_tables
        WHERE schemaname = 'raw' ORDER BY relname""")
    sample = q("SELECT SUM(sample_households) AS hh FROM analytics.fct_mpce WHERE state_code = 'IN'").iloc[0].hh

    check(inspection["counts"]["FAIL"] == 0, "inspection has failures")
    check((audit.status == "FAIL").sum() == 0, "audit log has failures")
    return {
        "source": {
            "title": "Survey on Household Consumption Expenditure: 2023-24",
            "publisher": "National Statistics Office, Ministry of Statistics & Programme Implementation (MoSPI)",
            "report": "NSS Report No. 592", "fieldwork": "August 2023 - July 2024",
            "url": manifest["source_url"], "sha256": manifest["pdf_sha256"],
            "pages": manifest["pdf_pages_used"], "extractedAtUtc": manifest["extracted_at_utc"],
            "sampleHouseholds": int(sample), "licenceNote": "Government of India open publication; cite MoSPI.",
        },
        "inspection": {"passed": inspection["counts"]["PASS"], "waived": inspection["counts"]["WAIVED"],
                       "failed": inspection["counts"]["FAIL"], "checks": inspection["reconciliation_checks"],
                       "sourceIssues": inspection["source_issues"]},
        "audit": {"runId": audit.run_id.iloc[0],
                  "entries": [{"area": a.check_area, "check": a.check_name, "table": a.table_name,
                               "before": num(a.before_value, 4), "after": num(a.after_value, 4),
                               "status": a.status, "action": a.action} for a in audit.itertuples()]},
        "database": {"engine": "PostgreSQL 18", "schemas": ["raw", "analytics"],
                     "tables": int(objects.tables), "views": int(objects.views),
                     "indexes": int(objects.indexes), "constraints": constraints},
        "completeness": {"cells": total_cells, "filled": filled,
                         "pct": num(100 * filled / total_cells, 2),
                         "note": "The only blanks are 23 item cells printed as '-' (no sample reported); "
                                 "they stay blank and are never filled with zero."},
        "reliability": [{"code": r.state_code, "name": r.state_name, "sector": r.sector,
                         "rse": num(r.rse_pct), "reliability": r.reliability,
                         "households": int(r.sample_households)} for r in rel.itertuples()],
        "rawTables": [{"name": r.name} for r in rows.itertuples()],
    }


def write(name: str, payload: dict) -> int:
    text = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    (OUT / name).write_text(text, encoding="utf-8")
    json.loads((OUT / name).read_text(encoding="utf-8"))          # re-read: valid JSON on disk
    size = (OUT / name).stat().st_size
    print(f"  {name:<16} {size / 1024:6.1f} KB")
    return size


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((RAW / "_manifest.json").read_text(encoding="utf-8"))
    states = build_states()
    payloads = {
        "overview.json": build_overview(states),
        "states.json": states,
        "categories.json": build_categories(states),
        "segments.json": build_segments(),
        "governance.json": build_governance(manifest),
    }
    print(f"Writing validated JSON to {OUT}:")
    sizes = {name: write(name, p) for name, p in payloads.items()}
    meta = {"generatedAt": datetime.now(IST).isoformat(timespec="seconds"),
            "pipelineVersion": "1.0.0", "source": "MoSPI HCES 2023-24 (NSS Report No. 592)",
            "files": {n: {"bytes": s} for n, s in sizes.items()},
            "rowCounts": manifest["row_counts"]}
    write("meta.json", meta)


if __name__ == "__main__":
    main()
