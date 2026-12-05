import CategoryMix from "../components/CategoryMix.jsx";
import ChartCard from "../components/ChartCard.jsx";
import FoodSplit from "../components/FoodSplit.jsx";
import GapQuadrant, { median } from "../components/GapQuadrant.jsx";
import StateSelect from "../components/StateSelect.jsx";
import { Card, Legend, ReliabilityBadge, TierChip } from "../components/ui.jsx";
import { inr, joinAnd, num, pct, ratio } from "../lib/format.js";
import { COLORS, TIER_COLORS } from "../lib/theme.js";

export default function MixView({ data, selected, onSelect }) {
  const { states, categories, stateByCode } = data;
  const st = stateByCode[selected];
  const india = states.india;

  // --- Food vs non-food takeaway -------------------------------------------
  const ruralDiff = st.rural.foodShare - india.rural.foodShare;
  const foodTakeaway =
    `In ${st.name}, food takes ${pct(st.rural.foodShare)} of the rural wallet and ${pct(st.urban.foodShare)} of the urban one ` +
    `(All-India: ${pct(india.rural.foodShare)} and ${pct(india.urban.foodShare)}). ` +
    (ruralDiff < 0
      ? `Rural food share is ${num(Math.abs(ruralDiff), 1)} points below the national level, leaving more room for non-food brands.`
      : `Rural food share is ${num(ruralDiff, 1)} points above the national level, so essentials and value packs come first.`);

  // --- Category groups -----------------------------------------------------
  const groupRows = categories.groups
    .map((g) => {
      const r = categories.byState[selected].Rural[g.name];
      const u = categories.byState[selected].Urban[g.name];
      return {
        group: g.name,
        rural: r,
        urban: u,
        ruralShare: (100 * r) / st.rural.mpce,
        urbanShare: (100 * u) / st.urban.mpce,
      };
    })
    .sort((a, b) => b.urban - a.urban);
  const widest = [...groupRows].sort((a, b) => b.urban - b.rural - (a.urban - a.rural))[0];
  const catchUp = (100 * st.rural.fmcgRs) / st.urban.fmcgRs;
  const mixTakeaway =
    `Each rural resident in ${st.name} spends ${inr(st.rural.fmcgRs)} a month on the FMCG basket (packaged food, personal and home care): ` +
    `${num(catchUp, 0)}% of the urban level of ${inr(st.urban.fmcgRs)}. ` +
    `The widest rupee gap is in ${widest.group.toLowerCase()} (urban ${inr(widest.urban)} vs rural ${inr(widest.rural)}).`;

  // --- Quadrant takeaway -------------------------------------------------
  const mx = median(states.states.map((s) => s.rural.mpce));
  const my = median(states.states.map((s) => s.gapIndex));
  const quadrant = (s) =>
    s.rural.mpce >= mx
      ? s.gapIndex >= my
        ? "affluent, urban-led"
        : "affluent & converged"
      : s.gapIndex >= my
        ? "urban-first"
        : "value-led, converged";
  const converged = states.states
    .filter((s) => quadrant(s) === "affluent & converged" && s.isMajor)
    .map((s) => s.name);
  const urbanFirst = states.states
    .filter((s) => quadrant(s) === "urban-first" && s.isMajor)
    .map((s) => s.name);
  const quadTakeaway =
    `${st.name} sits in the "${quadrant(st)}" quadrant (rural ${inr(st.rural.mpce)}, gap ${ratio(st.gapIndex)}). ` +
    `Among major states, ${joinAnd(converged.slice(0, 3))} can run one national premium range, while ` +
    `${joinAnd(urbanFirst.slice(0, 3))} need an urban-first launch with rural price packs.`;

  return (
    <div className="space-y-5">
      <Card className="flex flex-wrap items-center gap-x-5 gap-y-3 px-5 py-3.5">
        <StateSelect states={states.states} value={selected} onChange={onSelect} />
        <TierChip tier={st.tier} name={st.segment} />
        <span className="text-[13px] text-ink-3">
          Headroom <span className="tabular font-semibold text-ink">{num(st.headroom, 1)}</span>/100
        </span>
        <span className="flex items-center gap-1.5 text-[12px] text-ink-3">
          Rural <ReliabilityBadge level={st.rural.reliability} compact />
          Urban <ReliabilityBadge level={st.urban.reliability} compact />
        </span>
        {st.reliabilityNote ? <span className="text-[12px] text-bad">{st.reliabilityNote}</span> : null}
      </Card>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-5">
        <ChartCard
          className="xl:col-span-2"
          title="Food vs non-food share of spending"
          subtitle="Engel ratio: the lower the food share, the more room for discretionary categories"
          legend={
            <Legend
              items={[
                { label: "Rural food", color: COLORS.rural, shape: "square" },
                { label: "Rural non-food", color: COLORS.ruralSoft, shape: "square" },
                { label: "Urban food", color: COLORS.urban, shape: "square" },
                { label: "Urban non-food", color: COLORS.urbanSoft, shape: "square" },
              ]}
            />
          }
          takeaway={foodTakeaway}
        >
          <FoodSplit state={st} india={india} />
        </ChartCard>

        <ChartCard
          className="xl:col-span-3"
          title="Rural spending power vs urban gap"
          subtitle="Each dot is a State/UT, coloured by market tier. Click a dot to select it."
          legend={
            <Legend items={[1, 2, 3, 4].map((t) => ({ label: `Tier ${t}`, color: TIER_COLORS[t] }))} />
          }
          takeaway={quadTakeaway}
          table={{
            caption: "Rural MPCE and gap index by State/UT",
            columns: [
              { key: "name", label: "State/UT" },
              { key: "rural", label: "Rural MPCE", align: "right", format: inr },
              { key: "gap", label: "Urban ÷ rural", align: "right", format: (v) => ratio(v) },
              { key: "quadrant", label: "Quadrant" },
              { key: "tier", label: "Tier", align: "right" },
            ],
            rows: [...states.states]
              .sort((a, b) => b.rural.mpce - a.rural.mpce)
              .map((s) => ({ key: s.code, name: s.name, rural: s.rural.mpce, gap: s.gapIndex, quadrant: quadrant(s), tier: s.tier })),
          }}
        >
          <GapQuadrant states={states.states} selected={selected} onSelect={onSelect} />
        </ChartCard>
      </div>

      <ChartCard
        title={`Where the rupee goes in ${st.name}`}
        subtitle="Rupees per person per month across 13 category groups, rural vs urban"
        legend={
          <Legend
            items={[
              { label: "Rural", color: COLORS.rural },
              { label: "Urban", color: COLORS.urban },
            ]}
          />
        }
        takeaway={mixTakeaway}
        table={{
          caption: `Spending by category group in ${st.name}`,
          columns: [
            { key: "group", label: "Category group" },
            { key: "rural", label: "Rural", align: "right", format: inr },
            { key: "ruralShare", label: "Rural share", align: "right", format: (v) => pct(v) },
            { key: "urban", label: "Urban", align: "right", format: inr },
            { key: "urbanShare", label: "Urban share", align: "right", format: (v) => pct(v) },
          ],
          rows: groupRows.map((r) => ({ key: r.group, ...r })),
        }}
      >
        <CategoryMix rows={groupRows} />
      </ChartCard>
    </div>
  );
}
