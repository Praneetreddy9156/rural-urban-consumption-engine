import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AXIS_TICK, COLORS } from "../lib/theme.js";
import { inr, inrTick } from "../lib/format.js";
import { TooltipBody } from "./Tooltip.jsx";

const TIERS = [
  { key: "value", label: "Value", hint: "poorest 40%" },
  { key: "mass", label: "Mass", hint: "middle 40%" },
  { key: "premium", label: "Premium", hint: "richest 20%" },
];

function AffluenceTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <TooltipBody
      title={`${d.label} households (${d.hint})`}
      rows={[
        { label: "Rural", value: inr(d.rural), color: COLORS.rural },
        { label: "Urban", value: inr(d.urban), color: COLORS.urban },
      ]}
      note="Average MPCE of persons in this slice of the State/UT's own distribution."
    />
  );
}

export const affluenceRows = (state) =>
  TIERS.map((t) => ({
    ...t,
    name: `${t.label} (${t.hint})`,
    rural: state.rural.affluence[t.key],
    urban: state.urban.affluence[t.key],
  }));

// Household affluence tiers: Value / Mass / Premium, rural vs urban.
export default function AffluenceChart({ state }) {
  const rows = affluenceRows(state);
  return (
    <div className="h-[260px]">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 8, right: 8, bottom: 4, left: 4 }} barGap={2}>
          <CartesianGrid vertical={false} stroke={COLORS.grid} />
          <XAxis dataKey="label" tick={{ ...AXIS_TICK, fill: COLORS.ink2 }} axisLine={{ stroke: COLORS.axis }} tickLine={false} interval={0} />
          <YAxis tickFormatter={inrTick} tick={AXIS_TICK} axisLine={false} tickLine={false} width={64} />
          <Tooltip content={<AffluenceTooltip />} cursor={{ fill: "#f1f5f9" }} />
          <Bar dataKey="rural" name="Rural" fill={COLORS.rural} barSize={22} radius={[4, 4, 0, 0]} isAnimationActive={false} />
          <Bar dataKey="urban" name="Urban" fill={COLORS.urban} barSize={22} radius={[4, 4, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
