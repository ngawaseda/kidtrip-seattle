"""Curate multi-label POI seeds from seattleattractions pages.jsonl.

Outputs:
  data/processed/ml/seed_seattleattractions_pois.csv       (matched to gmap_id)
  data/processed/ml/seed_seattleattractions_unmatched.csv

Usage:
  python scripts/10_curate_seattleattractions_labels.py
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from label_rules import (  # noqa: E402
    accessibility_flags,
    age_bands_from_text,
    age_label_from_bands,
    exposure_from_text,
    seasonality_from_text,
    themes_from_text,
)

DEFAULT_JSONL = ROOT / "data" / "raw" / "scrapes" / "seattleattractions" / "pages.jsonl"
OUT_ML = ROOT / "data" / "processed" / "ml"


def norm_name(s: str) -> str:
    s = (s or "").lower().replace("&amp;", "&")
    s = re.sub(r"[^a-z0-9&+' ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def tokens(s: str) -> set[str]:
    stop = {"the", "and", "of", "a", "an", "llc", "inc", "co", "seattle", "wa", "attraction", "attractions"}
    return set(norm_name(s).split()) - stop


def token_set_ratio(a, b) -> float:
    A, B = tokens(a), tokens(b)
    if not A or not B:
        return 0.0
    return 100.0 * len(A & B) / len(A | B)


def clean_title(title: str) -> str:
    t = re.sub(r"\s*[|\-–—].*$", "", title or "").strip()
    t = re.sub(r"\s+", " ", t)
    for junk in ("Seattle Attractions", "Home", "Blog"):
        if t.lower() == junk.lower():
            return ""
    return t[:120]


def load_gl() -> list[dict]:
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
                if "Seattle, WA" not in (r.get("address") or "") and path.name.startswith("Outside"):
                    # prefer Seattle for this tourism site; still allow nearby later
                    pass
                rows.append({"gmap_id": r["gmap_id"], "name": r.get("name"), "address": r.get("address"),
                             "in_seattle": "Seattle, WA" in (r.get("address") or "")})
    return rows


def match_name(name: str, gl: list[dict], by_tok: dict[str, list[int]]) -> tuple[dict | None, float]:
    nt = tokens(name)
    cands = set()
    for t in list(nt)[:4]:
        cands.update(by_tok.get(t, []))
    best, best_s = None, -1.0
    for i in cands:
        g = gl[i]
        s = token_set_ratio(name, g["name"] or "")
        if g.get("in_seattle"):
            s += 2
        if s > best_s:
            best_s, best = s, g
    if best and best_s >= 82:
        return best, best_s
    return None, best_s


def curate_page(rec: dict) -> dict | None:
    title = clean_title(rec.get("title") or "")
    text = rec.get("text") or ""
    if not title or len(title) < 3:
        return None
    # Skip non-attraction pages
    low = f"{title} {text[:400]}".lower()
    if any(x in low for x in ("privacy policy", "cookie", "contact us", "about us", "subscribe")):
        if "museum" not in low and "park" not in low:
            return None
    blob = f"{title}\n{text[:2500]}"
    bands = age_bands_from_text(blob)
    return {
        "source_id": "seattleattractions",
        "source_url": rec.get("url"),
        "poi_name": title,
        "exposure": exposure_from_text(blob) or "",
        "themes": ";".join(themes_from_text(blob)),
        "age_group": age_label_from_bands(bands) or "",
        "seasonality": seasonality_from_text(blob),
        "accessibility": ";".join(accessibility_flags(blob)),
        "evidence": text[:280].replace("\n", " "),
        "page_type": rec.get("type"),
        "fetch_source": rec.get("source"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--jsonl", type=Path, default=DEFAULT_JSONL)
    a = ap.parse_args()
    if not a.jsonl.exists():
        raise SystemExit(f"Missing {a.jsonl}; run scripts/scrape_seattleattractions.py first")

    pages = []
    with a.jsonl.open(encoding="utf-8") as f:
        for line in f:
            pages.append(json.loads(line))
    print(f"pages: {len(pages)}")

    curated = []
    for p in pages:
        row = curate_page(p)
        if row:
            curated.append(row)
    print(f"curated attraction-like pages: {len(curated)}")

    print("loading Google Local for matching …")
    gl = load_gl()
    by_tok: dict[str, list[int]] = {}
    for i, g in enumerate(gl):
        for t in list(tokens(g["name"] or ""))[:3]:
            by_tok.setdefault(t, []).append(i)

    matched, unmatched = [], []
    for row in curated:
        g, score = match_name(row["poi_name"], gl, by_tok)
        if g:
            row = dict(row)
            row["gmap_id"] = g["gmap_id"]
            row["gl_name"] = g["name"]
            row["match_score"] = round(score, 2)
            matched.append(row)
        else:
            unmatched.append(row)

    OUT_ML.mkdir(parents=True, exist_ok=True)
    fields = [
        "source_id", "source_url", "poi_name", "gmap_id", "gl_name", "match_score",
        "exposure", "themes", "age_group", "seasonality", "accessibility", "evidence",
        "page_type", "fetch_source",
    ]
    for path, rows in (
        (OUT_ML / "seed_seattleattractions_pois.csv", matched),
        (OUT_ML / "seed_seattleattractions_unmatched.csv", unmatched),
    ):
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            for r in rows:
                w.writerow(r)
        print(f"{path.name}: {len(rows)}")


if __name__ == "__main__":
    main()
