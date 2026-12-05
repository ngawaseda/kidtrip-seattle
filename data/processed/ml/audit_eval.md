# Independent audit evaluation

n = 150

## Self-agreement (n=30, same-day name+categories-only second pass)
```
{
  "exposure": 0.8333333333333334,
  "age_single": 0.43333333333333335,
  "family_tier": 0.5333333333333333,
  "n": 30
}
```

## exposure (n_scored=117, dropped_unknown=33)

| Method | Coverage | Acc | Macro-F1 (pred) | Macro-F1 (abstain=err) | CI95 |
|---|---:|---:|---:|---:|---|
| A category | 0.7521 | 0.9318 | 0.738 | 0.3985 | [0.3175, 0.8599] |
| B keyword | 0.0769 | 0.7778 | 0.5697 | 0.1992 | [0.2815, 0.6667] |
| C model | 1.0 | 0.1282 | 0.0845 | 0.0845 | [0.0479, 0.1232] |
| H hybrid | 1.0 | 0.7949 | 0.5377 | 0.5377 | [0.427, 0.6481] |
| H stored | 1.0 | 0.7949 | 0.5377 | 0.5377 | [0.427, 0.6481] |

### Per-class (H hybrid, given prediction)

| Class | P | R | F1 | Support |
|---|---:|---:|---:|---:|
| indoor | 0.930 | 0.870 | 0.899 | 92 |
| outdoor | 0.400 | 1.000 | 0.571 | 12 |
| mixed | 1.000 | 0.077 | 0.143 | 13 |

## age_group (n_scored=117, dropped_unknown=33)

| Method | Coverage | Acc | Macro-F1 (pred) | Macro-F1 (abstain=err) | CI95 |
|---|---:|---:|---:|---:|---|
| A category | 0.7863 | 0.5217 | 0.1714 | 0.1529 | [0.1489, 0.1913] |
| B keyword | 0.0 | None | None | 0.0 | [None, None] |
| C model | 1.0 | 0.4786 | 0.1781 | 0.1781 | [0.1527, 0.2057] |
| H hybrid | 1.0 | 0.5385 | 0.1866 | 0.1866 | [0.1627, 0.2151] |
| H stored | 1.0 | 0.5385 | 0.1866 | 0.1866 | [0.1627, 0.2151] |

### Per-class (H hybrid, given prediction)

| Class | P | R | F1 | Support |
|---|---:|---:|---:|---:|
| preschoolers | 0.000 | 0.000 | 0.000 | 0 |
| children | 1.000 | 0.019 | 0.038 | 52 |
| youth | 0.000 | 0.000 | 0.000 | 0 |
| mixed_age | 0.564 | 0.954 | 0.709 | 65 |

## Threshold sweep
### exposure
| thr | coverage | acc | macro-F1 |
|---:|---:|---:|---:|
| 0.3 | 1.0 | 0.7949 | 0.5377 |
| 0.35 | 1.0 | 0.7949 | 0.5377 |
| 0.4 | 1.0 | 0.7949 | 0.5377 |
| 0.45 | 1.0 | 0.7949 | 0.5377 |
| 0.5 | 1.0 | 0.7949 | 0.5377 |
| 0.55 | 1.0 | 0.7949 | 0.5377 |
| 0.6 | 1.0 | 0.7949 | 0.5377 |
| 0.7 | 1.0 | 0.7949 | 0.5377 |

### age_group
| thr | coverage | acc | macro-F1 |
|---:|---:|---:|---:|
| 0.3 | 1.0 | 0.5385 | 0.1866 |
| 0.35 | 1.0 | 0.5385 | 0.1866 |
| 0.4 | 1.0 | 0.5385 | 0.1866 |
| 0.45 | 1.0 | 0.5385 | 0.1866 |
| 0.5 | 1.0 | 0.5385 | 0.1866 |
| 0.55 | 1.0 | 0.5385 | 0.1866 |
| 0.6 | 1.0 | 0.5385 | 0.1866 |
| 0.7 | 1.0 | 0.5385 | 0.1866 |

## Family-friendliness models on audit tiers

```
{
  "n_tier23_matched": 149,
  "n_tier4_matched": 0,
  "tier23_mean_logit_score": 0.4857,
  "tier23_positive_rate_logit": 0.4966,
  "tier23_positive_rate_svc": 0.4631,
  "tier23_positive_rate_lexicon": 0.4228,
  "tier4_positive_rate_logit": null,
  "note": "Family models scored on audit tiers; not used in ranking today."
}
```
