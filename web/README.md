# KidTrip Seattle — POI Explorer (React + FastAPI)

Local-first family POI explorer: filters (Seattle / WA-wide, theme, age, seasonality, exposure, accessibility), checkbox shortlist, Google Map + transport modes, and NWS weather rules that prefer indoor venues when rain / heat index ≥ 90°F / wind chill ≤ 20°F.

## Prerequisites

- Python 3.11+ with project `.venv`
- Node.js 20+ (for Vite/React)
- Google Maps API key with **Maps JavaScript API** + **Routes API** enabled (the legacy Directions API is not available to new projects)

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
