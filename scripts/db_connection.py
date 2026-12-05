r"""
db_connection.py

One place that knows how to reach PostgreSQL. Every other script does:

    from db_connection import get_engine
    engine = get_engine()

Credentials come from the project's .env file, never from the code.
Run this file directly to test the connection:

    .\.venv\Scripts\python.exe scripts\db_connection.py
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, Engine

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ("PGHOST", "PGPORT", "PGDATABASE", "PGUSER", "PGPASSWORD")


def _settings() -> dict[str, str]:
    env_file = ROOT / ".env"
    if not env_file.exists():
        raise SystemExit(f"{env_file} not found. Copy .env.example to .env and fill it in.")
    load_dotenv(env_file, override=True)          # the project's .env always wins
    missing = [k for k in REQUIRED if not os.getenv(k)]
    if missing:
        raise SystemExit(f"Missing in .env: {', '.join(missing)}")
    return {k: os.environ[k] for k in REQUIRED}


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Build the SQLAlchemy engine once and reuse it."""
    s = _settings()
    url = URL.create(                             # escapes special characters in the password
        drivername="postgresql+psycopg2",
        username=s["PGUSER"],
        password=s["PGPASSWORD"],
        host=s["PGHOST"],
        port=int(s["PGPORT"]),
        database=s["PGDATABASE"],
    )
    return create_engine(
        url,
        pool_pre_ping=True,                       # test a pooled connection before using it
        connect_args={"connect_timeout": 5, "application_name": "ami_consumption_engine"},
    )


def run_sql_file(path: Path) -> None:
    """Run a whole .sql file (many statements) in one transaction.

    Uses the driver's cursor directly, so '%' in comments or LIKE patterns is
    never mistaken for a query parameter. If any statement fails, nothing in
    the file is applied.
    """
    sql = Path(path).read_text(encoding="utf-8")
    raw = get_engine().raw_connection()
    try:
        with raw.cursor() as cur:
            cur.execute(sql)
        raw.commit()
    except Exception:
        raw.rollback()
        raise
    finally:
        raw.close()


def test_connection() -> None:
    query = text("""
        SELECT current_database()                  AS database,
               current_user                        AS login_role,
               current_setting('server_version')   AS server_version,
               pg_encoding_to_char(d.encoding)     AS encoding,
               current_setting('TimeZone')         AS timezone,
               r.rolsuper                          AS is_superuser
        FROM pg_database d
        JOIN pg_roles r ON r.rolname = current_user
        WHERE d.datname = current_database()
    """)
    with get_engine().connect() as conn:
        row = conn.execute(query).mappings().one()
    for k, v in row.items():
        print(f"  {k:<15} {v}")
    if row["is_superuser"]:
        print("  WARNING: connected as a superuser. Use the project role (ami_analyst) in .env.")
    print("Connection OK.")


if __name__ == "__main__":
    test_connection()
