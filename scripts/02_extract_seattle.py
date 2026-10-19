"""Extract Seattle businesses and their reviews from Google Local Data (Washington).

Reads the gzipped JSON-lines files one line at a time (never loads the full file),
keeps businesses inside Seattle, then keeps only reviews for those businesses.

Seattle filter = address contains "Seattle, WA" AND coordinates inside a box around
the city. The box is a coarse check that drops mis-geocoded rows; refine it later
with the official city boundary if needed.

Outputs (data/processed/):
  seattle_business.parquet   one row per business
  seattle_review.parquet     one row per review (text kept locally, NOT sent to Render)
  extract_counts.json        counts for the data-size report

Usage: python scripts/02_extract_seattle.py [--raw data/raw/google_local] [--out data/processed]
"""
import argparse
import gzip
import json
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

# Rough bounding box around Seattle city limits (lat/lon).
LAT_MIN, LAT_MAX = 47.48, 47.74
LON_MIN, LON_MAX = -122.46, -122.22

BUSINESS_SCHEMA = pa.schema([
    ("gmap_id", pa.string()), ("name", pa.string()), ("address", pa.string()),
    ("latitude", pa.float64()), ("longitude", pa.float64()),
    ("category", pa.list_(pa.string())), ("avg_rating", pa.float32()),
    ("num_of_reviews", pa.int32()), ("price", pa.string()),
    ("hours", pa.string()), ("misc", pa.string()),   # JSON strings
    ("status", pa.string()), ("url", pa.string()), ("description", pa.string()),
])
REVIEW_SCHEMA = pa.schema([
    ("gmap_id", pa.string()), ("user_id", pa.string()), ("time_ms", pa.int64()),
    ("rating", pa.int8()), ("text", pa.string()), ("has_pics", pa.bool_()),
    ("resp_text", pa.string()),
])


def is_seattle(rec):
    addr = rec.get("address") or ""
    lat, lon = rec.get("latitude"), rec.get("longitude")
    if "Seattle, WA" not in addr or lat is None or lon is None:
        return False
    return LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX


def to_int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def extract_businesses(meta_path, out_path):
    rows, seen, total, bad = [], set(), 0, 0
    with gzip.open(meta_path, "rt", encoding="utf-8") as f:
        for line in f:
            total += 1
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                bad += 1
                continue
            if not is_seattle(r) or r.get("gmap_id") in seen:
                continue
            seen.add(r["gmap_id"])
            rows.append({
                "gmap_id": r["gmap_id"], "name": r.get("name"), "address": r.get("address"),
                "latitude": r.get("latitude"), "longitude": r.get("longitude"),
                "category": r.get("category") or [], "avg_rating": r.get("avg_rating"),
                "num_of_reviews": to_int(r.get("num_of_reviews")), "price": r.get("price"),
                "hours": json.dumps(r.get("hours")) if r.get("hours") is not None else None,
                "misc": json.dumps(r.get("MISC")) if r.get("MISC") is not None else None,
                "status": r.get("state"), "url": r.get("url"), "description": r.get("description"),
            })
    pq.write_table(pa.Table.from_pylist(rows, schema=BUSINESS_SCHEMA), out_path)
    return seen, {"meta_lines": total, "meta_bad_lines": bad, "seattle_businesses": len(rows)}


def extract_reviews(review_path, ids, out_path, batch=200_000):
    writer = pq.ParquetWriter(out_path, REVIEW_SCHEMA)
    buf, total, kept, bad = [], 0, 0, 0
    t0 = time.time()
    with gzip.open(review_path, "rt", encoding="utf-8") as f:
        for line in f:
            total += 1
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                bad += 1
                continue
            if r.get("gmap_id") not in ids:
                continue
            resp = r.get("resp") or {}
            buf.append({
                "gmap_id": r["gmap_id"], "user_id": r.get("user_id"), "time_ms": to_int(r.get("time")),
                "rating": to_int(r.get("rating")), "text": r.get("text"),
                "has_pics": bool(r.get("pics")), "resp_text": resp.get("text") if isinstance(resp, dict) else None,
            })
            kept += 1
            if len(buf) >= batch:
                writer.write_table(pa.Table.from_pylist(buf, schema=REVIEW_SCHEMA))
                buf.clear()
            if total % 1_000_000 == 0:
                print(f"  {total:,} lines read, {kept:,} Seattle reviews kept ({time.time()-t0:.0f}s)")
    if buf:
        writer.write_table(pa.Table.from_pylist(buf, schema=REVIEW_SCHEMA))
    writer.close()
    return {"review_lines": total, "review_bad_lines": bad, "seattle_reviews": kept}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data/raw/google_local")
    ap.add_argument("--out", default="data/processed")
    a = ap.parse_args()
    raw, out = Path(a.raw), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    print("Filtering businesses ...")
    ids, counts = extract_businesses(raw / "meta-Washington.json.gz", out / "seattle_business.parquet")
    print(f"  kept {counts['seattle_businesses']:,} of {counts['meta_lines']:,} Washington businesses")

    print("Filtering reviews (this is the slow step) ...")
    counts.update(extract_reviews(raw / "review-Washington.json.gz", ids, out / "seattle_review.parquet"))
    print(f"  kept {counts['seattle_reviews']:,} of {counts['review_lines']:,} Washington reviews")

    for name in ("seattle_business.parquet", "seattle_review.parquet"):
        counts[f"{name}_mb"] = round((out / name).stat().st_size / 1e6, 1)
    (out / "extract_counts.json").write_text(json.dumps(counts, indent=2))
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
