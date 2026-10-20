# KidTrip Seattle

Weather-aware family outing planner for Seattle — **CSE 6242 Fall 2026, Team 162**.

This repo is the Week 1+ project scaffold: Postgres schema, Google Local → Seattle extract scripts, Seattle open-data loader, label scheme, and team rules. The interactive map UI comes later (team plan Weeks 6–8).

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # paste Render DATABASE_URL when you have it
```

Optional sanity check (no network, no DB):

```bash
python scripts/00_smoke_check.py
```

## Where data lives

| Data | Where | Why |
|---|---|---|
| Raw Google Local files (GB) | `data/raw/` on each laptop (not in Git) | too large for Git |
| Seattle reviews with text | `data/processed/seattle_review.parquet` (local) | training corpus |
| Businesses, list entries, labels, forecasts | **Render Postgres** via `DATABASE_URL` | shared, small |

Shared DB host: Render Postgres in Oregon (`*.oregon-postgres.render.com`, database `kidtrip_sea`). Paste the External Database URL into `.env` as `DATABASE_URL` (add `?sslmode=require` if missing). Never commit `.env`.

Pull a local copy of shared tables for IDE / DuckDB work (writes gitignored Parquet + CSV):

```bash
python scripts/07_pull_render_to_local.py
# → data/processed/render_export/{source,list_entry,...}.parquet + manifest.json
```

Do **not** commit `data/processed/render_export/` (covered by `data/processed/**` in `.gitignore`).

Render free DBs are deleted after ~30 days; for a ~10-week project prefer a paid small plan or upgrade before day 30.

## Week 1 pipeline

1. **Schema** — create Render Postgres, then:
   ```bash
   psql "$DATABASE_URL" -f db/schema.sql
   ```
2. **Google Local (WA)** — download, extract Seattle, push businesses:
   ```bash
   bash scripts/01_download_google_local.sh
   python scripts/02_extract_seattle.py
   python scripts/04_push_businesses.py
   ```
3. **Open data** — download GeoJSON/CSV into `data/raw/opendata/`, then load (see examples in `scripts/03_load_open_data.py`):
   ```bash
   python scripts/03_load_open_data.py data/raw/opendata/play_area.geojson --inspect
   ```
4. **Agree** `docs/labels.md` and fill `docs/team-charter.md`.
5. Track progress with `docs/FIRST_TASKS.md` and later fill `docs/data_summary.md`.

### Catalog links

- Seattle Parks Play Area: catalog.data.gov/dataset/seattle-parks-and-recreation-gis-map-layer-web-services-url-play-area-e568d
- Park Features by PMAID: catalog.data.gov/dataset/park-features-by-pmaid
- Seattle Public Libraries: data-seattlecitygis.opendata.arcgis.com/datasets/SeattleCityGIS::seattle-public-libraries-1

## Week 1 done when

- [ ] All members can open PRs against `main` (no direct pushes)
- [ ] Render DB exists and `db/schema.sql` has been applied
- [ ] `docs/extract_counts.json` committed (counts only)
- [ ] `gl_business` and `list_entry` have rows
- [ ] `docs/labels.md` and `docs/team-charter.md` agreed

## Stack (Week 1)

Python 3 · DuckDB · PyArrow · psycopg · Postgres (Render) · shell + curl for downloads.

No auth app, no local web server in this slice.

## Data sources

- Google Local Data (2021), UCSD McAuley Lab — cite Li et al. 2022 / Yan et al. 2023
- City of Seattle open data (data.seattle.gov, Seattle GIS)

## Git

Branch per task (e.g. `w1-extract-seattle`), open a PR, one teammate reviews before merge. Never commit `.env` or Parquet/raw dumps.
