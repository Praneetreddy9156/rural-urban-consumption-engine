// Native <select> grouped by region: keyboard and screen-reader friendly.
export default function StateSelect({ states, value, onChange, id = "state-select" }) {
  const regions = [...new Set(states.map((s) => s.region))].sort();
  return (
    <label htmlFor={id} className="flex min-w-0 max-w-full items-center gap-2 text-[13px] text-ink-2">
      <span className="shrink-0 font-medium">State/UT</span>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="w-full min-w-0 max-w-[15rem] rounded-lg border border-line bg-card px-3 py-1.5 text-[13px] text-ink shadow-sm focus-visible:outline-2 focus-visible:outline-urban sm:w-auto"
      >
        {regions.map((r) => (
          <optgroup key={r} label={r}>
            {states
              .filter((s) => s.region === r)
              .sort((a, b) => a.name.localeCompare(b.name))
              .map((s) => (
                <option key={s.code} value={s.code}>
                  {s.name}
                </option>
              ))}
          </optgroup>
        ))}
      </select>
    </label>
  );
}
