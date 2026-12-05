import { useEffect, useRef } from "react";
import { Database, ExternalLink, FileCheck2, ShieldCheck, X } from "lucide-react";
import { num } from "../lib/format.js";
import { ReliabilityBadge, StatusChip } from "./ui.jsx";

function Section({ icon: Icon, title, children }) {
  return (
    <section className="border-t border-line px-6 py-5 first:border-t-0">
      <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-ink">
        <Icon size={16} className="text-ink-3" aria-hidden="true" />
        {title}
      </h3>
      {children}
    </section>
  );
}

function Stat({ label, value }) {
  return (
    <div className="rounded-lg bg-canvas px-3 py-2">
      <div className="tabular text-lg font-semibold text-ink">{value}</div>
      <div className="text-[11px] text-ink-3">{label}</div>
    </div>
  );
}

// Right-side drawer with the full data-quality and governance record.
export default function GovernanceDrawer({ open, onClose, governance }) {
  const closeRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    closeRef.current?.focus();
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  const { source, inspection, audit, database, completeness, reliability } = governance;
  const c = database.constraints;
  const weak = reliability.filter((r) => r.reliability !== "High");

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <button type="button" aria-label="Close data-quality panel" className="absolute inset-0 bg-ink/20" onClick={onClose} />
      <aside
        role="dialog"
        aria-modal="true"
        aria-labelledby="gov-title"
        className="relative flex h-full w-full max-w-xl flex-col overflow-y-auto bg-card shadow-2xl"
      >
        <header className="sticky top-0 z-10 flex items-center justify-between border-b border-line bg-card px-6 py-4">
          <div>
            <h2 id="gov-title" className="text-base font-semibold text-ink">Data quality &amp; governance</h2>
            <p className="text-xs text-ink-3">Every number traces back to a page of MoSPI's report.</p>
          </div>
          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            className="rounded-md p-1.5 text-ink-3 hover:bg-canvas hover:text-ink focus-visible:outline-2 focus-visible:outline-urban"
            aria-label="Close"
          >
            <X size={18} />
          </button>
        </header>

        <Section icon={FileCheck2} title="Source">
          <p className="text-[13px] leading-relaxed text-ink-2">
            <span className="font-medium text-ink">{source.title}</span> ({source.report}), {source.publisher}.
            Fieldwork {source.fieldwork}; {num(source.sampleHouseholds)} households surveyed.
          </p>
          <a
            href={source.url}
            target="_blank"
            rel="noreferrer"
            className="mt-2 inline-flex items-center gap-1 text-[13px] font-medium text-urban hover:underline"
          >
            Open the report (PDF) <ExternalLink size={13} aria-hidden="true" />
          </a>
          <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
            <dt className="text-ink-3">Tables used</dt>
            <dd className="text-ink-2">
              {Object.entries(source.pages).map(([s, p]) => `${s.startsWith("T") || s.startsWith("C") ? s : `Statement ${s}`} (p. ${p})`).join(", ")}
            </dd>
            <dt className="text-ink-3">PDF SHA-256</dt>
            <dd className="break-all font-mono text-[11px] text-ink-2">{source.sha256}</dd>
          </dl>
        </Section>

        <Section icon={ShieldCheck} title="Validation of the extracted numbers">
          <div className="mb-3 grid grid-cols-3 gap-2">
            <Stat label="checks passed" value={inspection.passed} />
            <Stat label="waived (source issue)" value={inspection.waived} />
            <Stat label="failed" value={inspection.failed} />
          </div>
          <ul className="space-y-1.5">
            {inspection.checks.map((ch) => (
              <li key={ch.check} className="flex items-start gap-2 text-[12px] text-ink-2">
                <StatusChip status={ch.status} />
                <span className="pt-0.5">{ch.check}</span>
              </li>
            ))}
          </ul>
          {inspection.sourceIssues.map((s) => (
            <p key={s.area} className="mt-3 rounded-lg bg-warn-bg px-3 py-2 text-[12px] leading-relaxed text-warn">
              <span className="font-semibold">Documented source issue ({s.area}).</span> {s.evidence}
            </p>
          ))}
        </Section>

        <Section icon={Database} title="PostgreSQL validation">
          <div className="grid grid-cols-3 gap-2">
            <Stat label="CHECK constraints" value={c.checks} />
            <Stat label="NOT NULL constraints" value={c.notNull} />
            <Stat label="primary keys" value={c.primaryKeys} />
            <Stat label="foreign keys" value={c.foreignKeys} />
            <Stat label="tables / views" value={`${database.tables} / ${database.views}`} />
            <Stat label="completeness" value={`${num(completeness.pct, 2)}%`} />
          </div>
          <p className="mt-3 text-[12px] leading-relaxed text-ink-3">
            {database.engine}, schemas <code>raw</code> (as printed) and <code>analytics</code> (clean). Rows that break a
            rule are rejected on load. {completeness.note}
          </p>
        </Section>

        <Section icon={FileCheck2} title={`Cleaning log (run ${audit.runId})`}>
          <ul className="divide-y divide-line">
            {audit.entries.map((e) => (
              <li key={e.check} className="py-2.5">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusChip status={e.status} />
                  <span className="text-[13px] font-medium text-ink">{e.check}</span>
                  <span className="tabular text-[11px] text-ink-3">
                    {num(e.before, e.before % 1 ? 2 : 0)} → {num(e.after, e.after % 1 ? 2 : 0)}
                  </span>
                </div>
                <p className="mt-1 text-[12px] leading-relaxed text-ink-3">{e.action}</p>
              </li>
            ))}
          </ul>
        </Section>

        <Section icon={ShieldCheck} title="Statistical precision of each estimate">
          <p className="mb-2 text-[12px] text-ink-3">
            Relative standard error (RSE) from the report's Appendix C. High ≤ 5%, Moderate 5–10%, Low above 10%.
            {` ${reliability.length - weak.length} of ${reliability.length} estimates are High.`}
          </p>
          <ul className="space-y-1">
            {weak.map((r) => (
              <li key={`${r.code}-${r.sector}`} className="flex items-center justify-between gap-2 text-[12px]">
                <span className="text-ink-2">
                  {r.name} · {r.sector} <span className="text-ink-3">({num(r.households)} households)</span>
                </span>
                <ReliabilityBadge level={r.reliability} rse={r.rse} />
              </li>
            ))}
          </ul>
        </Section>
      </aside>
    </div>
  );
}
