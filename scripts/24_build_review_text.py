"""Collect a short review-text digest per relevant POI, used as extra ML features.

Streams the full Washington review dump once (about 16.5M reviews, ~1 minute) and keeps, for every
business in data/processed/relevant/, up to --max-reviews reviews (each cut to --per-review chars).
The digest is small enough to commit, so scripts 18/21 can use review keywords without the
multi-GB raw dump.

Output: data/processed/relevant/review_text.parquet  (gmap_id, review_text, n_reviews)

Usage:
  python scripts/24_build_review_text.py
  python scripts/24_build_review_text.py --max-reviews 8 --per-review 250
"""
from __future__ import annotations

import argparse
import gzip
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from relevant_filter import BUSINESS_NAMES, RELEVANT_DIR, business_path  # noqa: E402

RAW_REVIEWS = ROOT / "data" / "raw" / "google_local" / "review-Washington.json.gz"
OUT = RELEVANT_DIR / "review_text.parquet"


def relevant_ids() -> set[str]:
    ids: set[str] = set()
    for name in BUSINESS_NAMES:
        with gzip.open(business_path(name, True), "rt", encoding="utf-8") as f:
            for line in f:
                ids.add(json.loads(line)["gmap_id"])
    return ids


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-reviews", type=int, default=5, help="reviews kept per business")
    ap.add_argument("--per-review", type=int, default=300, help="max characters kept per review")
    ap.add_argument("--min-chars", type=int, default=25, help="skip reviews shorter than this")
    a = ap.parse_args()

    if not RAW_REVIEWS.exists():
        raise SystemExit(f"Missing {RAW_REVIEWS} (the raw Google Local review dump is not stored in git)")
    ids = relevant_ids()
    print(f"relevant businesses: {len(ids):,}")

    bags: dict[str, list[str]] = defaultdict(list)
    t0 = time.time()
    n = 0
    with gzip.open(RAW_REVIEWS, "rt", encoding="utf-8") as f:
        for line in f:
            n += 1
            if n % 4_000_000 == 0:
                print(f"  scanned {n:,} reviews; {len(bags):,} businesses with text ({time.time() - t0:.0f}s)")
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            gid = r.get("gmap_id")
            if gid not in ids or len(bags[gid] if gid in bags else ()) >= a.max_reviews:
                continue
            t = " ".join((r.get("text") or "").split())
            if len(t) < a.min_chars:
                continue
            bags[gid].append(t[: a.per_review])

    df = pd.DataFrame(
        {
            "gmap_id": list(bags),
            "review_text": [" ".join(v) for v in bags.values()],
            "n_reviews": [len(v) for v in bags.values()],
        }
    )
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False, compression="zstd")
    print(
        f"scanned {n:,} reviews in {time.time() - t0:.0f}s -> {len(df):,}/{len(ids):,} businesses "
        f"have review text; wrote {OUT} ({OUT.stat().st_size / 1e6:.1f} MB)"
    )


if __name__ == "__main__":
    main()
