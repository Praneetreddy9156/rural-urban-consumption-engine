import { useState } from "react";
import { TIER_COLORS } from "../lib/theme.js";
import { inr, num, pct } from "../lib/format.js";
import { useElementWidth } from "../lib/useElementWidth.js";
import { FloatingTooltip } from "./Tooltip.jsx";

const SCORE = {
  combined: (s) => s.headroom,
  rural: (s) => s.rural.headroom,
  urban: (s) => s.urban.headroom,
};

// Top and bottom N States/UTs by headroom score. Bars are coloured by the
// State/UT's tier (colour follows the entity, not its rank in this list).
export default function HeadroomRanking({ states, mode, n = 5, onSelect }) {
  const [ref, width] = useElementWidth();
  const [tip, setTip] = useState(null);
  const score = SCORE[mode];
  const sorted = [...states].sort((a, b) => score(b) - score(a));
  const groups = [
    { label: "Most headroom", items: sorted.slice(0, n), offset: 0 },
    { label: "Least headroom", items: sorted.slice(-n), offset: sorted.length - n },
  ];

  const show = (s, evt) => {
    const box = ref.current.getBoundingClientRect();
    const sector = mode === "urban" ? s.urban : s.rural;
    // Keyboard focus has no pointer position: anchor to the row instead.
    const row = evt.currentTarget.getBoundingClientRect();
    const px = typeof evt.clientX === "number" ? evt.clientX : row.left + row.width * 0.6;
    const py = typeof evt.clientY === "number" ? evt.clientY : row.top + row.height / 2;
    setTip({
      x: px - box.left,
      y: py - box.top,
      content: {
        title: `${s.name} · Tier ${s.tier}`,
        rows: [
          { label: "Headroom score", value: `${num(score(s), 1)} / 100` },
          { label: mode === "urban" ? "Urban MPCE" : "Rural MPCE", value: inr(sector.mpce) },
          { label: "Non-food share", value: pct(sector.nonFoodShare) },
          { label: "Durables & services", value: pct(sector.discretionaryShare) },
        ],
        note: mode === "combined" ? "Combined = average of the rural and urban scores." : undefined,
      },
    });
  };

  return (
    <div ref={ref} className="relative space-y-5" onMouseLeave={() => setTip(null)}>
      {groups.map((g) => (
        <div key={g.label}>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-ink-3">{g.label}</h3>
          <ol className="space-y-1.5">
            {g.items.map((s, i) => {
              const v = score(s);
              return (
                <li key={s.code}>
                  <button
                    type="button"
                    onMouseMove={(e) => show(s, e)}
                    onFocus={(e) => show(s, e)}
                    onBlur={() => setTip(null)}
                    onClick={() => onSelect?.(s.code)}
                    className="grid w-full grid-cols-[1.5rem_8.5rem_1fr] items-center gap-2 rounded-md py-0.5 text-left hover:bg-canvas focus-visible:outline-2 focus-visible:outline-urban"
                    aria-label={`${s.name}, headroom score ${num(v, 1)}, tier ${s.tier}`}
                  >
                    <span className="tabular text-right text-xs text-ink-3">{g.offset + i + 1}</span>
                    <span className="truncate text-[13px] text-ink">{s.name}</span>
                    <span className="flex items-center gap-2">
                      <span className="h-3 flex-1 rounded-r-[4px]">
                        <span
                          className="block h-3 rounded-r-[4px]"
                          style={{ width: `${Math.max(2, v)}%`, background: TIER_COLORS[s.tier] }}
                        />
                      </span>
                      <span className="tabular w-9 text-right text-xs font-semibold text-ink">{num(v, 0)}</span>
                    </span>
                  </button>
                </li>
              );
            })}
          </ol>
        </div>
      ))}
      <FloatingTooltip tip={tip} containerWidth={width} />
    </div>
  );
}
