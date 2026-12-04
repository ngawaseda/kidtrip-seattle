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
import math
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from relevant_filter import BUSINESS_NAMES, business_path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "explorer"
ML = ROOT / "data" / "processed" / "ml"

# Adult-only category terms, matched on WORD BOUNDARIES within a single category string
# (plain substring matching wrongly flagged "Barbecue", "Public ..." etc.).
ADULT_CATEGORY_RE = re.compile(
    r"\b(bar|pub|gastropub|night ?club|cocktail|liquor store|beer store|hookah|strip club|"
    r"adult entertainment|casino|cannabis|marijuana|vape|tobacco|brewery|distillery|"
    r"wine store|beer garden)\b",
    re.I,
)


# "<food/drink> bar" is a food counter, not an adult venue: Juice bar, Sushi bar, Espresso bar,
# Snack bar, Poke bar, Oyster bar ... The leading food word is the main keyword, so these
# phrases are blanked out before the adult regex runs. Plain "Bar", "Wine bar", "Sports bar",
# "Cocktail bar" etc. are NOT listed here and stay adult-only.
FAMILY_BAR_RE = re.compile(
    r"\b(juice|sushi|espresso|coffee|snack|salad|poke|salsa|oyster|smoothie|ice cream|yogurt|"
    r"frozen yogurt|tea|boba|milk tea|milkshake|dessert|candy|chocolate|crepe|waffle|donut|bagel|"
    r"taco|burrito|sandwich|noodle|ramen|soup|pizza|breakfast|brunch|raw|fruit|health|protein|"
    r"cereal|cookie|pretzel)\s+bars?\b",
    re.I,
)


def adult_category_hit(cat: str) -> bool:
    """True if a single category string is an adult-only category (word-boundary match)."""
    return bool(ADULT_CATEGORY_RE.search(FAMILY_BAR_RE.sub(" ", cat)))


# Name cues for adult-only venues whose Google category is generic (e.g. a winery listed only as
# "Tourist attraction"). "bar" is NOT used on names: "Bar-B-Que", "Barbecue" would match.
ADULT_NAME_RE = re.compile(
    r"\b(winery|wineries|wine|wines|cellars?|wine tasting|brewing|brewhouse|brewery|brewpub|taproom|"
    r"tap house|distillery|ciderworks|cideries|cidery|cannabis|dispensary|marijuana|tavern|saloon|night ?club|strip club|"
    r"casino|vape|smoke shop|hookah|public house|speakeasy)\b",
    re.I,
)


def load_coords() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for path in (business_path(n) for n in BUSINESS_NAMES):  # pre-filtered relevant dataset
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
    """True if ANY category looks adult-only (used for the legacy/loose check)."""
    if isinstance(cats, str):
        cats = [c for c in cats.split(";") if c]
    return any(adult_category_hit(c) for c in cats)


def is_adult_poi(cats: list[str], core: set[str], name: str = "") -> bool:
    """Adult-only decision for a POI.

    * primary (first) category is adult -> adult;
    * otherwise adult only when it has an adult category AND no core family/leisure category,
      so e.g. the Space Needle (observation deck + wine bar) stays but a "Restaurant, Bar" is dropped.
    """
    if name and ADULT_NAME_RE.search(name):
        return True
    if not cats:
        return False
    if adult_category_hit(cats[0]):
        return True
    if is_adult_category(cats) and not any(c in core for c in cats):
        return True
    return False


def load_core_categories() -> set[str]:
    path = OUT / "relevant_categories.tsv"
    if not path.exists():
        return set()
    df = pd.read_csv(path, sep="\t")
    return set(df.loc[df["tier"] == "core", "category"].astype(str))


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


def load_kid_dining_ids() -> set[str]:
    """Curated kid-friendly restaurants / cafes (scripts/27): explicit evidence, so they are kept in the
    catalogue even when Google lists a bar / brewery / pub category ("kid-friendly, serves alcohol")."""
    path = ML / "seed_kid_dining.csv"
    if not path.exists():
        return set()
    return {str(x) for x in pd.read_csv(path, usecols=["gmap_id"])["gmap_id"].dropna()}


def load_family_scores() -> pd.DataFrame:
    path = ML / "predictions.csv"
    if not path.exists():
        return pd.DataFrame(columns=["gmap_id", "sup_logit_pred", "sup_logit_score", "seed_label"])
    cols = ["gmap_id", "sup_logit_pred", "sup_logit_score", "seed_label"]
    df = pd.read_csv(path, usecols=lambda c: c in cols)
    df["gmap_id"] = df["gmap_id"].astype(str)
    return df


DUP_LISTING_METERS = 60.0


def _norm_name(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(name or "").lower())


