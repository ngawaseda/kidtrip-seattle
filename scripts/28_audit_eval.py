"""Evaluate the labeling cascade on the independent audit set (critical-review P0/P1).

Ablations (exposure / age_group / seasonality, vs audit gold):
  A  category defaults only
  B  keyword rules only
  C  ML model only (loaded from scripts/18 models; name+categories[+reviews])
  H  full hybrid cascade (same decide_label logic as script 18)

Also:
  - coverage and accuracy conditional on making a prediction
  - per-class precision / recall / F1 and confusion matrices
  - bootstrap 95% CIs on macro-F1
  - confidence-threshold sweep (0.30–0.70) for the model stage
  - family-friendliness supervised scores on audited tier-2/3 venues (if predictions exist)

Writes:
  data/processed/ml/audit_eval.json
  data/processed/ml/audit_eval.md
"""
from __future__ import annotations

import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
ML = ROOT / "data" / "processed" / "ml"
MODELS = ML / "models"

from label_rules import (  # noqa: E402
    age_bands_from_text,
    age_label_from_bands,
    exposure_from_text,
    seasonality_from_text,
)
import review_features as rf  # noqa: E402

spec = importlib.util.spec_from_file_location("classify_all", ROOT / "scripts" / "18_classify_all_pois.py")
c18 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c18)

TASKS = {
    "exposure": {
        "labels": c18.EXPOSURE_LABELS,
        "gold_col": "exposure",
        "audit_unknown": {"unknown"},
    },
    "age_group": {
        "labels": c18.AGE_LABELS,
        "gold_col": "age_single",
        "audit_unknown": {"unknown"},
    },
    "seasonality": {
        "labels": c18.SEASON_LABELS,
        "gold_col": None,  # no seasonality gold in audit; skip detailed age-style eval
        "audit_unknown": set(),
    },
}


def category_label(cats: str, task: str, rules: list) -> str | None:
    """Return the first matching category default for *task*, or None."""
    cat_list = [c.strip() for c in (cats or "").replace("|", ";").split(";") if c.strip()]
    if not cat_list:
        cat_list = [cats] if cats else []
    rule = c18.match_category_rule(cat_list, rules)
    if not rule:
        return None
    val = rule.get(task)
    return val if isinstance(val, str) and val.strip() else None


def keyword_label(name: str, cats: str, task: str) -> str | None:
    text = f"{name} {cats}"
    if task == "exposure":
        return exposure_from_text(text)
    if task == "seasonality":
        return seasonality_from_text(text)
    if task == "age_group":
        bands = age_bands_from_text(text)
        return age_label_from_bands(bands)
    return None


def load_models() -> dict:
    out = {}
    for task in ("exposure", "age_group", "seasonality"):
        p = MODELS / f"{task}.joblib"
        if p.exists():
            out[task] = joblib.load(p)
    return out


def model_predict(pipe, name: str, cats: str, gid: str, review_lookup: dict | None) -> tuple[str, float]:
    text = f"{name} {cats}"
    if review_lookup and gid in review_lookup:
        text = f"{text} {review_lookup[gid]}"
    # Pipelines from script 18 expect a DataFrame with a 'text' column or a Series.
    try:
        proba = pipe.predict_proba(pd.DataFrame({"text": [text]}))[0]
        classes = list(pipe.classes_)
    except Exception:
        try:
            proba = pipe.predict_proba([text])[0]
            classes = list(pipe.classes_)
        except Exception:
            pred = pipe.predict([text])[0]
            return str(pred), 0.5
    i = int(np.argmax(proba))
    return str(classes[i]), float(proba[i])


def bootstrap_macro_f1(y_true, y_pred, labels, n=500, seed=6242) -> tuple[float, float, float]:
    rng = np.random.default_rng(seed)
    y_true = np.asarray(y_true)
    y_pred = np.asarray(y_pred)
    scores = []
    n_obs = len(y_true)
    if n_obs == 0:
        return float("nan"), float("nan"), float("nan")
    for _ in range(n):
        idx = rng.integers(0, n_obs, size=n_obs)
        scores.append(
            f1_score(y_true[idx], y_pred[idx], labels=labels, average="macro", zero_division=0)
        )
    arr = np.asarray(scores)
    return float(np.mean(arr)), float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))


