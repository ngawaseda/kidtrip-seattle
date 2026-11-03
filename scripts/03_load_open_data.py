"""Load a downloaded open-data file (GeoJSON or CSV) into the list_entry table.

Download each dataset by hand first (from its catalog page) into data/raw/opendata/,
then load it with the right column names, e.g.:

  python scripts/03_load_open_data.py data/raw/opendata/play_area.geojson \
      --source-id seattle_parks_play_area --source-name "Seattle Parks Play Area" \
      --source-url "https://catalog.data.gov/dataset/seattle-parks-and-recreation-gis-map-layer-web-services-url-play-area-e568d" \
      --name-field PROPNAME --address-field ADDRESS --lat-field LATITUDE --lon-field LONGITUDE \
      --label "play area"

  python scripts/03_load_open_data.py data/raw/opendata/libraries.geojson \
      --source-id spl_branches --source-name "Seattle Public Library branches" \
      --source-url "https://data.seattle.gov/dataset/Seattle-Public-Libraries" \
      --name-field NAME --address-field ADDRESS --lat-field LATITUDE --lon-field LONGITUDE \
      --label library

Run with --inspect first to print the file's column names and first rows.
Needs DATABASE_URL in the environment (or .env) unless --dry-run is given.
"""
import argparse
import csv
import json
import os
import sys
from pathlib import Path


def load_env():
    p = Path(".env")
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def centroid(geom):
    """Point for any GeoJSON geometry: the point itself, or the mean of all vertices."""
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


def read_rows(path):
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", type=Path)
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

    rows = list(read_rows(a.file))
    if a.inspect:
        print(f"{len(rows)} rows. Columns: {sorted(k for k in rows[0] if not k.startswith('__'))}" if rows else "no rows")
        for r in rows[:3]:
            print({k: v for k, v in r.items()})
        return
    for req in ("source_id", "source_name", "name_field"):
        if not getattr(a, req):
            sys.exit(f"--{req.replace('_', '-')} is required (run --inspect to see column names)")

    out = []
    for i, r in enumerate(rows):
        name = (r.get(a.name_field) or "").strip()
        if not name:
            continue
        lat = to_float(r.get(a.lat_field)) if a.lat_field else r.get("__lat")
        lon = to_float(r.get(a.lon_field)) if a.lon_field else r.get("__lon")
        key = str(r.get(a.key_field)) if a.key_field and r.get(a.key_field) is not None else f"row{i}"
        out.append((a.source_id, key, name, r.get(a.address_field) if a.address_field else None,
                    lat, lon, a.label, a.source_url))
    print(f"{len(out)} entries with a name (of {len(rows)} rows)")
    if a.dry_run:
        return

    load_env()
    import psycopg
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn, conn.cursor() as cur:
        # conn.execute(Path("./scripts/03_create_tables.sql").read_text()) # uncomment if need to create tables
        cur.execute(
            """INSERT INTO source (source_id, name, url, kind) VALUES (%s, %s, %s, %s)
               ON CONFLICT (source_id) DO UPDATE SET name = EXCLUDED.name, url = EXCLUDED.url,
               retrieved_at = now()""",
            (a.source_id, a.source_name, a.source_url, a.kind))
        cur.executemany(
            """INSERT INTO list_entry (source_id, source_key, name, address, latitude, longitude,
                                       list_label, source_url)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (source_id, source_key) DO UPDATE SET
                 name = EXCLUDED.name, address = EXCLUDED.address, latitude = EXCLUDED.latitude,
                 longitude = EXCLUDED.longitude, list_label = EXCLUDED.list_label,
                 retrieved_at = now()""",
            out)
        cur.execute("SELECT count(*) FROM list_entry WHERE source_id = %s", (a.source_id,))
        print(f"list_entry now holds {cur.fetchone()[0]} rows for {a.source_id}")


if __name__ == "__main__":
    main()