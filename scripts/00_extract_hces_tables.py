r"""
00_extract_hces_tables.py

Copies six official tables out of MoSPI's HCES 2023-24 Final Report
(NSS Report No. 592) into tidy CSV files, one row per number.

    Statement 1      average MPCE by State/UT and sector
    Statement 2R/2U  average MPCE in 12 fractile (affluence) classes
    Statement 3R/3U  rupees spent per person per 30 days, 32 item categories
    Statement 4R/4U  the same 32 categories as % of total spending
    Table 1.1        sample size: villages/blocks and households surveyed
    Table C1         relative standard error and 95% confidence interval of MPCE
    Table 3.2        MPCE 2022-23 vs 2023-24 for the 18 major states + All-India

Numbers are copied exactly as printed. Nothing is cleaned, rounded or renamed
here: that is Phase 2's job. A "-" in the report (no sample) becomes an empty
cell, never a zero.

Run from the project root:
    .\.venv\Scripts\python.exe scripts\00_extract_hces_tables.py
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
PDF_PATH = ROOT / "data" / "raw" / "mospi_hces_2023_24_final_report_nss592.pdf"
OUT_DIR = ROOT / "data" / "raw" / "extracted"
SOURCE_URL = ("https://mospi.gov.in/sites/default/files/publication_reports/"
              "Final_Report_HCES_2023-24L.pdf")

# Each table is found by its printed title, not by page number, so a reprint
# with shifted pages still works. The expected page count is a safety check.
STATEMENTS = {
    "1":  {"title": r"Statement 1:\s*Average monthly per capita",   "pages": 1},
    "2R": {"title": r"Statement 2R:\s*Average MPCE over 12 fractile", "pages": 1},
    "2U": {"title": r"Statement 2U:\s*Average MPCE over 12 fractile", "pages": 1},
    "3R": {"title": r"Statement 3R:\s*Break-up of monthly",          "pages": 6},
    "3U": {"title": r"Statement 3U:\s*Break-up of monthly",          "pages": 6},
    "4R": {"title": r"Statement 4R:\s*Percentage break-up",          "pages": 6},
    "4U": {"title": r"Statement 4U:\s*Percentage break-up",          "pages": 6},
    "T1.1": {"title": r"Table 1\.1:\s*Number of FSUs allotted",      "pages": 1},
    "C1": {"title": r"Table C1:\s*Relative Standard Errors",         "pages": 1},
    "T3.2": {"title": r"Table 3\.2:\s*Average MPCE and urban-rural differences in MPCE in 2022-23",
             "pages": 1},
}
FRACTILES = ["0-5", "5-10", "10-20", "20-30", "30-40", "40-50", "50-60",
             "60-70", "70-80", "80-90", "90-95", "95-100", "all"]
N_ITEMS = 32
N_AREAS = 37          # 36 States/UTs + All-India
NUMBER = re.compile(r"^\d[\d,]*(\.\d+)?$")


# ---------- small helpers ---------------------------------------------------

def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def unwrap(cell: str) -> str:
    """Undo line-wrapping in a header cell, without renaming anything.

    Chhattis-|garh  -> Chhattisgarh   (word split by a hyphen; | = line break)
    All-|India      -> All-India      (real hyphen kept)
    A & N|Island    -> A & N Island
    """
    cell = re.sub(r"-\n(?=[a-z])", "", cell)
    cell = re.sub(r"-\n", "-", cell)
    return re.sub(r"\s*\n\s*", " ", cell).strip()


def number(token: str) -> str:
    """'2,442.57' -> '2442.57' (kept as text, so 1277.20 stays 1277.20); '-' -> ''."""
    if token == "-":
        return ""
    if not NUMBER.match(token):
        raise ValueError(f"Not a number: {token!r}")
    return token.replace(",", "")


def lines(cell: str) -> list[str]:
    """Split a table cell into lines, gluing wrapped lines back on.

    A line that starts with a lowercase letter continues the line above,
    e.g. 'Dadra & Nagar Haveli' + 'and Daman & Diu'.
    """
    out: list[str] = []
    for raw in cell.splitlines():
        line = raw.strip()
        if not line:
            continue
        if out and line[0].islower():
            out[-1] = f"{out[-1]} {line}"
        else:
            out.append(line)
    return out


def table_rows(page: pymupdf.Page) -> list[list[str | None]]:
    tables = page.find_tables().tables
    if len(tables) != 1:
        raise RuntimeError(f"Page {page.number + 1}: expected 1 table, found {len(tables)}")
    return tables[0].extract()


def column_names(page: pymupdf.Page) -> list[str]:
    """Read the State/UT name printed above each numbered column, e.g. (39).

    Statements 3 and 4 number their columns (3), (4) ... (39). Each name is
    the group of words sitting above one number, between that number and the
    'Value (Rs.) ...' or '% share ...' banner. Reading by position is safer
    than trusting a table detector with header cells.
    """
    words = page.get_text("words")              # (x0, y0, x1, y1, text, ...)
    def mid(w): return (w[0] + w[2]) / 2
    labels = sorted((w for w in words if re.fullmatch(r"\(\d+\)", w[4])), key=mid)
    left_col = [w for w in labels if int(w[4][1:-1]) <= 2]      # sl. no., item
    state_cols = [w for w in labels if int(w[4][1:-1]) >= 3]
    left_edge = (mid(left_col[-1]) + mid(state_cols[0])) / 2
    bottom = min(w[1] for w in state_cols)
    banner = [w for w in words if w[4] in ("Value", "%") and w[3] < bottom and mid(w) > left_edge]
    top = max(w[3] for w in banner)

    groups: list[list] = [[] for _ in state_cols]
    for w in words:
        if w[1] >= top - 0.5 and w[3] <= bottom + 0.5 and mid(w) > left_edge:
            nearest = min(range(len(state_cols)), key=lambda i: abs(mid(state_cols[i]) - mid(w)))
            groups[nearest].append(w)

    names = []
    for g in groups:
        g.sort(key=lambda w: (round(w[1]), w[0]))
        text_lines, last_y = [], None
        for w in g:                               # words on the same line join with spaces
            if last_y is not None and abs(w[1] - last_y) < 3:
                text_lines[-1] += " " + w[4]
            else:
                text_lines.append(w[4])
                last_y = w[1]
        names.append(unwrap("\n".join(text_lines)))
    return names


def find_pages(doc: pymupdf.Document) -> dict[str, list[int]]:
    found: dict[str, list[int]] = {s: [] for s in STATEMENTS}
    for page in doc:
        text = page.get_text()
        for s, spec in STATEMENTS.items():
            if re.search(r"(?m)^\s*" + spec["title"], text):
                found[s].append(page.number)
    for s, spec in STATEMENTS.items():
        if len(found[s]) != spec["pages"]:
            raise RuntimeError(f"Statement {s}: expected {spec['pages']} page(s), "
                               f"found {len(found[s])}. Is this the right PDF?")
    return found


# ---------- one parser per table layout --------------------------------------

def check_areas(statement: str, names: list[str], expected: int = N_AREAS) -> None:
    """Every area exactly once (36 States/UTs + All-India unless stated)."""
    if len(names) != expected or len(set(names)) != expected:
        raise RuntimeError(f"Statement {statement}: expected {expected} distinct "
                           f"areas, got {len(set(names))}")


def parse_statement_1(doc, pno):
    body = table_rows(doc[pno])[-1]
    names = lines(body[0])
    plain = [l.split() for l in lines(body[1])]
    imputed = [l.split() for l in lines(body[3])]
    check_areas("1", names)
    rows = []
    for name, (r, u), (ri, ui) in zip(names, plain, imputed, strict=True):
        rows.append([name, "Rural", number(r), number(ri), "1", pno + 1])
        rows.append([name, "Urban", number(u), number(ui), "1", pno + 1])
    return rows


def parse_statement_2(doc, pno, sector, statement):
    table = table_rows(doc[pno])
    labels = [c for c in table[1] if c]
    if labels != FRACTILES:
        raise RuntimeError(f"Statement {statement}: unexpected fractile header {labels}")
    body = table[-1]
    names = lines(body[0])
    values = [l.split() for l in lines(body[1])]
    check_areas(statement, names)
    rows = []
    for name, vals in zip(names, values, strict=True):
        if len(vals) != len(FRACTILES):
            raise RuntimeError(f"Statement {statement}, {name}: {len(vals)} values")
        for label, v in zip(FRACTILES, vals):
            rows.append([name, sector, label, number(v), statement, pno + 1])
    return rows


def parse_statement_3_or_4(doc, pages, sector, statement):
    rows, seen = [], []
    for pno in pages:
        states = column_names(doc[pno])
        body = table_rows(doc[pno])[-1]
        items = []
        for line in lines(body[0]):
            m = re.match(r"^(\d+)\.\s*(.+)$", line)
            if m:
                items.append((int(m.group(1)), m.group(2).strip()))
            else:                      # wrapped label, e.g. 'conveyance&'
                no, label = items[-1]
                items[-1] = (no, f"{label} {line}")
        values = [l.split() for l in lines(body[2])]
        if [n for n, _ in items] != list(range(1, N_ITEMS + 1)) or len(values) != N_ITEMS:
            raise RuntimeError(f"Statement {statement}, page {pno + 1}: expected items 1-{N_ITEMS}")
        for (item_no, label), vals in zip(items, values):
            if len(vals) != len(states):
                raise RuntimeError(f"Statement {statement}, page {pno + 1}, item {item_no}: "
                                   f"{len(vals)} values for {len(states)} states")
            for state, v in zip(states, vals):
                rows.append([state, sector, item_no, label, number(v), statement, pno + 1])
        seen += states
    check_areas(statement, seen)
    return rows


def area_rows(doc, pno, statement, n_values, n_areas=N_AREAS):
    """Tables laid out one State/UT per row: a name, then n_values numbers."""
    out = []
    for row in table_rows(doc[pno]):
        cells = [c for c in row if c]
        if len(cells) == 1 + n_values and all(NUMBER.match(c) for c in cells[1:]):
            out.append((unwrap(cells[0]), [number(c) for c in cells[1:]]))
    check_areas(statement, [name for name, _ in out], n_areas)
    return out


def parse_table_3_2(doc, pno):
    """18 major states + All-India. Kept wide, exactly as printed:
    2022-23 rural, urban, urban-rural difference %, then the same for 2023-24."""
    return [[name, *vals, "T3.2", pno + 1] for name, vals in area_rows(doc, pno, "T3.2", 6, n_areas=19)]


def parse_table_1_1(doc, pno):
    """Columns: FSUs allotted R/U, FSUs surveyed R/U, households R/U/R+U."""
    rows = []
    for name, (fa_r, fa_u, fs_r, fs_u, hh_r, hh_u, hh_all) in area_rows(doc, pno, "T1.1", 7):
        if int(hh_r) + int(hh_u) != int(hh_all):
            raise RuntimeError(f"Table 1.1, {name}: rural + urban households != total")
        rows.append([name, "Rural", fa_r, fs_r, hh_r, "T1.1", pno + 1])
        rows.append([name, "Urban", fa_u, fs_u, hh_u, "T1.1", pno + 1])
    return rows


def parse_table_c1(doc, pno):
    """Columns: RSE % R/U, then 95% CI lower/upper for Rural, then for Urban."""
    rows = []
    for name, (rse_r, rse_u, lo_r, hi_r, lo_u, hi_u) in area_rows(doc, pno, "C1", 6):
        rows.append([name, "Rural", rse_r, lo_r, hi_r, "C1", pno + 1])
        rows.append([name, "Urban", rse_u, lo_u, hi_u, "C1", pno + 1])
    return rows


# ---------- main ----------------------------------------------------------------

def write_csv(name: str, header: list[str], rows: list[list]) -> int:
    with (OUT_DIR / name).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"  {name:<34} {len(rows):>5} rows")
    return len(rows)


def main() -> None:
    if not PDF_PATH.exists():
        raise SystemExit(f"PDF not found: {PDF_PATH}\nDownload it first (Phase 1, step 5).")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open(PDF_PATH)
    pages = find_pages(doc)

    s1 = parse_statement_1(doc, pages["1"][0])
    s2 = (parse_statement_2(doc, pages["2R"][0], "Rural", "2R")
          + parse_statement_2(doc, pages["2U"][0], "Urban", "2U"))
    s3 = (parse_statement_3_or_4(doc, pages["3R"], "Rural", "3R")
          + parse_statement_3_or_4(doc, pages["3U"], "Urban", "3U"))
    s4 = (parse_statement_3_or_4(doc, pages["4R"], "Rural", "4R")
          + parse_statement_3_or_4(doc, pages["4U"], "Urban", "4U"))
    t11 = parse_table_1_1(doc, pages["T1.1"][0])
    c1 = parse_table_c1(doc, pages["C1"][0])
    t32 = parse_table_3_2(doc, pages["T3.2"][0])

    print(f"Read {PDF_PATH.name} ({doc.page_count} pages). Writing to {OUT_DIR}:")
    tail = ["source_statement", "source_page"]
    counts = {
        "hces_s1_mpce_state_sector.csv": write_csv(
            "hces_s1_mpce_state_sector.csv",
            ["state_ut", "sector", "avg_mpce_rs", "avg_mpce_with_imputation_rs", *tail], s1),
        "hces_s2_mpce_fractile.csv": write_csv(
            "hces_s2_mpce_fractile.csv",
            ["state_ut", "sector", "fractile_class", "avg_mpce_rs", *tail], s2),
        "hces_s3_item_value.csv": write_csv(
            "hces_s3_item_value.csv",
            ["state_ut", "sector", "item_no", "item_category", "value_rs_30d", *tail], s3),
        "hces_s4_item_share.csv": write_csv(
            "hces_s4_item_share.csv",
            ["state_ut", "sector", "item_no", "item_category", "share_pct", *tail], s4),
        "hces_t11_sample_size.csv": write_csv(
            "hces_t11_sample_size.csv",
            ["state_ut", "sector", "fsu_allotted", "fsu_surveyed", "sample_households", *tail], t11),
        "hces_c1_mpce_rse_ci.csv": write_csv(
            "hces_c1_mpce_rse_ci.csv",
            ["state_ut", "sector", "rse_pct", "ci95_lower_rs", "ci95_upper_rs", *tail], c1),
        "hces_t32_mpce_trend_major_states.csv": write_csv(
            "hces_t32_mpce_trend_major_states.csv",
            ["state_ut", "rural_2022_23_rs", "urban_2022_23_rs", "urban_rural_diff_2022_23_pct",
             "rural_2023_24_rs", "urban_2023_24_rs", "urban_rural_diff_2023_24_pct", *tail], t32),
    }

    manifest = {
        "source": "MoSPI, NSS Report No. 592: Survey on Household Consumption Expenditure 2023-24",
        "source_url": SOURCE_URL,
        "pdf_file": PDF_PATH.name,
        "pdf_sha256": sha256(PDF_PATH),
        "pdf_pages_used": {s: f"{ps[0] + 1}-{ps[-1] + 1}" if len(ps) > 1 else str(ps[0] + 1)
                           for s, ps in pages.items()},
        "row_counts": counts,
        "extracted_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "extractor": f"pymupdf {pymupdf.__version__}",
    }
    (OUT_DIR / "_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("  _manifest.json (source, checksum, pages used)")


if __name__ == "__main__":
    main()
