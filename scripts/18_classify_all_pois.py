"""Classify all Seattle + Outside POIs for exposure, age_group, seasonality.

Priority per label (highest first):
  1. curated seed override (list / Age Design)
  2. category → default table (when non-empty)
  3. TF-IDF + LogisticRegression model (trained on seeds)
  4. keyword rules (fallback; seasonality always gets a value)

Usage:
  python scripts/18_classify_all_pois.py
  python scripts/18_classify_all_pois.py --scope seattle
  python scripts/18_classify_all_pois.py --retrain

Outputs under data/processed/ml/:
  poi_label_predictions.parquet
  poi_label_predictions.csv.gz
  poi_label_predictions_summary.json
  poi_label_predictions_report.md
  models/{exposure,age_group,seasonality}.joblib + models/manifest.json

Reads the pre-filtered dataset in data/processed/relevant/ (built once by
scripts/23_build_relevant_dataset.py); no category filtering happens here.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import sys
import time
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from relevant_filter import BUSINESS_NAMES, business_path, seed_path  # noqa: E402
from label_rules import (  # noqa: E402
    age_bands_from_text,
    age_label_from_bands,
    exposure_from_text,
    seasonality_from_text,
)

OUT = ROOT / "data" / "processed" / "ml"
MODELS = OUT / "models"

EXPOSURE_LABELS = ["indoor", "outdoor", "mixed"]
AGE_LABELS = ["preschoolers", "children", "youth", "mixed_age"]
SEASON_LABELS = ["summer", "winter", "yearround", "seasonal_other"]

SEED_FILES = [
    ("seed_seattleattractions_pois.csv", "seattleattractions"),
    ("seed_youth_list_pois.csv", "youth_list"),
    ("seed_summer_pools_pois.csv", "summer_pools"),
    ("seed_age_play_equipment.csv", "play_equipment"),
]

# Models written here are ONLY produced by this script. scripts/14 (CV experiments) writes to
# models/label_seed/ so the two can never overwrite each other. manifest.json records which
# script / data universe produced the files; a mismatch forces a retrain instead of silently
# loading a mixture.
MODEL_TRAINER = "18_classify_all_pois.py"
MANIFEST = MODELS / "manifest.json"


def load_category_rules() -> list[dict]:
    path = OUT / "category_label_defaults.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["rules"]


def match_category_rule(cats: list[str], rules: list[dict]) -> dict | None:
    joined = " | ".join(c.lower() for c in cats)
    for rule in rules:
        pats = [p.strip() for p in rule["category_pattern"].split("|")]
        if any(p in joined for p in pats):
            return rule
    return None


def load_seed_overrides(relevant: bool = True) -> dict[str, dict]:
    """gmap_id → {exposure, age_group, seasonality, origin}."""
    out: dict[str, dict] = {}
    for name, origin in SEED_FILES:
        path = seed_path(name, relevant)
        if not path.exists():
            continue
        with path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                gid = (row.get("gmap_id") or "").strip()
                if not gid or gid.lower() == "nan":
                    continue
                slot = out.setdefault(gid, {"origin": origin})
                # Age Design wins on age conflicts for playgrounds
                for col, key in (
                    ("exposure", "exposure"),
                    ("age_group", "age_group"),
                    ("seasonality", "seasonality"),
                ):
                    val = (row.get(col) or "").strip()
                    if not val:
                        continue
                    if key == "age_group" and origin == "play_equipment":
                        slot[key] = val
                        slot["origin"] = origin
                    elif key not in slot:
                        slot[key] = val
                        slot.setdefault("origin", origin)
    return out


def load_seeds_for_training(relevant: bool = True) -> pd.DataFrame:
    """Seed rows; relevant=True reads the pre-filtered copies (data/processed/relevant/)."""
    frames = []
    for name, src in SEED_FILES:
        path = seed_path(name, relevant)
        if not path.exists():
            continue
        df = pd.read_csv(path)
        df["seed_source"] = src
        if "play_area_name" in df.columns and "poi_name" not in df.columns:
            df["poi_name"] = df["play_area_name"]
        if "blurb" not in df.columns:
            df["blurb"] = df["evidence"] if "evidence" in df.columns else ""
        frames.append(df)
    if not frames:
        raise SystemExit("No seed CSVs found")
    return pd.concat(frames, ignore_index=True, sort=False)


def poi_text(name: str, cats: list[str]) -> str:
    return f"{name or ''} {' '.join(cats or [])}".strip()


def train_model(texts: list[str], labels: list[str], task: str) -> tuple[Pipeline, dict]:
    counts = Counter(labels)
    meta = {"label_counts": dict(counts), "n": len(labels), "task": task}
    pipe = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=12000)),
        ("clf", LogisticRegression(max_iter=2000, class_weight="balanced")),
    ])
    min_c = min(counts.values()) if counts else 0
    if len(counts) < 2 or len(labels) < 12:
        pipe.fit(texts, labels)
        meta["cv"] = "skipped"
        return pipe, meta
    if min_c < 2:
        pipe.fit(texts, labels)
        meta["cv"] = "skipped_rare_classes"
        return pipe, meta
    n_splits = min(5, min_c)
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
    pred = cross_val_predict(pipe, texts, labels, cv=cv)
    meta.update({
        "cv": f"stratified_{n_splits}",
        "macro_f1": float(f1_score(labels, pred, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(labels, pred, average="weighted", zero_division=0)),
        "classification_report": classification_report(
            labels, pred, output_dict=True, zero_division=0
        ),
    })
    pipe.fit(texts, labels)
    return pipe, meta


def models_are_current(paths: dict[str, Path], category_filter: bool) -> bool:
    """True only if every model exists AND was written by this script for the same data universe."""
    if not all(p.exists() for p in paths.values()) or not MANIFEST.exists():
        return False
    try:
        m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return False
    return m.get("trainer") == MODEL_TRAINER and m.get("relevant_only") == category_filter


def ensure_models(retrain: bool, category_filter: bool = True) -> dict[str, Pipeline]:
    MODELS.mkdir(parents=True, exist_ok=True)
    paths = {
        "exposure": MODELS / "exposure.joblib",
        "age_group": MODELS / "age_group.joblib",
        "seasonality": MODELS / "seasonality.joblib",
    }
    need = retrain or not models_are_current(paths, category_filter)
    metrics_path = OUT / "all_poi_model_metrics.json"
    if not need:
        print("loading existing models …")
        return {k: joblib.load(p) for k, p in paths.items()}

    if not retrain:
        print("models missing or not produced by this script / data universe → retraining")
    print("training models from seed labels …")
    # category_filter=True -> pre-filtered seeds + business files (data/processed/relevant/)
    seeds = load_seeds_for_training(relevant=category_filter)
    print(f"  seed rows: {len(seeds)} (relevant-only={category_filter})")
    # enrich with GL name+category when matched
    gl_index = {}
    for gz in (business_path(n, category_filter) for n in BUSINESS_NAMES):
        with gzip.open(gz, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                gl_index[r["gmap_id"]] = poi_text(r.get("name") or "", r.get("category") or [])

    texts_base = []
    for _, row in seeds.iterrows():
        name = str(row.get("poi_name") or "")
        blurb = str(row.get("blurb") or "")
        gid = row.get("gmap_id")
        extra = gl_index.get(gid, "") if isinstance(gid, str) else ""
        texts_base.append(f"{name} {blurb} {extra}".strip())

    metrics = {}
    models = {}
    for task, col, allowed in (
        ("exposure", "exposure", EXPOSURE_LABELS),
        ("age_group", "age_group", AGE_LABELS),
        ("seasonality", "seasonality", SEASON_LABELS),
    ):
        y = seeds[col].fillna("").astype(str).str.strip() if col in seeds.columns else pd.Series([""] * len(seeds))
        mask = y.isin(allowed)
        X = [texts_base[i] for i in np.where(mask)[0]]
        labels = y[mask].tolist()
        print(f"  {task}: {len(labels)} seeds {Counter(labels)}")
        if len(labels) < 8 or len(set(labels)) < 2:
            raise SystemExit(f"Not enough seeds to train {task}")
        pipe, meta = train_model(X, labels, task)
        joblib.dump(pipe, paths[task])
        models[task] = pipe
        metrics[task] = {k: v for k, v in meta.items() if k != "classification_report"}
        metrics[task]["classification_report"] = meta.get("classification_report")
        print(f"    macro_f1={meta.get('macro_f1')} cv={meta.get('cv')}")

    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    MANIFEST.write_text(
        json.dumps({"trainer": MODEL_TRAINER, "relevant_only": category_filter,
                    "tasks": sorted(models)}, indent=2),
        encoding="utf-8",
    )
    return models


def iter_pois(scope: str, category_filter: bool = True):
    """Yield POIs. category_filter=True reads the pre-filtered files (no per-row filtering)."""
    files = []
    if scope in ("all", "seattle"):
        files.append(("seattle", business_path("Seattle_WA", category_filter)))
    if scope in ("all", "outside"):
        files.append(("outside", business_path("Outside_Seattle_WA", category_filter)))
    for region, path in files:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                r["_region"] = region
                yield r


def decide_label(
    task: str,
    seed_val: str | None,
    cat_val: str | None,
    model_pred: str,
    model_proba: float,
    keyword_val: str | None,
) -> tuple[str, str, float]:
    """Return (label, origin, confidence)."""
    if seed_val:
        return seed_val, "seed", 1.0
    if cat_val:
        return cat_val, "category_default", 0.85
    if task == "seasonality":
        # Prefer model when confident; else keyword (always defined)
        if model_proba >= 0.45:
            return model_pred, "model", float(model_proba)
        return (keyword_val or "seasonal_other"), "keyword_rule", 0.55
    # exposure / age
    if model_proba >= 0.40:
        if keyword_val and keyword_val != model_pred and model_proba < 0.55:
            return keyword_val, "keyword_rule", 0.60
        return model_pred, "model", float(model_proba)
    if keyword_val:
        return keyword_val, "keyword_rule", 0.55
    return model_pred, "model", float(model_proba)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scope", choices=["all", "seattle", "outside"], default="all")
    ap.add_argument("--retrain", action="store_true")
    ap.add_argument("--batch-size", type=int, default=5000)
    ap.add_argument("--all-categories", action="store_true",
                    help="use the FULL local extracts + unfiltered seeds instead of the pre-filtered "
                         "data/processed/relevant/ dataset (built by scripts/23_build_relevant_dataset.py)")
    a = ap.parse_args()
    cat_filter = not a.all_categories

    t0 = time.time()
    models = ensure_models(a.retrain, cat_filter)
    rules = load_category_rules()
    overrides = load_seed_overrides(relevant=cat_filter)
    print(f"seed overrides: {len(overrides)}")

    # First pass: collect rows + texts for batch predict
    records = []
    texts = []
    print(f"loading POIs scope={a.scope} …")
    for r in iter_pois(a.scope, cat_filter):
        name = r.get("name") or ""
        cats = r.get("category") or []
        text = poi_text(name, cats)
        records.append({
            "gmap_id": r["gmap_id"],
            "name": name,
            "categories": ";".join(cats),
            "region": r["_region"],
            "avg_rating": r.get("avg_rating"),
            "num_of_reviews": r.get("num_of_reviews"),
        })
        texts.append(text)
    print(f"pois: {len(records)} ({time.time() - t0:.1f}s)")

    # Batch model predictions + probabilities
    preds = {task: [] for task in ("exposure", "age_group", "seasonality")}
    probas = {task: [] for task in ("exposure", "age_group", "seasonality")}
    for task, pipe in models.items():
        print(f"predicting {task} …")
        classes = list(pipe.named_steps["clf"].classes_)
        for i in range(0, len(texts), a.batch_size):
            batch = texts[i : i + a.batch_size]
            pred = pipe.predict(batch)
            if hasattr(pipe, "predict_proba"):
                proba = pipe.predict_proba(batch)
                conf = proba.max(axis=1)
            else:
                conf = np.full(len(batch), 0.5)
            preds[task].extend(pred.tolist())
            probas[task].extend(conf.tolist())
        print(f"  done {task}")

    # Resolve final labels
    out_rows = []
    summaries = {
        "exposure": Counter(),
        "age_group": Counter(),
        "seasonality": Counter(),
        "exposure_origin": Counter(),
        "age_group_origin": Counter(),
        "seasonality_origin": Counter(),
        "by_region": {},
    }

    for i, rec in enumerate(records):
        gid = rec["gmap_id"]
        text = texts[i]
        cats = rec["categories"].split(";") if rec["categories"] else []
        ov = overrides.get(gid, {})
        cat_rule = match_category_rule(cats, rules) or {}

        exp_kw = exposure_from_text(text)
        age_kw = age_label_from_bands(age_bands_from_text(text))
        # Strong summer cues before generic seasonality keyword
        low = text.lower()
        if any(k in low for k in (
            "spray park", "wading pool", "outdoor pool", "water park", "lifeguard",
        )) or (("pool" in low) and ("outdoor" in low or "wading" in low or "spray" in low)):
            sea_kw = "summer"
        else:
            sea_kw = seasonality_from_text(text)

        exposure, exp_origin, exp_conf = decide_label(
            "exposure",
            ov.get("exposure"),
            cat_rule.get("exposure") or None,
            preds["exposure"][i],
            probas["exposure"][i],
            exp_kw,
        )
        age_group, age_origin, age_conf = decide_label(
            "age_group",
            ov.get("age_group"),
            cat_rule.get("age_group") or None,
            preds["age_group"][i],
            probas["age_group"][i],
            age_kw,
        )
        seasonality, sea_origin, sea_conf = decide_label(
            "seasonality",
            ov.get("seasonality"),
            cat_rule.get("seasonality") or None,
            preds["seasonality"][i],
            probas["seasonality"][i],
            sea_kw,
        )

        row = {
            **rec,
            "exposure": exposure,
            "exposure_origin": exp_origin,
            "exposure_confidence": round(exp_conf, 4),
            "age_group": age_group,
            "age_group_origin": age_origin,
            "age_group_confidence": round(age_conf, 4),
            "seasonality": seasonality,
            "seasonality_origin": sea_origin,
            "seasonality_confidence": round(sea_conf, 4),
        }
        out_rows.append(row)
        summaries["exposure"][exposure] += 1
        summaries["age_group"][age_group] += 1
        summaries["seasonality"][seasonality] += 1
        summaries["exposure_origin"][exp_origin] += 1
        summaries["age_group_origin"][age_origin] += 1
        summaries["seasonality_origin"][sea_origin] += 1
        region = rec["region"]
        br = summaries["by_region"].setdefault(
            region,
            {"n": 0, "exposure": Counter(), "age_group": Counter(), "seasonality": Counter()},
        )
        br["n"] += 1
        br["exposure"][exposure] += 1
        br["age_group"][age_group] += 1
        br["seasonality"][seasonality] += 1

    df = pd.DataFrame(out_rows)
    OUT.mkdir(parents=True, exist_ok=True)
    parquet_path = OUT / "poi_label_predictions.parquet"
    csv_path = OUT / "poi_label_predictions.csv.gz"
    df.to_parquet(parquet_path, index=False)
    df.to_csv(csv_path, index=False, compression="gzip")

    def serialize(obj):
        if isinstance(obj, Counter):
            return dict(obj)
        if isinstance(obj, dict):
            return {k: serialize(v) for k, v in obj.items()}
        return obj

    summary = {
        "n": len(df),
        "scope": a.scope,
        "category_filter": "off" if a.all_categories else "relevant_categories",
        "seconds": round(time.time() - t0, 1),
        "label_counts": {
            "exposure": dict(summaries["exposure"]),
            "age_group": dict(summaries["age_group"]),
            "seasonality": dict(summaries["seasonality"]),
        },
        "origin_counts": {
            "exposure": dict(summaries["exposure_origin"]),
            "age_group": dict(summaries["age_group_origin"]),
            "seasonality": dict(summaries["seasonality_origin"]),
        },
        "by_region": serialize(summaries["by_region"]),
        "outputs": {
            "parquet": str(parquet_path.relative_to(ROOT)),
            "csv_gz": str(csv_path.relative_to(ROOT)),
        },
    }
    (OUT / "poi_label_predictions_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )

    lines = [
        "# All-POI label classification\n",
        f"- scope: `{a.scope}` · n={len(df):,} · {summary['seconds']}s\n",
        "## Label counts\n",
    ]
    for task in ("exposure", "age_group", "seasonality"):
        lines.append(f"### {task}\n")
        for lab, n in sorted(summaries[task].items(), key=lambda x: -x[1]):
            lines.append(f"- `{lab}`: {n:,}")
        lines.append("")
        lines.append("Origins:")
        for lab, n in sorted(summaries[f"{task}_origin"].items(), key=lambda x: -x[1]):
            lines.append(f"- `{lab}`: {n:,}")
        lines.append("")
    lines.append("## By region\n")
    for region, br in summaries["by_region"].items():
        lines.append(f"### {region} (n={br['n']:,})\n")
        for task in ("exposure", "age_group", "seasonality"):
            parts = ", ".join(f"{k}={v}" for k, v in sorted(br[task].items(), key=lambda x: -x[1]))
            lines.append(f"- {task}: {parts}")
        lines.append("")
    (OUT / "poi_label_predictions_report.md").write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps(summary, indent=2))
    print(f"wrote {parquet_path}")
    print(f"wrote {csv_path}")


if __name__ == "__main__":
    main()
