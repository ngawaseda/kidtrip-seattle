#!/usr/bin/env python3
"""Validate data/allowlist/seattle_kid_sources.yaml structure and optional URL liveness."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
ALLOWLIST = ROOT / "data" / "allowlist" / "seattle_kid_sources.yaml"
KINDS = {"open_data", "official", "blog"}
PRIORITIES = {"P0", "P1"}
METHODS = {"download", "html", "manual"}
REQUIRED = ("id", "kind", "name", "url", "notes", "priority", "scrape_method")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check-urls", action="store_true", help="HTTP HEAD/GET each url (slow)")
    ap.add_argument("--timeout", type=float, default=20.0)
    a = ap.parse_args()

    try:
        import yaml
    except ImportError:
        sys.exit("pip install pyyaml")

    if not ALLOWLIST.is_file():
        sys.exit(f"missing {ALLOWLIST}")
    data = yaml.safe_load(ALLOWLIST.read_text(encoding="utf-8")) or {}
    sources = data.get("sources")
    if not isinstance(sources, list) or not sources:
        sys.exit("sources: must be a non-empty list")

    errors = []
    ids = set()
    for i, s in enumerate(sources):
        if not isinstance(s, dict):
            errors.append(f"[{i}] not a mapping")
            continue
        for k in REQUIRED:
            if not s.get(k):
                errors.append(f"[{i}] missing {k}")
        sid = s.get("id")
        if sid in ids:
            errors.append(f"duplicate id: {sid}")
        ids.add(sid)
        if s.get("kind") not in KINDS:
            errors.append(f"{sid}: bad kind {s.get('kind')}")
        if s.get("priority") not in PRIORITIES:
            errors.append(f"{sid}: bad priority {s.get('priority')}")
        if s.get("scrape_method") not in METHODS:
            errors.append(f"{sid}: bad scrape_method {s.get('scrape_method')}")
        url = s.get("url") or ""
        if urlparse(url).scheme not in ("http", "https"):
            errors.append(f"{sid}: url must be http(s)")
        if s.get("kind") == "open_data" and s.get("priority") == "P0":
            for need in ("download_url", "local_file", "name_field"):
                if not s.get(need):
                    errors.append(f"{sid}: P0 open_data needs {need}")

    if errors:
        print("INVALID:")
        for e in errors:
            print(" -", e)
        sys.exit(1)

    print(f"OK: {len(sources)} sources ({sum(1 for s in sources if s['priority']=='P0')} P0, "
          f"{sum(1 for s in sources if s['kind']=='open_data')} open_data, "
          f"{sum(1 for s in sources if s['kind']=='official')} official, "
          f"{sum(1 for s in sources if s['kind']=='blog')} blog)")

    if a.check_urls:
        import requests

        ua = "KidTripSeattleBot/0.1 (+https://github.com/ngawaseda/kidtrip-seattle; CSE6242 Team162)"
        bad = []
        for s in sources:
            try:
                r = requests.get(s["url"], headers={"User-Agent": ua}, timeout=a.timeout, allow_redirects=True)
                code = r.status_code
            except Exception as e:  # noqa: BLE001
                code = f"ERR:{e}"
            print(f"{code:>4}  {s['id']}")
            if not isinstance(code, int) or code >= 400:
                bad.append((s["id"], code))
        if bad:
            print("URL failures:", bad)
            sys.exit(1)
        print("All allowlist URLs reachable.")


if __name__ == "__main__":
    main()
