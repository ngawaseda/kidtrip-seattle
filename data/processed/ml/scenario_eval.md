# Scenario recommendation evaluation

Scores come from an explicit author rubric over catalogue fields, not from parents. B4 and B5 are currently identical because the family-friendliness score is unused in ranking.

## Aggregate

| Method | P@10 | NDCG@10 | Inappropriate | Diversity | Mean score |
|---|---:|---:|---:|---:|---:|
| B1 | 0.65 | 0.838 | 0.036 | 6.0 | 2.064 |
| B2 | 0.664 | 0.857 | 0.036 | 5.0 | 2.179 |
| B3 | 0.95 | 0.984 | 0.036 | 4.21 | 2.864 |
| B4 | 0.971 | 0.975 | 0.0 | 3.57 | 2.936 |
| B5 | 0.971 | 0.975 | 0.0 | 3.57 | 2.936 |

## Correctness check (indoor share)
```
{
  "indoor_share_top10_default_rating": 0.6,
  "indoor_share_top10_unsafe_weather": 1.0,
  "note": "Correctness check of the sort only; not recommendation effectiveness."
}
```

## Per scenario

### rainy_young: Rainy Saturday, children aged 3 and 6
B5 P@10=1.0 NDCG=1.0 | B1 P@10=1.0 | B2 P@10=0.9

### sunny_school_age: Sunny afternoon, children aged 8 and 10
B5 P@10=0.6 NDCG=0.693 | B1 P@10=0.4 | B2 P@10=0.3

### hot_preschool: Hot summer day, preschooler
B5 P@10=1.0 NDCG=1.0 | B1 P@10=1.0 | B2 P@10=0.9

### cold_toddler: Cold winter morning, toddler
B5 P@10=1.0 NDCG=1.0 | B1 P@10=0.8 | B2 P@10=0.9

### no_car: Family without a car (near downtown)
B5 P@10=1.0 NDCG=1.0 | B1 P@10=0.7 | B2 P@10=1.0

### short_outing: Two-hour outing near downtown
B5 P@10=1.0 NDCG=1.0 | B1 P@10=0.5 | B2 P@10=1.0

### budget: Family on a limited budget (prefer parks/libraries)
B5 P@10=1.0 NDCG=1.0 | B1 P@10=0.5 | B2 P@10=0.2

### rain_teens: Rainy day with teens
B5 P@10=1.0 NDCG=1.0 | B1 P@10=0.8 | B2 P@10=0.9

### snow_play: Cold clear day wanting outdoor winter play
B5 P@10=1.0 NDCG=0.955 | B1 P@10=0.4 | B2 P@10=0.2

### museum_day: Educational indoor outing, mixed ages
B5 P@10=1.0 NDCG=1.0 | B1 P@10=0.7 | B2 P@10=0.9

### park_picnic: Mild sunny day for a park picnic
B5 P@10=1.0 NDCG=1.0 | B1 P@10=0.4 | B2 P@10=0.2

### wet_food_break: Light rain, need a family meal stop
B5 P@10=1.0 NDCG=1.0 | B1 P@10=0.6 | B2 P@10=0.8

### active_kids: Active afternoon for energetic kids
B5 P@10=1.0 NDCG=1.0 | B1 P@10=0.5 | B2 P@10=0.2

### accessible: Wheelchair-accessible indoor option on a rainy day
B5 P@10=1.0 NDCG=1.0 | B1 P@10=0.8 | B2 P@10=0.9
