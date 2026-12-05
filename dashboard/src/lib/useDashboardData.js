import { useEffect, useState } from "react";

const FILES = ["overview", "states", "categories", "segments", "governance", "meta"];

// Loads the six static JSON files exported by scripts/03_export_dashboard_json.py.
export function useDashboardData() {
  const [state, setState] = useState({ status: "loading" });

  useEffect(() => {
    let alive = true;
    const base = import.meta.env.BASE_URL;
    Promise.all(
      FILES.map((name) =>
        fetch(`${base}data/${name}.json`).then((res) => {
          if (!res.ok) throw new Error(`${name}.json could not be loaded (HTTP ${res.status})`);
          return res.json();
        }),
      ),
    )
      .then((parts) => {
        if (!alive) return;
        const data = Object.fromEntries(FILES.map((name, i) => [name, parts[i]]));
        data.stateByCode = Object.fromEntries(data.states.states.map((s) => [s.code, s]));
        setState({ status: "ready", data });
      })
      .catch((err) => alive && setState({ status: "error", error: err.message }));
    return () => {
      alive = false;
    };
  }, []);

  return state;
}
