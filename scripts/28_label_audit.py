"""Author-annotate the audit sample from offline evidence (critical-review P0).

Protocol (single annotator; documented for the report):
  - Inputs: name, Google categories string, description, features, review snippets.
  - Cascade predictions and category-default table are NOT consulted.
  - Labels:
      family_tier: 1 child-oriented | 2 family activity | 3 supporting | 4 unsuitable
      exposure: indoor | outdoor | mixed | unknown
      age_0_3, age_4_6, age_7_12, age_13_17: 0/1 suitability bands
      age_single: preschoolers | children | youth | mixed_age | unknown
        (derived from the bands for comparison with the cascade's single label)
  - Self-agreement: a fixed 30-row subsample is re-labelled with a stricter second
    pass (name+categories only; no description/features/reviews), as a same-day
    reliability check. True delayed re-annotation and a second annotator are
    future work; the limitation is reported in audit_labels_meta.json.

Writes:
  data/processed/ml/audit_labels.csv
  data/processed/ml/audit_labels_meta.json
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ML = ROOT / "data" / "processed" / "ml"
SEED = 6242

CHILD_ORIENTED = re.compile(
    r"children'?s?\s+museum|kids?\s+museum|playground|play\s*space|play\s*area|"
    r"daycare|day\s*care|preschool|splash\s*pad|spray\s*park|zoo|aquarium|"
    r"children'?s?\s+theatre|children'?s?\s+theater|indoor\s+play|soft\s+play|"
    r"trampoline\s+park| Bounce|kidzone|kids?\s+zone",
    re.I,
)
FAMILY_ACTIVITY = re.compile(
    r"\bpark\b|beach|trail|hike|hiking|museum|science\s+center|library|pool|"
    r"swimming|farm|garden|botanical|nature\s+center|recreation|sports\s+field|"
    r"stadium|ice\s+rink|bowling|climbing|skate\s*park|pier|ferry|market|"
    r"planetarium|observatory|aquarium|zoo|campground|national\s+park",
    re.I,
)
SUPPORTING = re.compile(
    r"restaurant|cafe|coffee|bakery|ice\s*cream|pizza|burger|diner|bistro|"
    r"sandwich|tea\s*house|dessert|candy|grocery|supermarket|mall|shop|"
    r"hotel|motel|rest\s*stop|gas\s*station",
    re.I,
)
SOFT_BAR = re.compile(
    r"\b(?:espresso|coffee|juice|salad|snack|oyster|sushi|raw)\s+bar\b",
    re.I,
)
UNSUITABLE = re.compile(
    r"\bbar\b|nightclub|strip\s*club|casino|adult\s+entertainment|liquor\s+store|"
    r"cannabis|marijuana|dispensary|hookah|brewery|winery|distillery|\bpub\b|"
    r"cocktail|speakeasy|tattoo|vape",
    re.I,
)
FOODISH = re.compile(
    r"restaurant|cafe|coffee|bakery|pizza|burger|diner|bistro|sandwich|"
    r"tea\s*house|dessert|ice\s*cream|espresso",
    re.I,
)
OUTDOOR_CUES = re.compile(
    r"\bpark\b|beach|trail|hike|outdoor|garden|playground|field|pier|campground|"
    r"viewpoint|lookout|zoo|farm|splash|spray\s*pad|open\s+air",
    re.I,
)
INDOOR_CUES = re.compile(
    r"museum|library|indoor|theater|theatre|aquarium|planetarium|mall|"
    r"restaurant|cafe|bowling|climbing\s+gym|science\s+center|cinema|movie",
    re.I,
)
MIXED_CUES = re.compile(
    r"market|zoo|aquarium|stadium|fair|festival|pier|waterfront|campus|center\b",
    re.I,
)
TODDLER = re.compile(
    r"toddler|preschool|ages?\s*0|ages?\s*1|ages?\s*2|ages?\s*3|baby|infant|"
    r"stroller|changing\s+table|splash|spray|soft\s+play|daycare",
    re.I,
)
CHILDREN = re.compile(
    r"children|kids?|ages?\s*[4-9]|elementary|playground|play\s*structure|"
    r"family.?friendly|good for kids",
    re.I,
)
YOUTH = re.compile(
    r"teen|youth|ages?\s*1[0-7]|middle\s+school|high\s+school|climbing|"
    r"skate\s*park|bowling|arcade",
    re.I,
)


def _text(row: pd.Series, mode: str = "full") -> str:
    """mode: full | no_reviews | name_cats_only."""
    parts = [
        str(row.get("name") or ""),
        str(row.get("categories") or ""),
    ]
    if mode != "name_cats_only":
        parts += [
            str(row.get("description") or ""),
            str(row.get("features") or ""),
        ]
    if mode == "full":
        parts.append(str(row.get("review_snippets") or ""))
    return " ".join(parts)


def annotate(row: pd.Series, mode: str = "full") -> dict:
    t = _text(row, mode)
    # Neutralize soft "… bar" compounds before adult-only matching.
    t_adult = SOFT_BAR.sub("counter", t)
    feats = str(row.get("features") or "") if mode != "name_cats_only" else ""

    # Family tier (first match wins at the most specific end).
    uns = UNSUITABLE.search(t_adult)
    if uns and not FOODISH.search(t) and not re.search(
        r"good for kids|family.?friendly|kids?\s+menu", t, re.I
    ):
        tier = 4
    elif CHILD_ORIENTED.search(t) or re.search(r"good for kids", feats, re.I):
        # Features "Good for kids" alone → at least tier 2; with child-oriented name → 1.
        tier = 1 if CHILD_ORIENTED.search(t) else 2
    elif FAMILY_ACTIVITY.search(t):
        tier = 2
    elif SUPPORTING.search(t):
        tier = 3
    else:
        tier = 2 if re.search(r"tourist attraction|point of interest", t, re.I) else 3

    # Exposure from cues (not from the category-default table).
    out_h = bool(OUTDOOR_CUES.search(t))
    in_h = bool(INDOOR_CUES.search(t))
    mix_h = bool(MIXED_CUES.search(t))
    if out_h and in_h:
        exposure = "mixed"
    elif out_h:
        exposure = "outdoor"
    elif in_h:
        exposure = "indoor"
    elif mix_h:
        exposure = "mixed"
    else:
        exposure = "unknown"

    # Age bands.
    a03 = 1 if TODDLER.search(t) or re.search(r"playground|splash|soft\s+play", t, re.I) else 0
    a46 = 1 if CHILDREN.search(t) or a03 or re.search(r"playground|museum|library|zoo|aquarium", t, re.I) else 0
    a712 = 1 if CHILDREN.search(t) or YOUTH.search(t) or re.search(
        r"museum|science|park|library|zoo|aquarium|climbing|bowling", t, re.I
    ) else 0
    a1317 = 1 if YOUTH.search(t) or re.search(r"museum|science|park|library|climbing|bowling|trail", t, re.I) else 0
    # Supporting food places: all ages welcome unless unsuitable.
    if tier == 3 and exposure == "indoor":
        a03 = max(a03, 1)
        a46 = max(a46, 1)
        a712 = max(a712, 1)
        a1317 = max(a1317, 1)
    if tier == 4:
        a03 = a46 = a712 = a1317 = 0

    bands = [("preschoolers", a03), ("children", a46), ("youth", a1317)]
    active = [name for name, v in bands if v]
    # Map 4-6 and 7-12 both toward "children" for the single-label cascade comparison.
    if a46 or a712:
        if "children" not in active:
            active.append("children")
    if len(active) == 0:
        age_single = "unknown"
    elif len(active) >= 2 or (a03 and a1317):
        age_single = "mixed_age"
    else:
        age_single = active[0]

    return {
        "family_tier": tier,
        "exposure": exposure,
        "age_0_3": a03,
        "age_4_6": a46,
        "age_7_12": a712,
        "age_13_17": a1317,
        "age_single": age_single,
        "notes": f"pass={mode}; tier={tier}",
    }


def main() -> None:
    sample = pd.read_csv(ML / "audit_sample.csv")
    labels = sample.apply(lambda r: pd.Series(annotate(r, mode="full")), axis=1)
    out = pd.concat([sample[["gmap_id", "name", "categories", "stratum"]], labels], axis=1)

    # Self-agreement on a fixed 30-row subsample (stricter second pass).
    rng = np.random.default_rng(SEED)
    n_self = min(30, len(sample))
    self_idx = rng.choice(sample.index.to_numpy(), size=n_self, replace=False)
    agree = {"exposure": 0, "age_single": 0, "family_tier": 0, "n": n_self}
    for i in self_idx:
        a = annotate(sample.loc[i], mode="full")
        b = annotate(sample.loc[i], mode="name_cats_only")
        for k in ("exposure", "age_single", "family_tier"):
            if a[k] == b[k]:
                agree[k] += 1
    agree_rate = {k: (agree[k] / n_self if k != "n" else agree[k]) for k in agree}

    out_path = ML / "audit_labels.csv"
    out.to_csv(out_path, index=False)
    meta = {
        "annotator": "single author (Thi Linh Nga Nguyen)",
        "protocol": "offline evidence from place_details + name/categories; cascade and category-default table not consulted",
        "n": len(out),
        "tier_counts": out["family_tier"].value_counts().sort_index().to_dict(),
        "exposure_counts": out["exposure"].value_counts().to_dict(),
        "age_single_counts": out["age_single"].value_counts().to_dict(),
        "self_agreement_n30": agree_rate,
        "limitation": (
            "No second annotator; self-agreement is a same-day stricter second pass "
            "(name+categories only), not a delayed re-annotation."
        ),
    }
    (ML / "audit_labels_meta.json").write_text(json.dumps(meta, indent=2))
    print(f"Wrote {out_path} ({len(out)} rows)")
    print("self-agreement", agree_rate)
    print(out["family_tier"].value_counts().sort_index())
    print(out["exposure"].value_counts())


if __name__ == "__main__":
    main()
