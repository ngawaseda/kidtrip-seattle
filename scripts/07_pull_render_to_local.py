#!/usr/bin/env python3
"""Pull Render Postgres application tables into local Parquet (+ CSV) for IDE work.

Reads DATABASE_URL from the environment or .env (add ?sslmode=require if missing).
Writes under data/processed/render_export/ (gitignored) plus manifest.json.

  python scripts/07_pull_render_to_local.py
  python scripts/07_pull_render_to_local.py --out data/processed/render_export --no-csv
  python scripts/07_pull_render_to_local.py --skip-empty   # omit 0-row tables

Never commit the export directory or .env.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]

# Application tables from db/schema.sql (order preserved in manifest)
TABLES = (
    "source",
    "list_entry",
    "gl_business",
    "venue_match",
    "venue_label",
    "forecast_hour",
)


def load_env() -> None:
    p = ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"'))


def database_url() -> str:
    load_env()
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url or "USER:PASSWORD" in url or "@HOST." in url:
        sys.exit("DATABASE_URL missing or still a placeholder — set Render URL in .env")
    if "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return url


def pg_type_to_arrow(type_code, type_name: str | None) -> pa.DataType:
    """Best-effort map; fall back to string for arrays/jsonb."""
    name = (type_name or "").lower()
    if name in ("text", "varchar", "character varying", "name", "citext"):
        return pa.string()
    if name in ("int2", "smallint"):
        return pa.int16()
    if name in ("int4", "integer"):
        return pa.int32()
    if name in ("int8", "bigint"):
        return pa.int64()
    if name in ("float4", "real"):
        return pa.float32()
    if name in ("float8", "double precision"):
        return pa.float64()
    if name in ("bool", "boolean"):
        return pa.bool_()
    if name in ("timestamptz", "timestamp with time zone"):
        return pa.timestamp("us", tz="UTC")
    if name in ("timestamp", "timestamp without time zone"):
        return pa.timestamp("us")
    if name in ("json", "jsonb"):
        return pa.string()
    if name.endswith("[]") or name.startswith("_"):
        return pa.string()
    return pa.string()


def fetch_table(cur, table: str) -> tuple[list[str], list[str], list[tuple]]:
    cur.execute(
        """
        SELECT column_name, data_type, udt_name
        FROM information_schema.columns
        WHERE table_schema = 'public' AND table_name = %s
        ORDER BY ordinal_position
        """,
        (table,),
    )
    meta = cur.fetchall()
    if not meta:
        raise SystemExit(f"table not found: {table}")
    cols = [r[0] for r in meta]
    types = [r[2] or r[1] for r in meta]
    # Quote identifiers safely (our table names are fixed snake_case)
    col_sql = ", ".join(f'"{c}"' for c in cols)
    cur.execute(f'SELECT {col_sql} FROM "{table}"')
    rows = cur.fetchall()
    return cols, types, rows


def cell_for_arrow(value, udt: str):
    if value is None:
        return None
    name = (udt or "").lower()
    if name in ("json", "jsonb") or name.endswith("[]") or name.startswith("_"):
        if isinstance(value, (dict, list)):
            return json.dumps(value)
        return str(value)
    return value


def to_arrow_table(cols: list[str], types: list[str], rows: list[tuple]) -> pa.Table:
    arrays = []
    for i, (col, udt) in enumerate(zip(cols, types)):
        values = [cell_for_arrow(r[i], udt) for r in rows]
        arrays.append(pa.array(values, type=pg_type_to_arrow(None, udt)))
    return pa.Table.from_arrays(arrays, names=cols)


def write_csv(path: Path, cols: list[str], rows: list[tuple], types: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            out = []
            for i, v in enumerate(r):
                if v is None:
                    out.append("")
                elif isinstance(v, (dict, list)):
                    out.append(json.dumps(v))
                else:
                    out.append(v)
            w.writerow(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "--out",
        type=Path,
        default=ROOT / "data" / "processed" / "render_export",
        help="export directory (default: data/processed/render_export)",
    )
    ap.add_argument("--no-csv", action="store_true", help="skip CSV sidecar files")
    ap.add_argument("--skip-empty", action="store_true", help="do not write files for 0-row tables")
    ap.add_argument("--tables", nargs="+", default=list(TABLES), help="subset of tables to export")
    a = ap.parse_args()

    out: Path = a.out if a.out.is_absolute() else ROOT / a.out
    out.mkdir(parents=True, exist_ok=True)

    import psycopg

    url = database_url()
    exported_at = datetime.now(timezone.utc).isoformat()
    manifest: dict = {
        "exported_at": exported_at,
        "database_host": url.split("@")[-1].split("/")[0].split("?")[0],
        "tables": [],
    }

    with psycopg.connect(url) as conn, conn.cursor() as cur:
        for table in a.tables:
            cols, types, rows = fetch_table(cur, table)
            n = len(rows)
            entry = {
                "table": table,
                "row_count": n,
                "columns": [{"name": c, "udt": t} for c, t in zip(cols, types)],
                "parquet": None,
                "csv": None,
                "skipped_empty": False,
            }
            print(f"{table}: {n} rows, {len(cols)} cols")
            if n == 0 and a.skip_empty:
                entry["skipped_empty"] = True
                print(f"  skipped (empty)")
                manifest["tables"].append(entry)
                continue

            arrow = to_arrow_table(cols, types, rows)
            pq_path = out / f"{table}.parquet"
            pq.write_table(arrow, pq_path)
            entry["parquet"] = str(pq_path.relative_to(ROOT))
            print(f"  → {pq_path}")

            if not a.no_csv:
                csv_path = out / f"{table}.csv"
                write_csv(csv_path, cols, rows, types)
                entry["csv"] = str(csv_path.relative_to(ROOT))
                print(f"  → {csv_path}")

            manifest["tables"].append(entry)

    man_path = out / "manifest.json"
    man_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"manifest → {man_path}")
    nonempty = [t for t in manifest["tables"] if t["row_count"] > 0]
    print(f"done: {len(nonempty)} non-empty / {len(manifest['tables'])} tables → {out}")


if __name__ == "__main__":
    main()
