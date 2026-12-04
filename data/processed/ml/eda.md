# Exploratory data analysis (before modeling)

```json
{
 "google_local_meta": {
  "n_records": 121304,
  "n_unique_gmap_id": 120642,
  "n_repeated_records": 662,
  "missing_pct": {
   "description": 82.0,
   "price": 82.0,
   "hours": 22.7,
   "MISC": 18.9,
   "category": 0.5,
   "avg_rating": 0.0,
   "address": 1.8
  },
  "zero_reviews_pct": 0.0,
  "rating_mean": 4.3,
  "rating_median": 4.4,
  "rating_ge_4_pct": 79.6,
  "reviews_per_business": {
   "median": 34.0,
   "mean": 136.4,
   "p90": 338,
   "max": 9998,
   "lt5_pct": 12.4,
   "top1pct_share_of_reviews": 19.2
  },
  "n_distinct_categories": 3414,
  "categories_per_business_mean": 2.25,
  "top_categories": [
   [
    "Restaurant",
    7268,
    6.0
   ],
   [
    "Tourist attraction",
    3307,
    2.7
   ],
   [
    "Park",
    3279,
    2.7
   ],
   [
    "Coffee shop",
    3169,
    2.6
   ],
   [
    "Fast food restaurant",
    2715,
    2.2
   ],
   [
    "Gas station",
    2484,
    2.0
   ],
   [
    "Auto repair shop",
    2470,
    2.0
   ],
   [
    "Bar",
    2361,
    1.9
   ],
   [
    "Cafe",
    2344,
    1.9
   ],
   [
    "Beauty salon",
    2191,
    1.8
   ],
   [
    "Grocery store",
    2018,
    1.7
   ],
   [
    "Hair salon",
    1989,
    1.6
   ]
  ],
  "top20_category_link_share_pct": 18.0,
  "single_business_categories_pct": 12.6,
  "with_relevant_category_pct": 28.8,
  "coords_outside_washington": 18,
  "closed_flags": {
   "permanently_closed": 7186,
   "temporarily_closed": 974
  },
  "closed_pct": 6.7,
  "seattle_address_records": 15164
 },
 "google_local_reviews": {
  "n_reviews": 16541734,
  "with_text_pct": 58.3,
  "with_photos_pct": 3.1,
  "with_owner_response_pct": 12.6,
  "rating_share_pct": {
   "1": 6.3,
   "2": 3.2,
   "3": 8.1,
   "4": 19.5,
   "5": 62.4,
   "None": 0.5
  },
  "median_words_sample": 15,
  "per_year": {
   "1999": 4,
   "2001": 1,
   "2002": 3,
   "2003": 1,
   "2004": 1,
   "2005": 2,
   "2006": 78,
   "2007": 219,
   "2008": 429,
   "2009": 746,
   "2010": 5248,
   "2011": 18281,
   "2012": 30394,
   "2013": 50738,
   "2014": 78306,
   "2015": 189333,
   "2016": 758736,
   "2017": 2298026,
   "2018": 4090672,
   "2019": 4843869,
   "2020": 2905007,
   "2021": 1271640
  },
  "years_covered": [
   1999,
   2021
  ]
 },
 "play_equipment": {
  "rows": 753,
  "distinct_play_areas": 205,
  "age_design": {
   "2-12": 259,
   "5-12": 255,
   "2-5": 239
  },
  "life_cycle": {
   "IN USE": 741,
   "REMOVED": 12
  },
  "missing_age_pct": 0.0,
  "missing_coords_pct": 0.0
 },
 "park_features": {
  "rows": 1044,
  "distinct_feature_types": 26,
  "spray_rows": 10
 },
 "play_area_polygons": 158,
 "libraries": 27,
 "lists_21plus": {
  "city_rows": 5937,
  "state_only_rows": 796,
  "city_with_state_license_pct": 95.6,
  "city_tiers": {
   "A: confirmed (state license + address/name match)": 5674,
   "C: NAICS only (city file)": 263
  },
  "summary": {
   "raw_city": 5937,
   "raw_state_only": 796,
   "cleaned_city_hard": 709,
   "cleaned_city_serves_alcohol": 322,
   "cleaned_state_only_hard": 165,
   "matched_hard_negatives": 228,
   "matched_serves_alcohol": 163,
   "matched_hard_in_seattle": 228,
   "by_source_hard": {
    "21plus_city_matched": 192,
    "21plus_state_only": 36
   },
   "by_state_categories_hard": {
    "Tobacco/vapor": 85,
    "NA": 62,
    "Alcohol (on-premise)": 49,
    "Alcohol (on-premise); Tobacco/vapor": 16,
    "Cannabis (applicant)": 10,
    "Alcohol (on-premise); Cannabis (applicant); Tobacco/vapor": 6
   },
   "outputs": {
    "hard_negatives": "data/processed/ml/seed_negatives_21plus.csv",
    "serves_alcohol": "data/processed/ml/seed_serves_alcohol_21plus.csv"
   }
  }
 },
 "kid_dining_list": {
  "list_rows": 96,
  "by_region": {
   "Seattle": 35,
   "Greater Seattle / Puget Sound": 22,
   "Vancouver / Clark County": 18,
   "Tacoma": 9,
   "Spokane": 7,
   "Bellingham / Whatcom": 5
  },
  "by_type": {
   "Restaurant": 41,
   "Brewery / pub": 21,
   "Cafe / bakery": 20,
   "Play cafe": 9,
   "Other food": 5
  },
  "by_evidence": {
   "Play space or toys": 39,
   "Listed only": 24,
   "Kid activity or amenity": 17,
   "Kids menu or kid food": 11,
   "Kids-eat deal": 5
  },
  "rows_matched_to_google": 58,
  "positive_businesses": 60,
  "match_methods": {
   "address": 30,
   "unique_in_place": 21,
   "branch_hint": 3,
   "chain_top": 2,
   "fuzzy_name": 2
  }
 },
 "family_seed_labels": {
  "n_seed_pos": 5248,
  "n_seed_neg": 2559,
  "seed_source_counts": {
   "category_kid": 5114,
   "category_adult": 2470,
   "visit_seattle": 74,
   "21plus_hard": 64,
   "kid_dining_list": 60,
   "conflict_adult": 25
  },
  "n_reviews_used": 4118549,
  "review_vocabulary": 6000,
  "n_businesses_modeled": 34225
 },
 "kid_dining_holdout": {
  "n": 60,
  "dining_weight": 10.0,
  "recall_logistic_regression": 0.4,
  "recall_linear_svc": 0.45,
  "recall_lexicon_gt0": 0.4,
  "recall_kmeans_k2": 0.3333333333333333,
  "recall_gmm_k2": 0.3333333333333333,
  "recall_nmf_topics": 0.0,
  "recall_kmeans_k8_mapped": 0.11666666666666667
 },
 "seed_label_counts": {
  "exposure": {
   "indoor": 21,
   "outdoor": 228,
   "mixed": 5
  },
  "age_group": {
   "mixed_age": 158,
   "youth": 68,
   "children": 23,
   "preschoolers": 13
  },
  "seasonality": {
   "yearround": 176,
   "summer": 44,
   "winter": 3,
   "seasonal_other": 3
  }
 },
 "seed_majority_accuracy": {
  "exposure": 0.898,
  "age_group": 0.603,
  "seasonality": 0.779
 }
}
```