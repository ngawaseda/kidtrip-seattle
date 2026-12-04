# Independent audit evaluation

n = 150

## Self-agreement (n=30, reviews-ablated second pass)
```
{
  "exposure": 1.0,
  "age_single": 1.0,
  "family_tier": 1.0,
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

## age_group (n_scored=106, dropped_unknown=44)

| Method | Coverage | Acc | Macro-F1 (pred) | Macro-F1 (abstain=err) | CI95 |
|---|---:|---:|---:|---:|---|
| A category | 0.7925 | 0.4762 | 0.1613 | 0.1449 | [0.1348, 0.1842] |
| B keyword | 0.0 | None | None | 0.0 | [None, None] |
| C model | 1.0 | 0.4528 | 0.1726 | 0.1726 | [0.1444, 0.2025] |
| H hybrid | 1.0 | 0.5 | 0.1783 | 0.1783 | [0.151, 0.2061] |
| H stored | 1.0 | 0.5 | 0.1783 | 0.1783 | [0.151, 0.2061] |

### Per-class (H hybrid, given prediction)

| Class | P | R | F1 | Support |
|---|---:|---:|---:|---:|
| preschoolers | 0.000 | 0.000 | 0.000 | 0 |
| children | 1.000 | 0.019 | 0.038 | 52 |
| youth | 0.000 | 0.000 | 0.000 | 0 |
| mixed_age | 0.520 | 0.963 | 0.675 | 54 |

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
| 0.3 | 1.0 | 0.5 | 0.1783 |
| 0.35 | 1.0 | 0.5 | 0.1783 |
| 0.4 | 1.0 | 0.5 | 0.1783 |
| 0.45 | 1.0 | 0.5 | 0.1783 |
| 0.5 | 1.0 | 0.5 | 0.1783 |
| 0.55 | 1.0 | 0.5 | 0.1783 |
| 0.6 | 1.0 | 0.5 | 0.1783 |
| 0.7 | 1.0 | 0.5 | 0.1783 |
