"""Split Google Local WA metadata into Seattle vs rest-of-WA, with border distances.

Seattle rows: address contains "Seattle, WA".
Outside rows: everyone else in meta-Washington.json.gz, plus a new key

  seattle_border_distance_km: {"min": <float>, "max": <float>} | null

where min/max are great-circle km from the business to the closest and farthest
points on the Seattle bounding-box border (same box as scripts/02_extract_seattle.py).
null when latitude/longitude are missing.

Outputs (JSON lines, gzipped — same shape as the UCSD dumps):
  data/processed/Seattle_WA.json.gz
  data/processed/Outside_Seattle_WA.json.gz
  data/processed/wa_split_counts.json

Usage:
  python scripts/06_split_wa_seattle_distance.py
  python scripts/06_split_wa_seattle_distance.py --raw data/raw/google_local --out data/processed
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
from pathlib import Path

# Same coarse Seattle envelope as scripts/02_extract_seattle.py.
LAT_MIN, LAT_MAX = 47.48, 47.74
LON_MIN, LON_MAX = -122.46, -122.22

EARTH_KM = 6371.0

# Generous WA envelope — used only to drop clearly broken geocodes (e.g. lon=180).
WA_LAT_MIN, WA_LAT_MAX = 45.0, 49.5
WA_LON_MIN, WA_LON_MAX = -125.0, -116.0


def parse(path: Path):
    with gzip.open(path, "rt", encoding="utf-8") as g:
        for line in g:
            yield json.loads(line)


def coords_plausible_wa(lat: float, lon: float) -> bool:
    return WA_LAT_MIN <= lat <= WA_LAT_MAX and WA_LON_MIN <= lon <= WA_LON_MAX


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    rlat1, rlon1, rlat2, rlon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    dlat = rlat2 - rlat1
    dlon = rlon2 - rlon1
    a = math.sin(dlat / 2) ** 2 + math.cos(rlat1) * math.cos(rlat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_KM * math.asin(math.sqrt(min(1.0, a)))


def _km_per_deg_lat() -> float:
    return (math.pi / 180.0) * EARTH_KM


def _km_per_deg_lon(lat: float) -> float:
    return (math.pi / 180.0) * EARTH_KM * math.cos(math.radians(lat))


def distance_to_seattle_border_km(lat: float, lon: float) -> dict[str, float]:
    """Min/max great-circle distance (km) from a point to the Seattle bbox border.

    Closest border point: clamp to the rectangle, then if the point is inside the
    box, walk to the nearest of the four edges. Farthest border point is always
    one of the four corners.
    """
    corners = (
        (LAT_MIN, LON_MIN),
        (LAT_MIN, LON_MAX),
        (LAT_MAX, LON_MIN),
        (LAT_MAX, LON_MAX),
    )
    d_max = max(haversine_km(lat, lon, c_lat, c_lon) for c_lat, c_lon in corners)

    inside = LAT_MIN <= lat <= LAT_MAX and LON_MIN <= lon <= LON_MAX
    if inside:
        # Orthodromic distance to each edge ≈ local degrees * km/deg.
        d_lat = _km_per_deg_lat()
        d_lon = _km_per_deg_lon(lat)
        d_min = min(
            (lat - LAT_MIN) * d_lat,
            (LAT_MAX - lat) * d_lat,
            (lon - LON_MIN) * d_lon,
            (LON_MAX - lon) * d_lon,
        )
    else:
        clamp_lat = min(max(lat, LAT_MIN), LAT_MAX)
        clamp_lon = min(max(lon, LON_MIN), LON_MAX)
        d_min = haversine_km(lat, lon, clamp_lat, clamp_lon)

    return {"min": round(d_min, 3), "max": round(d_max, 3)}


def is_seattle_wa(rec: dict) -> bool:
    return "Seattle, WA" in (rec.get("address") or "")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", default="data/raw/google_local")
    ap.add_argument("--out", default="data/processed")
    a = ap.parse_args()
    raw, out = Path(a.raw), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    meta_path = raw / "meta-Washington.json.gz"
    seattle_path = out / "Seattle_WA.json.gz"
    outside_path = out / "Outside_Seattle_WA.json.gz"

    n_in = n_seattle = n_outside = n_outside_no_coords = n_outside_bad_coords = 0
    with (
        gzip.open(seattle_path, "wt", encoding="utf-8") as f_sea,
        gzip.open(outside_path, "wt", encoding="utf-8") as f_out,
    ):
        for rec in parse(meta_path):
            n_in += 1
            if is_seattle_wa(rec):
                n_seattle += 1
                f_sea.write(json.dumps(rec, ensure_ascii=False) + "\n")
                continue

            lat, lon = rec.get("latitude"), rec.get("longitude")
            if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
                lat_f, lon_f = float(lat), float(lon)
                if coords_plausible_wa(lat_f, lon_f):
                    rec["seattle_border_distance_km"] = distance_to_seattle_border_km(lat_f, lon_f)
                else:
                    # Keep the raw (bad) lat/lon; do not invent a distance.
                    rec["seattle_border_distance_km"] = None
                    n_outside_bad_coords += 1
            else:
                rec["seattle_border_distance_km"] = None
                n_outside_no_coords += 1
            n_outside += 1
            f_out.write(json.dumps(rec, ensure_ascii=False) + "\n")

    counts = {
        "meta_lines": n_in,
        "seattle_wa": n_seattle,
        "outside_seattle_wa": n_outside,
        "outside_missing_coords": n_outside_no_coords,
        "outside_implausible_coords": n_outside_bad_coords,
        "seattle_bbox": {
            "lat_min": LAT_MIN,
            "lat_max": LAT_MAX,
            "lon_min": LON_MIN,
            "lon_max": LON_MAX,
            "note": "min/max km are to this bounding-box border, not the official city polygon",
        },
        "Seattle_WA_mb": round(seattle_path.stat().st_size / 1e6, 2),
        "Outside_Seattle_WA_mb": round(outside_path.stat().st_size / 1e6, 2),
    }
    (out / "wa_split_counts.json").write_text(json.dumps(counts, indent=2), encoding="utf-8")
    print(json.dumps(counts, indent=2))
    print(f"→ {seattle_path}")
    print(f"→ {outside_path}")


if __name__ == "__main__":
    main()
