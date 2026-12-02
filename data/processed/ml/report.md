# Family-friendly classification (unsupervised vs supervised)

- Scope: **wa** · negatives: **both** · category filter: **relevant categories only**
- Businesses modeled: **34,266** (of 34,882)
- Seed labels: **5,077** positive / **3,901** negative (Visit Seattle + kid categories; negatives=both)
- Cleaned 21+ hard negatives available: **228**

## Unsupervised vs seed labels

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| lexicon_gt0 | 0.973 | 0.963 | 0.990 | 0.976 | 0.989 |
| lexicon_seedthr | 0.971 | 0.979 | 0.968 | 0.974 | 0.989 |
| kmeans_k2 | 0.958 | 0.948 | 0.979 | 0.963 | nan |
| gmm_k2 | 0.799 | 0.741 | 0.991 | 0.848 | 0.889 |
| nmf_topics | 0.941 | 0.911 | 0.994 | 0.950 | 0.985 |
| kmeans_k8_mapped | 0.919 | 0.877 | 0.997 | 0.933 | nan |

## Supervised benchmark (5-fold CV on seeds)

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| logistic_regression_cv | 0.978 | 0.975 | 0.987 | 0.981 | 0.995 |
| linear_svc_cv | 0.980 | 0.975 | 0.990 | 0.982 | 0.997 |

## Agreement with supervised logistic predictions

| Unsupervised | Agree w/ logit | Agree w/ SVC | F1 vs seed |
|---|---:|---:|---:|
| lexicon_gt0 | 0.699 | 0.692 | 0.976 |
| kmeans_k2 | 0.970 | 0.953 | 0.963 |
| gmm_k2 | 0.799 | 0.796 | 0.848 |
| nmf_topics | 0.895 | 0.887 | 0.950 |
| kmeans_k8_mapped | 0.889 | 0.893 | 0.933 |

Elapsed: 73s
