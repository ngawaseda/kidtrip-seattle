"""Match the curated list of kid-friendly restaurants / cafes (WA) to Google Local businesses.

Input : project files/kid_friendly_dining_wa.csv  (96 rows from ParentMap, Seattle's Child,
        The Infatuation, Kid Friendly Seattle, Visit Pierce County, ... see
        project files/kid-friendly-dining-sources.md)
Output: data/processed/ml/seed_kid_dining.csv           matched rows (gmap_id + evidence), used as
                                                         POSITIVE seeds by scripts/08 and 21
        data/processed/ml/seed_kid_dining_unmatched.csv rows with no confident match
        data/processed/ml/seed_kid_dining_summary.json

Matching (full local extracts, so places with a bar/brewery category are found too):
  1. normalise names (lower case, '&'->'and', drop punctuation, 'the');
  2. a business matches a list row when its normalised name equals the row's name, or one starts
     with the other (word boundary, min. 6 chars);
  3. the row's location narrows the candidates: street number + street word when an address is
     given, otherwise the city / town / neighbourhood must appear in the business address (rows that
     only say "Vancouver area" accept the Clark County towns);
  4. rows with a street address or a branch in brackets keep their single best candidate; chains
     without that information keep up to 3 listings in the city (most reviewed first).

Usage:  python scripts/27_match_kid_dining.py
"""
from __future__ import annotations

import csv
import difflib
import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

SRC = ROOT / "project files" / "kid_friendly_dining_wa.csv"
OUT = ROOT / "data" / "processed" / "ml"
PROCESSED = ROOT / "data" / "processed"
FILES = [PROCESSED / "Seattle_WA.json.gz", PROCESSED / "Outside_Seattle_WA.json.gz"]

CLARK_TOWNS = ("vancouver", "camas", "washougal", "battle ground", "ridgefield", "la center",
               "woodland", "brush prairie", "hazel dell", "felida", "orchards", "salmon creek")
MAX_CHAIN = 3
FUZZY_RATIO = 0.88


def norm(s: str | None) -> str:
    s = (s or "").lower().replace("&amp;", "&").replace("’", "'")
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9' ]+", " ", s).replace("'", "")
    s = re.sub(r"\b(the)\b", " ", s)
    s = re.sub(r"\bdonuts\b", "doughnuts", s)
    return re.sub(r"\s+", " ", s).strip()


def split_name(raw: str) -> tuple[str, str]:
    """'Mox Boarding House (Ballard)' -> ('Mox Boarding House', 'Ballard')."""
    m = re.search(r"\(([^)]*)\)", raw)
    base = re.sub(r"\([^)]*\)", " ", raw).strip()
    return base, (m.group(1) if m else "")


def load_pool() -> list[dict]:
    pool = []
    for path in FILES:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                pool.append({
                    "gmap_id": r["gmap_id"],
                    "name": r.get("name") or "",
                    "n": norm(r.get("name")),
                    "address": r.get("address") or "",
                    "addr_n": norm(r.get("address")),
                    "category": r.get("category") or [],
                    "reviews": r.get("num_of_reviews") or 0,
                })
    return pool


def name_matches(row_n: str, biz_n: str) -> bool:
    if not row_n or not biz_n:
        return False
    if row_n == biz_n:
        return True
    if len(row_n) >= 4 and (biz_n.startswith(row_n + " ") or biz_n.endswith(" " + row_n)):
        return True
    return len(biz_n) >= 6 and row_n.startswith(biz_n + " ")


def place_terms(row: dict, hint: str) -> list[str]:
    """Normalised place words the business address must contain (any one)."""
    city = (row.get("city") or "").strip()
    out = []
    if "area" in city.lower() or "/" in city:
        base = norm(re.sub(r"\barea\b", "", city, flags=re.I))
        out = list(CLARK_TOWNS) if "vancouver" in base else [t for t in re.split(r"\s*/\s*", base) if t]
    elif city:
        out = [norm(city)]
    return [t for t in out if t]


def street_key(address: str) -> tuple[str, str] | None:
    m = re.match(r"\s*(\d+)\s+(?:[nsew]{1,2}\.?\s+)?([a-z0-9]+)", address.lower())
    return (m.group(1), m.group(2)) if m else None


