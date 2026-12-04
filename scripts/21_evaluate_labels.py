"""Evaluate the POI label pipeline (exposure / age_group / seasonality) and the explorer data.

Experiments (all run on the relevant-category universe):

  L1  Label-source comparison on curated seeds (gold = list / Age-Design seeds):
        majority baseline | keyword rules | category defaults | TF-IDF+LogReg (5-fold CV)
        | the same model with review text added | combined pipeline (category default ->
        model -> keyword, using the review features/keywords exactly as script 18 selected them)
        + review-keyword signals scored on the seeds that have reviews
  L2  Label provenance: share of explorer POIs labelled by seed / category default / model / rule
  L3  Landmark sanity check: labels for well-known Seattle venues
  L4  Adult-leakage audit: explorer POIs whose name/category looks adult-only

Outputs: data/processed/ml/label_eval.json, label_eval.md
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
ML = ROOT / "data" / "processed" / "ml"
EXP = ROOT / "data" / "processed" / "explorer"

from label_rules import (  # noqa: E402
    age_bands_from_text,
    age_label_from_bands,
    exposure_from_text,
    review_signals_from_hits,
    seasonality_from_text,
)
from relevant_filter import BUSINESS_NAMES, business_path  # noqa: E402
import review_features as rf  # noqa: E402

spec = importlib.util.spec_from_file_location("classify_all", ROOT / "scripts" / "18_classify_all_pois.py")
c18 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c18)

TASKS = {
    "exposure": c18.EXPOSURE_LABELS,
    "age_group": c18.AGE_LABELS,
    "seasonality": c18.SEASON_LABELS,
}

LANDMARKS = [
    "Seattle Aquarium", "Woodland Park Zoo", "Pacific Science Center", "Museum of Pop Culture",
    "Gas Works Park", "Seattle Children's Museum", "Space Needle", "Green Lake Park",
    "Discovery Park", "Volunteer Park", "Seattle Art Museum", "Museum of Flight",
    "Seattle Center", "Pike Place Market", "Alki Beach Park", "Kerry Park",
]

ADULT_PATTERN = re.compile(
    r"\b(bar|pub|tavern|saloon|nightclub|night club|cannabis|marijuana|dispensary|vape|"
    r"smoke shop|tobacco|hookah|strip club|lounge|brewery|taproom|distillery|casino|liquor)\b",
    re.I,
)


def build_seed_table() -> pd.DataFrame:
    seeds = c18.load_seeds_for_training(relevant=True).reset_index(drop=True)
    import gzip

    meta: dict[str, tuple[str, list[str]]] = {}
    for gz in BUSINESS_NAMES:
        with gzip.open(business_path(gz), "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                meta[r["gmap_id"]] = (r.get("name") or "", r.get("category") or [])
    stats = rf.load_stats() if rf.available() else None
    texts, cats, revs, gids = [], [], [], []
    for _, row in seeds.iterrows():
        gid = row.get("gmap_id")
        name, cl = meta.get(gid, ("", [])) if isinstance(gid, str) else ("", [])
        base = f"{row.get('poi_name') or ''} {row.get('blurb') or ''} {c18.poi_text(name, cl)}"
        texts.append(base.strip())
        cats.append(cl)
        has = stats is not None and isinstance(gid, str) and gid in stats.index
        revs.append(
            {k[5:]: int(stats.loc[gid][k]) for k in stats.columns if k.startswith("hits_")} if has else {}
        )
        gids.append(gid if isinstance(gid, str) else "")
    seeds["text"] = texts
    seeds["cats"] = cats
    seeds["review"] = revs  # summed keyword hits over ALL reviews ({} = no review text)
    seeds["gid"] = gids
    return seeds


def keyword_pred(task: str, text: str) -> str | None:
    if task == "exposure":
        return exposure_from_text(text)
    if task == "age_group":
        return age_label_from_bands(age_bands_from_text(text))
    return seasonality_from_text(text)


def score(y_true, y_pred, labels) -> dict:
    y_pred = [p if p in labels else "__none__" for p in y_pred]
    return {
        "n": len(y_true),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 3),
        "macro_f1": round(float(f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0)), 3),
    }


def exp_L1(seeds: pd.DataFrame) -> dict:
    rules = c18.load_category_rules()
    task_features = c18.read_task_features()
    kw_tasks = set(c18.DEFAULT_REVIEW_KEYWORD_TASKS)
    out = {}
    for task, labels in TASKS.items():
        y = seeds[task].fillna("").astype(str).str.strip() if task in seeds.columns else pd.Series([""] * len(seeds))
        mask = y.isin(labels).to_numpy()
        idx = np.where(mask)[0]
        Y = y[mask].tolist()
        X = [seeds["text"].iloc[i] for i in idx]
        C = [seeds["cats"].iloc[i] for i in idx]
        G = [seeds["gid"].iloc[i] for i in idx]
        X_text = X
        X = c18.model_frame(X, G)
        R = [seeds["review"].iloc[i] for i in idx]
        res: dict = {"n_seeds": len(Y), "label_counts": dict(Counter(Y))}

        maj = Counter(Y).most_common(1)[0][0]
        res["majority"] = score(Y, [maj] * len(Y), labels)

        kw = [keyword_pred(task, t) for t in X_text]
        cov = [k is not None for k in kw]
        res["keyword_rule"] = score(Y, [k or "__none__" for k in kw], labels)
        res["keyword_rule"]["coverage"] = round(float(np.mean(cov)), 3)

        catp = []
        for cl in C:
            r = c18.match_category_rule(cl, rules) or {}
            catp.append(r.get(task) or None)
        covc = [p is not None for p in catp]
        res["category_default"] = score(Y, [p or "__none__" for p in catp], labels)
        res["category_default"]["coverage"] = round(float(np.mean(covc)), 3)
        if any(covc):
            ys = [y_ for y_, c in zip(Y, covc) if c]
            ps = [p for p in catp if p is not None]
            res["category_default"]["accuracy_when_covered"] = round(float(accuracy_score(ys, ps)), 3)

        counts = Counter(Y)
        n_splits = min(5, min(counts.values()))
        if n_splits >= 2 and len(counts) >= 2:
            cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
            pipe = c18.build_pipeline(False)
            pipe_r = c18.build_pipeline(True) if rf.available() else None
            classes = sorted(counts)
            proba = cross_val_predict(pipe, X, Y, cv=cv, method="predict_proba")
            mp = [classes[i] for i in proba.argmax(axis=1)]
            res["tfidf_logreg_cv"] = score(Y, mp, labels)
            proba_r = cross_val_predict(pipe_r, X, Y, cv=cv, method="predict_proba") if pipe_r else proba
            mp_r = [classes[i] for i in proba_r.argmax(axis=1)]
            res["tfidf_logreg_cv_reviews"] = score(Y, mp_r, labels)
            res["n_seeds_with_reviews"] = int(sum(bool(r) for r in R))
            res["review_weight"] = c18.REVIEW_WEIGHT

            # combined cascade as run by script 18: per-task feature set + review keyword fallback
            use_rev = task_features.get(task) == c18.FEATURES_WITH_REVIEWS
            P, M = (proba_r, mp_r) if use_rev else (proba, mp)
            kw_final = []
            for i in range(len(Y)):
                k = kw[i]
                if task in kw_tasks and (k is None or (task == "seasonality" and k == "seasonal_other")):
                    k = review_signals_from_hits(R[i]).get(task) or k
                kw_final.append(k)
            comb = [
                c18.decide_label(task, None, catp[i], M[i], float(P[i].max()), kw_final[i])[0]
                for i in range(len(Y))
            ]
            res["combined_pipeline"] = score(Y, comb, labels)
            res["combined_pipeline"]["uses_review_model"] = use_rev
            res["combined_pipeline"]["uses_review_keywords"] = task in kw_tasks

        # review-keyword signal alone, on the seeds that have review text
        has = [i for i, r in enumerate(R) if r]
        sig = [review_signals_from_hits(R[i]).get(task) for i in has]
        fired = [(Y[i], s) for i, s in zip(has, sig) if s is not None]
        res["review_keyword_signal"] = {
            "seeds_with_reviews": len(has),
            "fired": len(fired),
            "accuracy_when_fired": round(float(np.mean([y_ == s for y_, s in fired])), 3) if fired else None,
            "majority_accuracy_on_fired": round(float(np.mean([y_ == Counter(y for y, _ in fired).most_common(1)[0][0] for y_, _ in fired])), 3) if fired else None,
        }
        out[task] = res
    return out


def exp_L2() -> dict:
    s = json.loads((ML / "poi_label_predictions_summary.json").read_text())
    n = s["n"]
    return {
        task: {k: round(v / n, 3) for k, v in s["origin_counts"][task].items()}
        for task in TASKS
    } | {"n_pois": n}


def exp_L3() -> list[dict]:
    pois = json.loads((EXP / "pois_seattle.json").read_text())
    by_name = {}
    for p in pois:
        by_name.setdefault(p["name"].lower(), []).append(p)
    rows = []
    for name in LANDMARKS:
        hits = by_name.get(name.lower()) or [
            p for k, v in by_name.items() if k.startswith(name.lower()) for p in v
        ]
        if not hits:
            rows.append({"name": name, "found": False})
            continue
        p = max(hits, key=lambda x: (x.get("avg_rating") or 0))
        rows.append({
            "name": name, "found": True, "exposure": p["exposure"], "age_group": p["age_group"],
            "seasonality": p["seasonality"], "groups": p["groups"],
        })
    return rows


def exp_L4() -> dict:
    out = {}
    for scope in ("seattle", "wa"):
        pois = json.loads((EXP / f"pois_{scope}.json").read_text())
        flagged = [
            p for p in pois
            if ADULT_PATTERN.search(p["name"]) or ADULT_PATTERN.search(" ".join(p["categories"]))
        ]
        out[scope] = {
            "n_pois": len(pois),
            "n_name_or_category_flagged": len(flagged),
            "rate": round(len(flagged) / len(pois), 4),
            "examples": [p["name"] for p in flagged[:12]],
        }
    return out


def main() -> None:
    seeds = build_seed_table()
    res = {
        "L1_label_sources": exp_L1(seeds),
        "L2_provenance": exp_L2(),
        "L3_landmarks": exp_L3(),
        "L4_adult_audit": exp_L4(),
    }
    (ML / "label_eval.json").write_text(json.dumps(res, indent=2), encoding="utf-8")

    L = ["# Label evaluation (relevant-category universe)\n", "## L1 label sources vs curated seeds\n"]
    for task, r in res["L1_label_sources"].items():
        L.append(f"### {task} (n={r['n_seeds']}, {r['label_counts']})\n")
        L.append("| method | accuracy | macro-F1 | coverage |")
        L.append("|---|---:|---:|---:|")
        for k in ("majority", "keyword_rule", "category_default", "tfidf_logreg_cv",
                  "tfidf_logreg_cv_reviews", "combined_pipeline"):
            if k in r:
                m = r[k]
                L.append(f"| {k} | {m['accuracy']} | {m['macro_f1']} | {m.get('coverage', '')} |")
        if "review_keyword_signal" in r:
            s = r["review_keyword_signal"]
            L.append(
                f"Review keywords alone: fired on {s['fired']} of {s['seeds_with_reviews']} seeds with reviews; "
                f"accuracy when fired {s['accuracy_when_fired']} (always predicting the majority of those: "
                f"{s['majority_accuracy_on_fired']}).\n"
            )
        L.append("")
    L.append("## L2 provenance (share of classified POIs)\n")
    L.append("```\n" + json.dumps(res["L2_provenance"], indent=1) + "\n```\n")
    L.append("## L3 landmarks\n")
    L.append("| venue | exposure | age | season | groups |")
    L.append("|---|---|---|---|---|")
    for r in res["L3_landmarks"]:
        if r["found"]:
            L.append(f"| {r['name']} | {r['exposure']} | {r['age_group']} | {r['seasonality']} | {', '.join(r['groups'])} |")
        else:
            L.append(f"| {r['name']} | not in explorer | | | |")
    L.append("\n## L4 adult-leakage audit\n")
    L.append("```\n" + json.dumps(res["L4_adult_audit"], indent=1) + "\n```\n")
    (ML / "label_eval.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
