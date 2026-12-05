// Same values as the @theme tokens in index.css, for SVG/Recharts props.
export const COLORS = {
  ink: "#0f172a",
  ink2: "#475569",
  ink3: "#64748b",
  line: "#e2e8f0",
  grid: "#eef2f6",
  axis: "#cbd5e1",
  surface: "#ffffff",
  rural: "#0d9488",
  ruralSoft: "#99f6e4",
  urban: "#4f46e5",
  urbanSoft: "#c7d2fe",
  accent: "#d97706",
};

// Ordinal ramp: Tier 1 (most headroom) is darkest.
export const TIER_COLORS = { 1: "#78350f", 2: "#b45309", 3: "#d97706", 4: "#f59e0b" };

export const SECTOR_COLORS = { Rural: COLORS.rural, Urban: COLORS.urban };

export const AXIS_TICK = { fill: COLORS.ink3, fontSize: 12 };
