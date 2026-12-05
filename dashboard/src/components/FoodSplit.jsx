import { pct } from "../lib/format.js";
import { COLORS } from "../lib/theme.js";

// Tall segmented bars (28px): food vs non-food share of spending.
// Darker block = food, lighter block = non-food, in the sector's colour.
function SplitBar({ label, food, sector }) {
  const dark = sector === "Rural" ? COLORS.rural : COLORS.urban;
  const light = sector === "Rural" ? COLORS.ruralSoft : COLORS.urbanSoft;
  const nonFood = 100 - food;
  return (
    <div>
      <div className="mb-1 flex items-baseline justify-between text-[13px]">
        <span className="text-ink-2">{label}</span>
      </div>
      <div
        className="flex h-7 w-full gap-[2px]"
        role="img"
        aria-label={`${label}: food ${pct(food)}, non-food ${pct(nonFood)}`}
      >
        <div
          className="flex items-center rounded-[4px] px-2 text-xs font-semibold text-white"
          style={{ width: `${food}%`, background: dark }}
        >
          Food {pct(food)}
        </div>
        <div
          className="flex items-center rounded-[4px] px-2 text-xs font-semibold text-[#0b0b0b]"
          style={{ width: `${nonFood}%`, background: light }}
        >
          Non-food {pct(nonFood)}
        </div>
      </div>
    </div>
  );
}

export default function FoodSplit({ state, india }) {
  return (
    <div className="space-y-4">
      <div className="space-y-3">
        <p className="text-xs font-semibold uppercase tracking-wide text-ink-3">{state.name}</p>
        <SplitBar label="Rural" food={state.rural.foodShare} sector="Rural" />
        <SplitBar label="Urban" food={state.urban.foodShare} sector="Urban" />
      </div>
      <div className="space-y-3 border-t border-line pt-4">
        <p className="text-xs font-semibold uppercase tracking-wide text-ink-3">All-India benchmark</p>
        <SplitBar label="Rural" food={india.rural.foodShare} sector="Rural" />
        <SplitBar label="Urban" food={india.urban.foodShare} sector="Urban" />
      </div>
    </div>
  );
}
