"""Build Google Local category → default label table.

Outputs:
  data/processed/ml/category_label_defaults.csv
  data/processed/ml/category_label_defaults.json
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "ml"

# Each rule: (match substrings in lowercase category, defaults dict)
# First matching rule wins when applying; table lists all rules for documentation.
RULES: list[dict] = [
    {
        "category_pattern": "library",
        "exposure": "indoor",
        "age_group": "mixed_age",
        "seasonality": "yearround",
        "themes": "educational",
    },
    {
        "category_pattern": "museum|planetarium|science center",
        "exposure": "indoor",
        "age_group": "mixed_age",
        "seasonality": "yearround",
        "themes": "educational;cultural",
    },
    {
        "category_pattern": "art museum|history museum|theater|theatre|performing arts",
        "exposure": "indoor",
        "age_group": "mixed_age",
        "seasonality": "yearround",
        "themes": "cultural",
    },
    {
        "category_pattern": "zoo",
        "exposure": "mixed",
        "age_group": "mixed_age",
        "seasonality": "yearround",
        "themes": "animals;nature",
    },
    {
        "category_pattern": "aquarium",
        "exposure": "mixed",
        "age_group": "mixed_age",
        "seasonality": "yearround",
        "themes": "animals;educational",
    },
    {
        "category_pattern": "indoor playground|play cafe|children's amusement",
        "exposure": "indoor",
        "age_group": "preschoolers",
        "seasonality": "yearround",
        "themes": "outdoor play",
    },
    {
        "category_pattern": "playground",
        "exposure": "outdoor",
        "age_group": "",  # Age Design preferred
        "seasonality": "yearround",
        "themes": "outdoor play",
    },
    {
        "category_pattern": "park|botanical garden|garden|nature preserve|trail",
        "exposure": "outdoor",
        "age_group": "mixed_age",
        "seasonality": "yearround",
        "themes": "nature",
    },
    {
        "category_pattern": "beach",
        "exposure": "outdoor",
        "age_group": "mixed_age",
        "seasonality": "summer",
        "themes": "nature;sports",
    },
    {
        "category_pattern": "swimming pool",
        "exposure": "",  # indoor vs outdoor unclear from category alone
        "age_group": "mixed_age",
        "seasonality": "seasonal_other",
        "themes": "sports",
    },
    {
        "category_pattern": "bowling|arcade|movie theater|cinema|climbing gym|climbing",
        "exposure": "indoor",
        "age_group": "youth",
        "seasonality": "yearround",
        "themes": "sports",
    },
    {
        "category_pattern": "ice skating|ice rink",
        "exposure": "indoor",
        "age_group": "youth",
        "seasonality": "yearround",
        "themes": "sports",
    },
    {
        "category_pattern": "ski|snow park|sno-park",
        "exposure": "outdoor",
        "age_group": "youth",
        "seasonality": "winter",
        "themes": "sports",
    },
    {
        "category_pattern": "community center|ymca|recreation center",
        "exposure": "indoor",
        "age_group": "mixed_age",
        "seasonality": "yearround",
        "themes": "sports",
    },
    {
        "category_pattern": "tourist attraction|amusement park",
        "exposure": "mixed",
        "age_group": "mixed_age",
        "seasonality": "seasonal_other",
        "themes": "",
    },
    {
        "category_pattern": "ferry|train|monorail|airport",
        "exposure": "mixed",
        "age_group": "mixed_age",
        "seasonality": "yearround",
        "themes": "transportation",
    },
    {
        "category_pattern": "restaurant|cafe|coffee|bakery|pizza|market",
        "exposure": "indoor",
        "age_group": "mixed_age",
        "seasonality": "yearround",
        "themes": "food",
    },
]


def match_category(cat: str) -> dict | None:
    c = (cat or "").lower()
    for rule in RULES:
        pats = [p.strip() for p in rule["category_pattern"].split("|")]
        if any(p in c for p in pats):
            return rule
    return None


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fields = ["category_pattern", "exposure", "age_group", "seasonality", "themes", "notes"]
    rows = []
    for r in RULES:
        rows.append({
            **{k: r.get(k, "") for k in fields if k != "notes"},
            "notes": "first matching pattern wins when applying to a category string",
        })
    path = OUT / "category_label_defaults.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    (OUT / "category_label_defaults.json").write_text(
        json.dumps({"rules": RULES, "priority": "first_match"}, indent=2),
        encoding="utf-8",
    )
    print(f"wrote {len(rows)} rules → {path}")


if __name__ == "__main__":
    main()
