"""Build slim explorer POI dataset (exclude adult_only).

Joins label predictions, coords, accessibility, family scores, theme defaults.

Outputs:
  data/processed/explorer/pois.parquet
  data/processed/explorer/pois_seattle.json
  data/processed/explorer/pois_wa.json
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "explorer"
ML = ROOT / "data" / "processed" / "ml"

ADULT_CATEGORY_SUBSTR = (
    "bar", "pub", "night club", "nightclub", "cocktail", "wine bar",
    "liquor store", "beer store", "hookah", "strip club", "adult entertainment",
    "casino", "cannabis", "marijuana", "vape", "tobacco", "brewery", "distillery",
    "wine store", "beer garden",
)


def load_coords() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for path in (
        ROOT / "data" / "processed" / "Seattle_WA.json.gz",
        ROOT / "data" / "processed" / "Outside_Seattle_WA.json.gz",
    ):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                gid = r.get("gmap_id")
                if not gid:
                    continue
                lat, lon = r.get("latitude"), r.get("longitude")
                if lat is None or lon is None:
                    continue
                try:
                    lat_f, lon_f = float(lat), float(lon)
                except (TypeError, ValueError):
                    continue
                if abs(lat_f) > 90 or abs(lon_f) > 180:
                    continue
                out[gid] = {
                    "lat": lat_f,
                    "lon": lon_f,
                    "address": r.get("address") or "",
                    "category_list": r.get("category") or [],
                }
    return out


def load_category_theme_rules() -> list[dict]:
    path = ML / "category_label_defaults.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["rules"]


def theme_from_cats(cats: list[str], rules: list[dict]) -> str:
    joined = " | ".join(c.lower() for c in cats)
    for rule in rules:
        pats = [p.strip() for p in rule["category_pattern"].split("|")]
        if any(p in joined for p in pats):
            themes = (rule.get("themes") or "").strip()
            if themes:
                return themes.split(";")[0].strip()
    return ""


def is_adult_category(cats: list[str] | str) -> bool:
    if isinstance(cats, str):
        text = cats.lower()
    else:
        text = " ".join(cats).lower()
    return any(a in text for a in ADULT_CATEGORY_SUBSTR)


def load_relevant_categories() -> set[str]:
    """Categories kept for child/family trips: core attractions + all dining.

    Source: data/processed/explorer/relevant_categories.tsv (tier, category, ...).
    Empty set disables the filter.
    """
    path = OUT / "relevant_categories.tsv"
    if not path.exists():
        print("WARN: relevant_categories.tsv missing; category filter disabled")
        return set()
    df = pd.read_csv(path, sep="\t")
    return set(df["category"].dropna().astype(str))


def load_category_groups() -> dict[str, str]:
    """category -> broad group (from scripts/20_build_category_groups.py)."""
    path = OUT / "category_groups.tsv"
    if not path.exists():
        print("WARN: category_groups.tsv missing; run scripts/20_build_category_groups.py")
        return {}
    df = pd.read_csv(path, sep="\t")
    return dict(zip(df["category"].astype(str), df["group"].astype(str)))


GROUP_ORDER = [
    "Restaurant", "Cafe & sweets", "Nature", "Physical activity", "Recreation",
    "Sightseeing", "Shopping", "Tours & rentals", "Services",
]


def load_access() -> dict[str, list[str]]:
    path = ML / "venue_accessibility.csv"
    out: dict[str, list[str]] = {}
    if not path.exists():
        return out
    df = pd.read_csv(path, usecols=["gmap_id", "label"])
    for gid, g in df.groupby("gmap_id"):
        out[str(gid)] = sorted({str(x) for x in g["label"].dropna().unique()})
    return out


def load_adult_negatives() -> set[str]:
    path = ML / "seed_negatives_21plus.csv"
    if not path.exists():
        return set()
    df = pd.read_csv(path, usecols=["gmap_id"])
    return {str(x) for x in df["gmap_id"].dropna().astype(str)}


def load_family_scores() -> pd.DataFrame:
    path = ML / "predictions.csv"
    if not path.exists():
        return pd.DataFrame(columns=["gmap_id", "sup_logit_pred", "sup_logit_score", "seed_label"])
    cols = ["gmap_id", "sup_logit_pred", "sup_logit_score", "seed_label"]
    df = pd.read_csv(path, usecols=lambda c: c in cols)
    df["gmap_id"] = df["gmap_id"].astype(str)
    return df


def main() -> None:
    print("loading predictions …")
    pred = pd.read_parquet(ML / "poi_label_predictions.parquet")
    pred["gmap_id"] = pred["gmap_id"].astype(str)

    print("loading coords …")
    coords = load_coords()
    print(f"  coords: {len(coords)}")

    print("loading family scores / adult / access / themes …")
    fam = load_family_scores()
    adult_ids = load_adult_negatives()
    access = load_access()
    rules = load_category_theme_rules()

    df = pred.merge(fam, on="gmap_id", how="left")

    cat_group = load_category_groups()
    relevant = load_relevant_categories()
    print(f"relevant categories (core+dining): {len(relevant)}")

    rows = []
    n_adult = 0
    n_nocoord = 0
    n_not_relevant = 0
    for r in df.itertuples(index=False):
        gid = r.gmap_id
        c = coords.get(gid)
        if not c:
            n_nocoord += 1
            continue
        cats = c["category_list"] or (
            str(r.categories).split(";") if getattr(r, "categories", None) else []
        )
        cats = [x for x in cats if x]

        adult = False
        if gid in adult_ids:
            adult = True
        elif is_adult_category(cats):
            adult = True
        else:
            seed = getattr(r, "seed_label", None)
            pred_bin = getattr(r, "sup_logit_pred", None)
            try:
                if seed is not None and not (isinstance(seed, float) and pd.isna(seed)):
                    if int(seed) == 0:
                        adult = True
                elif pred_bin is not None and not (isinstance(pred_bin, float) and pd.isna(pred_bin)):
                    if int(pred_bin) == 0 and is_adult_category(str(getattr(r, "categories", "") or "")):
                        adult = True
            except (TypeError, ValueError):
                pass

        if adult:
            n_adult += 1
            continue

        theme = theme_from_cats(cats, rules)

        # Category relevance (core + dining): keep POIs with >=1 relevant category
        rel_cats = [x for x in cats if x in relevant]
        if relevant and not rel_cats:
            n_not_relevant += 1
            continue

        groups = sorted(
            {cat_group[x] for x in rel_cats if x in cat_group},
            key=lambda g: GROUP_ORDER.index(g) if g in GROUP_ORDER else 99,
        )

        rows.append({
            "gmap_id": gid,
            "name": r.name,
            "lat": c["lat"],
            "lon": c["lon"],
            "address": c["address"],
            "categories": rel_cats if relevant else cats,
            "all_categories": cats,
            "groups": groups,
            "theme": theme,
            "age_group": r.age_group,
            "seasonality": r.seasonality,
            "exposure": r.exposure,
            "accessibility": access.get(gid, []),
            "region": r.region,
            "avg_rating": float(r.avg_rating) if r.avg_rating is not None and not pd.isna(r.avg_rating) else None,
            "num_of_reviews": int(r.num_of_reviews) if r.num_of_reviews is not None and not pd.isna(r.num_of_reviews) else 0,
        })

    out_df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)

    # parquet with list columns as JSON strings for portability
    pq = out_df.copy()
    pq["categories"] = pq["categories"].apply(json.dumps)
    pq["all_categories"] = pq["all_categories"].apply(json.dumps)
    pq["groups"] = pq["groups"].apply(json.dumps)
    pq["accessibility"] = pq["accessibility"].apply(json.dumps)
    pq.to_parquet(OUT / "pois.parquet", index=False)

    def slim(recs: list[dict]) -> list[dict]:
        return [
            {
                "gmap_id": x["gmap_id"],
                "name": x["name"],
                "lat": x["lat"],
                "lon": x["lon"],
                "categories": x["categories"],
                "groups": x["groups"],
                "theme": x["theme"],
                "age_group": x["age_group"],
                "seasonality": x["seasonality"],
                "exposure": x["exposure"],
                "accessibility": x["accessibility"],
                "region": x["region"],
                "avg_rating": x["avg_rating"],
            }
            for x in recs
        ]

    seattle = [r for r in rows if r["region"] == "seattle"]
    (OUT / "pois_seattle.json").write_text(json.dumps(slim(seattle)), encoding="utf-8")
    (OUT / "pois_wa.json").write_text(json.dumps(slim(rows)), encoding="utf-8")

    summary = {
        "n_kept": len(rows),
        "n_seattle": len(seattle),
        "n_outside": len(rows) - len(seattle),
        "n_excluded_adult": n_adult,
        "n_excluded_not_relevant_category": n_not_relevant,
        "n_relevant_categories": len(relevant),
        "n_skipped_no_coords": n_nocoord,
    }
    (OUT / "build_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