def _meters(a: dict, b: dict) -> float:
    r = 6371000.0
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dphi = p2 - p1
    dlmb = math.radians(b["lon"] - a["lon"])
    h = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def dedupe_rows(rows: list[dict]) -> tuple[list[dict], int, int, dict[str, dict]]:
    """Make every place appear once, without losing any reviews.

    1. The business dump repeats some records verbatim: keep one row per gmap_id (the copies are
       the same listing, so nothing is added up).
    2. Google sometimes has two listings (different gmap_id) for one place: same name within
       DUP_LISTING_METERS. They are MERGED into the listing with the most reviews (the primary,
       which supplies name, labels and coordinates): review counts are added and the rating is the
       review-weighted mean. The ids of the merged listings are returned so that script 25 can pool
       their review text and photos for the place card.

    Returns (rows, n_repeated_rows, n_merged_listings, merges) where
    merges = {primary_gmap_id: {"aliases": [...], "num_of_reviews": n, "avg_rating": r}}.
    Order of the remaining rows is unchanged.
    """
    best: dict[str, dict] = {}
    for r in rows:
        cur = best.get(r["gmap_id"])
        if cur is None or r["num_of_reviews"] > cur["num_of_reviews"]:
            best[r["gmap_id"]] = r
    unique = [r for r in rows if best[r["gmap_id"]] is r]
    n_dup_id = len(rows) - len(unique)

    by_name: dict[str, list[dict]] = {}
    for r in unique:
        by_name.setdefault(_norm_name(r["name"]), []).append(r)
    merges: dict[str, dict] = {}
    absorbed: set[str] = set()
    for same in by_name.values():
        if len(same) < 2:
            continue
        kept: list[dict] = []
        for r in sorted(same, key=lambda x: (-x["num_of_reviews"], x["gmap_id"])):
            primary = next((k for k in kept if _meters(r, k) <= DUP_LISTING_METERS), None)
            if primary is None:
                kept.append(r)
                continue
            absorbed.add(r["gmap_id"])
            m = merges.setdefault(
                primary["gmap_id"],
                {"aliases": [], "num_of_reviews": primary["num_of_reviews"], "avg_rating": primary["avg_rating"]},
            )
            m["aliases"].append(r["gmap_id"])
            n_old, n_new = m["num_of_reviews"], r["num_of_reviews"]
            ratings = [(m["avg_rating"], n_old), (r["avg_rating"], n_new)]
            rated = [(x, n) for x, n in ratings if x is not None and n > 0]
            if rated:
                m["avg_rating"] = round(sum(x * n for x, n in rated) / sum(n for _, n in rated), 2)
            elif m["avg_rating"] is None:
                m["avg_rating"] = r["avg_rating"]
            m["num_of_reviews"] = n_old + n_new
    for r in unique:
        m = merges.get(r["gmap_id"])
        if m:
            r["num_of_reviews"] = m["num_of_reviews"]
            r["avg_rating"] = m["avg_rating"]
    out = [r for r in unique if r["gmap_id"] not in absorbed]
    return out, n_dup_id, len(absorbed), merges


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
    kid_dining = load_kid_dining_ids()
    access = load_access()
    rules = load_category_theme_rules()

    df = pred.merge(fam, on="gmap_id", how="left")

    cat_group = load_category_groups()
    relevant = load_relevant_categories()
    core_cats = load_core_categories()
    print(f"relevant categories (core+dining): {len(relevant)}")

    rows = []
    n_adult = 0
    n_gold_kept = 0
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

        adult = gid in adult_ids or is_adult_poi(cats, core_cats, str(r.name or ""))
        gold = gid in kid_dining
        if adult and gold:
            adult = False
            n_gold_kept += 1

        if adult:
            n_adult += 1
            continue

        theme = theme_from_cats(cats, rules)

        # Category relevance (core + dining): keep POIs with >=1 relevant category
        rel_cats = [x for x in cats if x in relevant]
        if relevant and not rel_cats and not gold:
            n_not_relevant += 1
            continue

        groups = sorted(
            {cat_group[x] for x in rel_cats if x in cat_group},
            key=lambda g: GROUP_ORDER.index(g) if g in GROUP_ORDER else 99,
        )
        if gold and not groups:
            groups = ["Restaurant"]  # a family brewery / taproom listed only under a bar category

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
            # ambiguous seasonal cues are treated as open year-round in the explorer
            "seasonality": "yearround" if r.seasonality == "seasonal_other" else r.seasonality,
            "exposure": r.exposure,
            "accessibility": access.get(gid, []),
            "region": r.region,
            "avg_rating": float(r.avg_rating) if r.avg_rating is not None and not pd.isna(r.avg_rating) else None,
            "num_of_reviews": int(r.num_of_reviews) if r.num_of_reviews is not None and not pd.isna(r.num_of_reviews) else 0,
        })

    rows, n_dup_id, n_dup_listing, merges = dedupe_rows(rows)
    print(f"removed {n_dup_id} repeated gmap_id rows; merged {n_dup_listing} duplicate listings into {len(merges)} places")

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
    (OUT / "merged_listings.json").write_text(json.dumps(merges, indent=1), encoding="utf-8")

    summary = {
        "n_kept": len(rows),
        "n_seattle": len(seattle),
        "n_outside": len(rows) - len(seattle),
        "n_excluded_adult": n_adult,
        "n_kept_kid_dining_gold_despite_adult_flag": n_gold_kept,
        "n_excluded_not_relevant_category": n_not_relevant,
        "n_relevant_categories": len(relevant),
        "n_skipped_no_coords": n_nocoord,
        "n_removed_repeated_gmap_id": n_dup_id,
        "n_merged_duplicate_listings": n_dup_listing,
        "n_places_with_merged_listings": len(merges),
    }
    (OUT / "build_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