def metrics_block(y_true, y_pred, labels, abstain_as_error: bool = True) -> dict:
    """y_pred may contain None for abstentions."""
    covered = [i for i, p in enumerate(y_pred) if p is not None]
    y_t = [y_true[i] for i in range(len(y_true))]
    y_p_full = [y_pred[i] if y_pred[i] is not None else "__abstain__" for i in range(len(y_pred))]
    coverage = len(covered) / len(y_true) if y_true else 0.0
    if covered:
        yt_c = [y_true[i] for i in covered]
        yp_c = [y_pred[i] for i in covered]
        acc_cond = accuracy_score(yt_c, yp_c)
        macro_c = f1_score(yt_c, yp_c, labels=labels, average="macro", zero_division=0)
        pr, rc, f1, sup = precision_recall_fscore_support(
            yt_c, yp_c, labels=labels, zero_division=0
        )
        per_class = {
            lab: {
                "precision": float(pr[i]),
                "recall": float(rc[i]),
                "f1": float(f1[i]),
                "support": int(sup[i]),
            }
            for i, lab in enumerate(labels)
        }
        cm = confusion_matrix(yt_c, yp_c, labels=labels).tolist()
        mean, lo, hi = bootstrap_macro_f1(yt_c, yp_c, labels)
    else:
        acc_cond = macro_c = float("nan")
        per_class = {}
        cm = []
        mean = lo = hi = float("nan")
    # Treat abstention as error against gold (as in the report's seed eval).
    if abstain_as_error:
        yp_err = [p if p is not None else "__miss__" for p in y_pred]
        labs_ext = list(labels) + ["__miss__"]
        macro_abs = f1_score(y_t, yp_err, labels=list(labels), average="macro", zero_division=0)
    else:
        macro_abs = macro_c
    return {
        "n": len(y_true),
        "coverage": round(coverage, 4),
        "accuracy_given_prediction": None if np.isnan(acc_cond) else round(float(acc_cond), 4),
        "macro_f1_given_prediction": None if np.isnan(macro_c) else round(float(macro_c), 4),
        "macro_f1_abstain_as_error": round(float(macro_abs), 4),
        "macro_f1_bootstrap_mean": None if np.isnan(mean) else round(mean, 4),
        "macro_f1_ci95": [
            None if np.isnan(lo) else round(lo, 4),
            None if np.isnan(hi) else round(hi, 4),
        ],
        "per_class": per_class,
        "confusion_matrix": {"labels": labels, "matrix": cm},
    }


def decide(task, seed_val, cat_val, model_pred, model_proba, keyword_val, thr_model, thr_kw=0.55):
    return c18.decide_label(task, seed_val, cat_val, model_pred, model_proba, keyword_val)


