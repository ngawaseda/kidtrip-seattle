#!/usr/bin/env python3
"""Local sanity check for the Week 1 scaffold (no network, no DATABASE_URL)."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
required = [
    ROOT / "db" / "schema.sql",
    ROOT / "requirements.txt",
    ROOT / "docs" / "labels.md",
    ROOT / "docs" / "team-charter.md",
    ROOT / "docs" / "FIRST_TASKS.md",
    ROOT / "scripts" / "01_download_google_local.sh",
    ROOT / "scripts" / "02_extract_seattle.py",
    ROOT / "scripts" / "03_load_open_data.py",
    ROOT / "scripts" / "04_push_businesses.py",
]

missing = [str(p.relative_to(ROOT)) for p in required if not p.is_file()]
if missing:
    print("MISSING:", ", ".join(missing))
    sys.exit(1)

schema = (ROOT / "db" / "schema.sql").read_text()
for table in ("source", "list_entry", "gl_business", "venue_match", "venue_label", "forecast_hour"):
    if f"CREATE TABLE IF NOT EXISTS {table}" not in schema:
        print(f"schema.sql missing table: {table}")
        sys.exit(1)

try:
    import duckdb  # noqa: F401
    import pyarrow  # noqa: F401
    import psycopg  # noqa: F401
    import requests  # noqa: F401
except ImportError as e:
    print(f"Install deps first: pip install -r requirements.txt ({e})")
    sys.exit(1)

print("Week 1 scaffold OK: required files, schema tables, and Python deps present.")
