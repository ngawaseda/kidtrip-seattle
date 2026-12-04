"""Unsupervised + supervised family-friendly business classifiers (WA Google Local).

Builds business-level review features from ALL reviews (script 24 bag of words), fits several unsupervised models, and compares
them to a supervised benchmark trained on seed labels:

  Positive seeds
    - curated kid-friendly restaurants / cafes (scripts/27_match_kid_dining.py; they override
      category and 21+ negatives, e.g. family-oriented taprooms)
    - Visit Seattle top-10 family list venues (name-matched)
    - Google categories that are child-oriented by definition (park, museum, …)
  Negative seeds
    - Google categories that are adult-oriented (bar, night club, liquor store, …)

Unsupervised models (no labels used while fitting):
  1. lexicon_score     — keyword rate in reviews + category tokens
  2. kmeans_k2         — KMeans (k=2) on TF-IDF
  3. gmm_k2            — GaussianMixture (k=2) on truncated SVD of TF-IDF
  4. nmf_topics        — NMF topics → cluster by kid vs adult topic mass
  5. kmeans_k8_mapped  — KMeans (k=8), map each cluster by seed majority

Supervised benchmark (same TF-IDF features):
  - logistic_regression
  - linear_svc

Usage:
  python scripts/08_family_friendly_models.py
  python scripts/08_family_friendly_models.py --scope seattle   # faster (default)
  python scripts/08_family_friendly_models.py --scope wa        # all WA businesses (reported results)

Writes under data/processed/ml/:
  business_features.parquet, seed_labels.csv, predictions.csv,
  metrics.json, cluster_summaries.json, report.md
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp
from sklearn.cluster import KMeans
from sklearn.decomposition import NMF, TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.mixture import GaussianMixture
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "ml"
sys.path.insert(0, str(ROOT / "scripts"))
from relevant_filter import business_path  # noqa: E402
import review_features as rf  # noqa: E402

# --- category heuristics (align with docs/labels.md) ----------------------------
KID_CATEGORY_SUBSTR = (
    "park", "playground", "museum", "zoo", "aquarium", "library", "science",
    "children", "kids", "amusement", "aquarium", "botanical", "nature center",
    "community center", "swimming pool", "beach", "aquarium", "tour attraction",
    "aquarium", "planetarium", "aquarium",
)
# Dedup while preserving order later
KID_CATEGORY_SUBSTR = tuple(dict.fromkeys(KID_CATEGORY_SUBSTR))

ADULT_CATEGORY_SUBSTR = (
    "bar", "pub", "night club", "nightclub", "cocktail", "wine bar",
    "liquor store", "beer store", "hookah", "strip club", "adult entertainment",
    "casino", "cannabis", "marijuana", "vape", "tobacco", "brewery", "distillery",
    "wine store", "beer garden",
)

KID_REVIEW_TERMS = (
    "kids", "kid", "children", "child", "family", "families", "toddler", "toddlers",
    "playground", "stroller", "school", "classroom", "field trip", "birthday party",
    "interactive", "hands-on", "science", "museum", "zoo", "aquarium", "carousel",
)
ADULT_REVIEW_TERMS = (
    "bar", "beer", "cocktail", "cocktails", "whiskey", "wine", "vodka", "tequila",
    "drunk", "nightlife", "happy hour", "shots", "bartender", "ipa", "taproom",
    "21+", "21 and over", "over 21", "cannabis", "hookah",
)

TOKEN_RE = re.compile(r"[a-z0-9']+")


def norm_name(s) -> str:
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = str(s).lower()
    s = s.replace("&amp;", "&").replace("’", "'").replace("‘", "'")
    s = re.sub(r"[^a-z0-9&+' ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def category_hit(categories: list[str] | None, needles: tuple[str, ...]) -> bool:
    cats = " | ".join(categories or []).lower()
    return any(n in cats for n in needles)


# Adult categories are matched on WORD BOUNDARIES (plain substring wrongly hit "Barber shop",
# "Barbecue restaurant"), and "<food> bar" (Juice bar, Sushi bar, Espresso bar, Snack bar ...)
# is a food counter, not an adult venue. Keep in sync with scripts/19_build_explorer_pois.py.
FAMILY_BAR_RE = re.compile(
    r"\b(juice|sushi|espresso|coffee|snack|salad|poke|salsa|oyster|smoothie|ice cream|yogurt|"
    r"frozen yogurt|tea|boba|milk tea|milkshake|dessert|candy|chocolate|crepe|waffle|donut|bagel|"
    r"taco|burrito|sandwich|noodle|ramen|soup|pizza|breakfast|brunch|raw|fruit|health|protein|"
    r"cereal|cookie|pretzel)\s+bars?\b",
    re.I,
)
ADULT_CATEGORY_RE = re.compile(
    r"\b(" + "|".join(re.escape(n) for n in ADULT_CATEGORY_SUBSTR) + r")\b", re.I
)


def adult_category_hit(categories: list[str] | None) -> bool:
    return any(ADULT_CATEGORY_RE.search(FAMILY_BAR_RE.sub(" ", c or "")) for c in (categories or []))


def parse_jsonl_gz(path: Path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def load_visit_seattle_venues() -> list[str]:
    p = OUT / "visit_seattle_family_venues.json"
    if p.exists():
        return json.loads(p.read_text())["venues"]
    # Fallback: minimal list if harvest file missing
    return [
        "Space Needle", "Pacific Science Center", "Seattle Aquarium",
        "Woodland Park Zoo", "Pike Place Market", "Museum of Pop Culture",
        "Gas Works Park", "Seattle Children's Museum", "Ballard Locks",
    ]


def load_businesses(scope: str, relevant: bool = True) -> pd.DataFrame:
    """Load WA meta (Seattle split files) into a DataFrame.

    relevant=True reads the pre-filtered dataset (data/processed/relevant/, built by
    scripts/23_build_relevant_dataset.py); False reads the full local extracts.
    """
    rows = []
    names = ["Seattle_WA"] if scope == "seattle" else ["Seattle_WA", "Outside_Seattle_WA"]
    files = [business_path(n, relevant) for n in names]
    for path in files:
        for rec in parse_jsonl_gz(path):
            rows.append({
                "gmap_id": rec.get("gmap_id"),
                "name": rec.get("name"),
                "address": rec.get("address"),
                "category": rec.get("category") or [],
                "avg_rating": rec.get("avg_rating"),
                "num_of_reviews": rec.get("num_of_reviews"),
                "in_seattle": "Seattle, WA" in (rec.get("address") or ""),
            })
    df = pd.DataFrame(rows).drop_duplicates("gmap_id")
    df["gmap_id"] = df["gmap_id"].astype(str)
    print(f"businesses loaded: {len(df):,} (scope={scope})")
    return df


def lexicon_rates(gids, n_words: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Kid / adult keyword hits per 100 words, summed over ALL reviews of each business.

    Counts come from the review bag of words (script 24); a lexicon term outside its vocabulary
    (rare words) is not counted.
    """
    denom = np.maximum(n_words.astype(float), 1.0)
    kid = rf.term_counts(gids, list(KID_REVIEW_TERMS)).sum(axis=1)
    adult = rf.term_counts(gids, list(ADULT_REVIEW_TERMS)).sum(axis=1)
    return kid / denom * 100.0, adult / denom * 100.0


