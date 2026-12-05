import { AlertTriangle, CheckCircle2, Info, Wrench, XCircle } from "lucide-react";

// Card shell used by every panel.
export function Card({ className = "", children, ...rest }) {
  return (
    <section className={`rounded-xl border border-line bg-card ${className}`} {...rest}>
      {children}
    </section>
  );
}

// Legend: identity is never colour alone - every swatch has a text label.
export function Legend({ items }) {
  return (
    <ul className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-2" aria-label="Legend">
      {items.map((it) => (
        <li key={it.label} className="flex items-center gap-1.5">
          <span
            aria-hidden="true"
            className={it.shape === "square" ? "h-2.5 w-2.5 rounded-[3px]" : "h-2.5 w-2.5 rounded-full"}
            style={{ background: it.color }}
          />
          {it.label}
        </li>
      ))}
    </ul>
  );
}

// Small segmented toggle (radio group semantics).
export function Segmented({ value, onChange, options, label }) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-lg border border-line bg-canvas p-0.5">
      {options.map((opt) => {
        const active = opt.value === value;
        return (
          <button
            key={opt.value}
            type="button"
            role="radio"
            aria-checked={active}
            onClick={() => onChange(opt.value)}
            className={`min-h-8 rounded-md px-3 py-1 text-xs font-medium transition-colors max-sm:min-h-9 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-urban ${
              active ? "bg-card text-ink shadow-sm" : "text-ink-3 hover:text-ink"
            }`}
          >
            {opt.label}
          </button>
        );
      })}
    </div>
  );
}

const STATUS = {
  PASS: { icon: CheckCircle2, cls: "bg-good-bg text-good", label: "Pass" },
  FIXED: { icon: Wrench, cls: "bg-[#eef2ff] text-[#3730a3]", label: "Fixed" },
  FLAGGED: { icon: AlertTriangle, cls: "bg-warn-bg text-warn", label: "Flagged" },
  WAIVED: { icon: Info, cls: "bg-[#f1f5f9] text-ink-2", label: "Waived" },
  FAIL: { icon: XCircle, cls: "bg-bad-bg text-bad", label: "Fail" },
};

// Status = icon + label + colour, never colour alone.
export function StatusChip({ status }) {
  const s = STATUS[status] ?? STATUS.WAIVED;
  const Icon = s.icon;
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold ${s.cls}`}>
      <Icon size={12} aria-hidden="true" />
      {s.label}
    </span>
  );
}

const RELIABILITY = {
  High: { cls: "bg-good-bg text-good", icon: CheckCircle2, text: "High precision" },
  Moderate: { cls: "bg-warn-bg text-warn", icon: Info, text: "Moderate precision" },
  Low: { cls: "bg-bad-bg text-bad", icon: AlertTriangle, text: "Low precision" },
};

export function ReliabilityBadge({ level, rse, compact = false }) {
  const r = RELIABILITY[level];
  if (!r) return null;
  const Icon = r.icon;
  return (
    <span
      className={`inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full px-1.5 py-0.5 text-xs font-medium ${r.cls}`}
      title={rse != null ? `Relative standard error ${rse}%` : undefined}
    >
      <Icon size={11} aria-hidden="true" />
      {compact ? level : r.text}
      {rse != null && !compact ? <span className="tabular opacity-80">· RSE {rse}%</span> : null}
    </span>
  );
}

export function TierChip({ tier, name }) {
  const colors = { 1: "#78350f", 2: "#b45309", 3: "#d97706", 4: "#f59e0b" };
  return (
    <span className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-2">
      <span aria-hidden="true" className="h-2.5 w-2.5 rounded-[3px]" style={{ background: colors[tier] }} />
      Tier {tier}
      {name ? <span className="text-ink-3">· {name}</span> : null}
    </span>
  );
}
