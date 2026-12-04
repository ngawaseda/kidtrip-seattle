"""Sample ~150 Seattle POIs for an independent audit set (critical-review P0).

Stratified (fixed seed):
  50 with a category default on exposure
  50 without a category default (model / keyword)
  30 where keyword rule and the cascade's model label disagree on exposure
  20 restaurants / cafes (supporting destinations)

Excludes curated gold seeds (lists, play equipment, kid dining) and the
family-friendliness seed table. Category-default *rules* are pattern tables, not
POI-specific, so they are not excluded by id.

Writes:
  data/processed/ml/audit_sample.csv   — ids + evidence (no cascade predictions)
  data/processed/ml/audit_sample_meta.json
"""
from __future__ import annotations

import gzip
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ML = ROOT / "data" / "processed" / "ml"
EXP = ROOT / "data" / "processed" / "explorer"
SEED = 6242

SEED_FILES = [
    "seed_seattleattractions_pois.csv",
    "seed_youth_list_pois.csv",
    "seed_summer_pools_pois.csv",
    "seed_age_play_equipment.csv",
    "seed_kid_dining.csv",
    "seed_labels.csv",
    "seed_negatives_21plus.csv",
]

REST_RE = re.compile(
    r"restaurant|cafe|coffee|bakery|ice cream|pizza|sandwich|burger|diner|bistro|tea house",
    re.I,
)


def seed_ids() -> set[str]:
    ids: set[str] = set()
    for name in SEED_FILES:
        p = ML / name
        if not p.exists():
            continue
        df = pd.read_csv(p)
        if "gmap_id" in df.columns:
            ids |= set(df["gmap_id"].astype(str))
    return ids


def load_details() -> dict:
    with gzip.open(EXP / "place_details.json.gz") as f:
        return json.load(f)


def evidence_row(gid: str, name: str, cats: str, details: dict) -> dict:
    d = details.get(gid) or {}
    revs = d.get("reviews") or []
    snippets = " | ".join(
        (r.get("text") or "")[:160] for r in revs[:3] if r.get("text")
    )
    feats = ", ".join(d.get("features") or [])
    return {
        "gmap_id": gid,
        "name": name,
        "categories": cats,
        "description": (d.get("description") or "")[:400],
        "features": feats[:300],
        "review_snippets": snippets[:500],
        "status": d.get("status"),
        "rating": d.get("rating"),
        "n_reviews": d.get("n_reviews"),
    }


def main() -> None:
    rng = np.random.default_rng(SEED)
    preds = pd.read_parquet(ML / "poi_label_predictions.parquet")
    sea = preds[preds["region"] == "seattle"].copy()
    exclude = seed_ids()
    pool = sea[~sea["gmap_id"].astype(str).isin(exclude)].copy()
    pool["cats"] = pool["categories"].fillna("").astype(str)
    pool["is_rest"] = pool["cats"].apply(lambda s: bool(REST_RE.search(s)))

    # Keyword exposure from name+categories (independent of cascade decision).
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    from label_rules import exposure_from_text

    pool["kw_exposure"] = pool.apply(
        lambda r: exposure_from_text(f"{r['name']} {r['cats']}"), axis=1
    )
    # "Disagree" stratum: cascade used the model, and keyword (when it fires) differs.
    disagree_mask = (pool["exposure_origin"] == "model") & pool["kw_exposure"].notna() & (
        pool["kw_exposure"] != pool["exposure"]
    )

    with_cat = pool[pool["exposure_origin"] == "category_default"]
    no_cat = pool[pool["exposure_origin"].isin(["model", "keyword_rule", "review_keyword"])]
    disagree = pool[disagree_mask]
    rest = pool[pool["is_rest"]]

    def take(df: pd.DataFrame, n: int, used: set[str]) -> pd.DataFrame:
        avail = df[~df["gmap_id"].astype(str).isin(used)]
        if len(avail) == 0:
            return avail.iloc[0:0]
        n = min(n, len(avail))
        idx = rng.choice(avail.index.to_numpy(), size=n, replace=False)
        return avail.loc[idx]

    used: set[str] = set()
    parts = []
    for label, df, n in [
        ("with_category_default", with_cat, 50),
        ("without_category_default", no_cat, 50),
        ("rule_model_disagree", disagree, 30),
        ("restaurant_cafe", rest, 20),
    ]:
        chunk = take(df, n, used)
        # Top up from the broader pool if a stratum is thin.
        if len(chunk) < n:
            extra = take(pool, n - len(chunk), used | set(chunk["gmap_id"].astype(str)))
            chunk = pd.concat([chunk, extra], ignore_index=False)
        chunk = chunk.copy()
        chunk["stratum"] = label
        used |= set(chunk["gmap_id"].astype(str))
        parts.append(chunk)
        print(f"  {label}: {len(chunk)}")

    sample = pd.concat(parts).drop_duplicates("gmap_id")
    details = load_details()
    rows = [
        {
            **evidence_row(str(r.gmap_id), str(r.name), str(r.cats), details),
            "stratum": r.stratum,
        }
        for r in sample.itertuples()
    ]
    out = pd.DataFrame(rows)
    out_path = ML / "audit_sample.csv"
    out.to_csv(out_path, index=False)
    meta = {
        "seed": SEED,
        "n": len(out),
        "strata": out["stratum"].value_counts().to_dict(),
        "n_excluded_seeds": len(exclude),
        "n_pool": int(len(pool)),
        "note": "Evidence only; cascade predictions deliberately omitted for blind labeling.",
    }
    (ML / "audit_sample_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"Wrote {out_path} ({len(out)} rows)")


if __name__ == "__main__":
    main()
