"""Aggregate Play Equipment Age Design into play-area age seeds and match gmap_id.

Age Design mapping (docs/labels.md):
  2-5 → preschoolers
  5-12 → children
  12-18 → youth
  2-12 → preschoolers + children
POI with ≥2 atomic bands → mixed_age

Outputs:
  data/processed/ml/seed_age_play_equipment.csv
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
import shutil
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT_ML = ROOT / "data" / "processed" / "ml"
ATTACH = Path(
    "/Users/nganguyen/.cursor/projects/Users-nganguyen-Projects-kidtrip-seattle/attachments/"
    "aa2cb318-3ad5-4906-8231-8e14d5628d70/Play_Equipment_5484909891482047264.xlsx_-_Play_Equipment_0.csv"
)
DEST = ROOT / "data" / "raw" / "opendata" / "play_equipment.csv"

AGE_MAP = {
    "2-5": {"preschoolers"},
    "5-12": {"children"},
    "12-18": {"youth"},
    "2-12": {"preschoolers", "children"},
}


def norm_name(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r"[^a-z0-9&+' ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def tokens(s: str) -> set[str]:
    stop = {"the", "and", "of", "a", "an", "park", "play", "area"}
    return set(norm_name(s).split()) - stop


def token_set_ratio(a, b) -> float:
    A, B = tokens(a), tokens(b)
    if not A or not B:
        return 0.0
    return 100.0 * len(A & B) / len(A | B)


def aggregate(df: pd.DataFrame) -> list[dict]:
    by_bands: dict[str, set[str]] = defaultdict(set)
    by_meta: dict[str, dict] = {}
    for _, r in df.iterrows():
        if str(r.get("Life Cycle") or "").upper() != "IN USE":
            continue
        name = str(r.get("Play Area Name") or "").strip()
        if not name or name.lower() == "nan":
            continue
        key = name.lower()
        bands = AGE_MAP.get(str(r.get("Age Design") or "").strip(), set())
        by_bands[key] |= bands
        lat, lon = r.get("y"), r.get("x")  # Age Design file uses x=lon, y=lat
        meta = by_meta.setdefault(key, {"play_area_name": name, "lat": None, "lon": None, "n_equipment": 0})
        meta["n_equipment"] += 1
        try:
            if meta["lat"] is None and lat is not None:
                meta["lat"] = float(lat)
                meta["lon"] = float(lon)
        except (TypeError, ValueError):
            pass
    rows = []
    for key, bands in by_bands.items():
        if not bands:
            label = ""
        elif len(bands) >= 2:
            label = "mixed_age"
        else:
            label = next(iter(bands))
        m = by_meta[key]
        rows.append({
            "play_area_name": m["play_area_name"],
            "age_group": label,
            "atomic_bands": ";".join(sorted(bands)),
            "n_equipment": m["n_equipment"],
            "latitude": m["lat"],
            "longitude": m["lon"],
            "exposure": "outdoor",
            "themes": "outdoor play",
            "seasonality": "yearround",  # playgrounds generally year-round; weather still applies
            "source_id": "seattle_parks_play_equipment",
        })
    return rows


def load_gl_playgrounds() -> list[dict]:
    path = ROOT / "data" / "processed" / "Seattle_WA.json.gz"
    rows = []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            cats = " ".join(r.get("category") or []).lower()
            name = (r.get("name") or "").lower()
            if "play" in cats or "park" in cats or "play" in name or "park" in name:
                rows.append(r)
    return rows


def haversine_m(lat1, lon1, lat2, lon2) -> float:
    import math
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(min(1.0, a)))


def match_rows(seeds: list[dict], gl: list[dict]) -> list[dict]:
    out = []
    for s in seeds:
        best, best_score = None, -1.0
        for g in gl:
            nsim = token_set_ratio(s["play_area_name"], g.get("name") or "")
            dscore = 0.0
            if s.get("latitude") is not None and g.get("latitude") is not None:
                try:
                    d = haversine_m(float(s["latitude"]), float(s["longitude"]),
                                    float(g["latitude"]), float(g["longitude"]))
                    if d <= 250:
                        dscore = max(0.0, 30 - d / 10)
                except (TypeError, ValueError):
                    pass
            score = nsim + dscore
            if score > best_score:
                best_score, best = score, g
        row = dict(s)
        if best and best_score >= 70:
            row["gmap_id"] = best["gmap_id"]
            row["gl_name"] = best.get("name")
            row["match_score"] = round(best_score, 2)
        else:
            row["gmap_id"] = ""
            row["gl_name"] = ""
            row["match_score"] = ""
        out.append(row)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path, default=None)
    a = ap.parse_args()
    src = a.csv
    if src is None:
        if DEST.exists():
            src = DEST
        elif ATTACH.exists():
            DEST.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ATTACH, DEST)
            src = DEST
            print(f"copied Play Equipment → {DEST}")
        else:
            raise SystemExit("Play Equipment CSV not found")
    df = pd.read_csv(src)
    seeds = aggregate(df)
    print(f"play areas with age labels: {len(seeds)}")
    from collections import Counter
    print("label counts:", Counter(s["age_group"] for s in seeds))

    gl = load_gl_playgrounds()
    print(f"GL park/play candidates: {len(gl)}")
    matched = match_rows(seeds, gl)
    OUT_ML.mkdir(parents=True, exist_ok=True)
    path = OUT_ML / "seed_age_play_equipment.csv"
    fields = [
        "play_area_name", "age_group", "atomic_bands", "n_equipment",
        "latitude", "longitude", "exposure", "themes", "seasonality",
        "source_id", "gmap_id", "gl_name", "match_score",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in matched:
            w.writerow(r)
    n_m = sum(1 for r in matched if r.get("gmap_id"))
    print(f"wrote {path} ({n_m}/{len(matched)} matched)")


if __name__ == "__main__":
    main()
