# Family-friendly classification (unsupervised vs supervised)

- Scope: **wa**
- Businesses modeled: **117,411** (of 120,642)
- Seed labels: **6,834** positive / **9,687** negative (Visit Seattle list + Google category heuristics)

## Unsupervised vs seed labels

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| lexicon_gt0 | 0.958 | 0.915 | 0.989 | 0.951 | 0.977 |
| lexicon_seedthr | 0.959 | 0.940 | 0.962 | 0.951 | 0.977 |
| kmeans_k2 | 0.708 | 0.587 | 0.994 | 0.738 | nan |
| gmm_k2 | 0.632 | 0.542 | 0.714 | 0.616 | 0.661 |
| nmf_topics | 0.809 | 0.699 | 0.945 | 0.803 | 0.961 |
| kmeans_k8_mapped | 0.857 | 0.976 | 0.671 | 0.796 | nan |

## Supervised benchmark (5-fold CV on seeds)

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| logistic_regression_cv | 0.977 | 0.965 | 0.979 | 0.972 | 0.996 |
| linear_svc_cv | 0.980 | 0.970 | 0.981 | 0.975 | 0.997 |

## Agreement with supervised logistic predictions

| Unsupervised | Agree w/ logit | Agree w/ SVC | F1 vs seed |
|---|---:|---:|---:|
| lexicon_gt0 | 0.622 | 0.577 | 0.951 |
| kmeans_k2 | 0.590 | 0.682 | 0.738 |
| gmm_k2 | 0.564 | 0.545 | 0.616 |
| nmf_topics | 0.749 | 0.707 | 0.803 |
| kmeans_k8_mapped | 0.679 | 0.580 | 0.796 |

## Notes / caveats

- **Seed labels are weak labels**, not hand annotation: Visit Seattle top-10 family venues (name-matched) + Google category heuristics (parks/museums/… vs bars/liquor/…).
- **`lexicon_*` F1 is optimistic** vs these seeds because the lexicon also uses overlapping kid/adult category cues. Prefer **NMF** / **kmeans_k8_mapped** as the fairer unsupervised baselines against the supervised CV benchmark.
- **`kmeans_k8_mapped`** fits clusters without labels, then maps each cluster to family/adult by seed majority (semi-supervised assignment step).
- Features = TF-IDF on Google categories + up to 2,500 chars of aggregated review text per business.
- Re-run: `python scripts/08_family_friendly_models.py --scope wa` (or `--scope seattle`).

Elapsed: 142s
