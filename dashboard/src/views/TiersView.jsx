import { useState } from "react";
import { ShieldCheck } from "lucide-react";
import AffluenceChart, { affluenceRows } from "../components/AffluenceChart.jsx";
import ChartCard from "../components/ChartCard.jsx";
import ModelComparison, { silhouetteRows } from "../components/ModelComparison.jsx";
import StateSelect from "../components/StateSelect.jsx";
import { Card, Legend, ReliabilityBadge } from "../components/ui.jsx";
import { inr, num, pct, ratio } from "../lib/format.js";
import { COLORS, TIER_COLORS } from "../lib/theme.js";

function TierCard({ tier, active, onClick }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={active}
      className={`rounded-xl border bg-card p-4 text-left transition-shadow focus-visible:outline-2 focus-visible:outline-urban ${
        active ? "border-ink shadow-md" : "border-line hover:shadow-sm"
      }`}
    >
      <div className="flex items-center gap-2">
        <span aria-hidden="true" className="h-3 w-3 rounded-[3px]" style={{ background: TIER_COLORS[tier.tier] }} />
        <span className="text-xs font-semibold uppercase tracking-wide text-ink-3">Tier {tier.tier}</span>
      </div>
      <p className="mt-1.5 text-[15px] font-semibold text-ink">{tier.name}</p>
      <p className="mt-2 text-[12px] text-ink-3">
        {tier.members.length} States/UTs · score {num(tier.scoreRange[0], 0)}–{num(tier.scoreRange[1], 0)}
      </p>
      <dl className="mt-3 grid grid-cols-2 gap-2 text-[12px]">
        <div>
          <dt className="text-ink-3">Avg rural MPCE</dt>
          <dd className="tabular font-semibold text-ink">{inr(tier.avgRuralMpce)}</dd>
        </div>
        <div>
          <dt className="text-ink-3">Rural food share</dt>
          <dd className="tabular font-semibold text-ink">{pct(tier.avgRuralFoodShare)}</dd>
        </div>
      </dl>
    </button>
  );
}