def visit_name_match(biz_name: str, venue_name: str) -> bool:
    """Strict-ish match: equal, or one name starts with the other (min length 8)."""
    b, v = norm_name(biz_name), norm_name(venue_name)
    if len(v) < 8 or len(b) < 4:
        return False
    if b == v:
        return True
    if b.startswith(v + " ") or v.startswith(b + " "):
        return True
    # Allow trailing parenthetical / hyphenated suffixes already normalized away
    if b.startswith(v) and len(b) - len(v) <= 12:
        return True
    return False


def load_21plus_hard_negatives() -> set[str]:
    """gmap_ids from cleaned 21+ hard negatives (scripts/09_clean_21plus_negatives.py)."""
    path = OUT / "seed_negatives_21plus.csv"
    if not path.exists():
        return set()
    neg = pd.read_csv(path)
    if "gmap_id" not in neg.columns:
        return set()
    return set(neg["gmap_id"].dropna().astype(str))


def load_kid_dining_positives() -> set[str]:
    """gmap_ids of the curated kid-friendly restaurants / cafes (scripts/27_match_kid_dining.py)."""
    path = OUT / "seed_kid_dining.csv"
    if not path.exists():
        return set()
    d = pd.read_csv(path)
    return set(d["gmap_id"].dropna().astype(str))


