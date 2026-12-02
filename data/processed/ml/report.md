# Family-friendly classification (unsupervised vs supervised)

- Scope: **wa** · negatives: **both**
- Businesses modeled: **117,411** (of 120,642)
- Seed labels: **6,834** positive / **9,751** negative (Visit Seattle + kid categories; negatives=both)
- Cleaned 21+ hard negatives available: **228**

## Unsupervised vs seed labels

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| lexicon_gt0 | 0.957 | 0.914 | 0.989 | 0.950 | 0.977 |
| lexicon_seedthr | 0.959 | 0.940 | 0.962 | 0.951 | 0.977 |
| kmeans_k2 | 0.706 | 0.585 | 0.994 | 0.736 | nan |
| gmm_k2 | 0.632 | 0.541 | 0.714 | 0.615 | 0.661 |
| nmf_topics | 0.808 | 0.696 | 0.945 | 0.802 | 0.961 |
| kmeans_k8_mapped | 0.858 | 0.976 | 0.671 | 0.796 | nan |

## Supervised benchmark (5-fold CV on seeds)

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| logistic_regression_cv | 0.976 | 0.964 | 0.979 | 0.971 | 0.996 |
| linear_svc_cv | 0.979 | 0.968 | 0.981 | 0.974 | 0.997 |

## Agreement with supervised logistic predictions

| Unsupervised | Agree w/ logit | Agree w/ SVC | F1 vs seed |
|---|---:|---:|---:|
| lexicon_gt0 | 0.623 | 0.580 | 0.950 |
| kmeans_k2 | 0.587 | 0.677 | 0.736 |
| gmm_k2 | 0.563 | 0.544 | 0.615 |
| nmf_topics | 0.747 | 0.706 | 0.802 |
| kmeans_k8_mapped | 0.682 | 0.586 | 0.796 |

Elapsed: 138s
