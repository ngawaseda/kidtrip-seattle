# Exposure / theme / age label models

## exposure

- n labeled: 257
- trainable: True
- label_counts: `{'indoor': 21, 'outdoor': 230, 'mixed': 6}`
- macro_f1: **0.558** (weighted 0.928)

## age_group

- n labeled: 262
- trainable: True
- label_counts: `{'mixed_age': 158, 'youth': 68, 'children': 23, 'preschoolers': 13}`
- macro_f1: **0.416** (weighted 0.645)

## theme

- n labeled: 228
- trainable: True
- label_counts: `{'educational': 10, 'nature': 2, 'food': 1, 'sports': 45, 'outdoor play': 170}`
- note: class with <2 samples: Counter({'outdoor play': 170, 'sports': 45, 'educational': 10, 'nature': 2, 'food': 1})
