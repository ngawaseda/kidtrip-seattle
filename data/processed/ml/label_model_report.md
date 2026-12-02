# Exposure / theme / age label models

## exposure

- n labeled: 254
- trainable: True
- label_counts: `{'indoor': 21, 'outdoor': 228, 'mixed': 5}`
- macro_f1: **0.557** (weighted 0.929)

## age_group

- n labeled: 262
- trainable: True
- label_counts: `{'mixed_age': 158, 'youth': 68, 'children': 23, 'preschoolers': 13}`
- macro_f1: **0.416** (weighted 0.645)

## theme

- n labeled: 225
- trainable: True
- label_counts: `{'educational': 9, 'nature': 2, 'food': 1, 'sports': 43, 'outdoor play': 170}`
- note: class with <2 samples: Counter({'outdoor play': 170, 'sports': 43, 'educational': 9, 'nature': 2, 'food': 1})
