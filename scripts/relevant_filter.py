"""Shared helper: keep only POIs whose Google category is relevant to child/family trips.

The relevant-category list (core attractions + all dining) lives in
data/processed/explorer/relevant_categories.tsv.  The ML scripts (08, 14, 18) use this
so models are fitted and applied only on that universe.
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELEVANT_TSV = ROOT / "data" / "processed" / "explorer" / "relevant_categories.tsv"

_CACHE: set[str] | None = None


def load_relevant_categories() -> set[str]:
    global _CACHE
    if _CACHE is None:
        if not RELEVANT_TSV.exists():
            raise SystemExit(f"Missing {RELEVANT_TSV}")
        with RELEVANT_TSV.open(encoding="utf-8") as f:
            _CACHE = {r["category"] for r in csv.DictReader(f, delimiter="\t") if r.get("category")}
    return _CACHE


def has_relevant_category(categories) -> bool:
    """categories: list[str] | ';'-joined str | None."""
    if categories is None:
        return False
    if isinstance(categories, str):
        categories = [c for c in categories.split(";") if c]
    rel = load_relevant_categories()
    return any(c in rel for c in categories)


def relevant_gmap_ids() -> dict[str, bool]:
    """gmap_id -> True/False for every business in Seattle_WA + Outside_Seattle_WA."""
    import gzip
    import json

    out: dict[str, bool] = {}
    for name in ("Seattle_WA", "Outside_Seattle_WA"):
        path = ROOT / "data" / "processed" / f"{name}.json.gz"
        if not path.exists():
            continue
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                out[r["gmap_id"]] = has_relevant_category(r.get("category") or [])
    return out


def filter_seed_frame(df, gmap_col: str = "gmap_id"):
    """Drop seed rows matched to a gmap_id whose categories are NOT relevant.

    Rows without a gmap_id are kept (no category information to judge them by).
    """
    if gmap_col not in df.columns:
        return df
    rel = relevant_gmap_ids()
    drop = [
        isinstance(g, str) and g in rel and not rel[g]
        for g in df[gmap_col].tolist()
    ]
    return df.loc[[not d for d in drop]].copy()
