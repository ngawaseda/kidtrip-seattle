"""Clean 21+ city/state lists into hard seed negatives for family-friendly ML.

Applies the filters from project files/data-inventory-and-sufficiency.md §2:
  1. Require house-number address AND name similarity >= 90 (city matched file), OR
  2. Keep reliable NAICS-only rows (drinking places, brewery/winery/distillery, tobacco), OR
  3. Keep HQ name matches with cannabis/tobacco state categories
  4. Do NOT hard-label full-service restaurants as adults-only (serves_alcohol flag only)
  5. From state-only file: keep adult-sounding names (bar/tavern/pub/…); drop hotels/golf/etc.

Then match survivors to Google Local WA businesses (Seattle_WA + Outside_Seattle_WA)
by normalized name + address tokens so rows get a gmap_id for the classifier.

Outputs (data/processed/ml/):
  seed_negatives_21plus.csv
  seed_negatives_21plus_summary.json

Usage:
  python scripts/09_clean_21plus_negatives.py
"""
from __future__ import annotations

import argparse
import gzip
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "processed" / "ml"

CITY_PATH = ROOT / "data" / "raw" / "21plus_city_matched - 21plus_city_matched.csv.csv"
STATE_PATH = ROOT / "data" / "raw" / "21plus_state_only - 21plus_state_only.csv.csv"

HARD_NAICS_SUBSTR = (
    "DRINKING PLACES",
    "BREWERIES",
    "WINERIES",
    "DISTILLERIES",
    "TOBACCO",
    "ELECTRONIC CIGARETTE",
    "BEER, WINE, AND LIQUOR RETAILERS",
    "WINE AND DISTILLED ALCOHOLIC",
    "BEER AND ALE MERCHANT",
)

# NAICS that look adult due to substring "BAR" but are not (barber, snack bars)
SOFT_EXCLUDE_NAICS = (
    "BARBER",
    "SNACK AND NONALCOHOLIC",
    "COSMETOLOGY",
)

RESTAURANT_NAICS = ("RESTAURANT", "FOOD SERVICE", "EATING PLACE", "CAFETERIA")

STATE_ADULT_NAME_RE = re.compile(
    r"\b(BAR|TAVERN|PUB|NIGHTCLUB|NIGHT CLUB|LOUNGE|BREW(?:ERY|PUB)?|DISTILL|"
    r"WINERY|WINE BAR|COCKTAIL|CANNABIS|DISPENSARY|VAPE|TOBACCO|HOOKAH|"
    r"STRIP\s*CLUB|GENTLEMEN'?S\s*CLUB|LIQUOR)\b",
    re.I,
)
STATE_SOFT_NAME_RE = re.compile(
    r"RESTAURANT|CAFE|PIZZA|GRILL|KITCHEN|DINER|BISTRO|HOTEL|INN|GOLF|FERRY|SUSHI",
    re.I,
)


def norm_text(s) -> str:
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return ""
    s = str(s).lower().replace("&amp;", "&")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def tokens(s: str) -> set[str]:
    stop = {"the", "and", "of", "a", "an", "llc", "inc", "co", "corp", "wa", "seattle"}
    return set(norm_text(s).split()) - stop


def token_set_ratio(a, b) -> float:
    A, B = tokens(a), tokens(b)
    if not A or not B:
        return 0.0
    return 100.0 * len(A & B) / len(A | B)


def has_house_number(addr_key: str) -> bool:
    return bool(re.match(r"^\d", str(addr_key or "").strip()))


def is_hard_naics(desc) -> bool:
    if desc is None or (isinstance(desc, float) and np.isnan(desc)):
        return False
    d = str(desc).upper()
    if any(x in d for x in SOFT_EXCLUDE_NAICS):
        return False
    return any(x in d for x in HARD_NAICS_SUBSTR)


