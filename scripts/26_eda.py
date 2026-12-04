"""Exploratory data analysis of every input, before any modeling (report Sec. 4).

Reads the raw Google Local WA metadata and review dump (streamed once, ~1 min), the Seattle open
data, the 21+ lists and the label seeds, and writes plain numbers to
  data/processed/ml/eda.json   and   data/processed/ml/eda.md

Usage: python scripts/26_eda.py
"""
from __future__ import annotations

import collections
import gzip
import json
import statistics as st
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from relevant_filter import load_relevant_categories  # noqa: E402

RAW = ROOT / "data" / "raw"
ML = ROOT / "data" / "processed" / "ml"
EXPLORER = ROOT / "data" / "processed" / "explorer"
WA_BBOX = (45.5, 49.1, -124.9, -116.8)  # lat min/max, lon min/max (generous box around Washington)


def pct(x: float) -> float:
    return round(100 * x, 1)


def meta_eda() -> dict:
    rows = []
    with gzip.open(RAW / "google_local" / "meta-Washington.json.gz", "rt", encoding="utf-8") as f:
        for line in f:
            rows.append(json.loads(line))
    n = len(rows)
    ids = collections.Counter(r["gmap_id"] for r in rows)
    miss = lambda key: pct(sum(1 for r in rows if not r.get(key)) / n)  # noqa: E731
    ratings = [r["avg_rating"] for r in rows if r.get("avg_rating") is not None]
    nrev = [r.get("num_of_reviews") or 0 for r in rows]
    cats = collections.Counter(c for r in rows for c in (r.get("category") or []))
    per_biz_cats = [len(r.get("category") or []) for r in rows]
    top = cats.most_common(12)
    tot_cat_links = sum(cats.values())
    relevant = load_relevant_categories()
    in_rel = sum(1 for r in rows if any(c in relevant for c in (r.get("category") or [])))
    out_wa = sum(
        1
        for r in rows
        if r.get("latitude") is not None
        and r.get("longitude") is not None
        and not (WA_BBOX[0] <= float(r["latitude"]) <= WA_BBOX[1] and WA_BBOX[2] <= float(r["longitude"]) <= WA_BBOX[3])
    )
    state = collections.Counter()
    for r in rows:
        s = (r.get("state") or "").lower()
        if "permanently closed" in s:
            state["permanently_closed"] += 1
        elif "temporarily closed" in s:
            state["temporarily_closed"] += 1
    seattle = sum(1 for r in rows if ", Seattle, WA" in (r.get("address") or ""))
    return {
        "n_records": n,
        "n_unique_gmap_id": len(ids),
        "n_repeated_records": n - len(ids),
        "missing_pct": {k: miss(k) for k in ("description", "price", "hours", "MISC", "category", "avg_rating", "address")},
        "zero_reviews_pct": pct(sum(1 for x in nrev if x == 0) / n),
        "rating_mean": round(st.mean(ratings), 2),
        "rating_median": st.median(ratings),
        "rating_ge_4_pct": pct(sum(1 for x in ratings if x >= 4) / len(ratings)),
        "reviews_per_business": {
            "median": st.median(nrev),
            "mean": round(st.mean(nrev), 1),
            "p90": sorted(nrev)[int(0.9 * n)],
            "max": max(nrev),
            "lt5_pct": pct(sum(1 for x in nrev if x < 5) / n),
            "top1pct_share_of_reviews": pct(sum(sorted(nrev, reverse=True)[: n // 100]) / max(sum(nrev), 1)),
        },
        "n_distinct_categories": len(cats),
        "categories_per_business_mean": round(st.mean(per_biz_cats), 2),
        "top_categories": [[c, k, pct(k / n)] for c, k in top],
        "top20_category_link_share_pct": pct(sum(k for _, k in cats.most_common(20)) / tot_cat_links),
        "single_business_categories_pct": pct(sum(1 for k in cats.values() if k == 1) / len(cats)),
        "with_relevant_category_pct": pct(in_rel / n),
        "coords_outside_washington": out_wa,
        "closed_flags": dict(state),
        "closed_pct": pct(sum(state.values()) / n),
        "seattle_address_records": seattle,
    }


def review_eda() -> dict:
    per_year: collections.Counter = collections.Counter()
    ratings: collections.Counter = collections.Counter()
    n = with_text = with_pics = with_resp = 0
    words: list[int] = []
    t0 = time.time()
    with gzip.open(RAW / "google_local" / "review-Washington.json.gz", "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            n += 1
            ts = r.get("time")
            if ts:
                per_year[datetime.fromtimestamp(int(ts) / 1000, tz=timezone.utc).year] += 1
            ratings[r.get("rating")] += 1
            txt = r.get("text")
            if txt:
                with_text += 1
                if n % 50 == 0:  # sample for length
                    words.append(len(txt.split()))
            if r.get("pics"):
                with_pics += 1
            if r.get("resp"):
                with_resp += 1
            if n % 4_000_000 == 0:
                print(f"  reviews scanned {n:,} ({time.time() - t0:.0f}s)")
    return {
        "n_reviews": n,
        "with_text_pct": pct(with_text / n),
        "with_photos_pct": pct(with_pics / n),
        "with_owner_response_pct": pct(with_resp / n),
        "rating_share_pct": {str(k): pct(v / n) for k, v in sorted(ratings.items(), key=lambda kv: str(kv[0]))},
        "median_words_sample": st.median(words),
        "per_year": {int(y): c for y, c in sorted(per_year.items())},
        "years_covered": [min(per_year), max(per_year)],
    }


def other_eda() -> dict:
    out: dict = {}
    pe = pd.read_csv(RAW / "opendata" / "play_equipment.csv")
    out["play_equipment"] = {
        "rows": len(pe),
        "distinct_play_areas": int(pe["Play Area Name"].nunique()),
        "age_design": pe["Age Design"].value_counts().to_dict(),
        "life_cycle": pe["Life Cycle"].value_counts().to_dict(),
        "missing_age_pct": pct(pe["Age Design"].isna().mean()),
        "missing_coords_pct": pct(pe[["x", "y"]].isna().any(axis=1).mean()),
    }
    pf = pd.read_csv(RAW / "opendata" / "park_features_by_pmaid.csv")
    out["park_features"] = {
        "rows": len(pf),
        "distinct_feature_types": int(pf["feature desc"].nunique()),
        "spray_rows": int(pf["feature desc"].astype(str).str.contains("spray", case=False).sum()),
    }
    out["play_area_polygons"] = len(json.load(open(RAW / "opendata" / "play_area.geojson"))["features"])
    out["libraries"] = len(json.load(open(RAW / "opendata" / "libraries.geojson"))["features"])
    city = pd.read_csv(next(RAW.glob("21plus_city_matched*.csv")))
    state = pd.read_csv(next(RAW.glob("21plus_state_only*.csv")))
    out["lists_21plus"] = {
        "city_rows": len(city),
        "state_only_rows": len(state),
        "city_with_state_license_pct": pct(city["has_state_license"].astype(str).str.lower().isin(["true", "1"]).mean())
        if "has_state_license" in city
        else None,
        "city_tiers": city["tier"].value_counts().to_dict() if "tier" in city else None,
        "summary": json.loads((ML / "seed_negatives_21plus_summary.json").read_text()),
    }
    kd = pd.read_csv(ML / "seed_kid_dining.csv")
    kd_all = pd.read_csv(ROOT / "project files" / "kid_friendly_dining_wa.csv")
    out["kid_dining_list"] = {
        "list_rows": len(kd_all),
        "by_region": kd_all["region"].value_counts().to_dict(),
        "by_type": kd_all["type"].value_counts().to_dict(),
        "by_evidence": kd_all["evidence"].value_counts().to_dict(),
        "rows_matched_to_google": int(kd["list_name"].nunique()),
        "positive_businesses": int(kd["gmap_id"].nunique()),
        "match_methods": kd.drop_duplicates("list_name")["match_method"].value_counts().to_dict(),
    }
    fm = json.loads((ML / "metrics.json").read_text())
    out["family_seed_labels"] = {
        k: fm[k] for k in ("n_seed_pos", "n_seed_neg", "seed_source_counts", "n_reviews_used", "review_vocabulary",
                           "n_businesses_modeled") if k in fm
    }
    out["kid_dining_holdout"] = fm.get("kid_dining_holdout")
    ev = json.loads((ML / "label_eval.json").read_text())["L1_label_sources"]
    out["seed_label_counts"] = {t: ev[t]["label_counts"] for t in ("exposure", "age_group", "seasonality")}
    out["seed_majority_accuracy"] = {t: ev[t]["majority"]["accuracy"] for t in ("exposure", "age_group", "seasonality")}
    return out


def main() -> None:
    print("meta …")
    meta = meta_eda()
    print("reviews …")
    rev = review_eda()
    print("open data / lists / seeds …")
    other = other_eda()
    res = {"google_local_meta": meta, "google_local_reviews": rev, **other}
    (ML / "eda.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    lines = ["# Exploratory data analysis (before modeling)", "", "```json", json.dumps(res, indent=1, ensure_ascii=False), "```"]
    (ML / "eda.md").write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(res, indent=1, ensure_ascii=False)[:6000])


if __name__ == "__main__":
    main()