def match_row(row: dict, pool_by_name: dict[str, list[dict]], pool: list[dict]) -> tuple[list[dict], str]:
    base, hint = split_name(row["name"])
    row_n = norm(base)
    cands = [b for b in pool if name_matches(row_n, b["n"])]
    fuzzy = False
    if not cands:
        # near-identical spelling ("Endolyn" / "Endolyne") is accepted only inside the row's place
        terms0 = place_terms(row, hint)
        if terms0:
            cands = [
                b for b in pool
                if any(t in b["addr_n"] for t in terms0)
                and abs(len(b["n"]) - len(row_n)) <= 8
                and difflib.SequenceMatcher(None, row_n, b["n"]).ratio() >= FUZZY_RATIO
            ]
            fuzzy = bool(cands)
        if not cands:
            return [], "no_name_match"

    key = street_key(row.get("address") or "")
    if key:
        by_addr = [b for b in cands if key[0] in b["addr_n"].split() and key[1] in b["addr_n"]]
        if by_addr:
            return [max(by_addr, key=lambda b: b["reviews"])], "address"

    terms = place_terms(row, hint)
    near = [b for b in cands if any(t in b["addr_n"] for t in terms)] if terms else cands
    if not near:
        return [], "no_place_match"

    hint_n = norm(hint or row.get("neighborhood", "").replace("(inferred)", ""))
    if hint_n:
        # a branch/neighbourhood in brackets: prefer a name or address that contains it
        by_hint = [b for b in near if hint_n in b["n"] or hint_n in b["addr_n"]]
        if by_hint:
            return [max(by_hint, key=lambda b: b["reviews"])], "branch_hint"
        if hint:  # named branch we cannot find -> do not guess
            return [], "branch_not_found"

    near.sort(key=lambda b: -b["reviews"])
    exact = [b for b in near if b["n"] == row_n] or near
    if fuzzy:
        return exact[:1], "fuzzy_name"
    if len(exact) == 1:
        return exact, "unique_in_place"
    return exact[:MAX_CHAIN], "chain_top"


def main() -> None:
    rows = list(csv.DictReader(SRC.open(encoding="utf-8")))
    pool = load_pool()
    print(f"list rows: {len(rows)}; Google businesses searched: {len(pool):,}")
    matched, unmatched = [], []
    methods = Counter()
    for row in rows:
        found, how = match_row(row, {}, pool)
        methods[how] += 1
        if not found:
            unmatched.append({**{k: row[k] for k in ("name", "region", "city", "type", "evidence", "source_url")},
                              "reason": how})
            continue
        for b in found:
            matched.append({
                "gmap_id": b["gmap_id"],
                "list_name": row["name"],
                "matched_name": b["name"],
                "matched_address": b["address"],
                "categories": ";".join(b["category"]),
                "region": row["region"],
                "city": row["city"],
                "type": row["type"],
                "evidence": row["evidence"],
                "kid_feature": row["kid_feature"],
                "sources": row["sources"],
                "source_url": row["source_url"],
                "match_method": how,
                "num_of_reviews": b["reviews"],
            })
    OUT.mkdir(parents=True, exist_ok=True)

    def dump(path: Path, data: list[dict]) -> None:
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(data[0]) if data else ["name"])
            w.writeheader()
            w.writerows(data)

    dump(OUT / "seed_kid_dining.csv", matched)
    dump(OUT / "seed_kid_dining_unmatched.csv", unmatched)
    ids = {m["gmap_id"] for m in matched}
    rows_matched = len({m["list_name"] for m in matched})
    summary = {
        "list_rows": len(rows),
        "list_rows_matched": rows_matched,
        "list_rows_unmatched": len(unmatched),
        "positive_businesses": len(ids),
        "match_methods": dict(methods),
        "by_region": dict(Counter(m["region"] for m in {x["list_name"]: x for x in matched}.values())),
        "unmatched_reasons": dict(Counter(u["reason"] for u in unmatched)),
        "brewery_or_bar_listings": sum(1 for m in matched if re.search(r"brew|\bbar\b|pub|taproom|tap house", m["categories"], re.I)),
    }
    (OUT / "seed_kid_dining_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    for u in unmatched:
        print("  unmatched:", u["name"], "|", u["city"], "|", u["reason"])


if __name__ == "__main__":
    main()