export default function TiersView({ data, selected, onSelect, onOpenGovernance }) {
  const { segments, stateByCode, governance } = data;
  const [activeTier, setActiveTier] = useState(stateByCode[selected]?.tier ?? 1);
  const tier = segments.tiers.find((t) => t.tier === activeTier);
  const members = tier.members.map((c) => stateByCode[c]);
  const st = stateByCode[selected];
  const best = segments.method.diagnostics.filter((d) => d.model === "kmeans").sort((a, b) => b.silhouette - a.silhouette)[0];
  const minRho = Math.min(...segments.method.sensitivity.map((s) => s.rho));

  const aff = st.rural.affluence;
  const affTakeaway =
    `In rural ${st.name}, the richest 20% spend ${inr(aff.premium)} per person a month, ${ratio(aff.premiumToValue, 1)} the poorest 40% ` +
    `(${inr(aff.value)}); in urban areas the multiple is ${ratio(st.urban.affluence.premiumToValue, 1)}. ` +
    `A wide multiple means a premium pool worth a separate range; a narrow one favours a single mass offer.`;

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {segments.tiers.map((t) => (
          <TierCard key={t.tier} tier={t} active={t.tier === activeTier} onClick={() => setActiveTier(t.tier)} />
        ))}
      </div>

      <ChartCard
        title={`Tier ${tier.tier} · ${tier.name}`}
        subtitle="Members ranked by headroom score. Select a State/UT to see its household affluence below."
        takeaway={segments.takeaways.tiers}
      >
        <div className="mb-4 rounded-lg border border-line px-4 py-3">
          <p className="text-xs font-semibold uppercase tracking-wide text-ink-3">Go-to-market strategy</p>
          <p className="mt-1 text-[13px] leading-relaxed text-ink">{tier.gtm}</p>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] border-collapse text-left text-[13px]">
            <thead className="text-xs text-ink-3">
              <tr className="border-b border-line">
                <th scope="col" className="py-2 pr-3 font-medium">State/UT</th>
                <th scope="col" className="py-2 pr-3 font-medium">Headroom score</th>
                <th scope="col" className="py-2 pr-3 text-right font-medium">Rural MPCE</th>
                <th scope="col" className="py-2 pr-3 text-right font-medium">Urban MPCE</th>
                <th scope="col" className="py-2 pr-3 text-right font-medium">Urban ÷ rural</th>
                <th scope="col" className="py-2 pr-3 text-right font-medium">Rural food share</th>
                <th scope="col" className="py-2 font-medium">Precision</th>
              </tr>
            </thead>
            <tbody>
              {members.map((m) => {
                const weakest = m.rural.rse >= m.urban.rse ? m.rural : m.urban;
                return (
                  <tr
                    key={m.code}
                    onClick={() => onSelect(m.code)}
                    className={`cursor-pointer border-b border-line last:border-0 hover:bg-canvas ${m.code === selected ? "bg-canvas" : ""}`}
                  >
                    <td className="py-2 pr-3">
                      <button
                        type="button"
                        onClick={() => onSelect(m.code)}
                        className="font-medium text-ink hover:underline focus-visible:outline-2 focus-visible:outline-urban"
                      >
                        {m.name}
                      </button>
                    </td>
                    <td className="py-2 pr-3">
                      <span className="flex items-center gap-2">
                        <span className="h-2.5 w-28 rounded-r-[4px] bg-grid">
                          <span
                            className="block h-2.5 rounded-r-[4px]"
                            style={{ width: `${m.headroom}%`, background: TIER_COLORS[m.tier] }}
                          />
                        </span>
                        <span className="tabular text-xs font-semibold">{num(m.headroom, 1)}</span>
                      </span>
                    </td>
                    <td className="tabular py-2 pr-3 text-right">{inr(m.rural.mpce)}</td>
                    <td className="tabular py-2 pr-3 text-right">{inr(m.urban.mpce)}</td>
                    <td className="tabular py-2 pr-3 text-right">{ratio(m.gapIndex)}</td>
                    <td className="tabular py-2 pr-3 text-right">{pct(m.rural.foodShare)}</td>
                    <td className="py-2">
                      <ReliabilityBadge level={weakest.reliability} compact />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </ChartCard>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-5">
        <ChartCard
          className="xl:col-span-3"
          title={`Household affluence tiers in ${st.name}`}
          subtitle="Average MPCE of the poorest 40% (Value), middle 40% (Mass) and richest 20% (Premium) of persons"
          controls={<StateSelect id="affluence-state" states={data.states.states} value={selected} onChange={onSelect} />}
          legend={
            <Legend
              items={[
                { label: "Rural", color: COLORS.rural },
                { label: "Urban", color: COLORS.urban },
              ]}
            />
          }
          takeaway={affTakeaway}
          table={{
            caption: `Household affluence tiers in ${st.name}`,
            columns: [
              { key: "name", label: "Household tier" },
              { key: "rural", label: "Rural MPCE", align: "right", format: inr },
              { key: "urban", label: "Urban MPCE", align: "right", format: inr },
            ],
            rows: affluenceRows(st).map((r) => ({ key: r.key, ...r })),
          }}
        >
          <AffluenceChart state={st} />
        </ChartCard>

        <ChartCard
          className="xl:col-span-2"
          title="Why transparent tiers, not K-means clusters?"
          subtitle="K-means silhouette score by number of clusters (six standardised features)"
          takeaway={`K-means peaks at a silhouette of ${num(best.silhouette, 2)} (k=${best.k}), below the 0.50 mark for clear natural groups, and agrees only loosely with the tiers (adjusted Rand ${num(segments.method.agreementAri, 2)}). The quartile rule gives equal, explainable tiers whose ranking barely moves under other weights (Spearman ≥ ${num(minRho, 2)}).`}
          table={{
            caption: "Segmentation diagnostics",
            columns: [
              { key: "label", label: "Model" },
              { key: "silhouette", label: "Silhouette", align: "right", format: (v) => num(v, 3) },
              { key: "minSize", label: "Smallest group", align: "right" },
              { key: "chosen", label: "Chosen", format: (v) => (v ? "Yes" : "No") },
            ],
            rows: silhouetteRows(segments.method.diagnostics).map((r) => ({ key: r.label, ...r })),
          }}
        >
          <ModelComparison diagnostics={segments.method.diagnostics} />
        </ChartCard>
      </div>

      <Card className="flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex items-start gap-3">
          <ShieldCheck size={22} className="mt-0.5 shrink-0 text-good" aria-hidden="true" />
          <div>
            <h2 className="text-[15px] font-semibold text-ink">Data quality &amp; governance</h2>
            <p className="mt-0.5 text-[13px] text-ink-2">
              {governance.inspection.passed} reconciliation and contract checks passed, {governance.inspection.waived} waived for a
              documented ₹0.10 typo in the source, {governance.inspection.failed} failed ·{" "}
              {governance.database.constraints.checks} PostgreSQL CHECK constraints · {num(governance.completeness.pct, 2)}% of cells
              filled · source: MoSPI NSS Report No. 592.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onOpenGovernance}
          className="rounded-lg border border-line bg-card px-3.5 py-2 text-[13px] font-medium text-ink hover:bg-canvas focus-visible:outline-2 focus-visible:outline-urban"
        >
          View checks &amp; cleaning log
        </button>
      </Card>
    </div>
  );
}
