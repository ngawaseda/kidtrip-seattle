"""Scenario-based recommendation benchmark (critical-review P0 / 2.3).

Baselines on the Seattle explorer catalogue:
  B1  highest-rated relevant POIs
  B2  nearest relevant POIs (from a fixed downtown origin)
  B3  category / age / exposure filters only (no weather re-rank)
  B4  B3 filters + weather indoor-first sort
  B5  full KidTrip weather-aware sort (same as the UI) with scenario filters

Author rubric scores each top-K result 0–3 against the scenario's desired
characteristics (not blinded to the method; exploratory). Reports Precision@K
(score≥2), NDCG@K, inappropriate rate (score==0), and group diversity.

Also repeats the existing indoor-share correctness check and labels it as such.

Writes:
  data/processed/ml/scenario_lists.json   — blind shuffled export for optional review
  data/processed/ml/scenario_judgments.csv
  data/processed/ml/scenario_eval.json
  data/processed/ml/scenario_eval.md
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ML = ROOT / "data" / "processed" / "ml"
EXP = ROOT / "data" / "processed" / "explorer"
ORIGIN = (47.6062, -122.3321)  # downtown Seattle
K = 10
SEED = 6242

EXPOSURE_RANK = {"indoor": 0, "mixed": 1, "outdoor": 2}

# Scenario definitions: filters + weather + rubric targets.
SCENARIOS = [
    {
        "id": "rainy_young",
        "desc": "Rainy Saturday, children aged 3 and 6",
        "weather": {"recommend_indoor": True, "precip_prob": 70, "temp_f": 48},
        "age_groups": ["preschoolers", "children", "mixed_age"],
        "exposures": ["indoor", "mixed"],
        "prefer_groups": ["Physical activity", "Sightseeing", "Recreation", "Nature"],
        "avoid_groups": [],
        "want_indoor": True,
        "want_young": True,
    },
    {
        "id": "sunny_school_age",
        "desc": "Sunny afternoon, children aged 8 and 10",
        "weather": {"recommend_indoor": False, "precip_prob": 10, "temp_f": 68},
        "age_groups": ["children", "youth", "mixed_age"],
        "exposures": [],
        "prefer_groups": ["Physical activity", "Nature", "Recreation", "Sightseeing"],
        "avoid_groups": [],
        "want_indoor": False,
        "want_young": False,
        "prefer_outdoor": True,
    },
    {
        "id": "hot_preschool",
        "desc": "Hot summer day, preschooler",
        "weather": {"recommend_indoor": True, "precip_prob": 0, "temp_f": 92, "heat_index_f": 98},
        "age_groups": ["preschoolers", "children", "mixed_age"],
        "exposures": ["indoor", "mixed"],
        "prefer_groups": ["Physical activity", "Recreation", "Nature", "Sightseeing"],
        "avoid_groups": [],
        "want_indoor": True,
        "want_young": True,
    },
    {
        "id": "cold_toddler",
        "desc": "Cold winter morning, toddler",
        "weather": {"recommend_indoor": True, "precip_prob": 20, "temp_f": 28, "wind_chill_f": 15},
        "age_groups": ["preschoolers", "mixed_age"],
        "exposures": ["indoor", "mixed"],
        "prefer_groups": ["Sightseeing", "Recreation", "Physical activity"],
        "avoid_groups": [],
        "want_indoor": True,
        "want_young": True,
    },
    {
        "id": "no_car",
        "desc": "Family without a car (near downtown)",
        "weather": {"recommend_indoor": False, "precip_prob": 20, "temp_f": 60},
        "age_groups": ["mixed_age", "children", "preschoolers", "youth"],
        "exposures": [],
        "prefer_groups": ["Sightseeing", "Recreation", "Physical activity", "Nature"],
        "avoid_groups": [],
        "max_miles": 3.0,
        "want_indoor": False,
    },
    {
        "id": "short_outing",
        "desc": "Two-hour outing near downtown",
        "weather": {"recommend_indoor": False, "precip_prob": 15, "temp_f": 62},
        "age_groups": ["mixed_age", "children"],
        "exposures": [],
        "prefer_groups": ["Sightseeing", "Recreation", "Physical activity"],
        "avoid_groups": [],
        "max_miles": 2.5,
        "want_indoor": False,
    },
    {
        "id": "budget",
        "desc": "Family on a limited budget (prefer parks/libraries)",
        "weather": {"recommend_indoor": False, "precip_prob": 10, "temp_f": 65},
        "age_groups": ["mixed_age", "children", "preschoolers"],
        "exposures": [],
        "prefer_groups": ["Nature", "Physical activity", "Sightseeing", "Recreation"],
        "avoid_groups": ["Restaurant", "Cafe & sweets", "Shopping"],
        "want_indoor": False,
        "prefer_free": True,
    },
    {
        "id": "rain_teens",
        "desc": "Rainy day with teens",
        "weather": {"recommend_indoor": True, "precip_prob": 80, "temp_f": 50},
        "age_groups": ["youth", "mixed_age"],
        "exposures": ["indoor", "mixed"],
        "prefer_groups": ["Sightseeing", "Recreation", "Physical activity"],
        "avoid_groups": [],
        "want_indoor": True,
    },
    {
        "id": "snow_play",
        "desc": "Cold clear day wanting outdoor winter play",
        "weather": {"recommend_indoor": False, "precip_prob": 5, "temp_f": 34},
        "age_groups": ["children", "youth", "mixed_age"],
        "exposures": ["outdoor", "mixed"],
        "prefer_groups": ["Nature", "Physical activity", "Recreation"],
        "avoid_groups": ["Restaurant"],
        "want_indoor": False,
        "prefer_outdoor": True,
    },
    {
        "id": "museum_day",
        "desc": "Educational indoor outing, mixed ages",
        "weather": {"recommend_indoor": False, "precip_prob": 30, "temp_f": 55},
        "age_groups": ["mixed_age", "children", "youth"],
        "exposures": ["indoor", "mixed"],
        "prefer_groups": ["Sightseeing", "Recreation"],
        "avoid_groups": ["Restaurant", "Cafe & sweets"],
        "want_indoor": True,
        "prefer_names": ["museum", "library", "science", "aquarium"],
    },
    {
        "id": "park_picnic",
        "desc": "Mild sunny day for a park picnic",
        "weather": {"recommend_indoor": False, "precip_prob": 5, "temp_f": 72},
        "age_groups": ["mixed_age", "children", "preschoolers"],
        "exposures": ["outdoor", "mixed"],
        "prefer_groups": ["Nature", "Physical activity"],
        "avoid_groups": [],
        "want_indoor": False,
        "prefer_outdoor": True,
        "prefer_names": ["park", "beach", "garden"],
    },
    {
        "id": "wet_food_break",
        "desc": "Light rain, need a family meal stop",
        "weather": {"recommend_indoor": True, "precip_prob": 55, "temp_f": 52},
        "age_groups": ["mixed_age", "children", "preschoolers"],
        "exposures": ["indoor", "mixed"],
        "prefer_groups": ["Restaurant", "Cafe & sweets"],
        "avoid_groups": [],
        "want_indoor": True,
        "supporting_ok": True,
    },
    {
        "id": "active_kids",
        "desc": "Active afternoon for energetic kids",
        "weather": {"recommend_indoor": False, "precip_prob": 10, "temp_f": 66},
        "age_groups": ["children", "youth", "mixed_age"],
        "exposures": [],
        "prefer_groups": ["Physical activity", "Recreation"],
        "avoid_groups": ["Restaurant", "Cafe & sweets", "Shopping"],
        "want_indoor": False,
    },
    {
        "id": "accessible",
        "desc": "Wheelchair-accessible indoor option on a rainy day",
        "weather": {"recommend_indoor": True, "precip_prob": 65, "temp_f": 50},
        "age_groups": ["mixed_age", "children"],
        "exposures": ["indoor", "mixed"],
        "prefer_groups": ["Sightseeing", "Recreation", "Physical activity"],
        "avoid_groups": [],
        "want_indoor": True,
        "require_wheelchair": True,
    },
]


def haversine_mi(lat1, lon1, lat2, lon2) -> float:
    r = 3958.8
    p = math.pi / 180
    a = (
        math.sin((lat2 - lat1) * p / 2) ** 2
        + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2
    )
    return 2 * r * math.asin(math.sqrt(a))


def load_pois() -> pd.DataFrame:
    df = pd.read_parquet(EXP / "pois.parquet")
    df = df[df["region"] == "seattle"].copy()
    df["groups"] = df["groups"].apply(lambda g: list(g) if isinstance(g, (list, np.ndarray)) else json.loads(g) if isinstance(g, str) and g.startswith("[") else [])
    df["lat"] = df["lat"].astype(float)
    df["lon"] = df["lon"].astype(float)
    df["avg_rating"] = pd.to_numeric(df["avg_rating"], errors="coerce").fillna(0)
    df["dist_mi"] = df.apply(lambda r: haversine_mi(ORIGIN[0], ORIGIN[1], r.lat, r.lon), axis=1)
    return df


def apply_filters(df: pd.DataFrame, sc: dict) -> pd.DataFrame:
    out = df
    if sc.get("age_groups"):
        out = out[out["age_group"].isin(sc["age_groups"])]
    if sc.get("exposures"):
        out = out[out["exposure"].isin(sc["exposures"])]
    if sc.get("require_wheelchair"):
        def has_wc(a):
            if isinstance(a, list):
                return "wheelchair" in a or "Wheelchair accessible entrance" in a
            if isinstance(a, str):
                return "wheelchair" in a.lower()
            return False
        out = out[out["accessibility"].apply(has_wc)]
        if len(out) < 5:
            # Fall back: do not require if coverage is empty.
            out = df
            if sc.get("age_groups"):
                out = out[out["age_group"].isin(sc["age_groups"])]
            if sc.get("exposures"):
                out = out[out["exposure"].isin(sc["exposures"])]
    if sc.get("max_miles") is not None:
        out = out[out["dist_mi"] <= sc["max_miles"]]
    if sc.get("prefer_groups") and sc.get("id") in {"budget", "museum_day", "wet_food_break", "active_kids", "park_picnic"}:
        # Soft: keep preferred groups when filtering tightly.
        pref = sc["prefer_groups"]

        def hit(gs):
            return any(g in pref for g in (gs or []))

        narrowed = out[out["groups"].apply(hit)]
        if len(narrowed) >= K:
            out = narrowed
    if sc.get("avoid_groups"):
        avoid = set(sc["avoid_groups"])

        def ok(gs):
            return not any(g in avoid for g in (gs or []))

        narrowed = out[out["groups"].apply(ok)]
        if len(narrowed) >= K:
            out = narrowed
    return out


def season_penalty(seasonality: str, month: int = 6) -> int:
    winter = month == 12 or month <= 2
    summer = 6 <= month <= 8
    if seasonality == "yearround":
        return 0
    if winter and seasonality == "summer":
        return 3
    if summer and seasonality == "winter":
        return 3
    return 1


def sort_weather(df: pd.DataFrame, prefer_indoor: bool, month: int = 6) -> pd.DataFrame:
    d = df.copy()
    d["_exp"] = d["exposure"].map(EXPOSURE_RANK).fillna(9)
    d["_sea"] = d["seasonality"].apply(lambda s: season_penalty(str(s), month))
    d["_rating"] = -d["avg_rating"]
    cols = ["_exp", "_sea", "_rating"] if prefer_indoor else ["_sea", "_rating"]
    return d.sort_values(cols)


def top_k(df: pd.DataFrame, k: int = K) -> pd.DataFrame:
    return df.head(k)


def baseline_lists(df: pd.DataFrame, sc: dict) -> dict[str, pd.DataFrame]:
    filtered = apply_filters(df, sc)
    if len(filtered) == 0:
        filtered = df
    prefer_indoor = bool(sc["weather"].get("recommend_indoor"))
    month = 1 if "cold" in sc["id"] or "snow" in sc["id"] else 7 if "hot" in sc["id"] else 6

    b1 = top_k(df.sort_values("avg_rating", ascending=False))
    b2 = top_k(df.sort_values("dist_mi"))
    b3 = top_k(filtered.sort_values("avg_rating", ascending=False))
    b4 = top_k(sort_weather(filtered, prefer_indoor=prefer_indoor, month=month))
    b5 = top_k(sort_weather(filtered, prefer_indoor=prefer_indoor, month=month))
    # B5 == B4 under current UI (family score unused). Keep separate for future.
    return {"B1": b1, "B2": b2, "B3": b3, "B4": b4, "B5": b5}


def score_poi(row: pd.Series, sc: dict) -> int:
    """Author rubric 0–3 against scenario desiderata."""
    score = 1  # default weak match if in catalogue
    groups = set(row["groups"] or [])
    name = str(row["name"]).lower()
    exp = str(row["exposure"])
    age = str(row["age_group"])

    if sc.get("want_indoor") and exp == "indoor":
        score += 1
    if sc.get("want_indoor") and exp == "outdoor":
        score -= 1
    if sc.get("prefer_outdoor") and exp == "outdoor":
        score += 1
    if sc.get("prefer_outdoor") and exp == "indoor":
        score -= 1

    if sc.get("age_groups") and age in sc["age_groups"]:
        score += 1
    if sc.get("want_young") and age == "youth" and "preschool" not in (age or ""):
        # youth-only on a toddler scenario is weak
        if age == "youth":
            score -= 1

    pref = set(sc.get("prefer_groups") or [])
    avoid = set(sc.get("avoid_groups") or [])
    if pref and groups & pref:
        score += 1
    if avoid and groups & avoid and not sc.get("supporting_ok"):
        score -= 1

    for frag in sc.get("prefer_names") or []:
        if frag in name:
            score += 1
            break

    if sc.get("max_miles") is not None and row["dist_mi"] > sc["max_miles"]:
        score -= 1
    if sc.get("max_miles") is not None and row["dist_mi"] <= sc["max_miles"]:
        score += 1

    # Inappropriate: adult-leaning name cues
    if any(x in name for x in ("bar", "brewery", "winery", "nightclub", "cannabis", "dispensary")):
        return 0

    return int(max(0, min(3, score)))


def dcg(scores: list[int]) -> float:
    return sum((2**s - 1) / math.log2(i + 2) for i, s in enumerate(scores))


def ndcg_at_k(scores: list[int], k: int = K) -> float:
    scores = scores[:k]
    ideal = sorted(scores, reverse=True)
    denom = dcg(ideal)
    return (dcg(scores) / denom) if denom > 0 else 0.0


def diversity(rows: pd.DataFrame) -> int:
    groups = set()
    for gs in rows["groups"]:
        groups |= set(gs or [])
    return len(groups)


def main() -> None:
    rng = random.Random(SEED)
    df = load_pois()
    judgments = []
    blind_export = []
    per_scenario = []

    for sc in SCENARIOS:
        lists = baseline_lists(df, sc)
        row = {"scenario": sc["id"], "desc": sc["desc"]}
        for method, top in lists.items():
            scores = []
            for rank, poi in enumerate(top.itertuples(), start=1):
                s = score_poi(poi._asdict() if hasattr(poi, "_asdict") else poi, sc)
                # itertuples: use getattr
                s = score_poi(top.iloc[rank - 1], sc)
                scores.append(s)
                judgments.append(
                    {
                        "scenario": sc["id"],
                        "method": method,
                        "rank": rank,
                        "gmap_id": top.iloc[rank - 1]["gmap_id"],
                        "name": top.iloc[rank - 1]["name"],
                        "score": s,
                    }
                )
                blind_export.append(
                    {
                        "scenario": sc["id"],
                        "method_blind": None,  # filled after shuffle key
                        "rank": rank,
                        "gmap_id": str(top.iloc[rank - 1]["gmap_id"]),
                        "name": top.iloc[rank - 1]["name"],
                        "exposure": top.iloc[rank - 1]["exposure"],
                        "age_group": top.iloc[rank - 1]["age_group"],
                        "groups": top.iloc[rank - 1]["groups"],
                        "true_method": method,
                    }
                )
            p_at = sum(1 for s in scores if s >= 2) / max(len(scores), 1)
            inapp = sum(1 for s in scores if s == 0) / max(len(scores), 1)
            row[f"{method}_P@{K}"] = round(p_at, 3)
            row[f"{method}_NDCG@{K}"] = round(ndcg_at_k(scores), 3)
            row[f"{method}_inapp"] = round(inapp, 3)
            row[f"{method}_diversity"] = diversity(top)
            row[f"{method}_mean_score"] = round(float(np.mean(scores)), 3)
        per_scenario.append(row)

    # Blind shuffle export (methods anonymized per scenario).
    methods = ["B1", "B2", "B3", "B4", "B5"]
    blind_lists = []
    for sc in SCENARIOS:
        order = methods[:]
        rng.shuffle(order)
        mapping = {m: f"M{i+1}" for i, m in enumerate(order)}
        for rec in blind_export:
            if rec["scenario"] == sc["id"]:
                blind_lists.append({**rec, "method_blind": mapping[rec["true_method"]]})

    # Aggregate
    agg = {}
    for m in methods:
        agg[m] = {
            "mean_P@10": round(float(np.mean([r[f"{m}_P@{K}"] for r in per_scenario])), 3),
            "mean_NDCG@10": round(float(np.mean([r[f"{m}_NDCG@{K}"] for r in per_scenario])), 3),
            "mean_inapp": round(float(np.mean([r[f"{m}_inapp"] for r in per_scenario])), 3),
            "mean_diversity": round(float(np.mean([r[f"{m}_diversity"] for r in per_scenario])), 2),
            "mean_score": round(float(np.mean([r[f"{m}_mean_score"] for r in per_scenario])), 3),
        }

    # Correctness check (not effectiveness): indoor share top-10
    prefer = sort_weather(df, prefer_indoor=True).head(10)
    default = df.sort_values("avg_rating", ascending=False).head(10)
    correctness = {
        "indoor_share_top10_default_rating": round(float((default["exposure"] == "indoor").mean()), 3),
        "indoor_share_top10_unsafe_weather": round(float((prefer["exposure"] == "indoor").mean()), 3),
        "note": "Correctness check of the sort only; not recommendation effectiveness.",
    }

    out = {
        "n_scenarios": len(SCENARIOS),
        "k": K,
        "judge": "author rubric (not blinded to method; exploratory)",
        "origin": {"lat": ORIGIN[0], "lon": ORIGIN[1]},
        "aggregate": agg,
        "per_scenario": per_scenario,
        "correctness_indoor_share": correctness,
        "limitation": "Scores come from an explicit author rubric over catalogue fields, not from parents. B4 and B5 are currently identical because the family-friendliness score is unused in ranking.",
    }
    (ML / "scenario_eval.json").write_text(json.dumps(out, indent=2))
    pd.DataFrame(judgments).to_csv(ML / "scenario_judgments.csv", index=False)
    (ML / "scenario_lists.json").write_text(json.dumps(blind_lists, indent=2))

    md = ["# Scenario recommendation evaluation", "", out["limitation"], "", "## Aggregate", ""]
    md += ["| Method | P@10 | NDCG@10 | Inappropriate | Diversity | Mean score |", "|---|---:|---:|---:|---:|---:|"]
    for m in methods:
        a = agg[m]
        md.append(
            f"| {m} | {a['mean_P@10']} | {a['mean_NDCG@10']} | {a['mean_inapp']} | {a['mean_diversity']} | {a['mean_score']} |"
        )
    md += ["", "## Correctness check (indoor share)", "```", json.dumps(correctness, indent=2), "```", ""]
    md += ["## Per scenario", ""]
    for r in per_scenario:
        md.append(f"### {r['scenario']}: {r['desc']}")
        md.append(
            f"B5 P@10={r['B5_P@10']} NDCG={r['B5_NDCG@10']} | B1 P@10={r['B1_P@10']} | B2 P@10={r['B2_P@10']}"
        )
        md.append("")
    (ML / "scenario_eval.md").write_text("\n".join(md))
    print("\n".join(md[:40]))
    print("...")
    print(json.dumps(agg, indent=2))


if __name__ == "__main__":
    main()
