import {
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AXIS_TICK, COLORS, TIER_COLORS } from "../lib/theme.js";
import { inr, inrTick, num, ratio } from "../lib/format.js";
import { TooltipBody } from "./Tooltip.jsx";

export const median = (values) => {
  const s = [...values].sort((a, b) => a - b);
  const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

function PointTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <TooltipBody
      title={`${d.name} · Tier ${d.tier}`}
      rows={[
        { label: "Rural MPCE", value: inr(d.x), color: COLORS.rural },
        { label: "Urban MPCE", value: inr(d.urban), color: COLORS.urban },
        { label: "Urban ÷ rural", value: ratio(d.y) },
        { label: "Headroom score", value: `${num(d.headroom, 1)} / 100` },
      ]}
      note="Click a point to select this State/UT."
    />
  );
}

// Quadrant scatter: rural spending power (x) vs urban-rural gap (y).
// Median lines split the 36 States/UTs into four go-to-market situations.
export default function GapQuadrant({ states, selected, onSelect }) {
  const data = states.map((s) => ({
    code: s.code,
    name: s.name,
    x: s.rural.mpce,
    y: s.gapIndex,
    urban: s.urban.mpce,
    tier: s.tier,
    headroom: s.headroom,
  }));
  const mx = median(data.map((d) => d.x));
  const my = median(data.map((d) => d.y));

  const renderPoint = ({ cx, cy, payload }) => {
    if (cx == null || cy == null) return null;
    const isSel = payload.code === selected;
    const labelLeft = payload.x > 7000;     // right part of the plot: put the label on the left
    return (
      <g
        onClick={() => onSelect?.(payload.code)}
        style={{ cursor: "pointer" }}
        role="button"
        aria-label={`${payload.name}: rural ${inr(payload.x)}, gap ${ratio(payload.y)}`}
      >
        <circle cx={cx} cy={cy} r={12} fill="transparent" />
        <circle
          cx={cx}
          cy={cy}
          r={isSel ? 7 : 5}
          fill={TIER_COLORS[payload.tier]}
          stroke={isSel ? COLORS.ink : COLORS.surface}
          strokeWidth={2}
        />
        {isSel ? (
          <text
            x={labelLeft ? cx - 12 : cx + 12}
            y={cy + 4}
            textAnchor={labelLeft ? "end" : "start"}
            fontSize={12}
            fontWeight={600}
            fill={COLORS.ink}
            paintOrder="stroke"
            stroke={COLORS.surface}
            strokeWidth={4}
          >
            {payload.name}
          </text>
        ) : null}
      </g>
    );
  };

  // Draw the selected point last so its ring and label sit on top.
  const ordered = [...data].sort((a, b) => (a.code === selected) - (b.code === selected));

  return (
    <div>
      <div className="h-[340px]">
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 12, right: 20, bottom: 24, left: 4 }}>
            <CartesianGrid stroke={COLORS.grid} />
            <XAxis
              type="number"
              dataKey="x"
              name="Rural MPCE"
              domain={[2000, 10000]}
              ticks={[2000, 4000, 6000, 8000, 10000]}
              tickFormatter={inrTick}
              tick={AXIS_TICK}
              axisLine={{ stroke: COLORS.axis }}
              tickLine={false}
              label={{ value: "Rural MPCE (rupees per person per month)", position: "insideBottom", offset: -14, fill: COLORS.ink3, fontSize: 12 }}
            />
            <YAxis
              type="number"
              dataKey="y"
              name="Urban ÷ rural"
              domain={[0.9, 2.1]}
              ticks={[1, 1.25, 1.5, 1.75, 2]}
              tickFormatter={(v) => ratio(v, 2)}
              tick={AXIS_TICK}
              axisLine={false}
              tickLine={false}
              width={52}
            />
            <ReferenceLine x={mx} stroke={COLORS.axis} strokeWidth={1} />
            <ReferenceLine y={my} stroke={COLORS.axis} strokeWidth={1} />
            <Tooltip content={<PointTooltip />} cursor={false} />
            <Scatter data={ordered} shape={renderPoint} isAnimationActive={false} />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <dl className="mt-2 grid grid-cols-2 gap-2 text-[12px] leading-snug">
        <div className="rounded-md bg-canvas px-2.5 py-2">
          <dt className="font-semibold text-ink">↖ Urban-first</dt>
          <dd className="text-ink-3">Lower rural spend, wide gap: launch in cities, follow with rural packs.</dd>
        </div>
        <div className="rounded-md bg-canvas px-2.5 py-2">
          <dt className="font-semibold text-ink">↗ Affluent, urban-led</dt>
          <dd className="text-ink-3">Strong rural spend, still a wide gap: premium works in both, faster in cities.</dd>
        </div>
        <div className="rounded-md bg-canvas px-2.5 py-2">
          <dt className="font-semibold text-ink">↙ Value-led, converged</dt>
          <dd className="text-ink-3">Lower spend, narrow gap: one value range for town and village.</dd>
        </div>
        <div className="rounded-md bg-canvas px-2.5 py-2">
          <dt className="font-semibold text-ink">↘ Affluent &amp; converged</dt>
          <dd className="text-ink-3">High rural spend, narrow gap: one national premium range.</dd>
        </div>
      </dl>
      <p className="mt-2 text-[11px] text-ink-3">
        Grey lines are the medians across 36 States/UTs: rural MPCE {inr(mx)}, gap {ratio(my)}.
      </p>
    </div>
  );
}
