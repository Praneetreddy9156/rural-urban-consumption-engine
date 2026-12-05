// Indian number formatting: 261953 -> "2,61,953", 4122 -> "₹4,122".
const inrFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

export const inr = (v) => (v == null || Number.isNaN(v) ? "–" : inrFormatter.format(v));

export const num = (v, digits = 0) =>
  v == null
    ? "–"
    : new Intl.NumberFormat("en-IN", {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
      }).format(v);

export const pct = (v, digits = 1) => (v == null ? "–" : `${num(v, digits)}%`);
export const ratio = (v, digits = 2) => (v == null ? "–" : `${num(v, digits)}×`);

export const signed = (v, digits = 1, suffix = "") =>
  v == null ? "–" : `${v > 0 ? "+" : v < 0 ? "−" : ""}${num(Math.abs(v), digits)}${suffix}`;

// "A, B and C"
export const joinAnd = (items) =>
  items.length <= 1 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;

// Axis ticks: full figures under 10,000, compact above (dataviz tick rule).
export const inrTick = (v) => (Math.abs(v) >= 10000 ? `₹${num(v / 1000, 0)}K` : `₹${num(v, 0)}`);
