"""Assign seasonality labels: summer | winter | yearround | seasonal_other.

Priority:
  1. Explicit list seeds (summer pools, seattleattractions curated)
  2. Category defaults
  3. Keyword rules on name+categories
  4. Fallback seasonal_other

Outputs:
  data/processed/ml/venue_seasonality.csv
  data/processed/ml/venue_seasonality_summary.json
"""
from __future__ import annotations

import csv
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from label_rules import seasonality_from_text  # noqa: E402

OUT = ROOT / "data" / "processed" / "ml"


def load_category_defaults():
    path = OUT / "category_label_defaults.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["rules"]


def cat_season(cats: list[str], rules: list[dict]) -> str | None:
    joined = " | ".join(c.lower() for c in cats)
    for rule in rules:
        pats = [p.strip() for p in rule["category_pattern"].split("|")]
        if any(p in joined for p in pats):
            s = rule.get("seasonality") or ""
            return s or None
    return None


def load_list_overrides() -> dict[str, tuple[str, str]]:
    """gmap_id → (seasonality, origin)."""
    out: dict[str, tuple[str, str]] = {}
    for path, origin in (
        (OUT / "seed_summer_pools_pois.csv", "list:summer_pools"),
        (OUT / "seed_seattleattractions_pois.csv", "list:seattleattractions"),
        (OUT / "seed_youth_list_pois.csv", "list:youth"),
        (OUT / "seed_age_play_equipment.csv", "list:play_equipment"),
    ):
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                gid = (row.get("gmap_id") or "").strip()
                sea = (row.get("seasonality") or "").strip()
                if not gid or not sea:
                    continue
                if sea not in {"summer", "winter", "yearround", "seasonal_other"}:
                    continue
                # Prefer summer/winter over weaker origins when conflict
                if gid in out:
                    prev, _ = out[gid]
                    if prev in {"summer", "winter"} and sea == "seasonal_other":
                        continue
                    if prev == "summer" and sea != "summer":
                        continue
                out[gid] = (sea, origin)
    return out


def main() -> None:
    rules = load_category_defaults()
    overrides = load_list_overrides()
    path = ROOT / "data" / "processed" / "Seattle_WA.json.gz"
    rows = []
    counts = Counter()
    origins = Counter()

    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            gid = r["gmap_id"]
            cats = r.get("category") or []
            name = r.get("name") or ""
            blob = f"{name} {' '.join(cats)}"

            if gid in overrides:
                sea, origin = overrides[gid]
            else:
                # Strong name cues for summer outdoor swimming before generic defaults
                low = blob.lower()
                if any(k in low for k in (
                    "spray park", "wading pool", "outdoor pool", "water park",
                    "beach", "lifeguard",
                )) or (("pool" in low) and ("outdoor" in low or "wading" in low or "spray" in low)):
                    sea, origin = "summer", "keyword_summer"
                else:
                    sea = cat_season(cats, rules)
                    origin = "category_default" if sea else ""
                    if not sea:
                        sea = seasonality_from_text(blob)
                        origin = "keyword_rule"

            rows.append({
                "gmap_id": gid,
                "name": name,
                "categories": ";".join(cats),
                "seasonality": sea,
                "origin": origin,
            })
            counts[sea] += 1
            origins[origin] += 1

    OUT.mkdir(parents=True, exist_ok=True)
    out_csv = OUT / "venue_seasonality.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["gmap_id", "name", "categories", "seasonality", "origin"])
        w.writeheader()
        w.writerows(rows)
    summary = {"n": len(rows), "by_label": dict(counts), "by_origin": dict(origins)}
    (OUT / "venue_seasonality_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"wrote {out_csv}")


if __name__ == "__main__":
    main()
