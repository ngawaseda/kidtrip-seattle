"""Fetch fixed youth/teen and summer-pool list pages and extract POI seed rows.

Writes under data/raw/scrapes/seed_lists/ (HTML cache + extracted.json per page)
and curated CSVs under data/processed/ml/:
  seed_youth_list_pois.csv
  seed_summer_pools_pois.csv

Usage:
  python scripts/11_scrape_seed_list_pages.py
  python scripts/11_scrape_seed_list_pages.py --match-gmap   # also match to Google Local
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import re
import time
import urllib.robotparser as robotparser
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
OUT_RAW = ROOT / "data" / "raw" / "scrapes" / "seed_lists"
OUT_ML = ROOT / "data" / "processed" / "ml"
CACHE = OUT_RAW / ".cache"
UA = "CSE6242-student-project-crawler/1.0 (academic, non-commercial)"
DELAY = 2.0

YOUTH_PAGES = [
    {
        "source_id": "vibemap_teens_seattle",
        "url": "https://vibemap.com/features/guides/12-things-to-do-in-seattle-with-teens/",
        "default_age": "youth",
        "kind": "youth",
    },
    {
        "source_id": "foxinabox_teens_seattle",
        "url": "https://foxinaboxseattle.com/best-activities-for-teens-in-seattle/",
        "default_age": "youth",
        "kind": "youth",
    },
    {
        "source_id": "laparent_seattle_kids_teens",
        "url": "https://www.laparent.com/seattle-family-trip-kids-teens/",
        "default_age": None,  # youth only if teen/tween framing
        "kind": "youth_mixed",
    },
    {
        "source_id": "parentmap_tweens_teens",
        "url": "https://www.parentmap.com/things-to-do/best-outings-tweens-teens-seattle/",
        "default_age": "youth",
        "kind": "youth",
    },
    {
        "source_id": "parentmap_instagram_kids",
        "url": "https://www.parentmap.com/things-to-do/best-instagram-worthy-spots-seattle-visit-kids/",
        "default_age": None,
        "kind": "youth_mixed",
    },
]

SUMMER_PAGES = [
    {
        "source_id": "parentmap_outdoor_pools",
        "url": "https://www.parentmap.com/things-to-do/outdoor-pools-and-water-parks-in-greater-seattle/",
        "default_age": None,
        "kind": "summer_pool",
        "seasonality": "summer",
        "exposure": "outdoor",
        "themes": "sports;outdoor play",
    },
]

session = requests.Session()
session.headers["User-Agent"] = UA
_last = [0.0]


def polite_get(url: str) -> str | None:
    robots = robotparser.RobotFileParser()
    robots.set_url(urljoin(url, "/robots.txt"))
    try:
        robots.read()
        if not robots.can_fetch(UA, url):
            print(f"  robots disallows {url}")
            return None
    except Exception:
        pass
    CACHE.mkdir(parents=True, exist_ok=True)
    key = CACHE / hashlib.sha1(url.encode()).hexdigest()
    if key.exists():
        return key.read_text(encoding="utf-8", errors="replace")
    wait = DELAY - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    _last[0] = time.time()
    try:
        r = session.get(url, timeout=45)
    except requests.RequestException as e:
        print(f"  error {url}: {e}")
        return None
    if r.status_code != 200:
        print(f"  HTTP {r.status_code} {url}")
        return None
    key.write_text(r.text, encoding="utf-8")
    return r.text


def clean_name(s: str) -> str:
    s = re.sub(r"\s+", " ", (s or "")).strip()
    s = re.sub(r"^[\d\.\)\-]+\s*", "", s)
    # "Colman Pool , West Seattle" → "Colman Pool"
    s = re.sub(
        r"\s*[,|\-–—]\s*(West Seattle|Magnolia|Edmonds|Kirkland|Renton|Tacoma|"
        r"Fircrest|Bellevue|Seattle|Shoreline|Ballard|Capitol Hill|Redmond|"
        r"Issaquah|Kent|Federal Way|Everett|Bothell|Mercer Island).*$",
        "",
        s,
        flags=re.I,
    )
    # "Explore the Museum of Pop Culture (MoPOP)" → "Museum of Pop Culture"
    s = re.sub(
        r"^(explore|visit|hit|hike|game|ride|soar|hang out at|go on|plan|try|see|"
        r"check out|tour|discover|enjoy|walk|shop|eat|play)\s+(through|at|to|a|the|on)?\s*",
        "",
        s,
        flags=re.I,
    )
    s = re.sub(r"\s*\([^)]*\)\s*$", "", s).strip()
    return s[:120]


def extract_candidates(html: str) -> list[dict]:
    """Heuristic: H2/H3 headings and strong list anchors as POI names."""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "svg", "form", "iframe"]):
        tag.decompose()
    main = soup.find("article") or soup.find("main") or soup.body or soup
    # Some sites put an empty <main>; fall back if it has almost no headings.
    if main is not None and len(main.find_all(["h2", "h3"])) < 2 and soup.body is not None:
        main = soup.body
    items = []
    seen = set()

    def add(name: str, blurb: str):
        name = clean_name(name)
        if len(name) < 3 or len(name) > 100:
            return
        key = name.lower()
        skip = ("share", "subscribe", "related", "advertisement", "cookie", "comment",
                "newsletter", "facebook", "instagram", "pinterest", "twitter", "menu")
        if any(s in key for s in skip):
            return
        if key in seen:
            return
        seen.add(key)
        items.append({"poi_name": name, "blurb": (blurb or "")[:500]})

    for h in main.find_all(["h2", "h3"]):
        name = h.get_text(" ", strip=True)
        blurb_parts = []
        for sib in h.find_next_siblings():
            if getattr(sib, "name", None) in ("h2", "h3"):
                break
            if getattr(sib, "name", None) in ("p", "ul", "ol"):
                blurb_parts.append(sib.get_text(" ", strip=True))
            if len(blurb_parts) >= 2:
                break
        add(name, " ".join(blurb_parts))

    # ParentMap / list style: bold lead-ins in paragraphs
    for p in main.find_all("p"):
        strong = p.find(["strong", "b"])
        if not strong:
            continue
        name = strong.get_text(" ", strip=True)
        if 3 <= len(name) <= 80:
            add(name, p.get_text(" ", strip=True))

    return items


TEEN_RE = re.compile(r"\b(teen|teens|tween|tweens|youth|high school|middle school)\b", re.I)
KID_RE = re.compile(r"\b(toddler|preschool|little kid|young child|stroller)\b", re.I)


def infer_age(default_age: str | None, kind: str, blurb: str, title: str) -> str | None:
    text = f"{title} {blurb}"
    if kind == "youth":
        return "youth"
    if kind == "summer_pool":
        if TEEN_RE.search(text):
            return "youth"
        if KID_RE.search(text):
            return "preschoolers"
        return None
    # youth_mixed
    if TEEN_RE.search(text) and KID_RE.search(text):
        return "mixed_age"
    if TEEN_RE.search(text):
        return "youth"
    if default_age:
        return default_age
    return "mixed_age" if "kid" in text.lower() else None


def infer_exposure(blurb: str, kind: str) -> str | None:
    if kind == "summer_pool":
        return "outdoor"
    t = blurb.lower()
    indoor = any(w in t for w in ("indoor", "rainy", "museum", "arcade", "bowling", "climbing gym"))
    outdoor = any(w in t for w in ("park", "beach", "hike", "outdoor", "garden", "trail"))
    if indoor and outdoor:
        return "mixed"
    if indoor:
        return "indoor"
    if outdoor:
        return "outdoor"
    return None


def infer_access(blurb: str) -> str:
    flags = []
    t = blurb.lower()
    if "wheelchair" in t or "ada" in t or "accessible" in t:
        flags.append("wheelchair_friendly")
    if "stroller" in t:
        flags.append("stroller_friendly")
    if "transit" in t or "bus" in t or "light rail" in t:
        flags.append("transit_accessible")
    if "parking" in t:
        flags.append("parking_available")
    return ";".join(flags)


def process_page(cfg: dict) -> list[dict]:
    url = cfg["url"]
    print(f"fetching {url}")
    html = polite_get(url)
    if not html:
        return []
    slug = cfg["source_id"]
    page_dir = OUT_RAW / slug
    page_dir.mkdir(parents=True, exist_ok=True)
    (page_dir / "page.html").write_text(html, encoding="utf-8")
    title = BeautifulSoup(html, "lxml").title
    title_t = title.get_text(strip=True) if title else slug
    cands = extract_candidates(html)
    rows = []
    for c in cands:
        age = infer_age(cfg.get("default_age"), cfg["kind"], c["blurb"], title_t)
        row = {
            "source_id": cfg["source_id"],
            "source_url": url,
            "poi_name": c["poi_name"],
            "blurb": c["blurb"],
            "age_group": age or "",
            "exposure": cfg.get("exposure") or infer_exposure(c["blurb"], cfg["kind"]) or "",
            "seasonality": cfg.get("seasonality") or "",
            "themes": cfg.get("themes") or "",
            "accessibility": infer_access(c["blurb"]),
            "fetched_at": datetime.now(timezone.utc).isoformat(),
        }
        rows.append(row)
    (page_dir / "extracted.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(f"  {len(rows)} candidates")
    return rows


def norm_name(s: str) -> str:
    s = (s or "").lower()
    s = re.sub(r"[^a-z0-9&+' ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def tokens(s: str) -> set[str]:
    stop = {"the", "and", "of", "a", "an", "llc", "inc", "co", "seattle", "wa"}
    return set(norm_name(s).split()) - stop


def token_set_ratio(a, b) -> float:
    A, B = tokens(a), tokens(b)
    if not A or not B:
        return 0.0
    return 100.0 * len(A & B) / len(A | B)


def load_gl_seattle() -> list[dict]:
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
                cats = " ".join(r.get("category") or []).lower()
                # Prefer parks/pools/attractions for list matching; keep all Seattle.
                in_sea = "Seattle, WA" in (r.get("address") or "")
                if not in_sea and path.name.startswith("Outside"):
                    if not any(k in cats or k in (r.get("name") or "").lower()
                               for k in ("pool", "park", "museum", "aquarium", "beach", "zoo")):
                        continue
                rows.append({
                    "gmap_id": r.get("gmap_id"),
                    "name": r.get("name"),
                    "address": r.get("address"),
                    "in_seattle": in_sea,
                })
    return rows


def match_rows(rows: list[dict], gl: list[dict]) -> list[dict]:
    by_tok: dict[str, list[int]] = {}
    gl_toks = [tokens(g["name"] or "") for g in gl]
    for i, toks in enumerate(gl_toks):
        for t in list(toks)[:4]:
            by_tok.setdefault(t, []).append(i)
    out = []
    for row in rows:
        name = clean_name(row["poi_name"])
        nt = tokens(name)
        # Skip section headers that aren't venues
        low = name.lower()
        if any(low.startswith(p) for p in (
            "seattle swimming", "eastside outdoor", "south sound", "best ", "more ",
            "plan a ", "related", "subscribe",
        )):
            r = dict(row)
            r.update({"gmap_id": "", "gl_name": "", "match_score": "", "poi_name": name})
            out.append(r)
            continue
        cands = set()
        for t in list(nt)[:4]:
            cands.update(by_tok.get(t, []))
        best, best_s = None, -1.0
        for i in cands:
            s = token_set_ratio(name, gl[i]["name"])
            if gl[i].get("in_seattle"):
                s += 1.5
            if s > best_s:
                best_s, best = s, gl[i]
        r = dict(row)
        r["poi_name"] = name
        if best and best_s >= 72:
            r["gmap_id"] = best["gmap_id"]
            r["gl_name"] = best["name"]
            r["match_score"] = round(best_s, 2)
        else:
            r["gmap_id"] = ""
            r["gl_name"] = ""
            r["match_score"] = ""
        out.append(r)
    return out


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--match-gmap", action="store_true")
    a = ap.parse_args()
    OUT_RAW.mkdir(parents=True, exist_ok=True)
    OUT_ML.mkdir(parents=True, exist_ok=True)

    youth_rows: list[dict] = []
    for cfg in YOUTH_PAGES:
        youth_rows.extend(process_page(cfg))
    summer_rows: list[dict] = []
    for cfg in SUMMER_PAGES:
        summer_rows.extend(process_page(cfg))

    fields = [
        "source_id", "source_url", "poi_name", "blurb", "age_group", "exposure",
        "seasonality", "themes", "accessibility", "gmap_id", "gl_name",
        "match_score", "fetched_at",
    ]
    if a.match_gmap:
        print("matching to Seattle_WA Google Local …")
        gl = load_gl_seattle()
        youth_rows = match_rows(youth_rows, gl)
        summer_rows = match_rows(summer_rows, gl)
    else:
        for r in youth_rows + summer_rows:
            r.setdefault("gmap_id", "")
            r.setdefault("gl_name", "")
            r.setdefault("match_score", "")

    write_csv(OUT_ML / "seed_youth_list_pois.csv", youth_rows, fields)
    write_csv(OUT_ML / "seed_summer_pools_pois.csv", summer_rows, fields)
    print(f"youth seeds: {len(youth_rows)} → {OUT_ML / 'seed_youth_list_pois.csv'}")
    print(f"summer pool seeds: {len(summer_rows)} → {OUT_ML / 'seed_summer_pools_pois.csv'}")


if __name__ == "__main__":
    main()
