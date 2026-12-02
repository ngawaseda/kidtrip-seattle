# Before vs after: relevant-category filter

Before = all 120,642 WA businesses; after = only the 34,882 with a relevant category (core attractions + dining).

| | before | after |
|---|---:|---:|
| businesses modeled | 117,411 | 34,266 |
| seed positives | 6,834 | 5,077 |
| seed negatives | 9,751 | 3,901 |
| 21+ hard negatives in modeled set | 228 | 64 |

## Family-friendly models (F1 vs seeds)

| model | before | after |
|---|---:|---:|
| lexicon_gt0 | 0.950 | 0.976 |
| lexicon_seedthr | 0.951 | 0.974 |
| kmeans_k2 | 0.736 | 0.963 |
| gmm_k2 | 0.615 | 0.848 |
| nmf_topics | 0.802 | 0.950 |
| kmeans_k8_mapped | 0.796 | 0.933 |
| logistic_regression_cv | 0.971 | 0.981 |
| linear_svc_cv | 0.974 | 0.982 |

## Label classifiers (seed CV macro-F1)

| task | before | after |
|---|---:|---:|
| exposure | 0.561 | 0.562 |
| age_group | 0.407 | 0.407 |
| seasonality | 0.470 | 0.466 |

## All-POI classification

POIs classified: 121,304 → 34,983

**exposure** — before {'outdoor': 93145, 'indoor': 25865, 'mixed': 2294} / after {'indoor': 21643, 'outdoor': 12170, 'mixed': 1170}

**age_group** — before {'mixed_age': 103482, 'youth': 15720, 'children': 1405, 'preschoolers': 697} / after {'mixed_age': 33403, 'youth': 1024, 'children': 406, 'preschoolers': 150}

**seasonality** — before {'yearround': 104630, 'seasonal_other': 14844, 'summer': 1376, 'winter': 454} / after {'yearround': 32933, 'seasonal_other': 1846, 'summer': 152, 'winter': 52}
