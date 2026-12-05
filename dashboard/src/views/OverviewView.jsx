import { useState } from "react";
import ChartCard from "../components/ChartCard.jsx";
import DumbbellChart from "../components/DumbbellChart.jsx";
import HeadroomRanking from "../components/HeadroomRanking.jsx";
import KpiCard from "../components/KpiCard.jsx";
import { Legend, Segmented } from "../components/ui.jsx";
import { inr, num, pct, ratio } from "../lib/format.js";
import { COLORS, TIER_COLORS } from "../lib/theme.js";

export default function OverviewView({ data, onPickState }) {
  const { overview, states } = data;
  const [scope, setScope] = useState("major");
  const [mode, setMode] = useState("combined");
  const rows = scope === "major" ? states.states.filter((s) => s.isMajor) : states.states;

  const ranked = [...states.states].sort((a, b) =>
    mode === "combined" ? b.headroom - a.headroom : b[mode].headroom - a[mode].headroom,
  );
  const headroomTakeaway =
    mode === "combined"
      ? overview.takeaways.headroom
      : `In ${mode} India, ${ranked[0].name} (${num(ranked[0][mode].headroom, 0)}) and ${ranked[1].name} (${num(
          ranked[1][mode].headroom,
          0,
        )}) lead, while ${ranked.at(-1).name} trails at ${num(ranked.at(-1)[mode].headroom, 0)}. ` +
        `Rural and urban are ranked separately because MoSPI does not publish the population split needed to merge them.`;

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {overview.kpis.map((k) => (
          <KpiCard key={k.id} kpi={k} />
        ))}
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-5">
        <ChartCard
          className="xl:col-span-3"
          title="Rural vs urban spend per person, by State/UT"
          subtitle="Average monthly per capita consumption expenditure (MPCE), 2023-24"
          controls={
            <Segmented
              label="Which States/UTs"
              value={scope}
              onChange={setScope}
              options={[
                { value: "major", label: "18 major states" },
                { value: "all", label: "All 36" },
              ]}
            />
          }
          legend={
            <Legend
              items={[
                { label: "Rural MPCE", color: COLORS.rural },
                { label: "Urban MPCE", color: COLORS.urban },
              ]}
            />
          }
          takeaway={overview.takeaways.mpceByState}
          table={{
            caption: "Rural and urban MPCE by State/UT",
            columns: [
              { key: "name", label: "State/UT" },
              { key: "rural", label: "Rural MPCE", align: "right", format: inr },
              { key: "urban", label: "Urban MPCE", align: "right", format: inr },
              { key: "gap", label: "Urban ÷ rural", align: "right", format: (v) => ratio(v) },
            ],
            rows: [...rows]
              .sort((a, b) => b.rural.mpce - a.rural.mpce)
              .map((s) => ({ key: s.code, name: s.name, rural: s.rural.mpce, urban: s.urban.mpce, gap: s.gapIndex })),
          }}
        >
          <DumbbellChart rows={rows} india={states.india} onSelect={onPickState} />
        </ChartCard>

        <ChartCard
          className="xl:col-span-2"
          title="Discretionary headroom: top and bottom 5"
          subtitle="Score 0–100: non-food share, durables & services share and MPCE, ranked within each sector"
          controls={
            <Segmented
              label="Score"
              value={mode}
              onChange={setMode}
              options={[
                { value: "combined", label: "Combined" },
                { value: "rural", label: "Rural" },
                { value: "urban", label: "Urban" },
              ]}
            />
          }
          legend={
            <Legend
              items={[1, 2, 3, 4].map((t) => ({ label: `Tier ${t}`, color: TIER_COLORS[t], shape: "square" }))}
            />
          }
          takeaway={headroomTakeaway}
          table={{
            caption: "Headroom score by State/UT",
            columns: [
              { key: "rank", label: "#", align: "right" },
              { key: "name", label: "State/UT" },
              { key: "score", label: "Score", align: "right", format: (v) => num(v, 1) },
              { key: "tier", label: "Tier", align: "right" },
              { key: "nonFood", label: "Non-food share", align: "right", format: (v) => pct(v) },
            ],
            rows: ranked.map((s, i) => ({
              key: s.code,
              rank: i + 1,
              name: s.name,
              score: mode === "combined" ? s.headroom : s[mode].headroom,
              tier: s.tier,
              nonFood: mode === "urban" ? s.urban.nonFoodShare : s.rural.nonFoodShare,
            })),
          }}
        >
          <HeadroomRanking states={states.states} mode={mode} onSelect={onPickState} />
        </ChartCard>
      </div>
    </div>
  );
}
