// Shared tooltip body (used by Recharts tooltips and the custom SVG charts).
export function TooltipBody({ title, rows, note }) {
  return (
    <div className="pointer-events-none min-w-44 rounded-lg border border-line bg-card px-3 py-2 text-xs shadow-lg">
      {title ? <div className="mb-1 font-semibold text-ink">{title}</div> : null}
      <dl className="space-y-0.5">
        {rows.map((r) => (
          <div key={r.label} className="flex items-center justify-between gap-4">
            <dt className="flex items-center gap-1.5 text-ink-3">
              {r.color ? (
                <span aria-hidden="true" className="h-2 w-2 rounded-full" style={{ background: r.color }} />
              ) : null}
              {r.label}
            </dt>
            <dd className="tabular font-medium text-ink">{r.value}</dd>
          </div>
        ))}
      </dl>
      {note ? <p className="mt-1.5 max-w-56 text-[11px] leading-snug text-ink-3">{note}</p> : null}
    </div>
  );
}

// Positioned tooltip for custom (non-Recharts) charts. Flips left near the right edge.
export function FloatingTooltip({ tip, containerWidth }) {
  if (!tip) return null;
  const flip = containerWidth && tip.x > containerWidth - 240;
  return (
    <div
      className="absolute z-20"
      style={{
        left: flip ? undefined : tip.x + 14,
        right: flip ? containerWidth - tip.x + 14 : undefined,
        top: Math.max(0, tip.y - 10),
      }}
    >
      <TooltipBody {...tip.content} />
    </div>
  );
}
