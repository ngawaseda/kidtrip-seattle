# Allowlist — Track 1 seed sources

Only domains / pages listed in `seattle_kid_sources.yaml` may be downloaded or scraped.
Unknown hosts are rejected by `scripts/06_validate_allowlist.py` and by the HTML scraper.

## Add a source

1. Confirm the page is kid/family-oriented (parks, museums, libraries, playgrounds, zoos, aquariums, family guides).
2. Fetch the URL in a browser; drop dead links (4xx) and login walls.
3. Append a YAML object under `sources:` with:

| Field | Required | Values |
|---|---|---|
| `id` | yes | snake_case stable id → `source.source_id` |
| `kind` | yes | `open_data` \| `official` \| `blog` |
| `name` | yes | Human label |
| `url` | yes | Catalog or article URL |
| `notes` | yes | ToS / field hints / why it is allowlisted |
| `priority` | yes | `P0` (Week 1 open data) or `P1` |
| `scrape_method` | yes | `download` \| `html` \| `manual` |

Optional for open data: `download_url`, `local_file`, `name_field`, `key_field`, `address_field`, `lat_field`, `lon_field`, `label`.

4. Run:

```bash
python scripts/06_validate_allowlist.py
```

5. Open a PR. Never put secrets or full article republications in git.

## Out of allowlist

Login walls, paywalled archives, personal directories, Facebook/Instagram dumps, adult venues, private school internal pages, and anything whose ToS forbids automated access.

## Pipelines

| Method | Script |
|---|---|
| `download` (P0) | `scripts/03_load_open_data.py` (+ `--download` / `--from-allowlist`) |
| `html` | `scripts/05_scrape_allowlist.py` (robots + rate limit + cache) |
| `manual` | Hand-enter seeds later; keep URL here for provenance |

Adult / category blocklist: `scripts/blocklist.py` (aligned with `docs/labels.md`).
