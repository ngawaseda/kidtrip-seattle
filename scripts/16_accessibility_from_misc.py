"""Combine Google MISC.Accessibility with list-derived accessibility flags.

MISC wins for wheelchair_*; list text can add stroller/transit/parking when MISC silent.

Outputs:
  data/processed/ml/venue_accessibility.csv
  data/processed/ml/venue_accessibility_summary.json
"""
from __future__ import annotations

import csv
import gzip
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "ml"

WHEEL_MAP = {
    "wheelchair accessible entrance": "wheelchair_friendly",
    "wheelchair accessible restroom": "wheelchair_friendly",
    "wheelchair accessible parking": "wheelchair_friendly",
    "wheelchair accessible elevator": "wheelchair_friendly",
    "wheelchair accessible seating": "wheelchair_friendly",
}


def misc_flags(misc) -> set[str]:
    flags: set[str] = set()
    if not isinstance(misc, dict):
        return flags
    acc = misc.get("Accessibility") or misc.get("accessibility") or []
    if isinstance(acc, str):
        acc = [acc]
    for item in acc:
        key = str(item).strip().lower()
        if key in WHEEL_MAP:
            flags.add(WHEEL_MAP[key])
        elif "wheelchair" in key:
            flags.add("wheelchair_friendly")
    return flags


def load_list_flags() -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for path in (
        OUT / "seed_seattleattractions_pois.csv",
        OUT / "seed_youth_list_pois.csv",
        OUT / "seed_summer_pools_pois.csv",
    ):
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                gid = (row.get("gmap_id") or "").strip()
                if not gid:
                    continue
                raw = (row.get("accessibility") or "").strip()
                if not raw:
                    continue
                flags = {x.strip() for x in raw.split(";") if x.strip()}
                out.setdefault(gid, set()).update(flags)
    return out


def main() -> None:
    list_flags = load_list_flags()
    path = ROOT / "data" / "processed" / "Seattle_WA.json.gz"
    rows = []
    label_counts = Counter()
    origin_counts = Counter()
    n_with_any = 0

    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            gid = r["gmap_id"]
            mflags = misc_flags(r.get("MISC"))
            lflags = list_flags.get(gid, set())
            # MISC wins for wheelchair; list can add non-wheelchair or fill gaps
            combined = set(mflags)
            for fl in lflags:
                if fl == "wheelchair_friendly" and mflags:
                    continue  # MISC already spoke
                if fl == "wheelchair_friendly" and not mflags:
                    combined.add(fl)
                elif fl != "wheelchair_friendly":
                    combined.add(fl)

            origins = []
            if mflags:
                origins.append("misc")
            if lflags:
                origins.append("list")
            origin = "+".join(origins) if origins else "none"

            if combined:
                n_with_any += 1
            for lab in sorted(combined):
                label_counts[lab] += 1
                rows.append({
                    "gmap_id": gid,
                    "name": r.get("name"),
                    "label": lab,
                    "origin": origin,
                    "misc_raw": json.dumps(
                        (r.get("MISC") or {}).get("Accessibility")
                    ) if isinstance(r.get("MISC"), dict) else "",
                })
            origin_counts[origin] += 1

    OUT.mkdir(parents=True, exist_ok=True)
    out_csv = OUT / "venue_accessibility.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f, fieldnames=["gmap_id", "name", "label", "origin", "misc_raw"]
        )
        w.writeheader()
        w.writerows(rows)
    summary = {
        "n_venues_scanned": sum(origin_counts.values()),
        "n_venues_with_any_flag": n_with_any,
        "label_counts": dict(label_counts),
        "origin_counts": dict(origin_counts),
        "note": "OSM/GTFS transit join deferred (phase 2)",
    }
    (OUT / "venue_accessibility_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))
    print(f"wrote {out_csv} ({len(rows)} label rows)")


if __name__ == "__main__":
    main()
