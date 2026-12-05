r"""
02_kpi_and_segmentation.py  -  Phase 3: KPIs and market tiers

Reads analytics.v_state_sector_kpis (one row per State/UT x sector) and:

1. KPIs per State/UT
   - MPCE, rural and urban                       (Rs per person per month)
   - Rural-Urban Gap Index = Urban MPCE / Rural MPCE
   - Engel ratio = food share of spending (%), and its complement, non-food share
   - Discretionary share = durables + conveyance + consumer services + entertainment
2. Discretionary Growth Headroom Score (0-100), per sector, then per State/UT
   = average of three percentile ranks within the sector:
     non-food share, discretionary share, MPCE.
   Percentile ranks, not min-max: Sikkim and Chandigarh are real outliers and
   would squash everyone else on a min-max scale.
3. Segmentation: rule-based quartile tiers vs K-means (k = 2..6), compared by
   silhouette score. Decision rule, fixed before looking at results: keep the
   simpler quartile tiers unless K-means reaches "reasonable structure"
   (silhouette >= 0.50, Kaufman & Rousseeuw) with every cluster >= 3 States/UTs.
4. Writes analytics.state_market_segments and analytics.segmentation_diagnostics.

Run from the project root:
    .\.venv\Scripts\python.exe scripts\02_kpi_and_segmentation.py
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from sqlalchemy import text

from db_connection import get_engine

ROOT = Path(__file__).resolve().parent.parent
MODEL_VERSION = "v1.0-hces2023-24"
RANDOM_STATE = 42             # fixed seed: K-means gives the same clusters every run
SILHOUETTE_BAR = 0.50         # "reasonable structure" (Kaufman & Rousseeuw, 1990)
MIN_CLUSTER = 3

TIERS = {   # quartile tier -> (name, go-to-market strategy in plain English)
    1: ("Premium-ready",
        "Launch premium and discretionary ranges here first (personal-care upgrades, packaged "
        "snacks and beverages, small appliances). Lean on modern trade and e-commerce; "
        "rural buyers already behave like urban ones."),
    2: ("Aspirational growth",
        "Push trade-up: mid-premium packs, bundles and brand building in towns and villages. "
        "Deepen rural distribution, because rural wallets are close behind urban ones."),
    3: ("Value-to-mass",
        "Win with core mass brands at sharp price points (Rs 10-20 packs) and wide reach through "
        "wholesale and rural haats. Keep premium SKUs to the big cities."),
    4: ("Essentials-first",
        "Food still takes about half the wallet. Lead with staples and low-unit-price packs "
        "(sachets), win on availability rather than advertising, and track income growth "
        "for the next step up."),
}


def percentile_rank(s: pd.Series) -> pd.Series:
    """Same as SQL PERCENT_RANK(): (rank - 1) / (n - 1), ties share the lower rank."""
    return (s.rank(method="min") - 1) / (len(s) - 1)


def headroom(group: pd.DataFrame, weights=(1 / 3, 1 / 3, 1 / 3)) -> pd.Series:
    w_nf, w_disc, w_mpce = weights
    return 100 * (w_nf * percentile_rank(group["non_food_share_pct"])
                  + w_disc * percentile_rank(group["discretionary_share_pct"])
                  + w_mpce * percentile_rank(group["avg_mpce_rs"]))


def main() -> None:
    engine = get_engine()
    kpi = pd.read_sql("SELECT * FROM analytics.v_state_sector_kpis WHERE state_code <> 'IN'", engine)
    num = ["avg_mpce_rs", "food_share_pct", "non_food_share_pct", "discretionary_share_pct"]
    kpi[num] = kpi[num].astype(float)
    if len(kpi) != 72:
        raise SystemExit(f"Expected 72 State/UT x sector rows, got {len(kpi)}")

    # --- 2. Headroom score, per sector -------------------------------------
    kpi["headroom_score"] = kpi.groupby("sector", group_keys=False).apply(headroom)
    wide = kpi.pivot(index="state_code", columns="sector",
                     values=["avg_mpce_rs", "food_share_pct", "non_food_share_pct",
                             "discretionary_share_pct", "headroom_score", "reliability", "rse_pct"])
    wide.columns = [f"{c}_{s.lower()}" for c, s in wide.columns]
    seg = pd.DataFrame(index=wide.index)
    seg["rural_mpce_rs"] = wide["avg_mpce_rs_rural"]
    seg["urban_mpce_rs"] = wide["avg_mpce_rs_urban"]
    seg["gap_index"] = (wide["avg_mpce_rs_urban"] / wide["avg_mpce_rs_rural"]).round(3)
    seg["rural_food_share_pct"] = wide["food_share_pct_rural"]
    seg["urban_food_share_pct"] = wide["food_share_pct_urban"]
    seg["rural_headroom_score"] = wide["headroom_score_rural"].astype(float).round(1)
    seg["urban_headroom_score"] = wide["headroom_score_urban"].astype(float).round(1)
    # Equal weight to the rural and urban market: HCES gives no population split.
    seg["headroom_score"] = ((seg["rural_headroom_score"] + seg["urban_headroom_score"]) / 2).round(1)

    # Sensitivity: does the ranking survive different weights?
    print("Weight sensitivity of the state headroom ranking (Spearman rho vs equal weights):")
    top9 = set(seg["headroom_score"].nlargest(9).index)
    sensitivity = []
    for w in [(0.5, 0.25, 0.25), (0.25, 0.5, 0.25), (0.25, 0.25, 0.5)]:
        alt = (kpi.assign(s=kpi.groupby("sector", group_keys=False).apply(headroom, weights=w))
               .pivot(index="state_code", columns="sector", values="s").mean(axis=1)
               .reindex(seg.index))
        rho = seg["headroom_score"].corr(alt, method="spearman")
        overlap = len(top9 & set(alt.nlargest(9).index))
        sensitivity.append(dict(weight_non_food=w[0], weight_discretionary=w[1], weight_mpce=w[2],
                                spearman_rho=round(rho, 3), top_tier_overlap=overlap))
        print(f"  weights {w}: rho = {rho:.3f}, {overlap}/9 Tier-1 States/UTs unchanged")

    # --- 3a. Rule-based quartile tiers ---------------------------------------
    # rank(method='first') breaks ties so the four tiers hold exactly 9 States/UTs each.
    seg["quartile_tier"] = pd.qcut(seg["headroom_score"].rank(method="first"), 4,
                                   labels=[4, 3, 2, 1]).astype(int)

    # --- 3b. K-means on the same information the score uses -----------------
    features = pd.DataFrame({
        "log_mpce_rural": np.log(wide["avg_mpce_rs_rural"].astype(float)),
        "log_mpce_urban": np.log(wide["avg_mpce_rs_urban"].astype(float)),
        "non_food_share_rural": wide["non_food_share_pct_rural"].astype(float),
        "non_food_share_urban": wide["non_food_share_pct_urban"].astype(float),
        "discretionary_share_rural": wide["discretionary_share_pct_rural"].astype(float),
        "discretionary_share_urban": wide["discretionary_share_pct_urban"].astype(float),
    })
    X = StandardScaler().fit_transform(features)      # mean 0, sd 1: no feature dominates by unit

    diagnostics = []
    labels_by_k = {}
    for k in range(2, 7):
        km = KMeans(n_clusters=k, n_init=50, random_state=RANDOM_STATE).fit(X)
        labels_by_k[k] = km.labels_
        diagnostics.append(dict(model="kmeans", n_segments=k,
                                silhouette=round(silhouette_score(X, km.labels_), 4),
                                inertia=round(km.inertia_, 4),
                                min_segment_size=int(np.bincount(km.labels_).min())))
    rule_sil = round(silhouette_score(X, seg["quartile_tier"]), 4)
    diagnostics.append(dict(model="quartile_rule", n_segments=4, silhouette=rule_sil,
                            inertia=None, min_segment_size=int(seg["quartile_tier"].value_counts().min())))
    diag = pd.DataFrame(diagnostics)

    eligible = diag[(diag.model == "kmeans") & (diag.silhouette >= SILHOUETTE_BAR)
                    & (diag.min_segment_size >= MIN_CLUSTER)]
    if eligible.empty:
        chosen = ("quartile_rule", 4)
        best = diag[diag.model == "kmeans"].sort_values("silhouette", ascending=False).iloc[0]
        reason = (f"K-means found no strong natural groups (best silhouette {best.silhouette:.2f} "
                  f"at k={best.n_segments}, below {SILHOUETTE_BAR}); the transparent quartile rule "
                  f"is easier to explain and re-run.")
    else:
        top = eligible.sort_values("silhouette", ascending=False).iloc[0]
        chosen = ("kmeans", int(top.n_segments))
        reason = f"K-means k={top.n_segments} shows clear structure (silhouette {top.silhouette:.2f})."
    diag["is_chosen"] = [(m, n) == chosen for m, n in zip(diag.model, diag.n_segments)]
    diag["note"] = np.where(diag["is_chosen"], reason, None)
    diag.loc[diag.model == "quartile_rule", "note"] = diag.loc[diag.model == "quartile_rule", "note"].fillna(
        "Silhouette is low by design: tiers cut one composite score, not a natural cluster shape.")

    seg["kmeans_cluster"] = labels_by_k[4]            # kept for comparison with the 4 tiers
    ari = adjusted_rand_score(seg["quartile_tier"], seg["kmeans_cluster"])
    print("\nSegmentation candidates (same 6 standardised features):")
    print(diag[["model", "n_segments", "silhouette", "min_segment_size", "is_chosen"]].to_string(index=False))
    print(f"Agreement between quartile tiers and K-means k=4 (adjusted Rand index): {ari:.2f}")
    print(f"Decision: {reason}")

    if chosen[0] == "quartile_rule":
        seg["segment_name"] = seg["quartile_tier"].map(lambda t: TIERS[t][0])
        seg["gtm_strategy"] = seg["quartile_tier"].map(lambda t: TIERS[t][1])
        seg["segment_method"] = "quartile_rule"
    else:                                              # not reached with this data; kept for re-runs
        seg["segment_name"] = [f"Cluster {c}" for c in labels_by_k[chosen[1]]]
        seg["gtm_strategy"] = "See cluster profile in docs/EXECUTIVE_BRIEF.md"
        seg["segment_method"] = f"kmeans_k{chosen[1]}"

    def reliability_note(code: str) -> str | None:
        notes = [f"{s} estimate has RSE {wide.loc[code, f'rse_pct_{s.lower()}']:.1f}% (low precision)"
                 for s in ("Rural", "Urban") if wide.loc[code, f"reliability_{s.lower()}"] == "Low"]
        return "; ".join(notes) + " - treat its score as indicative." if notes else None

    seg["low_reliability_note"] = [reliability_note(c) for c in seg.index]
    seg["model_version"] = MODEL_VERSION
    seg = seg.reset_index()

    # --- 4. Write back -------------------------------------------------------
    with engine.begin() as conn:                       # one transaction: all or nothing
        conn.execute(text("DELETE FROM analytics.state_market_segments"))
        conn.execute(text("DELETE FROM analytics.segmentation_diagnostics"))
        conn.execute(text("DELETE FROM analytics.headroom_weight_sensitivity"))
    seg.to_sql("state_market_segments", engine, schema="analytics", if_exists="append",
               index=False, method="multi")
    pd.DataFrame(sensitivity).to_sql("headroom_weight_sensitivity", engine, schema="analytics",
                                     if_exists="append", index=False, method="multi")
    diag.to_sql("segmentation_diagnostics", engine, schema="analytics", if_exists="append",
                index=False, method="multi")
    out = ROOT / "data" / "processed"
    seg.to_csv(out / "state_market_segments.csv", index=False, encoding="utf-8")
    diag.to_csv(out / "segmentation_diagnostics.csv", index=False, encoding="utf-8")

    summary = pd.read_sql("""
        SELECT quartile_tier AS tier, segment_name, COUNT(*) AS states,
               ROUND(AVG(headroom_score), 1) AS avg_headroom,
               ROUND(AVG(rural_mpce_rs))     AS avg_rural_mpce,
               ROUND(AVG(urban_mpce_rs))     AS avg_urban_mpce,
               STRING_AGG(state_code, ', ' ORDER BY headroom_score DESC) AS members
        FROM analytics.state_market_segments
        GROUP BY quartile_tier, segment_name ORDER BY quartile_tier""", engine)
    print("\nWritten to analytics.state_market_segments:")
    print(summary.to_string(index=False))


if __name__ == "__main__":
    main()