def build_seed_labels(
    df: pd.DataFrame,
    visit_names: list[str],
    negatives: str = "both",
    neg_21plus: set[str] | None = None,
    kid_dining: set[str] | None = None,
) -> tuple[pd.Series, pd.Series]:
    """Return (seed_label, seed_source) indexed like df rows via gmap_id.

    negatives:
      category — Google adult category heuristics only (legacy)
      21plus   — cleaned 21+ hard negatives only
      both     — union of category + 21plus (preferred after cleaning)
    """
    visit_norm = [v for v in visit_names if len(norm_name(v)) >= 8 and norm_name(v) != "museums"]
    neg_21plus = neg_21plus or set()
    kid_dining = kid_dining or set()
    labels = {}
    sources = {}
    for row in df.itertuples(index=False):
        gid = str(row.gmap_id)
        name_n = row.name or ""
        cats = row.category or []
        visit_matched = any(visit_name_match(name_n, vn) for vn in visit_norm)
        cat_pos = category_hit(cats, KID_CATEGORY_SUBSTR)
        cat_neg = adult_category_hit(cats)
        n21 = gid in neg_21plus

        use_cat_neg = negatives in ("category", "both")
        use_21 = negatives in ("21plus", "both")
        neg = (use_cat_neg and cat_neg) or (use_21 and n21)
        pos = visit_matched or cat_pos

        if gid in kid_dining:
            # curated kid-friendly restaurant / cafe: explicit evidence beats the category and 21+ negatives
            # (family-oriented taprooms are "kid-friendly, serves alcohol")
            labels[gid] = 1
            sources[gid] = "kid_dining_list"
        elif visit_matched and not (use_21 and n21 and not cat_pos):
            # Visit Seattle wins unless also a hard 21+ match with no kid category
            labels[gid] = 1
            sources[gid] = "visit_seattle"
        elif use_21 and n21:
            labels[gid] = 0
            sources[gid] = "21plus_hard"
        elif pos and not neg:
            labels[gid] = 1
            sources[gid] = "category_kid"
        elif neg and not pos:
            labels[gid] = 0
            sources[gid] = "category_adult" if cat_neg else "21plus_hard"
        elif neg and pos:
            labels[gid] = 0  # conservative when signals conflict
            sources[gid] = "conflict_adult"
        else:
            labels[gid] = np.nan
            sources[gid] = None
    return (
        pd.Series(labels, name="seed_label"),
        pd.Series(sources, name="seed_source"),
    )


def map_clusters_to_binary(cluster_ids: np.ndarray, seed: np.ndarray) -> np.ndarray:
    """Map each cluster → 0/1 by majority among labeled seeds in that cluster."""
    mapping = {}
    for c in np.unique(cluster_ids):
        mask = cluster_ids == c
        labeled = seed[mask]
        labeled = labeled[~np.isnan(labeled)]
        if len(labeled) == 0:
            mapping[c] = 0
        else:
            mapping[c] = int(labeled.mean() >= 0.5)
    return np.array([mapping[c] for c in cluster_ids], dtype=int)


def choose_k2_polarity(pred: np.ndarray, seed: np.ndarray) -> np.ndarray:
    """For 2-cluster methods, flip labels so cluster matches seed majority."""
    labeled_mask = ~np.isnan(seed)
    if labeled_mask.sum() == 0:
        return pred
    # score both orientations
    y = seed[labeled_mask].astype(int)
    p = pred[labeled_mask]
    f1_as_is = f1_score(y, p, zero_division=0)
    f1_flip = f1_score(y, 1 - p, zero_division=0)
    return pred if f1_as_is >= f1_flip else 1 - pred


