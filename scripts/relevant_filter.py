"""Shared helper: keep only POIs whose Google category is relevant to child/family trips.

The relevant-category list (core attractions + all dining) lives in
data/processed/explorer/relevant_categories.tsv.

scripts/23_build_relevant_dataset.py applies that list ONCE and writes pre-filtered
business files + seed CSVs under data/processed/relevant/.  Those are what gets committed
to GitHub; the full (unfiltered) Google Local extracts stay local.  The ML scripts
(08, 14, 18, 19, 21) read the pre-filtered files through business_path() / seed_path(),
so nothing has to be re-filtered on every retrain.
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELEVANT_TSV = ROOT / "data" / "processed" / "explorer" / "relevant_categories.tsv"

FULL_DIR = ROOT / "data" / "processed"
RELEVANT_DIR = FULL_DIR / "relevant"
BUSINESS_NAMES = ("Seattle_WA", "Outside_Seattle_WA")
SEED_FILES = (
    "seed_seattleattractions_pois.csv",
    "seed_youth_list_pois.csv",
    "seed_summer_pools_pois.csv",
    "seed_age_play_equipment.csv",
)

_CACHE: set[str] | None = None


def business_path(name: str, relevant: bool = True) -> Path:
    """Path of a business extract (Seattle_WA / Outside_Seattle_WA).

    relevant=True  -> pre-filtered copy that is committed to git (default);
    relevant=False -> full local extract (not stored in git).
    """
    path = (RELEVANT_DIR if relevant else FULL_DIR) / f"{name}.json.gz"
    if not path.exists():
        hint = (
            "run: python scripts/23_build_relevant_dataset.py"
            if relevant
            else "rebuild it with scripts/06_split_wa_seattle_distance.py (full extracts are not stored in git)"
        )
        raise SystemExit(f"Missing {path}; {hint}")
    return path


def seed_path(name: str, relevant: bool = True) -> Path:
    """Path of a seed CSV: pre-filtered copy (default) or the original under ml/.

    The original may not exist (callers skip missing seed files); the pre-filtered copy is
    required once the dataset has been built.
    """
    if not relevant:
        return FULL_DIR / "ml" / name
    path = RELEVANT_DIR / name
    if not path.exists() and (FULL_DIR / "ml" / name).exists():
        raise SystemExit(f"Missing {path}; run: python scripts/23_build_relevant_dataset.py")
    return path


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
    """gmap_id -> True/False for every business in the FULL Seattle_WA + Outside_Seattle_WA.

    Only needed by scripts/23_build_relevant_dataset.py (needs the full local extracts).
    """
    import gzip
    import json

    out: dict[str, bool] = {}
    for name in BUSINESS_NAMES:
        path = business_path(name, relevant=False)
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                out[r["gmap_id"]] = has_relevant_category(r.get("category") or [])
    return out


def filter_seed_frame(df, gmap_col: str = "gmap_id", rel: dict[str, bool] | None = None):
    """Drop seed rows matched to a gmap_id whose categories are NOT relevant.

    Rows without a gmap_id are kept (no category information to judge them by).
    Used by scripts/23_build_relevant_dataset.py to create the pre-filtered seed CSVs.
    """
    if gmap_col not in df.columns:
        return df
    if rel is None:
        rel = relevant_gmap_ids()
    drop = [
        isinstance(g, str) and g in rel and not rel[g]
        for g in df[gmap_col].tolist()
    ]
    return df.loc[[not d for d in drop]].copy()
