import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AXIS_TICK, COLORS } from "../lib/theme.js";
import { inr, inrTick, pct } from "../lib/format.js";
import { useElementWidth } from "../lib/useElementWidth.js";
import { TooltipBody } from "./Tooltip.jsx";

function CategoryTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  const row = payload[0].payload;
  return (
    <TooltipBody
      title={label}
      rows={[
        { label: "Rural", value: `${inr(row.rural)} · ${pct(row.ruralShare)}`, color: COLORS.rural },
        { label: "Urban", value: `${inr(row.urban)} · ${pct(row.urbanShare)}`, color: COLORS.urban },
      ]}
      note="Rupees per person per month, and share of total spending."
    />
  );
}

// Paired horizontal bars: rupees per person per month in 13 category groups.
export default function CategoryMix({ rows }) {
  const [ref, width] = useElementWidth();
  const narrow = width > 0 && width < 520;
  const height = rows.length * 34 + 40;
  return (
    <div ref={ref} style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 24, bottom: 4, left: 8 }} barGap={2}>
          <CartesianGrid horizontal={false} stroke={COLORS.grid} />
          <XAxis
            type="number"
            tickFormatter={inrTick}
            tick={AXIS_TICK}
            axisLine={{ stroke: COLORS.axis }}
            tickLine={false}
          />
          <YAxis
            type="category"
            dataKey="group"
            width={narrow ? 118 : 170}
            tick={{ ...AXIS_TICK, fill: COLORS.ink2, fontSize: narrow ? 11 : 12 }}
            axisLine={false}
            tickLine={false}
            interval={0}
          />
          <Tooltip content={<CategoryTooltip />} cursor={{ fill: "#f1f5f9" }} />
          <Bar dataKey="rural" name="Rural" fill={COLORS.rural} barSize={10} radius={[0, 4, 4, 0]} isAnimationActive={false} />
          <Bar dataKey="urban" name="Urban" fill={COLORS.urban} barSize={10} radius={[0, 4, 4, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
