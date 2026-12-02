"""Train exposure / theme / age multiclass models from curated seeds.

Uses name + category + short blurb TF-IDF, LogisticRegression with class_weight=balanced.
Falls back gracefully when a class has too few samples.

Inputs (under data/processed/ml/):
  seed_seattleattractions_pois.csv
  seed_youth_list_pois.csv
  seed_summer_pools_pois.csv
  seed_age_play_equipment.csv
  category_label_defaults.json (optional features)

Outputs:
  data/processed/ml/label_model_metrics.json
  data/processed/ml/label_predictions.csv
  data/processed/ml/label_model_report.md
  data/processed/ml/models/exposure.joblib (etc. when trainable)
"""
from __future__ import annotations

import json
import gzip
import sys
from collections import Counter, defaultdict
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
OUT = ROOT / "data" / "processed" / "ml"
MODELS = OUT / "models"
sys.path.insert(0, str(ROOT / "scripts"))
from relevant_filter import filter_seed_frame  # noqa: E402

TASKS = {
    "exposure": ["indoor", "outdoor", "mixed"],
    "age_group": ["preschoolers", "children", "youth", "mixed_age"],
    "theme": None,  # free-form from seeds; multi-label → pick primary for multiclass demo
}


def load_seed_frames() -> pd.DataFrame:
    frames = []
    files = [
        ("seed_seattleattractions_pois.csv", "seattleattractions"),
        ("seed_youth_list_pois.csv", "youth_list"),
        ("seed_summer_pools_pois.csv", "summer_pools"),
        ("seed_age_play_equipment.csv", "play_equipment"),
    ]
    for name, src in files:
        path = OUT / name
        if not path.exists():
            print(f"skip missing {name}")
            continue
        df = pd.read_csv(path)
        df["seed_source"] = src
        # normalize name column
        if "play_area_name" in df.columns and "poi_name" not in df.columns:
            df["poi_name"] = df["play_area_name"]
        if "blurb" not in df.columns:
            df["blurb"] = df.get("evidence", pd.Series([""] * len(df)))
        if "themes" not in df.columns:
            df["themes"] = ""
        frames.append(df)
    if not frames:
        raise SystemExit("No seed CSVs found under data/processed/ml/")
    return pd.concat(frames, ignore_index=True, sort=False)


def load_gl_text() -> dict[str, str]:
    """gmap_id → name + categories for feature enrichment."""
    out = {}
    path = ROOT / "data" / "processed" / "Seattle_WA.json.gz"
    if not path.exists():
        return out
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            cats = " ".join(r.get("category") or [])
            out[r["gmap_id"]] = f"{r.get('name') or ''} {cats}"
    return out


def build_text(row: pd.Series, gl_text: dict[str, str]) -> str:
    parts = [
        str(row.get("poi_name") or ""),
        str(row.get("blurb") or ""),
        str(row.get("evidence") or ""),
        str(row.get("themes") or "").replace(";", " "),
    ]
    gid = row.get("gmap_id")
    if isinstance(gid, str) and gid and gid in gl_text:
        parts.append(gl_text[gid])
    return " ".join(p for p in parts if p and p != "nan")


def primary_theme(val) -> str | None:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    s = str(val).strip()
    if not s:
        return None
    return s.split(";")[0].strip() or None


def train_task(df: pd.DataFrame, col: str, allowed: list[str] | None) -> dict:
    if col == "theme":
        y_raw = df["themes"].map(primary_theme).fillna("").astype(str)
        allowed = sorted({v for v in y_raw if v})
    else:
        if col not in df.columns:
            return {"label_counts": {}, "n": 0, "trainable": False, "reason": f"missing column {col}"}
        y_raw = df[col].fillna("").astype(str).str.strip()
    mask = y_raw != ""
    if allowed:
        mask &= y_raw.isin(allowed)
    X = df.loc[mask, "text"].tolist()
    y = y_raw.loc[mask].tolist()
    counts = Counter(y)
    result = {"label_counts": dict(counts), "n": len(y), "trainable": False}
    if len(y) < 12 or len(counts) < 2:
        result["reason"] = "too few labeled samples or classes"
        return result
    # Need ≥2 samples per class for stratified CV when possible
    min_c = min(counts.values())
    if min_c < 2:
        result["reason"] = f"class with <2 samples: {counts}"
        # still fit on all data for inference artifact
        pipe = Pipeline([
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=8000)),
            ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
        ])
        pipe.fit(X, y)
        MODELS.mkdir(parents=True, exist_ok=True)
        joblib.dump(pipe, MODELS / f"{col}.joblib")
        result["trainable"] = True
        result["cv"] = "skipped_rare_classes"
        return result

    n_splits = min(5, min_c)
    pipe = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1, max_features=8000)),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
    ])
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
    pred = cross_val_predict(pipe, X, y, cv=cv)
    report = classification_report(y, pred, output_dict=True, zero_division=0)
    result.update({
        "trainable": True,
        "macro_f1": float(f1_score(y, pred, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y, pred, average="weighted", zero_division=0)),
        "classification_report": report,
        "n_splits": n_splits,
    })
    pipe.fit(X, y)
    MODELS.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, MODELS / f"{col}.joblib")

    # store CV preds for seed rows
    result["_preds"] = list(zip(df.loc[mask].index.tolist(), pred))
    return result


def main() -> None:
    seeds = load_seed_frames()
    n_before = len(seeds)
    seeds = filter_seed_frame(seeds).reset_index(drop=True)
    print(f"relevant-category filter: {len(seeds)} / {n_before} seed rows kept")
    gl_text = load_gl_text()
    seeds["text"] = seeds.apply(lambda r: build_text(r, gl_text), axis=1)

    metrics = {}
    pred_rows = []
    for col, allowed in (
        ("exposure", TASKS["exposure"]),
        ("age_group", TASKS["age_group"]),
        ("theme", None),
    ):
        print(f"=== {col} ===")
        res = train_task(seeds, col, allowed)
        preds = res.pop("_preds", None)
        metrics[col] = res
        print(json.dumps({k: v for k, v in res.items() if k != "classification_report"}, indent=2))
        if preds:
            for idx, label in preds:
                pred_rows.append({
                    "seed_row_index": idx,
                    "gmap_id": seeds.at[idx, "gmap_id"] if "gmap_id" in seeds.columns else "",
                    "poi_name": seeds.at[idx, "poi_name"],
                    "task": col,
                    "true_label": seeds.at[idx, col] if col != "theme" else primary_theme(seeds.at[idx, "themes"]),
                    "pred_label": label,
                    "seed_source": seeds.at[idx, "seed_source"],
                })

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "label_model_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    if pred_rows:
        pd.DataFrame(pred_rows).to_csv(OUT / "label_predictions.csv", index=False)

    lines = ["# Exposure / theme / age label models\n"]
    for col, res in metrics.items():
        lines.append(f"## {col}\n")
        lines.append(f"- n labeled: {res.get('n')}")
        lines.append(f"- trainable: {res.get('trainable')}")
        lines.append(f"- label_counts: `{res.get('label_counts')}`")
        if res.get("macro_f1") is not None:
            lines.append(f"- macro_f1: **{res['macro_f1']:.3f}** (weighted {res['weighted_f1']:.3f})")
        if res.get("reason"):
            lines.append(f"- note: {res['reason']}")
        lines.append("")
    (OUT / "label_model_report.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote metrics → {OUT / 'label_model_metrics.json'}")


if __name__ == "__main__":
    main()
