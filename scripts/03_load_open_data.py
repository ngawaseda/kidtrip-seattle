#!/usr/bin/env python3
"""Load open-data GeoJSON/CSV into source + list_entry (Track 1 P0).

Examples:

  # Inspect columns
  python scripts/03_load_open_data.py data/raw/opendata/play_area.geojson --inspect

  # Dry-run parse (no DB)
  python scripts/03_load_open_data.py data/raw/opendata/play_area.geojson \\
      --source-id seattle_parks_play_area --source-name "Seattle Parks Play Area" \\
      --source-url "https://catalog.data.gov/dataset/play-area" \\
      --name-field PROPNAME --key-field OBJECTID --address-field ADDRESS \\
      --lat-field LATITUDE --lon-field LONGITUDE --label "play area" --dry-run

  # Download + load every P0 open_data row from the allowlist
  python scripts/03_load_open_data.py --from-allowlist --download
  python scripts/03_load_open_data.py --from-allowlist --dry-run

Needs DATABASE_URL in .env unless --dry-run / --inspect.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from blocklist import is_adult_blocked  # noqa: E402

UA = "KidTripSeattleBot/0.1 (+https://github.com/ngawaseda/kidtrip-seattle; CSE6242 Team162)"
ALLOWLIST = ROOT / "data" / "allowlist" / "seattle_kid_sources.yaml"


def load_env():
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def centroid(geom):
    if not geom:
        return None, None
    pts = []

    def walk(c):
        if isinstance(c, (list, tuple)) and c and isinstance(c[0], (int, float)):
            pts.append(c)
        elif isinstance(c, (list, tuple)):
            for x in c:
                walk(x)

    walk(geom.get("coordinates"))
    if not pts:
        return None, None
    lon = sum(p[0] for p in pts) / len(pts)
    lat = sum(p[1] for p in pts) / len(pts)
    return lat, lon


def read_rows(path: Path):
    if path.suffix.lower() in (".geojson", ".json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        for feat in data.get("features", []):
            props = dict(feat.get("properties") or {})
            lat, lon = centroid(feat.get("geometry"))
            props["__lat"], props["__lon"] = lat, lon
            yield props
    else:
        with path.open(newline="", encoding="utf-8-sig") as f:
            yield from csv.DictReader(f)


def to_float(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def download_file(url: str, dest: Path, min_interval_s: float = 2.5) -> Path:
    import requests

    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {url} → {dest}")
    time.sleep(min_interval_s)
    r = requests.get(url, headers={"User-Agent": UA}, timeout=120)
    r.raise_for_status()
    dest.write_bytes(r.content)
    print(f"  wrote {dest.stat().st_size} bytes")
    return dest


def load_allowlist():
    import yaml

    data = yaml.safe_load(ALLOWLIST.read_text(encoding="utf-8")) or {}
    return list(data.get("sources") or [])


def build_entries(rows, *, source_id, source_url, name_field, key_field, address_field, lat_field, lon_field, label):
    out, blocked = [], 0
    for i, r in enumerate(rows):
        name = (r.get(name_field) or "").strip()
        if not name:
            continue
        addr = r.get(address_field) if address_field else None
        label_val = label
        if is_adult_blocked(name, addr, label_val, r.get("feature desc"), r.get("CATEGORY")):
            blocked += 1
            continue
        lat = to_float(r.get(lat_field)) if lat_field else r.get("__lat")
        lon = to_float(r.get(lon_field)) if lon_field else r.get("__lon")
        # Park Features CSV: Service Layer ID alone is not unique — composite key
        if source_id == "seattle_park_features_pmaid":
            key = f"{r.get('PMAID')}:{r.get('Service Layer ID')}:{name}"
            if r.get("PMAID") is not None:
                name = f"{name} (PMAID {r.get('PMAID')})"
        else:
            raw_key = r.get(key_field) if key_field else None
            key = str(raw_key) if raw_key is not None and str(raw_key).strip() != "" else f"row{i}"
        out.append((source_id, key, name, addr, lat, lon, label_val, source_url, None))
    return out, blocked


def upsert(entries, *, source_id, source_name, source_url, kind):
    load_env()
    url = os.environ.get("DATABASE_URL")
    if not url or "USER:PASSWORD" in url or "PASSWORD@" in url:
        sys.exit("DATABASE_URL missing or still a placeholder — set Render URL in .env")
    import psycopg

    with psycopg.connect(url) as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO source (source_id, name, url, kind) VALUES (%s, %s, %s, %s)
               ON CONFLICT (source_id) DO UPDATE SET name = EXCLUDED.name, url = EXCLUDED.url,
               retrieved_at = now()""",
            (source_id, source_name, source_url, kind),
        )
        cur.executemany(
            """INSERT INTO list_entry (source_id, source_key, name, address, latitude, longitude,
                                       list_label, source_url, extract)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (source_id, source_key) DO UPDATE SET
                 name = EXCLUDED.name, address = EXCLUDED.address, latitude = EXCLUDED.latitude,
                 longitude = EXCLUDED.longitude, list_label = EXCLUDED.list_label,
                 source_url = EXCLUDED.source_url, extract = EXCLUDED.extract,
                 retrieved_at = now()""",
            entries,
        )
        cur.execute("SELECT count(*) FROM list_entry WHERE source_id = %s", (source_id,))
        n = cur.fetchone()[0]
        print(f"list_entry now holds {n} rows for {source_id}")
        return n


