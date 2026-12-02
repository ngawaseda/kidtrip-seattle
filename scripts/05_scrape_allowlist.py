#!/usr/bin/env python3
"""Thin HTML scraper for allowlisted official/blog pages only (Track 1).

Respects robots.txt, rate-limits to ~1 request / 2–3s, caches under
data/raw/scrapes/<source_id>/, and extracts facts-only fields:
name / address / tags / url / short extract (≤500 chars).

  python scripts/05_scrape_allowlist.py --list
  python scripts/05_scrape_allowlist.py --source-id visit_seattle_top10_family --dry-run
  python scripts/05_scrape_allowlist.py --source-id parentmap_childrens_museums --load

Does not crawl off-allowlist links. Adult/blocklist applied before upsert.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from blocklist import is_adult_blocked  # noqa: E402

UA = "KidTripSeattleBot/0.1 (+https://github.com/ngawaseda/kidtrip-seattle; CSE6242 Team162)"
ALLOWLIST = ROOT / "data" / "allowlist" / "seattle_kid_sources.yaml"
SCRAPE_ROOT = ROOT / "data" / "raw" / "scrapes"
MIN_INTERVAL_S = 2.5
EXTRACT_MAX = 500


def load_env():
    p = ROOT / ".env"
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def load_allowlist():
    import yaml

    data = yaml.safe_load(ALLOWLIST.read_text(encoding="utf-8")) or {}
    return list(data.get("sources") or [])


def robots_allowed(page_url: str) -> bool:
    """Fetch robots.txt via requests (avoids macOS urllib SSL cert issues)."""
    import requests

    parsed = urlparse(page_url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = RobotFileParser()
    try:
        time.sleep(0.5)
        resp = requests.get(robots_url, headers={"User-Agent": UA}, timeout=30)
        if resp.status_code == 404:
            return True  # no robots file → allow
        if resp.status_code >= 400:
            print(f"robots.txt HTTP {resp.status_code} ({robots_url}) — denying fetch")
            return False
        rp.parse(resp.text.splitlines())
        return rp.can_fetch(UA, page_url)
    except Exception as e:  # noqa: BLE001 — treat unreadable robots as deny for safety
        print(f"robots.txt unread ({robots_url}): {e} — denying fetch")
        return False


def fetch(url: str, dest_html: Path, *, force: bool = False) -> str:
    import requests

    if dest_html.is_file() and not force:
        print(f"cache hit {dest_html}")
        return dest_html.read_text(encoding="utf-8", errors="replace")
    if not robots_allowed(url):
        raise SystemExit(f"robots.txt disallows fetch: {url}")
    print(f"GET {url} (sleep {MIN_INTERVAL_S}s)")
    time.sleep(MIN_INTERVAL_S)
    r = requests.get(url, headers={"User-Agent": UA}, timeout=60)
    if r.status_code in (429, 500, 502, 503, 504):
        time.sleep(MIN_INTERVAL_S * 2)
        r = requests.get(url, headers={"User-Agent": UA}, timeout=60)
    r.raise_for_status()
    dest_html.parent.mkdir(parents=True, exist_ok=True)
    dest_html.write_text(r.text, encoding="utf-8")
    meta = {
        "url": url,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "status_code": r.status_code,
        "final_url": str(r.url),
    }
    (dest_html.parent / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return r.text


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def extract_candidates(html: str, page_url: str) -> list[dict]:
    """Heuristic facts-only extract: headings + nearby paragraph snippets.

    This is a skeleton — Week 2 can specialize parsers per source_id.
    """
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
        tag.decompose()

    title = _clean(soup.title.get_text() if soup.title else "")
    items = []
    seen = set()
    for h in soup.find_all(["h1", "h2", "h3"]):
        name = _clean(h.get_text())
        if len(name) < 3 or len(name) > 120:
            continue
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        # short extract from following sibling paragraph
        extract = ""
        for sib in h.next_siblings:
            if getattr(sib, "name", None) in ("p", "div", "li"):
                extract = _clean(sib.get_text())
                if extract:
                    break
        if len(extract) > EXTRACT_MAX:
            extract = extract[: EXTRACT_MAX - 1] + "…"
        # crude address: line with WA / Seattle street pattern nearby
        address = None
        blob = _clean(h.parent.get_text() if h.parent else "")
        m = re.search(
            r"\b\d{1,5}\s+[A-Za-z0-9 .'-]+(?:St|Ave|Blvd|Rd|Way|Dr|Pl|Court|Ct)\b[^,]*,?\s*Seattle,?\s*WA\b",
            blob,
            re.I,
        )
        if m:
            address = _clean(m.group(0))[:200]
        tags = []
        low = f"{name} {extract}".lower()
        for t in ("museum", "park", "playground", "library", "zoo", "aquarium", "theater", "garden"):
            if t in low:
                tags.append(t)
        items.append(
            {
                "name": name,
                "address": address,
                "tags": tags,
                "source_url": page_url,
                "extract": extract or title[:EXTRACT_MAX],
                "list_label": ",".join(tags) if tags else "family list",
            }
        )
    return items


def upsert_entries(source: dict, items: list[dict]) -> int:
    load_env()
    url = os.environ.get("DATABASE_URL")
    if not url or "USER:PASSWORD" in url:
        raise SystemExit("DATABASE_URL missing or placeholder")
    import psycopg

    sid = source["id"]
    rows = []
    blocked = 0
    for i, it in enumerate(items):
        if is_adult_blocked(it.get("name"), it.get("address"), it.get("list_label"), it.get("extract")):
            blocked += 1
            continue
        key = re.sub(r"[^a-z0-9]+", "-", it["name"].lower()).strip("-")[:80] or f"row{i}"
        rows.append(
            (
                sid,
                key,
                it["name"],
                it.get("address"),
                None,
                None,
                it.get("list_label"),
                it.get("source_url"),
                it.get("extract"),
            )
        )
    print(f"upsert candidates={len(rows)} blocked={blocked}")
    with psycopg.connect(url) as conn, conn.cursor() as cur:
        cur.execute(
            """INSERT INTO source (source_id, name, url, kind, notes) VALUES (%s, %s, %s, %s, %s)
               ON CONFLICT (source_id) DO UPDATE SET name = EXCLUDED.name, url = EXCLUDED.url,
               notes = EXCLUDED.notes, retrieved_at = now()""",
            (sid, source["name"], source["url"], source["kind"], source.get("notes")),
        )
        cur.executemany(
            """INSERT INTO list_entry (source_id, source_key, name, address, latitude, longitude,
                                       list_label, source_url, extract)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
               ON CONFLICT (source_id, source_key) DO UPDATE SET
                 name = EXCLUDED.name, address = EXCLUDED.address,
                 list_label = EXCLUDED.list_label, source_url = EXCLUDED.source_url,
                 extract = EXCLUDED.extract, retrieved_at = now()""",
            rows,
        )
        cur.execute("SELECT count(*) FROM list_entry WHERE source_id = %s", (sid,))
        n = cur.fetchone()[0]
        print(f"list_entry now holds {n} rows for {sid}")
        return n


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="list html/manual allowlist sources")
    ap.add_argument("--source-id", help="allowlist id to scrape")
    ap.add_argument("--force", action="store_true", help="re-fetch even if cache exists")
    ap.add_argument("--dry-run", action="store_true", help="fetch/parse only; no DB write")
    ap.add_argument("--load", action="store_true", help="upsert parsed rows into Render")
    a = ap.parse_args()

    sources = load_allowlist()
    htmlish = [s for s in sources if s.get("scrape_method") in ("html", "manual") and s.get("kind") in ("official", "blog")]
    if a.list:
        for s in htmlish:
            print(f"{s['id']:40} {s['scrape_method']:7} {s['url']}")
        return

    if not a.source_id:
        ap.error("--source-id is required (or --list)")
    source = next((s for s in sources if s["id"] == a.source_id), None)
    if not source:
        sys.exit(f"unknown source_id {a.source_id} — not on allowlist")
    if source.get("kind") not in ("official", "blog"):
        sys.exit(f"{a.source_id} kind={source.get('kind')} — use open-data loader instead")
    if source.get("scrape_method") == "manual" and not a.force:
        print(f"{a.source_id} is scrape_method=manual — fetching once for cache/skeleton parse; prefer hand seeds.")

    cache_dir = SCRAPE_ROOT / source["id"]
    html = fetch(source["url"], cache_dir / "page.html", force=a.force)
    items = extract_candidates(html, source["url"])
    print(f"parsed {len(items)} heading candidates")
    for it in items[:5]:
        print(" -", it["name"][:80], "|", (it.get("address") or "")[:60])
    out_json = cache_dir / "extracted.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(items, indent=2), encoding="utf-8")
    print(f"wrote {out_json}")

    if a.load and not a.dry_run:
        upsert_entries(source, items)
    elif a.dry_run or not a.load:
        print("dry-run / no --load: DB unchanged")


if __name__ == "__main__":
    main()
