import { useCallback, useEffect, useState } from "react";
import { LayoutDashboard, Layers, PieChart, ShieldCheck } from "lucide-react";
import GovernanceDrawer from "./components/GovernanceDrawer.jsx";
import { useDashboardData } from "./lib/useDashboardData.js";
import MixView from "./views/MixView.jsx";
import OverviewView from "./views/OverviewView.jsx";
import TiersView from "./views/TiersView.jsx";

const TABS = [
  { id: "overview", path: "/", label: "Executive overview", icon: LayoutDashboard },
  { id: "mix", path: "/category-mix", label: "Discretionary & category mix", icon: PieChart },
  { id: "tiers", path: "/market-tiers", label: "Market tiers & governance", icon: Layers },
];

const tabFromPath = (path) => TABS.find((t) => t.path === path)?.id ?? "overview";

// Tiny router: each tab has its own URL (Vercel rewrites every path to index.html).
function useTabRoute() {
  const [tab, setTab] = useState(() => tabFromPath(window.location.pathname));
  useEffect(() => {
    const onPop = () => setTab(tabFromPath(window.location.pathname));
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);
  const go = useCallback((id) => {
    const t = TABS.find((x) => x.id === id);
    if (window.location.pathname !== t.path) window.history.pushState({}, "", t.path);
    setTab(id);
    window.scrollTo({ top: 0 });
  }, []);
  return [tab, go];
}

export default function App() {
  const state = useDashboardData();
  const [tab, go] = useTabRoute();
  const [selected, setSelected] = useState("KL");
  const [govOpen, setGovOpen] = useState(false);
  const closeGov = useCallback(() => setGovOpen(false), []);

  const pickState = (code) => {
    setSelected(code);
    go("mix");
  };

  if (state.status === "loading") {
    return <p className="p-10 text-sm text-ink-3">Loading dashboard data…</p>;
  }
  if (state.status === "error") {
    return (
      <p role="alert" className="p-10 text-sm text-bad">
        The dashboard data could not be loaded: {state.error}
      </p>
    );
  }

  const { data } = state;
  const { governance, meta } = data;
  const checks = governance.inspection;

  return (
    <div className="min-h-screen">
      <header className="border-b border-line bg-card">
        <div className="mx-auto flex max-w-[1400px] flex-wrap items-center justify-between gap-4 px-5 pt-5 pb-3 sm:px-8">
          <div className="min-w-0">
            <p className="text-xs font-medium uppercase tracking-wider text-ink-3">
              Consumer data intelligence · MoSPI HCES 2023-24
            </p>
            <h1 className="mt-1 text-xl font-semibold tracking-tight text-ink sm:text-2xl">
              Rural vs urban household consumption &amp; affluence
            </h1>
          </div>
          <button
            type="button"
            onClick={() => setGovOpen(true)}
            title={`${checks.waived} checks fail only on a documented ₹0.10 typo in MoSPI's own table. Click for every check.`}
            className="inline-flex items-center gap-2 rounded-full border border-line bg-canvas px-3 py-1.5 text-xs font-medium text-ink-2 hover:bg-card focus-visible:outline-2 focus-visible:outline-urban"
          >
            <ShieldCheck size={15} className="text-good" aria-hidden="true" />
            {checks.passed} passed · {checks.waived} waived · {checks.failed} failed
            <span className="text-ink-3">· data checks</span>
          </button>
        </div>
        <nav aria-label="Dashboard sections" className="mx-auto max-w-[1400px] px-3 sm:px-6">
          <ul className="flex gap-1 overflow-x-auto">
            {TABS.map((t) => {
              const Icon = t.icon;
              const active = t.id === tab;
              return (
                <li key={t.id}>
                  <a
                    href={t.path}
                    onClick={(e) => {
                      e.preventDefault();
                      go(t.id);
                    }}
                    aria-current={active ? "page" : undefined}
                    className={`flex items-center gap-2 border-b-2 px-3 py-2.5 text-[13px] font-medium whitespace-nowrap focus-visible:outline-2 focus-visible:outline-urban ${
                      active ? "border-ink text-ink" : "border-transparent text-ink-3 hover:text-ink"
                    }`}
                  >
                    <Icon size={15} aria-hidden="true" />
                    {t.label}
                  </a>
                </li>
              );
            })}
          </ul>
        </nav>
      </header>

      <main className="mx-auto max-w-[1400px] px-5 py-6 sm:px-8">
        {tab === "overview" ? <OverviewView data={data} onPickState={pickState} /> : null}
        {tab === "mix" ? <MixView data={data} selected={selected} onSelect={setSelected} /> : null}
        {tab === "tiers" ? (
          <TiersView data={data} selected={selected} onSelect={setSelected} onOpenGovernance={() => setGovOpen(true)} />
        ) : null}
      </main>

      <footer className="mx-auto max-w-[1400px] px-5 pb-8 text-[12px] leading-relaxed text-ink-3 sm:px-8">
        Source: National Statistics Office, MoSPI,{" "}
        <a className="underline hover:text-ink" href={governance.source.url} target="_blank" rel="noreferrer">
          Survey on Household Consumption Expenditure 2023-24 (NSS Report No. 592)
        </a>
        . MPCE = monthly per capita consumption expenditure, usual NSS practice (without imputation of free items).
        Data refreshed {new Date(meta.generatedAt).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}.
        Independent portfolio analysis; not affiliated with MoSPI or any company.
      </footer>

      <GovernanceDrawer open={govOpen} onClose={closeGov} governance={governance} />
    </div>
  );
}
