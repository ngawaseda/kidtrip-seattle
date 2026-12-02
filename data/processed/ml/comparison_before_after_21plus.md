# Before/after: cleaned 21+ seed negatives

## Cleaning summary

- Raw city matched: **5,937** → cleaned hard **709** (+ 322 serves_alcohol, not hard-labeled)
- Raw state only: **796** → cleaned hard **165**
- Matched to Google Local `gmap_id`: **228** hard negatives ({'21plus_city_matched': 192, '21plus_state_only': 36})
- Serves-alcohol matches (held out): **163**

## Seed label counts (WA, modeled businesses)

| Setting | Positives | Negatives | Labeled n | Notes |
|---|---:|---:|---:|---|
| **Before** (`category`) | 6,834 | 9,687 | 16,521 | Google adult categories only |
| **After** (`both`) | 6,834 | 9,751 | 16,585 | category ∪ cleaned 21+ |
| **21plus-only** | 7,245 | 228 | 7,473 | 21+ hard negs only (class-imbalanced) |

Seed source mix after `both`:
```
{
  "category_adult": 9112,
  "category_kid": 6737,
  "conflict_adult": 411,
  "21plus_hard": 228,
  "visit_seattle": 97
}
```

## Unsupervised F1 vs seed labels

| Model | Before (category) | After (both) | Δ F1 | 21plus-only |
|---|---:|---:|---:|---:|
| lexicon_gt0 | 0.951 | 0.950 | -0.001 | 0.986 |
| kmeans_k2 | 0.738 | 0.736 | -0.002 | 0.987 |
| gmm_k2 | 0.616 | 0.615 | -0.001 | 0.814 |
| nmf_topics | 0.803 | 0.802 | -0.001 | 0.965 |
| kmeans_k8_mapped | 0.796 | 0.796 | +0.000 | 0.987 |

## Supervised benchmark F1 (5-fold CV)

| Model | Before (category) | After (both) | Δ F1 | 21plus-only |
|---|---:|---:|---:|---:|
| logistic_regression_cv | 0.972 | 0.971 | -0.001 | 0.996 |
| linear_svc_cv | 0.975 | 0.974 | -0.001 | 0.998 |

## Interpretation

- Cleaning dropped the noisy 5.9k city file to **709** hard city rows + **165** state-only, of which **228** matched Google Local — high precision, modest recall vs the raw dump.
- **`both` vs before:** metrics barely move (Δ F1 ≈ 0) because category adult seeds still dominate (~9.7k). The 21+ rows mostly overlap adult Google categories; only a small net add (~64 labeled rows).
- **`21plus-only`:** F1 looks higher but the label set is ~7.5k with **~30:1** pos:neg skew, so scores are not comparable to the category-based eval. Use it as a precision check on hard adult venues, not as the main benchmark.
- Recommended production seeds: **` --negatives both`** (current `metrics.json` / `predictions.csv`), with restaurants-with-liquor kept in `seed_serves_alcohol_21plus.csv` (not hard negatives).

## How to reproduce

```bash
python scripts/09_clean_21plus_negatives.py
python scripts/08_family_friendly_models.py --scope wa --negatives both
# optional ablation:
python scripts/08_family_friendly_models.py --scope wa --negatives 21plus
```
