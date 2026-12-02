"""Collect all page text from https://www.seattleattractions.com/ politely.

Strategy, cleanest first:
  1. WordPress REST API (/wp-json/wp/v2/...)  -> structured title/content per page, post and custom type
  2. XML sitemap (/wp-sitemap.xml or /sitemap_index.xml) -> list of every URL, then fetch each page
  3. Same-site link crawl from the homepage (fallback)

Rules it follows: obeys robots.txt, one request every DELAY seconds, identifies itself,
stays on the same domain, caches pages so re-runs don't re-download.

Usage:
  pip install requests beautifulsoup4 lxml
  python scrape_seattleattractions.py --out seattleattractions.jsonl
Output: one JSON object per page: {url, title, type, text, source, fetched_at}
"""
import argparse
import hashlib
import json
import time
import urllib.robotparser as robotparser
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse, urldefrag

import requests
from bs4 import BeautifulSoup

BASE = "https://www.seattleattractions.com/"
DOMAIN = urlparse(BASE).netloc
UA = "CSE6242-student-project-crawler/1.0 (academic, non-commercial)"
DELAY = 2.0  # seconds between requests
SKIP_EXT = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg", ".pdf", ".zip", ".mp4", ".css", ".js")

session = requests.Session()
session.headers["User-Agent"] = UA
robots = robotparser.RobotFileParser()
_last = [0.0]
ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "raw" / "scrapes" / "seattleattractions" / ".cache"
CACHE.mkdir(parents=True, exist_ok=True)


def load_robots() -> None:
    """Fetch robots.txt via requests (avoids macOS urllib SSL cert issues)."""
    robots_url = urljoin(BASE, "/robots.txt")
    robots.set_url(robots_url)
    try:
        r = session.get(robots_url, timeout=30)
        if r.status_code == 200:
            robots.parse(r.text.splitlines())
        else:
            robots.parse([])
    except requests.RequestException:
        robots.parse([])  # fail open for academic crawl if robots unreachable


def allowed(url):
    return robots.can_fetch(UA, url)


def get(url, as_json=False):
    """Polite GET with cache, robots check and rate limit. Returns text/JSON or None."""
    if not allowed(url):
        print(f"  robots.txt disallows {url}")
        return None
    key = CACHE / hashlib.sha1(url.encode()).hexdigest()
    if key.exists():
        body = key.read_text(encoding="utf-8")
    else:
        wait = DELAY - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            r = session.get(url, timeout=30)
        except requests.RequestException as e:
            print(f"  error {url}: {e}")
            return None
        if r.status_code != 200:
            print(f"  HTTP {r.status_code} {url}")
            return None
        body = r.text
        key.write_text(body, encoding="utf-8")
    if as_json:
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return None
    return body


def html_to_text(html):
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "noscript", "svg", "form", "iframe"]):
        tag.decompose()
    for tag in soup.select("header, footer, nav, .elementor-location-header, .elementor-location-footer"):
        tag.decompose()  # drop repeated site chrome
    title = soup.title.get_text(strip=True) if soup.title else ""
    main = soup.find("main") or soup.body or soup
    lines = [ln.strip() for ln in main.get_text("\n").splitlines()]
    return title, "\n".join(ln for ln in lines if ln)


def record(url, title, text, typ, source):
    return {"url": url, "title": title, "type": typ, "text": text, "source": source,
            "fetched_at": datetime.now(timezone.utc).isoformat()}


# ---------- 1. WordPress REST API ----------
def via_rest_api():
    types = get(urljoin(BASE, "/wp-json/wp/v2/types"), as_json=True)
    if not isinstance(types, dict):
        print("REST API not available.")
        return []
    out = []
    for name, info in types.items():
        rest_base = info.get("rest_base")
        if not rest_base or name in ("attachment", "wp_block", "wp_template", "wp_template_part",
                                     "wp_navigation", "nav_menu_item", "wp_global_styles", "wp_font_family", "wp_font_face"):
            continue
        page = 1
        while True:
            url = urljoin(BASE, f"/wp-json/wp/v2/{rest_base}?per_page=100&page={page}&_fields=link,title,content,type")
            items = get(url, as_json=True)
            if not isinstance(items, list) or not items:
                break
            for it in items:
                _, text = html_to_text(it.get("content", {}).get("rendered", ""))
                title = BeautifulSoup(it.get("title", {}).get("rendered", ""), "lxml").get_text()
                out.append(record(it.get("link"), title, text, it.get("type", name), "rest_api"))
            print(f"  {name}: page {page}, {len(items)} items")
            if len(items) < 100:
                break
            page += 1
    return out


# ---------- 2. Sitemap ----------
def sitemap_urls():
    candidates = [u for u in robots.site_maps() or []] + [
        urljoin(BASE, "/wp-sitemap.xml"), urljoin(BASE, "/sitemap_index.xml"), urljoin(BASE, "/sitemap.xml")]
    seen, urls = set(), []
    queue = deque(candidates)
    while queue:
        sm = queue.popleft()
        if sm in seen:
            continue
        seen.add(sm)
        xml = get(sm)
        if not xml:
            continue
        soup = BeautifulSoup(xml, "xml")
        for loc in soup.find_all("loc"):
            u = loc.get_text(strip=True)
            (queue.append(u) if u.endswith(".xml") else urls.append(u))
    return list(dict.fromkeys(urls))


# ---------- 3. Link crawl ----------
def crawl_urls(limit=2000):
    seen, order, queue = set(), [], deque([BASE])
    while queue and len(order) < limit:
        url = queue.popleft()
        if url in seen:
            continue
        seen.add(url)
        html = get(url)
        if not html:
            continue
        order.append(url)
        for a in BeautifulSoup(html, "lxml").find_all("a", href=True):
            u = urldefrag(urljoin(url, a["href"]))[0].split("?")[0]
            if urlparse(u).netloc == DOMAIN and not u.lower().endswith(SKIP_EXT) and u not in seen:
                queue.append(u)
    return order


def fetch_pages(urls, source):
    out = []
    for i, u in enumerate(urls, 1):
        html = get(u)
        if html:
            title, text = html_to_text(html)
            out.append(record(u, title, text, "page", source))
        if i % 25 == 0:
            print(f"  {i}/{len(urls)} pages")
    return out


def main():
    ap = argparse.ArgumentParser()
    default_out = ROOT / "data" / "raw" / "scrapes" / "seattleattractions" / "pages.jsonl"
    ap.add_argument("--out", type=Path, default=default_out)
    ap.add_argument("--method", choices=["auto", "api", "sitemap", "crawl"], default="auto")
    a = ap.parse_args()
    load_robots()

    rows = []
    if a.method in ("auto", "api"):
        print("Trying WordPress REST API ...")
        rows = via_rest_api()
    if not rows and a.method in ("auto", "sitemap"):
        print("Trying sitemap ...")
        urls = sitemap_urls()
        print(f"  {len(urls)} URLs in sitemap")
        rows = fetch_pages(urls, "sitemap")
    if not rows and a.method in ("auto", "crawl"):
        print("Falling back to link crawl ...")
        rows = fetch_pages(crawl_urls(), "crawl")

    out_path = a.out if a.out.is_absolute() else ROOT / a.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Saved {len(rows)} pages to {out_path}")


if __name__ == "__main__":
    main()
