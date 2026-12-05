import { useState } from "react";
import { BarChart3, Lightbulb, Table2 } from "lucide-react";
import { Card } from "./ui.jsx";

// One panel = title, controls, legend, chart (or table view), business takeaway.
export default function ChartCard({
  title,
  subtitle,
  controls,
  legend,
  takeaway,
  table,
  className = "",
  children,
}) {
  const [showTable, setShowTable] = useState(false);
  return (
    <Card className={`flex flex-col p-5 ${className}`}>
      <header className="mb-4 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-[15px] font-semibold leading-snug text-ink">{title}</h2>
          {subtitle ? <p className="mt-0.5 text-sm text-ink-3">{subtitle}</p> : null}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {controls}
          {table ? (
            <button
              type="button"
              onClick={() => setShowTable((v) => !v)}
              aria-pressed={showTable}
              className="inline-flex min-h-8 items-center gap-1 rounded-md border border-line px-2.5 py-1 text-xs text-ink-2 hover:bg-canvas max-sm:min-h-9 focus-visible:outline-2 focus-visible:outline-urban"
            >
              {showTable ? <BarChart3 size={14} aria-hidden="true" /> : <Table2 size={14} aria-hidden="true" />}
              {showTable ? "Chart" : "Table"}
            </button>
          ) : null}
        </div>
      </header>
      {legend && !showTable ? <div className="mb-3">{legend}</div> : null}
      <div className="min-h-0 flex-1">{showTable && table ? <DataTable {...table} /> : children}</div>
      {takeaway ? (
        <aside className="mt-4 flex gap-2.5 rounded-lg bg-canvas px-3.5 py-3 text-sm leading-relaxed text-ink-2">
          <Lightbulb size={16} className="mt-0.5 shrink-0 text-accent" aria-hidden="true" />
          <p>
            <span className="font-semibold text-ink">Business takeaway. </span>
            {takeaway}
          </p>
        </aside>
      ) : null}
    </Card>
  );
}

// Accessible table view of a chart's data.
export function DataTable({ columns, rows, caption }) {
  return (
    <div className="max-h-[420px] overflow-auto rounded-lg border border-line">
      <table className="w-full border-collapse text-left text-sm">
        {caption ? <caption className="sr-only">{caption}</caption> : null}
        <thead className="sticky top-0 bg-canvas text-xs text-ink-3">
          <tr>
            {columns.map((c) => (
              <th key={c.key} scope="col" className={`px-3 py-2 font-medium ${c.align === "right" ? "text-right" : ""}`}>
                {c.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={row.key ?? i} className="border-t border-line">
              {columns.map((c) => (
                <td key={c.key} className={`px-3 py-1.5 ${c.align === "right" ? "tabular text-right" : ""}`}>
                  {c.format ? c.format(row[c.key], row) : row[c.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
