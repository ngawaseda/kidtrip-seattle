"""Filter the Google Local extracts + seed CSVs to relevant categories ONCE.

Reads the FULL local extracts (not stored in git):
  data/processed/Seattle_WA.json.gz
  data/processed/Outside_Seattle_WA.json.gz
and keeps only businesses with >=1 category listed in
data/processed/explorer/relevant_categories.tsv (core attractions + all dining).

Writes the pre-filtered dataset that IS committed to GitHub:
  data/processed/relevant/Seattle_WA.json.gz
  data/processed/relevant/Outside_Seattle_WA.json.gz
  (plus the businesses on the curated kid-friendly dining list, see scripts/27_match_kid_dining.py)
  data/processed/relevant/seed_*.csv        (seed rows matched to a non-relevant business dropped)
  data/processed/relevant/summary.json

Model training / classification (08, 14, 18, 19, 21) read these files directly, so retraining
never has to re-apply the category filter.  Re-run this script only when
relevant_categories.tsv or the full extracts change.

Usage:
    python scripts/23_build_relevant_dataset.py
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from relevant_filter import (  # noqa: E402
    BUSINESS_NAMES,
    RELEVANT_DIR,
    SEED_FILES,
    business_path,
    filter_seed_frame,
    has_relevant_category,
    load_relevant_categories,
)

ML = ROOT / "data" / "processed" / "ml"
KID_DINING = ML / "seed_kid_dining.csv"  # curated kid-friendly restaurants (scripts/27)


def gold_keep_ids() -> set[str]:
    """Businesses on the curated kid-friendly dining list stay even if their Google category is a
    bar / brewery / pub (family taprooms), because the list is explicit evidence."""
    if not KID_DINING.exists():
        return set()
    return set(pd.read_csv(KID_DINING)["gmap_id"].dropna().astype(str))


def main() -> None:
    RELEVANT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"relevant categories: {len(load_relevant_categories())}")

    keep_ids = gold_keep_ids()
    print(f"kid-friendly dining gold ids kept regardless of category: {len(keep_ids)}")
    flags: dict[str, bool] = {}
    summary: dict = {"businesses": {}, "seeds": {}}
    for name in BUSINESS_NAMES:
        src = business_path(name, relevant=False)
        dst = RELEVANT_DIR / f"{name}.json.gz"
        n_in = n_out = 0
        with gzip.open(src, "rt", encoding="utf-8") as fin, gzip.open(dst, "wt", encoding="utf-8") as fout:
            for line in fin:
                if not line.strip():
                    continue
                n_in += 1
                r = json.loads(line)
                ok = has_relevant_category(r.get("category") or []) or r["gmap_id"] in keep_ids
                flags[r["gmap_id"]] = ok
                if ok:
                    n_out += 1
                    fout.write(line if line.endswith("\n") else line + "\n")
        summary["businesses"][name] = {"in": n_in, "kept": n_out, "mb": round(dst.stat().st_size / 1e6, 2)}
        print(f"{name}: kept {n_out:,} / {n_in:,}  ({dst.stat().st_size / 1e6:.1f} MB)")

    for fname in SEED_FILES:
        src = ML / fname
        if not src.exists():
            print(f"skip missing seed {fname}")
            continue
        df = pd.read_csv(src)
        kept = filter_seed_frame(df, rel=flags)
        kept.to_csv(RELEVANT_DIR / fname, index=False)
        summary["seeds"][fname] = {"in": len(df), "kept": len(kept)}
        print(f"{fname}: kept {len(kept)} / {len(df)} rows")

    (RELEVANT_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"wrote {RELEVANT_DIR}")


if __name__ == "__main__":
    main()
