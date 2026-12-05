import { Bar, BarChart, CartesianGrid, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { AXIS_TICK, COLORS } from "../lib/theme.js";
import { num } from "../lib/format.js";
import { TooltipBody } from "./Tooltip.jsx";

const BAR = "#94a3b8"; // single neutral series: no legend needed, the title names it

function SilhouetteTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  return (
    <TooltipBody
      title={d.label}
      rows={[
        { label: "Silhouette", value: num(d.silhouette, 3) },
        { label: "Smallest cluster", value: `${d.minSize} States/UTs` },
      ]}
      note="Below 0.50 the clusters overlap: no strong natural groups."
    />
  );
}

export const silhouetteRows = (diagnostics) =>
  diagnostics.map((d) => ({
    ...d,
    label: d.model === "kmeans" ? `K-means k=${d.k}` : "Quartile tiers (rule)",
    tick: d.model === "kmeans" ? `k=${d.k}` : "rule",
  }));

// K-means silhouette for k = 2..6 against the 0.50 "clear natural groups" bar.
// The quartile rule is not a clustering, so it is reported in the table view only.
export default function ModelComparison({ diagnostics }) {
  const rows = silhouetteRows(diagnostics.filter((d) => d.model === "kmeans"));
  return (
    <div className="h-[230px]">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 18, right: 8, bottom: 16, left: 4 }}>
          <CartesianGrid vertical={false} stroke={COLORS.grid} />
          <XAxis
            dataKey="tick"
            tick={AXIS_TICK}
            axisLine={{ stroke: COLORS.axis }}
            tickLine={false}
            interval={0}
            label={{ value: "Number of K-means clusters", position: "insideBottom", offset: -10, fill: COLORS.ink3, fontSize: 12 }}
          />
          <YAxis domain={[0, 0.6]} ticks={[0, 0.2, 0.4, 0.6]} tick={AXIS_TICK} axisLine={false} tickLine={false} width={36} />
          <ReferenceLine
            y={0.5}
            stroke={COLORS.ink2}
            label={{ value: "0.50 = clear natural groups", position: "insideTopRight", fill: COLORS.ink2, fontSize: 11 }}
          />
          <Tooltip content={<SilhouetteTooltip />} cursor={{ fill: "#f1f5f9" }} />
          <Bar dataKey="silhouette" fill={BAR} barSize={24} radius={[4, 4, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
