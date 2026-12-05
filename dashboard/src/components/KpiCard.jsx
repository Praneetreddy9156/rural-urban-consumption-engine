import { ArrowDownRight, ArrowUpRight } from "lucide-react";
import { inr, pct, ratio, signed } from "../lib/format.js";
import { Card } from "./ui.jsx";

const VALUE_FORMAT = {
  inr: (v) => inr(v),
  pct: (v) => pct(v, 1),
  ratio: (v) => ratio(v, 2),
};

const DELTA_FORMAT = {
  pct: (v) => signed(v, 1, "%"),
  pts: (v) => `${signed(v, 1)} pts`,
  ratio: (v) => `${signed(v, 3)}×`,
};

// Stat tile: label, value, subtitle, signed delta vs a named comparison.
export default function KpiCard({ kpi }) {
  const { label, value, format, subtitle, delta } = kpi;
  const Arrow = delta?.direction === "down" ? ArrowDownRight : ArrowUpRight;
  return (
    <Card className="p-5">
      <p className="text-[13px] font-medium text-ink-3">{label}</p>
      <p className="mt-1.5 text-3xl font-semibold tracking-tight text-ink">{VALUE_FORMAT[format](value)}</p>
      <p className="mt-1 text-[13px] leading-snug text-ink-2">{subtitle}</p>
      {delta ? (
        <p className="mt-3 flex items-center gap-1 border-t border-line pt-3 text-xs text-ink-3">
          <span className="inline-flex items-center gap-0.5 font-semibold text-ink">
            <Arrow size={14} aria-hidden="true" className="text-ink-2" />
            {DELTA_FORMAT[delta.format](delta.value)}
          </span>
          <span>{delta.text}</span>
        </p>
      ) : null}
    </Card>
  );
}
