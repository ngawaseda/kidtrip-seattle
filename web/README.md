# KidTrip Seattle — POI Explorer (React + FastAPI)

Local-first family POI explorer: filters (Seattle / WA-wide, theme, age, seasonality, exposure, accessibility), checkbox shortlist, Google Map + transport modes, and NWS weather rules that prefer indoor venues when the chance of rain, snow, storm or similar is ≥ 50%, heat index ≥ 90°F or wind chill ≤ 20°F.

Layout: sort/filters : results : map = 2 : 3 : 5. The page scrolls as one when the pointer is on the background; a card scrolls on its own when the pointer is on it. Theme: orange `#FE5D26` page, dark-green cards, mint `#90DCCA`, amber `#F5C46B`, coral `#E65747`. The result list is paged (First / Previous / Next / Last, 10, 20 or 50 per page, the choice is remembered). The weather card shows the current conditions and the NWS 7-day forecast; click a day to re-rank the list with that day's rule (`GET /api/weather` returns a `daily` list, cached for 5 minutes).

Evaluation extras (repo root): `python scripts/28_sample_audit.py && python scripts/28_label_audit.py && python scripts/28_audit_eval.py`, `python scripts/29_scenario_eval.py`, `python scripts/30_closure_sample.py` write under `data/processed/ml/`.

## Prerequisites

- Python 3.11+ with project `.venv`
- Node.js 20+ (for Vite/React)
- Google Maps API key with **Maps JavaScript API**, **Routes API** and **Places API (New)** enabled (the legacy Directions API is not available to new projects)

## Secrets

1. Copy [`.env.example`](../.env.example) → `.env` at the **repo root** (already gitignored).
2. Set `GOOGLE_MAPS_API_KEY=...` (never commit this value; never put it in React source).
3. In Google Cloud Console, **restrict** the key to those APIs and HTTP referrers `http://localhost:5173/*`, `http://localhost:8000/*`, and your public host.
4. If the key was ever pasted into chat or a ticket, **rotate** it.

The React app loads the key only from `GET /api/config` at runtime.

## Data prep

```bash
# from repo root
.venv/bin/python scripts/19_build_explorer_pois.py
```

Writes `data/processed/explorer/pois_seattle.json`, `pois_wa.json`, `pois.parquet`.

## Place card (photos, reviews, info)

Click a list row or a map marker to open one place card on the map (one at a time; **X**, **Esc** or another
place replaces it). Details are fetched **on demand** when the card opens:

1. **Google Places (live)** - `Place.searchByText` near the place's coordinates; accepted only if the name and
   location match. Gives photos, recent reviews, opening hours, phone, website. Results are kept in memory for
   the session only (Google terms: do not store Places content). Each card open is one billable request.
2. **Offline fallback** - `GET /api/place/{gmap_id}` serves `data/processed/explorer/place_details.json.gz`
   (built by `python scripts/25_build_place_details.py`): address, hours, amenities, 4 review snippets and
   reviewer photos from the Google Local dataset (2010-2021). Used when Google has no matching listing, the
   Places API is not enabled for the key, or the request fails. The card says which source it shows.

The labels under the place name (exposure, age, season, theme, rating, distance) are the same as in the list.
Duplicate Google listings of one place are merged (script 19): the card shows the pooled reviews, photos and rating. About 9% of the places are flagged permanently/temporarily closed in the dataset; the card shows a badge.

## Local development

```bash
# terminal 1 — API
.venv/bin/pip install -r web/requirements.txt
.venv/bin/uvicorn web.app:app --reload --port 8000

# terminal 2 — React
cd web/frontend
npm install
npm run dev
```

Open **http://localhost:5173** (Vite proxies `/api` → `:8000`).

## Production build (your server)

On your laptop:

```bash
cd web/frontend && npm run build
```

Copy to the server:

- `web/` (including `frontend/dist/`)
- `data/processed/explorer/`
- `web/requirements.txt` + a venv with those deps
- server-only `.env` with `GOOGLE_MAPS_API_KEY` (and optional `DATABASE_URL`)

On the server (repo root as cwd):

```bash
uvicorn web.app:app --host 0.0.0.0 --port 8000
```

FastAPI serves the SPA from `web/frontend/dist` and the `/api/*` routes. Put nginx/Caddy in front if you want TLS / port 80.

Add your public site origin to the Maps key referrer allowlist.
