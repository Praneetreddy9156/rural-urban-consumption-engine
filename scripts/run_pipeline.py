r"""
run_pipeline.py  -  rebuild everything from the PDF to the dashboard JSON

    .\.venv\Scripts\python.exe scripts\run_pipeline.py

Steps (stops at the first failure):
    1. 00_extract_hces_tables.py    PDF -> data/raw/extracted/*.csv
    2. 00_inspect_raw.py            file contracts + reconciliation checks
    3. 01_profile_and_clean.py      DDL, raw + analytics tables, audit log
    4. sql/02_analytics_queries.sql views for the six business questions
    5. 02_kpi_and_segmentation.py   headroom score, tiers, model comparison
    6. 03_export_dashboard_json.py  dashboard/public/data/*.json
"""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))


def run_script(name: str) -> None:
    subprocess.run([sys.executable, str(SCRIPTS / name)], cwd=ROOT, check=True)


def run_views() -> None:
    from db_connection import run_sql_file
    run_sql_file(ROOT / "sql" / "02_analytics_queries.sql")
    print("Created analytics views from sql/02_analytics_queries.sql")


STEPS = [
    ("Extract MoSPI tables from the PDF", lambda: run_script("00_extract_hces_tables.py")),
    ("Inspect and reconcile the extracted files", lambda: run_script("00_inspect_raw.py")),
    ("Profile, clean and load PostgreSQL", lambda: run_script("01_profile_and_clean.py")),
    ("Create analytics views", run_views),
    ("Compute KPIs and market tiers", lambda: run_script("02_kpi_and_segmentation.py")),
    ("Export dashboard JSON", lambda: run_script("03_export_dashboard_json.py")),
]

if __name__ == "__main__":
    started = time.perf_counter()
    for i, (label, step) in enumerate(STEPS, 1):
        print(f"\n=== Step {i}/{len(STEPS)}: {label} ===", flush=True)
        t0 = time.perf_counter()
        try:
            step()
        except subprocess.CalledProcessError as e:
            sys.exit(f"Step {i} failed (exit code {e.returncode}). Nothing after it was run.")
        print(f"--- done in {time.perf_counter() - t0:.1f}s", flush=True)
    print(f"\nPipeline finished in {time.perf_counter() - started:.1f}s")