def load_one_file(path: Path, args) -> int:
    rows = list(read_rows(path))
    if args.inspect:
        cols = sorted(k for k in rows[0] if not k.startswith("__")) if rows else []
        print(f"{len(rows)} rows. Columns: {cols}")
        for r in rows[:3]:
            print({k: v for k, v in r.items()})
        return 0
    for req in ("source_id", "source_name", "name_field"):
        if not getattr(args, req):
            sys.exit(f"--{req.replace('_', '-')} is required (run --inspect to see column names)")
    entries, blocked = build_entries(
        rows,
        source_id=args.source_id,
        source_url=args.source_url,
        name_field=args.name_field,
        key_field=args.key_field,
        address_field=args.address_field,
        lat_field=args.lat_field,
        lon_field=args.lon_field,
        label=args.label,
    )
    print(f"{len(entries)} entries with a name (of {len(rows)} rows); blocked={blocked}")
    if args.dry_run:
        return len(entries)
    return upsert(
        entries,
        source_id=args.source_id,
        source_name=args.source_name,
        source_url=args.source_url,
        kind=args.kind,
    )


def run_from_allowlist(download: bool, dry_run: bool) -> dict[str, int]:
    sources = [s for s in load_allowlist() if s.get("kind") == "open_data" and s.get("priority") == "P0"]
    if not sources:
        sys.exit(f"No P0 open_data sources in {ALLOWLIST}")
    counts = {}
    for s in sources:
        sid = s["id"]
        local = ROOT / s.get("local_file", f"data/raw/opendata/{sid}")
        if download:
            dl = s.get("download_url")
            if not dl:
                sys.exit(f"{sid}: missing download_url")
            download_file(dl, local)
        elif not local.is_file():
            sys.exit(f"{sid}: missing {local} (pass --download)")
        rows = list(read_rows(local))
        entries, blocked = build_entries(
            rows,
            source_id=sid,
            source_url=s.get("url"),
            name_field=s["name_field"],
            key_field=s.get("key_field"),
            address_field=s.get("address_field"),
            lat_field=s.get("lat_field"),
            lon_field=s.get("lon_field"),
            label=s.get("label"),
        )
        print(f"[{sid}] {len(entries)} entries / {len(rows)} rows; blocked={blocked}")
        if dry_run:
            counts[sid] = len(entries)
            continue
        counts[sid] = upsert(
            entries,
            source_id=sid,
            source_name=s["name"],
            source_url=s.get("url"),
            kind="open_data",
        )
    return counts


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", type=Path, nargs="?", help="GeoJSON or CSV path")
    ap.add_argument("--from-allowlist", action="store_true", help="load all P0 open_data allowlist sources")
    ap.add_argument("--download", action="store_true", help="download allowlist download_url first")
    ap.add_argument("--source-id")
    ap.add_argument("--source-name")
    ap.add_argument("--source-url")
    ap.add_argument("--kind", default="open_data", choices=["open_data", "official", "blog"])
    ap.add_argument("--name-field")
    ap.add_argument("--key-field", help="the source's own row id column (recommended)")
    ap.add_argument("--address-field")
    ap.add_argument("--lat-field")
    ap.add_argument("--lon-field")
    ap.add_argument("--label", help="raw list label for every row, e.g. 'play area'")
    ap.add_argument("--inspect", action="store_true", help="print columns and 3 rows, then stop")
    ap.add_argument("--dry-run", action="store_true", help="parse and count, but don't write")
    a = ap.parse_args()

    if a.from_allowlist:
        counts = run_from_allowlist(download=a.download, dry_run=a.dry_run)
        print("counts:", counts)
        return
    if not a.file:
        ap.error("provide a file path or --from-allowlist")
    path = a.file if a.file.is_absolute() else ROOT / a.file
    if a.download and a.source_url and urlparse(a.source_url).scheme in ("http", "https"):
        # optional: --download with explicit file still needs a direct download URL;
        # prefer --from-allowlist --download for P0.
        pass
    if not path.is_file():
        sys.exit(f"file not found: {path}")
    load_one_file(path, a)


if __name__ == "__main__":
    main()
