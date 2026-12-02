"""Consolidate seed + rule labels into venue_label-shaped CSV rows.

Outputs:
  data/processed/ml/venue_labels_export.csv
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "ml"


def add(rows: list[dict], gmap_id: str, label_type: str, label: str, origin: str, confidence: float = 1.0):
    gmap_id = (gmap_id or "").strip()
    label = (label or "").strip()
    if not gmap_id or not label:
        return
    rows.append({
        "gmap_id": gmap_id,
        "label_type": label_type,
        "label": label,
        "origin": origin,
        "confidence": confidence,
    })


def from_seed_csv(path: Path, origin: str, rows: list[dict]) -> None:
    if not path.exists():
        return
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            gid = r.get("gmap_id") or ""
            if r.get("exposure"):
                add(rows, gid, "exposure", r["exposure"], origin)
            if r.get("age_group"):
                add(rows, gid, "age_group", r["age_group"], origin)
            if r.get("seasonality"):
                add(rows, gid, "seasonality", r["seasonality"], origin)
            for theme in (r.get("themes") or "").split(";"):
                add(rows, gid, "theme", theme, origin)
            for acc in (r.get("accessibility") or "").split(";"):
                add(rows, gid, "accessibility", acc, origin)


def main() -> None:
    rows: list[dict] = []
    from_seed_csv(OUT / "seed_seattleattractions_pois.csv", "list", rows)
    from_seed_csv(OUT / "seed_youth_list_pois.csv", "list", rows)
    from_seed_csv(OUT / "seed_summer_pools_pois.csv", "list", rows)
    from_seed_csv(OUT / "seed_age_play_equipment.csv", "opendata", rows)

    # Seasonality rules for all Seattle venues
    sea_path = OUT / "venue_seasonality.csv"
    if sea_path.exists():
        with sea_path.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                add(rows, r["gmap_id"], "seasonality", r["seasonality"], r.get("origin") or "rule", 0.7)

    # Accessibility MISC+list
    acc_path = OUT / "venue_accessibility.csv"
    if acc_path.exists():
        with acc_path.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                add(rows, r["gmap_id"], "accessibility", r["label"], r.get("origin") or "misc", 0.9)

    # Dedup by PK shape
    seen = set()
    deduped = []
    for r in rows:
        key = (r["gmap_id"], r["label_type"], r["label"], r["origin"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(r)

    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "venue_labels_export.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["gmap_id", "label_type", "label", "origin", "confidence"])
        w.writeheader()
        w.writerows(deduped)
    print(f"wrote {len(deduped)} rows → {path}")


if __name__ == "__main__":
    main()