def main() -> None:
    labels_df = pd.read_csv(ML / "audit_labels.csv")
    preds = pd.read_parquet(ML / "poi_label_predictions.parquet")
    # Cascade columns renamed to avoid clashing with audit gold.
    casc = preds.rename(
        columns={
            "exposure": "cascade_exposure",
            "age_group": "cascade_age_group",
            "seasonality": "cascade_seasonality",
        }
    )[
        [
            "gmap_id",
            "name",
            "categories",
            "cascade_exposure",
            "exposure_origin",
            "exposure_confidence",
            "cascade_age_group",
            "age_group_origin",
            "age_group_confidence",
            "cascade_seasonality",
            "seasonality_origin",
            "seasonality_confidence",
        ]
    ]
    df = labels_df.merge(casc, on="gmap_id", how="left", suffixes=("_audit", "_casc"))
    # Resolve overlapping columns from the merge.
    if "name_audit" in df.columns:
        df["name"] = df["name_audit"].fillna(df.get("name_casc"))
    elif "name_casc" in df.columns:
        df["name"] = df["name_casc"]
    if "categories_casc" in df.columns:
        df["categories"] = df["categories_casc"]
    elif "categories_audit" in df.columns:
        df["categories"] = df["categories_audit"]
    df["name"] = df["name"].fillna("").astype(str)
    df["categories"] = df["categories"].fillna("").astype(str)

    rules = c18.load_category_rules()
    models = load_models()
    review_lookup = None

    results: dict = {"n_audit": len(df), "tasks": {}, "threshold_sweep": {}, "family_score_note": None}

    for task, meta in TASKS.items():
        gold_col = meta["gold_col"]
        if gold_col is None:
            continue
        labs = meta["labels"]
        # Drop audit unknowns from scoring (insufficient evidence).
        sub = df[~df[gold_col].isin(meta["audit_unknown"])].copy()
        y_true = sub[gold_col].tolist()
        names = sub["name"].fillna("").astype(str).tolist()
        cats = sub["categories"].fillna("").astype(str).tolist()
        gids = sub["gmap_id"].astype(str).tolist()

        # A: category only
        y_a = [category_label(c, task, rules) for c in cats]
        # B: keyword only
        y_b = [keyword_label(n, c, task) for n, c in zip(names, cats)]
        # C: model only
        y_c = []
        proba_c = []
        pipe = models.get(task)
        for n, c, g in zip(names, cats, gids):
            if pipe is None:
                y_c.append(None)
                proba_c.append(0.0)
            else:
                pred, pr = model_predict(pipe, n, c, g, review_lookup)
                y_c.append(pred)
                proba_c.append(pr)
        cascade_col = {
            "exposure": "cascade_exposure",
            "age_group": "cascade_age_group",
            "seasonality": "cascade_seasonality",
        }[task]
        y_h = sub[cascade_col].tolist()

        y_h2 = []
        for i in range(len(sub)):
            cat_v = y_a[i]
            kw_v = y_b[i]
            m_pred = y_c[i] if y_c[i] is not None else (labs[0] if labs else "unknown")
            m_pr = proba_c[i]
            lab, _origin, _conf = c18.decide_label(task, None, cat_v, m_pred, m_pr, kw_v)
            y_h2.append(lab)

        results["tasks"][task] = {
            "n_scored": len(y_true),
            "n_dropped_unknown": int((df[gold_col].isin(meta["audit_unknown"])).sum()),
            "A_category_only": metrics_block(y_true, y_a, labs),
            "B_keyword_only": metrics_block(y_true, y_b, labs),
            "C_model_only": metrics_block(y_true, y_c, labs),
            "H_hybrid_cascade": metrics_block(y_true, y_h2, labs),
            "H_stored_cascade": metrics_block(y_true, y_h, labs),
        }

        # Threshold sweep on model stage (category still wins when present).
        sweep = []
        for t in [0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.70]:
            y_sweep = []
            for i in range(len(sub)):
                cat_v = y_a[i]
                kw_v = y_b[i]
                m_pred = y_c[i] if y_c[i] is not None else labs[0]
                m_pr = proba_c[i]
                if cat_v:
                    y_sweep.append(cat_v)
                elif m_pr >= t:
                    if task != "seasonality" and kw_v and kw_v != m_pred and m_pr < 0.55:
                        y_sweep.append(kw_v)
                    else:
                        y_sweep.append(m_pred)
                elif kw_v:
                    y_sweep.append(kw_v)
                else:
                    y_sweep.append(m_pred)
            mb = metrics_block(y_true, y_sweep, labs)
            sweep.append(
                {
                    "threshold": t,
                    "coverage": mb["coverage"],
                    "accuracy_given_prediction": mb["accuracy_given_prediction"],
                    "macro_f1_given_prediction": mb["macro_f1_given_prediction"],
                    "macro_f1_abstain_as_error": mb["macro_f1_abstain_as_error"],
                }
            )
        results["threshold_sweep"][task] = sweep

    # Family-friendliness models on audited supporting / family venues (tier 2–3).
    hard = df[df["family_tier"].isin([2, 3])]
    results["family_tier_distribution"] = df["family_tier"].value_counts().sort_index().to_dict()
    results["n_tier23"] = int(len(hard))
    fam_path = ML / "predictions.csv"
    if fam_path.exists():
        fam = pd.read_csv(fam_path)
        cols = [
            c
            for c in (
                "gmap_id",
                "lexicon_score",
                "sup_logit_pred",
                "sup_logit_score",
                "sup_svc_pred",
                "sup_svc_score",
                "unsup_kmeans_k8_mapped",
            )
            if c in fam.columns
        ]
        merged = df.merge(fam[cols], on="gmap_id", how="left")
        amb = merged[merged["family_tier"].isin([2, 3])]
        unsuit = merged[merged["family_tier"] == 4]

        def _rate(frame: pd.DataFrame, pred_col: str) -> float | None:
            if pred_col not in frame.columns or frame.empty:
                return None
            s = frame[pred_col].dropna()
            if s.empty:
                return None
            return round(float((s.astype(float) > 0).mean() if s.dtype != object else (s == 1).mean()), 4)

        results["family_models_on_audit"] = {
            "n_tier23_matched": int(amb["sup_logit_score"].notna().sum()) if "sup_logit_score" in amb else 0,
            "n_tier4_matched": int(unsuit["sup_logit_score"].notna().sum()) if "sup_logit_score" in unsuit else 0,
            "tier23_mean_logit_score": None
            if "sup_logit_score" not in amb or amb["sup_logit_score"].dropna().empty
            else round(float(amb["sup_logit_score"].mean()), 4),
            "tier23_positive_rate_logit": _rate(amb, "sup_logit_pred"),
            "tier23_positive_rate_svc": _rate(amb, "sup_svc_pred"),
            "tier23_positive_rate_lexicon": _rate(amb, "lexicon_score")
            if "lexicon_score" in amb
            else None,
            "tier4_positive_rate_logit": _rate(unsuit, "sup_logit_pred"),
            "note": "Family models scored on audit tiers; not used in ranking today.",
        }
    else:
        results["family_models_on_audit"] = {"note": "predictions.csv missing"}

    # Self-agreement from meta.
    meta_path = ML / "audit_labels_meta.json"
    if meta_path.exists():
        results["self_agreement"] = json.loads(meta_path.read_text()).get("self_agreement_n30")

    (ML / "audit_eval.json").write_text(json.dumps(results, indent=2))
    md = render_md(results)
    (ML / "audit_eval.md").write_text(md)
    print(md)


