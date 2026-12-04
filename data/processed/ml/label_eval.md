# Label evaluation (relevant-category universe)

## L1 label sources vs curated seeds

### exposure (n=254, {'indoor': 21, 'outdoor': 228, 'mixed': 5})

| method | accuracy | macro-F1 | coverage |
|---|---:|---:|---:|
| majority | 0.898 | 0.315 |  |
| keyword_rule | 0.63 | 0.667 | 0.661 |
| category_default | 0.457 | 0.554 | 0.469 |
| tfidf_logreg_cv | 0.933 | 0.562 |  |
| tfidf_logreg_cv_reviews | 0.929 | 0.558 |  |
| combined_pipeline | 0.969 | 0.859 |  |
Review keywords alone: fired on 91 of 123 seeds with reviews; accuracy when fired 0.89 (always predicting the majority of those: 0.879).


### age_group (n=262, {'mixed_age': 158, 'youth': 68, 'children': 23, 'preschoolers': 13})

| method | accuracy | macro-F1 | coverage |
|---|---:|---:|---:|
| majority | 0.603 | 0.188 |  |
| keyword_rule | 0.156 | 0.188 | 0.176 |
| category_default | 0.145 | 0.09 | 0.206 |
| tfidf_logreg_cv | 0.676 | 0.407 |  |
| tfidf_logreg_cv_reviews | 0.66 | 0.395 |  |
| combined_pipeline | 0.664 | 0.394 |  |
Review keywords alone: fired on 61 of 118 seeds with reviews; accuracy when fired 0.164 (always predicting the majority of those: 0.738).


### seasonality (n=226, {'yearround': 176, 'summer': 44, 'winter': 3, 'seasonal_other': 3})

| method | accuracy | macro-F1 | coverage |
|---|---:|---:|---:|
| majority | 0.779 | 0.219 |  |
| keyword_rule | 0.093 | 0.221 | 1.0 |
| category_default | 0.478 | 0.186 | 0.518 |
| tfidf_logreg_cv | 0.942 | 0.466 |  |
| tfidf_logreg_cv_reviews | 0.934 | 0.54 |  |
| combined_pipeline | 0.925 | 0.52 |  |
Review keywords alone: fired on 60 of 119 seeds with reviews; accuracy when fired 0.217 (always predicting the majority of those: 0.883).


## L2 provenance (share of classified POIs)

```
{
 "exposure": {
  "category_default": 0.778,
  "model": 0.218,
  "seed": 0.003,
  "keyword_rule": 0.0,
  "review_keyword": 0.0
 },
 "age_group": {
  "category_default": 0.778,
  "model": 0.217,
  "seed": 0.003,
  "keyword_rule": 0.002
 },
 "seasonality": {
  "category_default": 0.782,
  "model": 0.203,
  "seed": 0.003,
  "keyword_rule": 0.012
 },
 "n_pois": 34986
}
```

## L3 landmarks

| venue | exposure | age | season | groups |
|---|---|---|---|---|
| Seattle Aquarium | mixed | youth | yearround | Recreation |
| Woodland Park Zoo | not in explorer | | | |
| Pacific Science Center | indoor | mixed_age | yearround | Recreation, Sightseeing |
| Museum of Pop Culture | indoor | youth | yearround | Recreation, Sightseeing |
| Gas Works Park | outdoor | mixed_age | yearround | Nature, Physical activity, Sightseeing |
| Seattle Children's Museum | indoor | mixed_age | yearround | Physical activity, Recreation, Sightseeing |
| Space Needle | mixed | mixed_age | winter | Cafe & sweets, Sightseeing |
| Green Lake Park | outdoor | children | yearround | Nature, Physical activity, Sightseeing, Tours & rentals |
| Discovery Park | outdoor | mixed_age | yearround | Nature, Physical activity, Sightseeing |
| Volunteer Park | outdoor | mixed_age | yearround | Physical activity, Sightseeing |
| Seattle Art Museum | mixed | mixed_age | yearround | Recreation, Sightseeing |
| Museum of Flight | indoor | mixed_age | yearround | Recreation |
| Seattle Center | outdoor | mixed_age | yearround | Recreation |
| Pike Place Market | mixed | mixed_age | yearround | Sightseeing, Shopping |
| Alki Beach Park | outdoor | mixed_age | yearround | Physical activity, Sightseeing |
| Kerry Park | outdoor | mixed_age | yearround | Physical activity, Sightseeing |

## L4 adult-leakage audit

```
{
 "seattle": {
  "n_pois": 4648,
  "n_name_or_category_flagged": 102,
  "rate": 0.0219,
  "examples": [
   "Seafood Bar",
   "Chase Lounge",
   "R&L Home Of Good Bar-B-Q",
   "Bistro Box Restaurant & Bar",
   "Brella's Restaurant & Lounge",
   "Downtown Dog Lounge Bakery",
   "RBG Bar and Grill",
   "Jenny Smoothie Bar",
   "Mr. D's Greek Restaurant Lounge",
   "A Terrible Beauty Irish Pub and Restaurant",
   "Royal Palace Bar and Grill",
   "Arabica Lounge"
  ]
 },
 "wa": {
  "n_pois": 32106,
  "n_name_or_category_flagged": 476,
  "rate": 0.0148,
  "examples": [
   "Seafood Bar",
   "Chase Lounge",
   "R&L Home Of Good Bar-B-Q",
   "Bistro Box Restaurant & Bar",
   "Brella's Restaurant & Lounge",
   "Downtown Dog Lounge Bakery",
   "RBG Bar and Grill",
   "Jenny Smoothie Bar",
   "Mr. D's Greek Restaurant Lounge",
   "A Terrible Beauty Irish Pub and Restaurant",
   "Royal Palace Bar and Grill",
   "Arabica Lounge"
  ]
 }
}
```
