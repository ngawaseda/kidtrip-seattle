"""Build the offline "place card" data: address, hours, kid-relevant amenities, review snippets, photos.

The explorer's place card first asks Google Places for live photos / reviews / hours. When Google has
no match (or no API key), the card falls back to this dataset, which comes from the Google Local WA
dump used for the ML work (reviews are 2010-2021, so they are labelled as such in the UI).

Inputs : data/processed/explorer/pois_wa.json   (POIs shown in the explorer)
         data/processed/explorer/merged_listings.json  (duplicate Google listings merged by script 19:
                 their reviews, photos and amenities are pooled into the surviving place)
         data/processed/relevant/{Seattle_WA,Outside_Seattle_WA}.json.gz  (business metadata)
         data/raw/google_local/review-Washington.json.gz                   (streamed once, ~1 min)
Output : data/processed/explorer/place_details.json.gz   {gmap_id: details}

Photos are only the public image URLs that reviewers attached on Google Maps (no files are copied).
Reviewer names are shortened to "First L.".

Usage:
  python scripts/25_build_place_details.py
  python scripts/25_build_place_details.py --reviews 4 --photos 8
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from relevant_filter import BUSINESS_NAMES, RELEVANT_DIR, business_path  # noqa: E402

EXPLORER = ROOT / "data" / "processed" / "explorer"
RAW_REVIEWS = ROOT / "data" / "raw" / "google_local" / "review-Washington.json.gz"
OUT = EXPLORER / "place_details.json.gz"

# MISC sections that matter for a family trip, in display order.
FEATURE_SECTIONS = ("Children", "Amenities", "Highlights", "Accessibility", "Atmosphere", "Planning")
SIZE_SUFFIX = re.compile(r"=[wh]\d[^/]*$")


def short_name(name: str) -> str:
    parts = (name or "").split()
    if not parts:
        return "Google user"
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0]}."


def pic_urls(pics) -> list[str]:
    """Reviewer photo URLs without the size suffix (the UI appends =w640)."""
    out: list[str] = []
    if not isinstance(pics, list):
        return out
    for p in pics:
        urls = p.get("url") if isinstance(p, dict) else None
        if isinstance(urls, str):
            urls = [urls]
        for u in urls or []:
            if isinstance(u, str) and u.startswith("https://") and "googleusercontent" in u:
                out.append(SIZE_SUFFIX.sub("", u))
    return out


def clean_address(name: str, address: str | None) -> str | None:
    if not address:
        return None
    if name and address.startswith(name + ", "):
        return address[len(name) + 2 :]
    return address


def meta_record(b: dict) -> dict:
    misc = b.get("MISC") if isinstance(b.get("MISC"), dict) else {}
    features: list[str] = []
    for sec in FEATURE_SECTIONS:
        for v in misc.get(sec) or []:
            if v not in features:
                features.append(v)
    state = str(b.get("state") or "")
    status = None
    low = state.lower()
    if "permanently closed" in low:
        status = "permanently_closed"
    elif "temporarily closed" in low:
        status = "temporarily_closed"
    hours = b.get("hours")
    return {
        "address": clean_address(b.get("name") or "", b.get("address")),
        "price": b.get("price") or None,
        "description": b.get("description") or None,
        "hours": hours if isinstance(hours, list) and hours else None,
        "features": features[:12],
        "status": status,
        "rating": b.get("avg_rating"),
        "n_reviews": b.get("num_of_reviews"),
        "reviews": [],
        "photos": [],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reviews", type=int, default=4, help="review snippets kept per place")
    ap.add_argument("--photos", type=int, default=8, help="reviewer photos kept per place")
    ap.add_argument("--chars", type=int, default=320, help="max characters per review")
    ap.add_argument("--min-chars", type=int, default=40)
    a = ap.parse_args()

    if not RAW_REVIEWS.exists():
        raise SystemExit(f"Missing {RAW_REVIEWS} (raw Google Local dump is not stored in git)")
    ids = {p["gmap_id"] for p in json.loads((EXPLORER / "pois_wa.json").read_text(encoding="utf-8"))}
    print(f"explorer POIs: {len(ids):,}")

    merged_path = EXPLORER / "merged_listings.json"
    merges: dict[str, dict] = json.loads(merged_path.read_text(encoding="utf-8")) if merged_path.exists() else {}
    alias_to_primary = {a: pid for pid, m in merges.items() if pid in ids for a in m["aliases"]}
    print(f"merged duplicate listings: {len(alias_to_primary):,} into {len(merges):,} places")

    meta_ids = ids | set(alias_to_primary)
    meta: dict[str, dict] = {}
    for name in BUSINESS_NAMES:
        with gzip.open(business_path(name, True), "rt", encoding="utf-8") as f:
            for line in f:
                b = json.loads(line)
                if b["gmap_id"] in meta_ids:
                    meta[b["gmap_id"]] = meta_record(b)
    details: dict[str, dict] = {gid: meta[gid] for gid in ids if gid in meta}
    for alias, primary in alias_to_primary.items():
        d, extra = details.get(primary), meta.get(alias)
        if d is None or extra is None:
            continue
        for field in ("address", "price", "description", "hours"):
            d[field] = d[field] or extra[field]
        d["features"] = list(dict.fromkeys(d["features"] + extra["features"]))[:12]
        # a place is closed only if every listing for it says so
        if d["status"] and not extra["status"]:
            d["status"] = None
    for pid, m in merges.items():
        if pid in details:
            details[pid]["rating"] = m["avg_rating"]
            details[pid]["n_reviews"] = m["num_of_reviews"]
    print(f"with metadata: {len(details):,}")

    # (time, rating, author, text) kept sorted newest-first, bounded.
    texts: dict[str, list[tuple[int, int, str, str]]] = {}
    pics: dict[str, list[tuple[int, str]]] = {}
    t0 = time.time()
    n = 0
    with gzip.open(RAW_REVIEWS, "rt", encoding="utf-8") as f:
        for line in f:
            n += 1
            if n % 4_000_000 == 0:
                print(f"  scanned {n:,} reviews ({time.time() - t0:.0f}s)")
            if '"gmap_id"' not in line:
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            gid = r.get("gmap_id")
            gid = alias_to_primary.get(gid, gid)  # reviews of merged listings go to the surviving place
            if gid not in details:
                continue
            ts = int(r.get("time") or 0)
            text = " ".join((r.get("text") or "").split())
            if len(text) >= a.min_chars:
                if len(text) > a.chars:
                    text = text[: a.chars].rsplit(" ", 1)[0] + "…"
                bag = texts.setdefault(gid, [])
                bag.append((ts, int(r.get("rating") or 0), short_name(r.get("name") or ""), text))
                if len(bag) > a.reviews * 4:
                    bag.sort(reverse=True)
                    del bag[a.reviews * 2 :]
            urls = pic_urls(r.get("pics"))
            if urls:
                pb = pics.setdefault(gid, [])
                pb.extend((ts, u) for u in urls)
                if len(pb) > a.photos * 2:
                    pb.sort(reverse=True)
                    del pb[a.photos :]

    for gid, d in details.items():
        bag, seen_rev = [], set()
        for item in sorted(texts.get(gid, []), reverse=True):
            key = (item[2], item[3])  # the dump sometimes repeats a review
            if key not in seen_rev:
                seen_rev.add(key)
                bag.append(item)
        bag = bag[: a.reviews]
        d["reviews"] = [
            {
                "author": au,
                "rating": ra,
                "text": tx,
                "date": datetime.fromtimestamp(ts / 1000, tz=timezone.utc).strftime("%Y-%m") if ts else None,
            }
            for ts, ra, au, tx in bag
        ]
        seen: list[str] = []
        for _, u in sorted(pics.get(gid, []), reverse=True):
            if u not in seen:
                seen.append(u)
        d["photos"] = seen[: a.photos]

    with gzip.open(OUT, "wt", encoding="utf-8", compresslevel=9) as f:
        json.dump(details, f, ensure_ascii=False, separators=(",", ":"))
    n_rev = sum(1 for d in details.values() if d["reviews"])
    n_pic = sum(1 for d in details.values() if d["photos"])
    n_closed = sum(1 for d in details.values() if d["status"])
    print(
        f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1e6:.1f} MB): {len(details):,} places; "
        f"{n_rev:,} with review text, {n_pic:,} with photos, {n_closed:,} flagged closed"
    )


if __name__ == "__main__":
    main()