def metrics_vs_seed(y_true: np.ndarray, y_pred: np.ndarray, y_score: np.ndarray | None = None) -> dict:
    out = {
        "n": int(len(y_true)),
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
    }
    if y_score is not None and len(np.unique(y_true)) > 1:
        try:
            out["roc_auc"] = float(roc_auc_score(y_true, y_score))
        except ValueError:
            out["roc_auc"] = None
    return out


def top_terms_for_clusters(X, terms, labels, n=12) -> dict:
    summaries = {}
    for c in sorted(set(labels)):
        idx = np.where(labels == c)[0]
        if len(idx) == 0:
            continue
        centroid = np.asarray(X[idx].mean(axis=0)).ravel()
        top = centroid.argsort()[::-1][:n]
        summaries[str(c)] = [terms[i] for i in top]
    return summaries


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scope", choices=("seattle", "wa"), default="seattle",
                    help="seattle=Seattle_WA businesses (default); wa=all Washington businesses (used for the reported results)")
    ap.add_argument("--negatives", choices=("category", "21plus", "both"), default="both",
                    help="negative seed source: category heuristics, cleaned 21plus, or both (default)")
    ap.add_argument("--all-categories", action="store_true",
                    help="disable the relevant-category filter (default: keep only relevant "
                         "categories from data/processed/explorer/relevant_categories.tsv)")
    ap.add_argument("--dining-weight", type=float, default=10.0,
                    help="sample weight of the curated kid-friendly restaurants in the supervised models")
    ap.add_argument("--min-reviews", type=int, default=1,
                    help="drop businesses with fewer text reviews (every review of the others is used)")
    a = ap.parse_args()

    if a.all_categories:
        raise SystemExit(
            "--all-categories is no longer supported: review features (script 24) are built for the relevant "
            "businesses only. The earlier all-business baseline is kept in "
            "data/processed/ml/comparison_before_after_category_filter.md."
        )
    OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    biz = load_businesses(a.scope, relevant=not a.all_categories)
    print("category filter: OFF (full extracts)" if a.all_categories
          else "category filter: pre-filtered relevant dataset")
    visit_names = load_visit_seattle_venues()
    neg_21 = load_21plus_hard_negatives()
    if a.negatives in ("21plus", "both") and not neg_21:
        raise SystemExit(
            "No cleaned 21+ negatives found. Run: python scripts/09_clean_21plus_negatives.py"
        )
    kid_dining = load_kid_dining_positives()
    print(f"kid-friendly dining positives available: {len(kid_dining)}")
    seed, seed_src = build_seed_labels(biz, visit_names, negatives=a.negatives, neg_21plus=neg_21,
                                       kid_dining=kid_dining)
    biz = biz.merge(seed.rename("seed_label"), left_on="gmap_id", right_index=True, how="left")
    biz = biz.merge(seed_src.rename("seed_source"), left_on="gmap_id", right_index=True, how="left")
    print(
        f"negative mode={a.negatives}; 21plus hard gmap_ids available={len(neg_21):,}; "
        f"applied={(biz['seed_source']=='21plus_hard').sum():,}"
    )

    if not rf.available():
        raise SystemExit("Missing review features; run scripts/24_build_review_text.py first")
    print("loading review features (ALL reviews of each business) …")
    gids = biz["gmap_id"].to_numpy()
    stats = rf.load_stats().reindex(gids)
    biz["n_reviews_text"] = stats["n_reviews_text"].fillna(0).astype(int).to_numpy()
    biz["n_words"] = stats["n_words"].fillna(0).astype(int).to_numpy()
    biz["category_text"] = biz["category"].apply(lambda c: " ".join(c or []))
    kid_r, adult_r = lexicon_rates(gids, biz["n_words"].to_numpy())
    biz["kid_lex_rate"] = kid_r
    biz["adult_lex_rate"] = adult_r
    biz["lexicon_score"] = biz["kid_lex_rate"] - biz["adult_lex_rate"]
    # Boost / penalize from categories
    biz["lexicon_score"] = np.where(
        biz["category"].apply(lambda c: category_hit(c, KID_CATEGORY_SUBSTR)),
        biz["lexicon_score"] + 0.5,
        biz["lexicon_score"],
    )
    biz["lexicon_score"] = np.where(
        biz["category"].apply(adult_category_hit),
        biz["lexicon_score"] - 0.5,
        biz["lexicon_score"],
    )

    # Features: category TF-IDF block + TF-IDF block of the summed review bag of words
    usable = biz["n_reviews_text"] >= a.min_reviews
    data = biz.loc[usable].copy().reset_index(drop=True)
    print(f"businesses with review text: {len(data):,} / {len(biz):,} "
          f"({int(data['n_reviews_text'].sum()):,} reviews used, none dropped)")
    print(f"seed labels: pos={(data['seed_label']==1).sum():,} neg={(data['seed_label']==0).sum():,} unlabeled={data['seed_label'].isna().sum():,}")

    cat_vec = TfidfVectorizer(min_df=5, ngram_range=(1, 2), stop_words="english")
    X_cat = cat_vec.fit_transform(data["category_text"])
    X_rev = rf.ReviewTfidf().transform(data["gmap_id"].to_numpy())
    X = sp.hstack([X_cat, X_rev]).tocsr()
    terms = np.array(list(cat_vec.get_feature_names_out()) + ["rev:" + t for t in rf.vocabulary()])
    seed_arr = data["seed_label"].to_numpy(dtype=float)

    predictions = pd.DataFrame({
        "gmap_id": data["gmap_id"],
        "name": data["name"],
        "address": data["address"],
        "seed_label": data["seed_label"],
        "lexicon_score": data["lexicon_score"],
    })

    labeled_mask = ~np.isnan(seed_arr)
    y_seed = seed_arr[labeled_mask].astype(int)

    metrics: dict = {
        "scope": a.scope,
        "negatives": a.negatives,
        "category_filter": "off" if a.all_categories else "relevant_categories",
        "n_businesses_total": int(len(biz)),
        "n_businesses_modeled": int(len(data)),
        "n_seed_pos": int((seed_arr == 1).sum()),
        "n_seed_neg": int((seed_arr == 0).sum()),
        "n_21plus_hard_available": int(len(neg_21)),
        "n_21plus_hard_in_modeled": int((data.get("seed_source") == "21plus_hard").sum()) if "seed_source" in data.columns else 0,
        "visit_seattle_venues": len(visit_names),
        "kid_dining_positives_available": len(kid_dining),
        "n_reviews_used": int(data["n_reviews_text"].sum()),
        "review_vocabulary": len(rf.vocabulary()),
        "seed_source_counts": data["seed_source"].value_counts(dropna=True).to_dict() if "seed_source" in data.columns else {},
        "unsupervised": {},
        "supervised": {},
        "comparison": {},
    }
    cluster_summaries: dict = {}

    # ---- 1. Lexicon threshold (median of seed-neg/pos midpoint or 0) ----
    lex = data["lexicon_score"].to_numpy()
    # threshold: midpoint between mean pos and mean neg lexicon if seeds exist
    if labeled_mask.sum() and (seed_arr[labeled_mask] == 1).any() and (seed_arr[labeled_mask] == 0).any():
        thr = 0.5 * (lex[seed_arr == 1].mean() + lex[seed_arr == 0].mean())
    else:
        thr = 0.0
    # Fitting threshold from seeds is mild supervision; also report raw score>0 as pure unsupervised
    pred_lex_pure = (lex > 0).astype(int)
    pred_lex_thr = (lex > thr).astype(int)
    predictions["unsup_lexicon_gt0"] = pred_lex_pure
    predictions["unsup_lexicon_seedthr"] = pred_lex_thr
    metrics["unsupervised"]["lexicon_gt0"] = metrics_vs_seed(y_seed, pred_lex_pure[labeled_mask], lex[labeled_mask])
    metrics["unsupervised"]["lexicon_seedthr"] = metrics_vs_seed(y_seed, pred_lex_thr[labeled_mask], lex[labeled_mask])
    metrics["unsupervised"]["lexicon_seedthr"]["threshold"] = float(thr)

    # ---- 2. KMeans k=2 ----
    print("fitting KMeans k=2 …")
    km2 = KMeans(n_clusters=2, random_state=42, n_init=10)
    c2 = km2.fit_predict(X)
    pred_km2 = choose_k2_polarity(c2, seed_arr)
    predictions["unsup_kmeans_k2"] = pred_km2
    predictions["unsup_kmeans_k2_cluster"] = c2
    metrics["unsupervised"]["kmeans_k2"] = metrics_vs_seed(y_seed, pred_km2[labeled_mask])
    cluster_summaries["kmeans_k2"] = top_terms_for_clusters(X, terms, c2)

    # ---- 3. GMM k=2 on SVD ----
    print("fitting GMM k=2 …")
    svd = TruncatedSVD(n_components=50, random_state=42)
    X50 = svd.fit_transform(X)
    gmm = GaussianMixture(n_components=2, random_state=42, covariance_type="diag", max_iter=200)
    cg = gmm.fit_predict(X50)
    proba = gmm.predict_proba(X50)
    pred_g = choose_k2_polarity(cg, seed_arr)
    # P(family) = responsibility of the component that maps to label 1
    family_comp = 0
    for comp in (0, 1):
        if (cg == comp).any() and pred_g[cg == comp].mean() >= 0.5:
            family_comp = comp
            break
    score_g = proba[:, family_comp]

    predictions["unsup_gmm_k2"] = pred_g
    predictions["unsup_gmm_score"] = score_g
    metrics["unsupervised"]["gmm_k2"] = metrics_vs_seed(y_seed, pred_g[labeled_mask], score_g[labeled_mask])
    cluster_summaries["gmm_k2"] = top_terms_for_clusters(X, terms, cg)

    # ---- 4. NMF topics ----
    print("fitting NMF (8 topics) …")
    n_topics = 8
    nmf = NMF(n_components=n_topics, random_state=42, init="nndsvda", max_iter=400)
    W = nmf.fit_transform(X)
    H = nmf.components_
    topic_terms = {
        str(i): [terms[j] for j in H[i].argsort()[::-1][:12]]
        for i in range(n_topics)
    }
    # Score each topic as kid-ish via term overlap
    kid_set = set(KID_REVIEW_TERMS) | set(KID_CATEGORY_SUBSTR)
    adult_set = set(ADULT_REVIEW_TERMS) | set(ADULT_CATEGORY_SUBSTR)

    def topic_polarity(term_list: list[str]) -> float:
        score = 0.0
        for t in term_list:
            parts = t.split()
            if any(p in kid_set or any(k in t for k in kid_set) for p in parts):
                score += 1
            if any(p in adult_set or any(k in t for k in adult_set) for p in parts):
                score -= 1
        return score

    topic_pol = np.array([topic_polarity(topic_terms[str(i)]) for i in range(n_topics)], dtype=float)
    # If all zero, fall back to seed-weighted topic usage
    if np.allclose(topic_pol, 0) and labeled_mask.any():
        for i in range(n_topics):
            topic_pol[i] = float(np.nanmean(np.where(labeled_mask, seed_arr * W[:, i], np.nan)))
    family_mass = W @ np.clip(topic_pol, 0, None)
    adult_mass = W @ np.clip(-topic_pol, 0, None)
    nmf_score = family_mass - adult_mass
    pred_nmf = (nmf_score > 0).astype(int)
    pred_nmf = choose_k2_polarity(pred_nmf, seed_arr)
    if np.mean(pred_nmf == (nmf_score > 0)) < 0.5:
        nmf_score = -nmf_score
    predictions["unsup_nmf"] = pred_nmf
    predictions["unsup_nmf_score"] = nmf_score
    metrics["unsupervised"]["nmf_topics"] = metrics_vs_seed(y_seed, pred_nmf[labeled_mask], nmf_score[labeled_mask])
    cluster_summaries["nmf_topics"] = topic_terms
    cluster_summaries["nmf_topic_polarity"] = {str(i): float(topic_pol[i]) for i in range(n_topics)}

    # ---- 5. KMeans k=8 mapped by seed majority ----
    print("fitting KMeans k=8 …")
    km8 = KMeans(n_clusters=8, random_state=42, n_init=10)
    c8 = km8.fit_predict(X)
    pred_km8 = map_clusters_to_binary(c8, seed_arr)
    predictions["unsup_kmeans_k8_mapped"] = pred_km8
    predictions["unsup_kmeans_k8_cluster"] = c8
    metrics["unsupervised"]["kmeans_k8_mapped"] = metrics_vs_seed(y_seed, pred_km8[labeled_mask])
    cluster_summaries["kmeans_k8"] = top_terms_for_clusters(X, terms, c8)

    # ---- Supervised benchmarks (CV on seed labels only) ----
    print("fitting supervised benchmarks (5-fold CV on seeds) …")
    X_lab = X[labeled_mask]
    src_lab = data.loc[labeled_mask, "seed_source"].to_numpy()
    is_dining = src_lab == "kid_dining_list"
    # The curated kid-friendly restaurants are the only positives from the dining domain, and only ~60
    # against ~5K category-based positives, so they are up-weighted (a.dining_weight) in fitting.
    weights = np.where(is_dining, a.dining_weight, 1.0)
    if len(y_seed) >= 40 and len(np.unique(y_seed)) == 2:
        # stratify on label x "is a dining positive" so every fold holds some of them
        strat = y_seed * 2 + is_dining.astype(int)
        folds = list(StratifiedKFold(n_splits=5, shuffle=True, random_state=42).split(X_lab, strat))

        def cv_run(make):
            pred = np.zeros(len(y_seed), dtype=int)
            score = np.zeros(len(y_seed))
            for tr, te in folds:
                clf = make()
                clf.fit(X_lab[tr], y_seed[tr], sample_weight=weights[tr])
                pred[te] = clf.predict(X_lab[te])
                score[te] = clf.predict_proba(X_lab[te])[:, 1] if hasattr(clf, "predict_proba") else clf.decision_function(X_lab[te])
            return pred, score

        def make_logit():
            return LogisticRegression(max_iter=1000, class_weight="balanced")

        def make_svc():
            return LinearSVC(class_weight="balanced", dual="auto")

        yhat_l, yscr_l = cv_run(make_logit)
        metrics["supervised"]["logistic_regression_cv"] = metrics_vs_seed(y_seed, yhat_l, yscr_l)
        yhat_s, yscr_s = cv_run(make_svc)
        metrics["supervised"]["linear_svc_cv"] = metrics_vs_seed(y_seed, yhat_s, yscr_s)
        if is_dining.any():
            # held-out recall on the curated kid-friendly restaurants (each is predicted by a model that never saw it)
            metrics["kid_dining_holdout"] = {
                "n": int(is_dining.sum()),
                "dining_weight": a.dining_weight,
                "recall_logistic_regression": float(yhat_l[is_dining].mean()),
                "recall_linear_svc": float(yhat_s[is_dining].mean()),
            }
            for nm, col in (("lexicon_gt0", "unsup_lexicon_gt0"), ("kmeans_k2", "unsup_kmeans_k2"),
                            ("gmm_k2", "unsup_gmm_k2"), ("nmf_topics", "unsup_nmf"),
                            ("kmeans_k8_mapped", "unsup_kmeans_k8_mapped")):
                metrics["kid_dining_holdout"][f"recall_{nm}"] = float(predictions[col].to_numpy()[labeled_mask][is_dining].mean())

        # Fit final supervised models on all seeds → score everyone
        logit = make_logit().fit(X_lab, y_seed, sample_weight=weights)
        svc = make_svc().fit(X_lab, y_seed, sample_weight=weights)
        predictions["sup_logit_pred"] = logit.predict(X)
        predictions["sup_logit_score"] = logit.predict_proba(X)[:, 1]
        predictions["sup_svc_pred"] = svc.predict(X)
        predictions["sup_svc_score"] = svc.decision_function(X)

        # Agreement of unsupervised with supervised (on all modeled rows)
        for name, col in [
            ("lexicon_gt0", "unsup_lexicon_gt0"),
            ("kmeans_k2", "unsup_kmeans_k2"),
            ("gmm_k2", "unsup_gmm_k2"),
            ("nmf_topics", "unsup_nmf"),
            ("kmeans_k8_mapped", "unsup_kmeans_k8_mapped"),
        ]:
            metrics["comparison"][name] = {
                "agree_with_logit": float((predictions[col] == predictions["sup_logit_pred"]).mean()),
                "agree_with_svc": float((predictions[col] == predictions["sup_svc_pred"]).mean()),
                "f1_vs_seed": metrics["unsupervised"][name if name != "lexicon_gt0" else "lexicon_gt0"]["f1"],
            }
    else:
        metrics["supervised"]["error"] = "not enough balanced seed labels for CV"

    # ---- Persist ----
    feat_cols = [
        "gmap_id", "name", "address", "avg_rating", "num_of_reviews", "in_seattle",
        "seed_label", "kid_lex_rate", "adult_lex_rate", "lexicon_score",
        "category_text",
    ]
    # merge modeled features back — save modeled subset features
    data[feat_cols].to_parquet(OUT / "business_features.parquet", index=False)

    seed_cols = ["gmap_id", "name", "address", "category_text", "seed_label"]
    if "seed_source" in data.columns:
        seed_cols.append("seed_source")
    seed_df = data.loc[labeled_mask, seed_cols].copy()
    seed_df.to_csv(OUT / "seed_labels.csv", index=False)
    predictions.to_csv(OUT / "predictions.csv", index=False)
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (OUT / "cluster_summaries.json").write_text(json.dumps(cluster_summaries, indent=2), encoding="utf-8")

    # Short markdown report
    lines = [
        "# Family-friendly classification (unsupervised vs supervised)",
        "",
        f"- Scope: **{a.scope}** · negatives: **{a.negatives}** · "
        f"category filter: **{'off' if a.all_categories else 'relevant categories only'}**",
        f"- Businesses modeled: **{len(data):,}** (of {len(biz):,})",
        f"- Seed labels: **{(seed_arr==1).sum():,}** positive / **{(seed_arr==0).sum():,}** negative "
        f"(Visit Seattle + kid categories; negatives={a.negatives})",
        f"- Cleaned 21+ hard negatives available: **{len(neg_21):,}**",
        "",
        "## Unsupervised vs seed labels",
        "",
        "| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for name, m in metrics["unsupervised"].items():
        lines.append(
            f"| {name} | {m.get('accuracy', float('nan')):.3f} | {m.get('precision', float('nan')):.3f} | "
            f"{m.get('recall', float('nan')):.3f} | {m.get('f1', float('nan')):.3f} | "
            f"{(m.get('roc_auc') if m.get('roc_auc') is not None else float('nan')):.3f} |"
        )
    lines += ["", "## Supervised benchmark (5-fold CV on seeds)", ""]
    if "error" in metrics["supervised"]:
        lines.append(metrics["supervised"]["error"])
    else:
        lines += [
            "| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for name, m in metrics["supervised"].items():
            lines.append(
                f"| {name} | {m['accuracy']:.3f} | {m['precision']:.3f} | {m['recall']:.3f} | "
                f"{m['f1']:.3f} | {m.get('roc_auc', float('nan')):.3f} |"
            )
    if metrics["comparison"]:
        lines += ["", "## Agreement with supervised logistic predictions", ""]
        lines += ["| Unsupervised | Agree w/ logit | Agree w/ SVC | F1 vs seed |", "|---|---:|---:|---:|"]
        for name, m in metrics["comparison"].items():
            lines.append(
                f"| {name} | {m['agree_with_logit']:.3f} | {m['agree_with_svc']:.3f} | {m['f1_vs_seed']:.3f} |"
            )
    lines += ["", f"Elapsed: {time.time()-t0:.0f}s", ""]
    (OUT / "report.md").write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps(metrics, indent=2))
    print(f"wrote outputs under {OUT} ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
