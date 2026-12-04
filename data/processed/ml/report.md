# Family-friendly classification (unsupervised vs supervised)

- Scope: **wa** · negatives: **both** · category filter: **relevant categories only**
- Businesses modeled: **34,225** (of 34,885)
- Seed labels: **5,248** positive / **2,559** negative (Visit Seattle + kid categories; negatives=both)
- Cleaned 21+ hard negatives available: **228**

## Unsupervised vs seed labels

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| lexicon_gt0 | 0.987 | 0.992 | 0.988 | 0.990 | 0.995 |
| lexicon_seedthr | 0.986 | 0.995 | 0.984 | 0.989 | 0.995 |
| kmeans_k2 | 0.920 | 0.902 | 0.989 | 0.944 | nan |
| gmm_k2 | 0.770 | 0.832 | 0.825 | 0.828 | 0.788 |
| nmf_topics | 0.906 | 0.986 | 0.872 | 0.926 | 0.981 |
| kmeans_k8_mapped | 0.937 | 0.926 | 0.986 | 0.955 | nan |

## Supervised benchmark (5-fold CV on seeds)

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| logistic_regression_cv | 0.991 | 0.996 | 0.990 | 0.993 | 0.998 |
| linear_svc_cv | 0.992 | 0.996 | 0.991 | 0.994 | 0.998 |

## Agreement with supervised logistic predictions

| Unsupervised | Agree w/ logit | Agree w/ SVC | F1 vs seed |
|---|---:|---:|---:|
| lexicon_gt0 | 0.581 | 0.585 | 0.990 |
| kmeans_k2 | 0.807 | 0.783 | 0.944 |
| gmm_k2 | 0.477 | 0.484 | 0.828 |
| nmf_topics | 0.747 | 0.729 | 0.926 |
| kmeans_k8_mapped | 0.792 | 0.774 | 0.955 |

Elapsed: 45s
