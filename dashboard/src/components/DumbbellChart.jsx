import { useMemo, useState } from "react";
import { COLORS } from "../lib/theme.js";
import { inr, inrTick, ratio } from "../lib/format.js";
import { useElementWidth } from "../lib/useElementWidth.js";
import { FloatingTooltip } from "./Tooltip.jsx";

const ROW = 24;          // px per State/UT row
const TOP = 22;          // room for the axis labels
const PAD_R = 16;
const MIN_TICK_GAP = 64; // px between axis labels, so they never collide

function niceTicks(min, max, step) {
  const ticks = [];
  for (let v = Math.ceil(min / step) * step; v <= max; v += step) ticks.push(v);
  return ticks;
}

// Dot plot: rural dot (teal) and urban dot (indigo) joined by a hairline.
// Sorted by rural MPCE so the spending ladder and the gaps read at once.
export default function DumbbellChart({ rows, india, onSelect }) {
  const [ref, width] = useElementWidth();
  const [tip, setTip] = useState(null);

  const data = useMemo(
    () => [...rows].sort((a, b) => b.rural.mpce - a.rural.mpce),
    [rows],
  );
  const all = [...data, india];
  const min = Math.min(...all.map((d) => d.rural.mpce));
  const max = Math.max(...all.map((d) => d.urban.mpce));
  const domainMin = Math.floor((min * 0.92) / 1000) * 1000;
  const domainMax = Math.ceil((max * 1.03) / 1000) * 1000;
  const LABEL_W = width < 480 ? 112 : 148;              // narrower name column on phones
  const plotW = Math.max(120, width - LABEL_W - PAD_R);
  const x = (v) => LABEL_W + ((v - domainMin) / (domainMax - domainMin)) * plotW;
  const maxTicks = Math.max(2, Math.floor(plotW / MIN_TICK_GAP));
  const step = [1000, 2000, 4000, 5000].find((s) => (domainMax - domainMin) / s <= maxTicks) ?? 5000;
  const ticks = niceTicks(domainMin, domainMax, step);
  const height = TOP + data.length * ROW + 8;
  const indiaR = x(india.rural.mpce);
  const indiaU = x(india.urban.mpce);

  const show = (d, i, evt) => {
    const box = evt.currentTarget.ownerSVGElement.getBoundingClientRect();
    setTip({
      x: evt.clientX - box.left,
      y: TOP + i * ROW,
      content: {
        title: d.name,
        rows: [
          { label: "Rural MPCE", value: inr(d.rural.mpce), color: COLORS.rural },
          { label: "Urban MPCE", value: inr(d.urban.mpce), color: COLORS.urban },
          { label: "Urban ÷ rural", value: ratio(d.gapIndex) },
        ],
        note:
          d.rural.reliability === "Low" || d.urban.reliability === "Low"
            ? "One of these estimates has low statistical precision (RSE above 10%)."
            : `95% CI rural ${inr(d.rural.ciLow)}–${inr(d.rural.ciHigh)}, urban ${inr(d.urban.ciLow)}–${inr(d.urban.ciHigh)}`,
      },
    });
  };

  return (
    <div ref={ref} className="relative" onMouseLeave={() => setTip(null)}>
      {width > 0 ? (
        <svg width={width} height={height} role="img" aria-label="Rural and urban MPCE by State/UT">
          {ticks.map((t) => (
            <g key={t}>
              <line x1={x(t)} x2={x(t)} y1={TOP - 4} y2={height - 4} stroke={COLORS.grid} />
              <text x={x(t)} y={12} textAnchor="middle" fontSize={11} fill={COLORS.ink3} className="tabular">
                {inrTick(t)}
              </text>
            </g>
          ))}
          {/* All-India reference lines, labelled once at the top */}
          <line x1={indiaR} x2={indiaR} y1={TOP - 4} y2={height - 4} stroke={COLORS.rural} strokeOpacity={0.35} />
          <line x1={indiaU} x2={indiaU} y1={TOP - 4} y2={height - 4} stroke={COLORS.urban} strokeOpacity={0.35} />
          {data.map((d, i) => {
            const cy = TOP + i * ROW + ROW / 2;
            const low = d.rural.reliability === "Low" || d.urban.reliability === "Low";
            return (
              <g
                key={d.code}
                onMouseMove={(e) => show(d, i, e)}
                onClick={() => onSelect?.(d.code)}
                style={{ cursor: onSelect ? "pointer" : "default" }}
              >
                <rect x={0} y={cy - ROW / 2} width={width} height={ROW} fill="transparent" />
                <text x={LABEL_W - 10} y={cy + 4} textAnchor="end" fontSize={12} fill={COLORS.ink2}>
                  {d.name.length > (width < 480 ? 14 : 20) ? `${d.name.slice(0, width < 480 ? 13 : 19)}…` : d.name}
                  {low ? " *" : ""}
                </text>
                <line x1={x(d.rural.mpce)} x2={x(d.urban.mpce)} y1={cy} y2={cy} stroke={COLORS.axis} strokeWidth={2} />
                <circle cx={x(d.rural.mpce)} cy={cy} r={5} fill={COLORS.rural} stroke={COLORS.surface} strokeWidth={2} />
                <circle cx={x(d.urban.mpce)} cy={cy} r={5} fill={COLORS.urban} stroke={COLORS.surface} strokeWidth={2} />
              </g>
            );
          })}
        </svg>
      ) : (
        <div style={{ height }} />
      )}
      <FloatingTooltip tip={tip} containerWidth={width} />
      <p className="mt-2 text-[11px] text-ink-3">
        Faint vertical lines mark the All-India averages (rural {inr(india.rural.mpce)}, urban {inr(india.urban.mpce)}).
        * = an estimate with low precision (RSE above 10%).
      </p>
    </div>
  );
}
