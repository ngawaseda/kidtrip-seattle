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
    ROOT / "data" / "allowlist" / "seattle_kid_sources.yaml",
    ROOT / "data" / "allowlist" / "README.md",
    ROOT / "scripts" / "01_download_google_local.sh",
    ROOT / "scripts" / "02_extract_seattle.py",
    ROOT / "scripts" / "03_load_open_data.py",
    ROOT / "scripts" / "04_push_businesses.py",
    ROOT / "scripts" / "05_scrape_allowlist.py",
    ROOT / "scripts" / "06_validate_allowlist.py",
    ROOT / "scripts" / "blocklist.py",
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
    import yaml  # noqa: F401
    import bs4  # noqa: F401
except ImportError as e:
    print(f"Install deps first: pip install -r requirements.txt ({e})")
    sys.exit(1)

# Allowlist must parse and include the three Week 1 P0 open-data ids
allow = yaml.safe_load((ROOT / "data" / "allowlist" / "seattle_kid_sources.yaml").read_text())
ids = {s["id"] for s in allow.get("sources", [])}
for need in ("seattle_parks_play_area", "seattle_park_features_pmaid", "spl_branches"):
    if need not in ids:
        print(f"allowlist missing P0 id: {need}")
        sys.exit(1)

sys.path.insert(0, str(ROOT / "scripts"))
from blocklist import is_adult_blocked  # noqa: E402

if not is_adult_blocked("Nightclub Downtown"):
    print("blocklist failed to flag nightclub")
    sys.exit(1)
if is_adult_blocked("Adult Fitness Equipment"):
    print("blocklist false-positive on Adult Fitness Equipment")
    sys.exit(1)

print("Week 1 scaffold OK: required files, schema tables, allowlist, blocklist, and Python deps present.")