def render_md(R: dict) -> str:
    lines = ["# Independent audit evaluation", "", f"n = {R['n_audit']}", ""]
    if R.get("self_agreement"):
        lines += [
            "## Self-agreement (n=30, same-day name+categories-only second pass)",
            "```",
            json.dumps(R["self_agreement"], indent=2),
            "```",
            "",
        ]
    for task, block in R.get("tasks", {}).items():
        lines.append(f"## {task} (n_scored={block['n_scored']}, dropped_unknown={block['n_dropped_unknown']})")
        lines.append("")
        lines.append("| Method | Coverage | Acc | Macro-F1 (pred) | Macro-F1 (abstain=err) | CI95 |")
        lines.append("|---|---:|---:|---:|---:|---|")
        for key, label in [
            ("A_category_only", "A category"),
            ("B_keyword_only", "B keyword"),
            ("C_model_only", "C model"),
            ("H_hybrid_cascade", "H hybrid"),
            ("H_stored_cascade", "H stored"),
        ]:
            m = block[key]
            ci = m["macro_f1_ci95"]
            lines.append(
                f"| {label} | {m['coverage']} | {m['accuracy_given_prediction']} | "
                f"{m['macro_f1_given_prediction']} | {m['macro_f1_abstain_as_error']} | {ci} |"
            )
        lines.append("")
        # Per-class for hybrid
        lines.append("### Per-class (H hybrid, given prediction)")
        lines.append("")
        lines.append("| Class | P | R | F1 | Support |")
        lines.append("|---|---:|---:|---:|---:|")
        for lab, s in block["H_hybrid_cascade"]["per_class"].items():
            lines.append(f"| {lab} | {s['precision']:.3f} | {s['recall']:.3f} | {s['f1']:.3f} | {s['support']} |")
        lines.append("")
    lines.append("## Threshold sweep")
    for task, sweep in R.get("threshold_sweep", {}).items():
        lines.append(f"### {task}")
        lines.append("| thr | coverage | acc | macro-F1 |")
        lines.append("|---:|---:|---:|---:|")
        for row in sweep:
            lines.append(
                f"| {row['threshold']} | {row['coverage']} | {row['accuracy_given_prediction']} | {row['macro_f1_given_prediction']} |"
            )
        lines.append("")
    fam = R.get("family_models_on_audit") or {}
    if fam:
        lines += [
            "## Family-friendliness models on audit tiers",
            "",
            "```",
            json.dumps(fam, indent=2),
            "```",
            "",
        ]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