def is_restaurant_naics(desc) -> bool:
    if desc is None or (isinstance(desc, float) and np.isnan(desc)):
        return False
    d = str(desc).upper()
    return any(x in d for x in RESTAURANT_NAICS)


def clean_city(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["name_sim_trade"] = [
        token_set_ratio(t, s) for t, s in zip(df["BUSLIC_TRADE_NAME"], df["state_name"])
    ]
    df["name_sim_legal"] = [
        token_set_ratio(t, s) for t, s in zip(df["BUSLIC_LEGAL_NAME"], df["state_name"])
    ]
    df["name_sim_best"] = df[["name_sim_trade", "name_sim_legal"]].max(axis=1)
    df["has_house_num"] = df["addr_key"].map(has_house_number)
    df["hard_naics"] = df["BUSLIC_NAICS_DESC"].map(is_hard_naics)
    df["is_restaurant"] = df["BUSLIC_NAICS_DESC"].map(is_restaurant_naics)
    cats = df["state_categories"].fillna("")
    df["is_cannabis_tobacco"] = cats.str.contains("Cannabis|Tobacco", regex=True)
    df["is_alcohol"] = cats.str.contains("Alcohol", regex=False)

    hq = df["has_house_num"] & (df["name_sim_best"] >= 90)
    tier_c = df["tier"].fillna("").str.startswith("C") | df["city_naics_hit"].fillna(False)

    # Hard negatives
    hard = (
        (tier_c & df["hard_naics"])
        | (hq & df["hard_naics"])
        | (hq & df["is_cannabis_tobacco"] & ~df["is_restaurant"])
    )
    # Alcohol restaurants: keep as soft flag only (not seed negative)
    soft_alcohol_restaurant = hq & df["is_restaurant"] & df["is_alcohol"] & ~df["hard_naics"]

    out = df.loc[hard | soft_alcohol_restaurant].copy()
    out["seed_role"] = np.where(hard.loc[out.index], "hard_negative", "serves_alcohol")
    out["source_file"] = "21plus_city_matched"
    out["display_name"] = out["BUSLIC_TRADE_NAME"].fillna(out["BUSLIC_LEGAL_NAME"])
    out["display_address"] = out["BUSLIC_LOCATION_ADRS_TEXT"]
    return out


def clean_state_only(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    adult_name = df["state_name"].fillna("").map(lambda s: bool(STATE_ADULT_NAME_RE.search(s)))
    soft_name = df["state_name"].fillna("").map(lambda s: bool(STATE_SOFT_NAME_RE.search(s)))
    cats = df["state_categories"].fillna("")
    cannabis_tobacco = cats.str.contains("Cannabis|Tobacco", regex=True)
    # Keep adult-named venues; for cannabis/tobacco keep even without adult keyword
    keep = (adult_name & ~soft_name) | (cannabis_tobacco & adult_name) | (
        cannabis_tobacco & df["addr_key"].map(has_house_number) & ~soft_name
    )
    # Also keep adult_name even if soft keyword present when clearly a bar ("SUSHI BAR")
    keep = keep | (adult_name & df["state_name"].fillna("").str.contains(r"\bBAR\b|\bPUB\b|\bTAVERN\b|\bLOUNGE\b", case=False, regex=True))

    out = df.loc[keep].copy()
    out["seed_role"] = "hard_negative"
    out["source_file"] = "21plus_state_only"
    out["display_name"] = out["state_name"]
    out["display_address"] = out["addr_key"]
    out["name_sim_best"] = np.nan
    out["has_house_num"] = out["addr_key"].map(has_house_number)
    out["hard_naics"] = False
    out["is_restaurant"] = out["state_name"].fillna("").map(lambda s: bool(re.search(r"RESTAURANT|CAFE|PIZZA|GRILL", s, re.I)))
    out["BUSLIC_NAICS_DESC"] = None
    out["BUSLIC_TRADE_NAME"] = out["state_name"]
    out["BUSLIC_LEGAL_NAME"] = out["state_name"]
    out["BUSLIC_LOCATION_ADRS_TEXT"] = out["addr_key"]
    out["tier"] = "state_only_filtered"
    out["city_naics_hit"] = False
    return out


def load_google_local() -> pd.DataFrame:
    rows = []
    for path in (
        ROOT / "data" / "processed" / "Seattle_WA.json.gz",
        ROOT / "data" / "processed" / "Outside_Seattle_WA.json.gz",
    ):
        if not path.exists():
            continue
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                rows.append({
                    "gmap_id": r.get("gmap_id"),
                    "gl_name": r.get("name"),
                    "gl_address": r.get("address"),
                    "gl_category": " | ".join(r.get("category") or []),
                    "in_seattle": "Seattle, WA" in (r.get("address") or ""),
                })
    return pd.DataFrame(rows).drop_duplicates("gmap_id")


def match_to_google(seeds: pd.DataFrame, gl: pd.DataFrame) -> pd.DataFrame:
    """Greedy name+address match; prefer Seattle rows for city licenses."""
    gl = gl.copy()
    gl["gl_name_n"] = gl["gl_name"].map(norm_text)
    gl["gl_addr_n"] = gl["gl_address"].map(norm_text)
    gl["gl_name_tok"] = gl["gl_name"].map(tokens)
    # index by first token for candidate generation
    by_token: dict[str, list[int]] = {}
    for i, toks in enumerate(gl["gl_name_tok"]):
        for t in list(toks)[:3]:
            by_token.setdefault(t, []).append(i)

    matched_rows = []
    for row in seeds.itertuples(index=False):
        name = getattr(row, "display_name", None) or getattr(row, "state_name", None)
        addr = getattr(row, "display_address", None) or getattr(row, "addr_key", None)
        name_n = norm_text(name)
        addr_n = norm_text(addr)
        name_tok = tokens(name)
        if not name_tok:
            continue
        cand_idx = set()
        for t in list(name_tok)[:3]:
            cand_idx.update(by_token.get(t, []))
        if not cand_idx:
            continue
        best = None
        best_score = -1.0
        for i in cand_idx:
            g = gl.iloc[i]
            # Prefer Seattle for city-matched sources
            if getattr(row, "source_file", "") == "21plus_city_matched" and not g["in_seattle"]:
                # still allow, but penalize
                seattle_bonus = 0.0
            else:
                seattle_bonus = 5.0 if g["in_seattle"] else 0.0
            nsim = token_set_ratio(name, g["gl_name"])
            if nsim < 70:
                continue
            # address overlap: house number or shared street tokens
            asim = token_set_ratio(addr, g["gl_address"])
            gl_addr = "" if pd.isna(g["gl_address"]) else str(g["gl_address"])
            house = re.match(r"^(\d+)", str(addr or "").strip())
            house_ok = True
            if house:
                house_ok = house.group(1) in gl_addr
            if nsim < 90 and not (house_ok and asim >= 30):
                continue
            if nsim >= 90 and not house_ok and asim < 20:
                continue
            score = nsim + 0.25 * asim + seattle_bonus
            if score > best_score:
                best_score = score
                best = g
        if best is None:
            continue
        matched_rows.append({
            "gmap_id": best["gmap_id"],
            "gl_name": best["gl_name"],
            "gl_address": best["gl_address"],
            "gl_category": best["gl_category"],
            "in_seattle": bool(best["in_seattle"]),
            "match_score": round(best_score, 2),
            "seed_role": row.seed_role,
            "source_file": row.source_file,
            "seed_name": name,
            "seed_address": addr,
            "state_name": getattr(row, "state_name", None),
            "state_categories": getattr(row, "state_categories", None),
            "state_sources": getattr(row, "state_sources", None),
            "naics_desc": getattr(row, "BUSLIC_NAICS_DESC", None),
            "name_sim_best": getattr(row, "name_sim_best", np.nan),
            "tier": getattr(row, "tier", None),
        })

    if not matched_rows:
        return pd.DataFrame()
    m = pd.DataFrame(matched_rows)
    # one row per gmap_id: prefer hard_negative over serves_alcohol, then higher score
    m["_hard"] = (m["seed_role"] == "hard_negative").astype(int)
    m = m.sort_values(["gmap_id", "_hard", "match_score"], ascending=[True, False, False])
    m = m.drop_duplicates("gmap_id", keep="first").drop(columns=["_hard"])
    return m


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--city", type=Path, default=CITY_PATH)
    ap.add_argument("--state", type=Path, default=STATE_PATH)
    ap.add_argument("--out-dir", type=Path, default=OUT)
    a = ap.parse_args()
    a.out_dir.mkdir(parents=True, exist_ok=True)

    city = pd.read_csv(a.city, low_memory=False)
    state = pd.read_csv(a.state, low_memory=False)
    print(f"raw city={len(city):,} state_only={len(state):,}")

    city_clean = clean_city(city)
    state_clean = clean_state_only(state)
    print(
        f"cleaned city hard={int((city_clean.seed_role=='hard_negative').sum()):,} "
        f"serves_alcohol={int((city_clean.seed_role=='serves_alcohol').sum()):,} | "
        f"state_only hard={len(state_clean):,}"
    )

    # Union for matching (hard + soft); matching script tags seed_role
    cols_keep = [
        "display_name", "display_address", "seed_role", "source_file",
        "state_name", "state_categories", "state_sources", "addr_key",
        "BUSLIC_NAICS_DESC", "BUSLIC_TRADE_NAME", "BUSLIC_LEGAL_NAME",
        "BUSLIC_LOCATION_ADRS_TEXT", "name_sim_best", "has_house_num",
        "hard_naics", "is_restaurant", "tier", "city_naics_hit",
    ]
    for c in cols_keep:
        if c not in city_clean.columns:
            city_clean[c] = None
        if c not in state_clean.columns:
            state_clean[c] = None
    seeds = pd.concat([city_clean[cols_keep], state_clean[cols_keep]], ignore_index=True)

    print("loading Google Local WA meta for matching …")
    gl = load_google_local()
    print(f"google local businesses: {len(gl):,}")
    matched = match_to_google(seeds, gl)
    hard = matched[matched["seed_role"] == "hard_negative"].copy()
    soft = matched[matched["seed_role"] == "serves_alcohol"].copy()

    out_csv = a.out_dir / "seed_negatives_21plus.csv"
    hard.to_csv(out_csv, index=False)
    soft_csv = a.out_dir / "seed_serves_alcohol_21plus.csv"
    soft.to_csv(soft_csv, index=False)

    summary = {
        "raw_city": int(len(city)),
        "raw_state_only": int(len(state)),
        "cleaned_city_hard": int((city_clean.seed_role == "hard_negative").sum()),
        "cleaned_city_serves_alcohol": int((city_clean.seed_role == "serves_alcohol").sum()),
        "cleaned_state_only_hard": int(len(state_clean)),
        "matched_hard_negatives": int(len(hard)),
        "matched_serves_alcohol": int(len(soft)),
        "matched_hard_in_seattle": int(hard["in_seattle"].sum()) if len(hard) else 0,
        "by_source_hard": hard["source_file"].value_counts().to_dict() if len(hard) else {},
        "by_state_categories_hard": hard["state_categories"].fillna("NA").value_counts().head(10).to_dict() if len(hard) else {},
        "outputs": {
            "hard_negatives": str(out_csv.relative_to(ROOT)),
            "serves_alcohol": str(soft_csv.relative_to(ROOT)),
        },
    }
    (a.out_dir / "seed_negatives_21plus_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"→ {out_csv} ({len(hard)} hard negatives with gmap_id)")
    print(f"→ {soft_csv} ({len(soft)} serves_alcohol, not used as hard labels)")


if __name__ == "__main__":
    main()
