# KidTrip Seattle

Weather-aware family outing planner for Seattle and Washington State — **CSE 6242 Fall 2026, Team 162**.

## Project aim

Parents planning a day out with children want answers to questions that Google Maps does not
answer well:

- Which places are actually **for kids** (and which are adult-only: bars, cannabis, casinos, …)?
- Is it **indoor, outdoor, or mixed**, so I can swap plans when it rains?
- What **age group** is it for — preschoolers, children, youth/teens, or mixed?
- Is it a **summer-only** or **winter** activity, or fine year-round?
- Is it **wheelchair / stroller friendly**, near transit, with parking?
- And, right now, **what does the weather say?** Pediatric guidance is to keep children indoors
  when the heat index is ≥ 90 °F (32 °C) or the wind chill is ≤ 20 °F (−6.5 °C).

KidTrip Seattle builds a labelled catalogue of family POIs from the public **Google Local (UCSD)**
dataset plus Seattle open data and curated parenting lists, then serves it in an interactive
explorer that filters by those labels, lets you pick a shortlist, plots it on Google Maps with
walking / driving / transit / bicycling directions, and re-ranks results using a live weather
forecast.

## Pipeline at a glance

```
 ┌──────────────┐  ┌───────────────┐  ┌────────────────┐
 │ Google Local │  │ Seattle open  │  │ Curated lists  │
 │ WA (UCSD)    │  │ data (parks,  │  │ (VisitSeattle, │
 │ meta+reviews │  │ play equip.,  │  │ ParentMap, …)  │
 └──────┬───────┘  │ libraries)    │  └───────┬────────┘
        │          └──────┬────────┘          │ scrape + match to gmap_id
        ▼                 ▼                   ▼
  1 Extract / split   2 Load to Postgres   3 Seed labels
  Seattle vs Outside  (Render, shared)     (age, exposure, season, theme)
        │                                     │
        └──────────────┬──────────────────────┘
                       ▼
        4 Family-friendly scoring + 21+ cleaning (adult_only)
                       ▼
        5 Label classifiers (exposure / age / seasonality / accessibility)
                       ▼
        6 Classify ALL 121k POIs  →  poi_label_predictions
                       ▼
        7 Explorer dataset (drop adult-only, keep family-relevant categories,
          cluster into 9 category groups)
                       ▼
        8 Web app: React + FastAPI + Google Maps + NWS weather rules
```

### Stage-by-stage

| # | Stage | Scripts | Main outputs (`data/processed/…`) |
|---|---|---|---|
| 0 | Smoke check | `00_smoke_check.py` | – |
| 1 | **Download & extract.** Google Local WA metadata/reviews; Seattle subset (address + bounding box); split into Seattle vs Outside with distance to the Seattle border | `01_download_google_local.sh`, `02_extract_seattle.py`, `06_split_wa_seattle_distance.py` | `Seattle_WA.json.gz` (15,168), `Outside_Seattle_WA.json.gz` (106,136), `seattle_business.parquet`, `seattle_review.parquet` (local only) |
| 2 | **Shared DB.** Schema, Seattle open data (play areas, park features, libraries), source catalogue, businesses → Render Postgres; pull back a local copy | `db/schema.sql`, `03_load_open_data.py`, `04_push_businesses.py`, `05_load_source_catalog.py`, `07_pull_render_to_local.py`, `db/migrate_venue_label_types.sql` | `render_export/*.parquet|csv` |
| 3 | **Seeds.** Hand-curated and scraped gold labels, matched to `gmap_id` by name + address | `10_curate_seattleattractions_labels.py`, `11_scrape_seed_list_pages.py`, `12_ingest_play_equipment_ages.py`, `27_match_kid_dining.py` (kid-friendly dining gold list), `scrape_seattleattractions.py` | `ml/seed_*.csv` (incl. `seed_kid_dining.csv`), `raw/scrapes/**` |
| 4 | **Family-friendly scoring & adult filter.** Unsupervised + supervised family scores (name + category + all-review TF-IDF; kid-dining gold positives); city/state 21+ lists cleaned into hard negatives | `08_family_friendly_models.py`, `09_clean_21plus_negatives.py` | `ml/predictions.csv`, `ml/seed_negatives_21plus.csv`, `ml/report.md` |
| 5 | **Label rules & classifiers.** Category → default labels; TF-IDF + LogisticRegression for exposure / age / theme; seasonality rules; accessibility from Google `MISC` + list text | `label_rules.py`, `13_build_category_defaults.py`, `14_train_label_classifiers.py`, `15_assign_seasonality.py`, `16_accessibility_from_misc.py`, `17_export_venue_labels.py` | `ml/category_label_defaults.csv`, `ml/models/*.joblib`, `ml/venue_{seasonality,accessibility}.csv`, `ml/venue_labels_export.csv` |
| 6 | **Classify all POIs** (Seattle + Outside). Priority: seed override → category default → ML model → keyword rule | `18_classify_all_pois.py` | `ml/poi_label_predictions.{parquet,csv.gz}`, `ml/poi_label_predictions_report.md` |
| 7 | **Explorer dataset.** Join labels + coordinates + accessibility; exclude `adult_only`; keep only family/leisure-relevant categories (core attractions + all dining; gold dining places always kept); merge duplicate listings; cluster 513 categories into 9 groups | `19_build_explorer_pois.py`, `20_build_category_groups.py` | `explorer/pois_seattle.json` (4,648), `explorer/pois_wa.json` (27,458 outside Seattle; 32,106 total), `explorer/category_groups.tsv` |
| 8 | **Web app** | `web/` | – |
| 9 | **Evaluation & EDA.** Independent audit, scenario benchmark, closure sample; label-source comparison; weather checks; EDA | `21_evaluate_labels.py`, `22_evaluate_app.py`, `26_eda.py`, `28_sample_audit.py`, `28_label_audit.py`, `28_audit_eval.py`, `29_scenario_eval.py`, `30_closure_sample.py` | `ml/label_eval.*`, `ml/app_eval.*`, `ml/eda.*`, `ml/audit_*`, `ml/scenario_*`, `ml/closure_sample.*` |

Scripts are numbered in run order; each docstring lists its inputs and outputs.

**Relevant-category filter (applied once).** `scripts/23_build_relevant_dataset.py` keeps only POIs
with at least one category in `data/processed/explorer/relevant_categories.tsv` (core attractions +
all dining; 34,986 of 121,304 WA businesses after keeping three gold taprooms) and writes the
result to `data/processed/relevant/` (`Seattle_WA.json.gz`, `Outside_Seattle_WA.json.gz`, filtered
`seed_*.csv`). Only that filtered dataset is pushed to GitHub, and `08`, `14`, `18`, `19`, `21` read
it directly — retraining never re-filters. Re-run `23` only if `relevant_categories.tsv` or the full
extracts change (the full extracts stay local). Pass `--all-categories` to `18` to use the full
local extracts instead.

**Review text as ML features (all reviews).** `scripts/24_build_review_text.py` streams the raw review dump
twice (~4 min): it fits a 6,000-term unigram + bigram vocabulary, then turns **every** text review of every
relevant POI (4.12M reviews, 34,225 of 34,986 POIs) into term counts summed per business, plus review-keyword
hit counts (indoor/outdoor, age bands, seasons). Nothing is truncated or sampled for modeling. The output is
`data/processed/relevant/review_bow.npz` (~32 MB), `review_vocab.json` and `review_stats.parquet`
(committed); `scripts/review_features.py` exposes it as a TF-IDF block (`ReviewTfidf`) next to the
name/category TF-IDF. `18_classify_all_pois.py` adds the block to a task's model only if seed-CV macro-F1
improves by ≥ 0.03 (currently **seasonality** only: .47 → .54; exposure .56 → .56 and age .41 → .40 stay on name +
categories) and uses the summed review keyword hits (`label_rules.review_signals_from_hits`) as a fallback
for exposure. `08_family_friendly_models.py` clusters and classifies on the same all-review features.
Use `--no-reviews` for the name + category baseline and `--review-keywords` to change which tasks may use
review keywords. Labels that came from review keywords have origin `review_keyword`.

**Kid-friendly dining gold labels.** `project files/kid_friendly_dining_wa.csv` (96 restaurants / cafes /
family taprooms from ParentMap, Seattle's Child, The Infatuation, Kid Friendly Seattle, ...; sources in
`project files/kid-friendly-dining-sources.md`) is matched to Google businesses by
`scripts/27_match_kid_dining.py` (58 rows -> 60 businesses; `data/processed/ml/seed_kid_dining.csv`, unmatched rows in
`seed_kid_dining_unmatched.csv`). They are **positives** for the family-friendliness models in `08` (override
category and 21+ negatives, sample weight 10), are kept in the relevant dataset (`23`) and in the catalogue
(`19`) even when Google lists a bar / brewery category ("kid-friendly, serves alcohol"), and `08` reports the
held-out recall on them (`metrics.json` -> `kid_dining_holdout`).

**Models.** `18_classify_all_pois.py` owns `ml/models/{exposure,age_group,seasonality}.joblib` (+
`manifest.json`; a mismatching manifest forces a retrain). `14_train_label_classifiers.py` writes its
CV-experiment models to `ml/models/label_seed/`, so the two never overwrite each other. Before/after metrics:
`data/processed/ml/comparison_before_after_category_filter.md`.

### Label scheme

Defined in [`docs/labels.md`](docs/labels.md): activity themes, **age group**
(`preschoolers` / `children` / `youth` / `mixed_age`), **exposure** (`indoor` / `outdoor` /
`mixed`), **seasonality** (`summer` / `winter` / `yearround`; ambiguous `seasonal_other` is shown as year-round),
**accessibility** flags, and `adult_only`.

Seed-set macro-F1: the text classifiers alone score exposure 0.56, age 0.41, seasonality 0.47
(0.54 with review text); the full cascade (seed → category default → model → keyword) scores
exposure 0.86, age 0.39, seasonality 0.52 — labels outside the seed lists lean heavily on category defaults, so treat
them as best-effort (see `data/processed/ml/poi_label_predictions_report.md`).

### Category groups

The explorer's *Category* filter uses 9 groups built by `scripts/20_build_category_groups.py`
(edit the `EXACT` / `RULES` lists there to move a category):

`Restaurant` · `Cafe & sweets` · `Nature` · `Physical activity` · `Recreation` ·
`Sightseeing` · `Shopping` · `Tours & rentals` · `Services`

Full mapping: `data/processed/explorer/category_groups.tsv`.

## The web app (`web/`)

- **Backend** — FastAPI (`web/app.py`): `/api/pois`, `/api/config`, `/api/weather`, `/api/health`.
  Weather comes from the keyless **NWS** hourly and 7-day forecasts (cached 5 minutes); heat index
  (Rothfusz) and wind chill are computed server-side. `recommend_indoor` is raised when the chance of
  rain, snow, storm or similar is ≥ 50%, the heat index is ≥ 90 °F or the wind chill is ≤ 20 °F. The
  response carries today's conditions plus a `daily` list with the same rule applied to each of the next 7 days.
- **Frontend** — Vite + React + TypeScript: scope (Seattle only / WA-wide), name search,
  multi-select dropdowns (category group, theme, age, seasonality, indoor/outdoor,
  accessibility), checkbox shortlist, and a Google Map with route modes. Three columns in a
  2 : 3 : 5 ratio (filters : results : map). The result list is paged (First / Previous / Next / Last;
  10, 20 or 50 per page, remembered). The weather card shows the 7-day forecast; clicking a day
  re-ranks the list with that day's rule (indoor first when unsafe outside; soft season penalty).
  The page scrolls as a whole when the pointer is on the background and a single card scrolls when
  the pointer is on it. Palette: orange background `#FE5D26` with dark-green cards, mint `#90DCCA`,
  amber `#F5C46B`, coral `#E65747`.
- **Secrets** — `GOOGLE_MAPS_API_KEY` lives only in the git-ignored `.env`, is served to the
  browser through `/api/config`, and must be restricted (APIs + HTTP referrers) in Google Cloud.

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
3. **Open data (Track 1 P0)** — allowlisted sources in `data/allowlist/`; download + upsert:
   ```bash
   python scripts/06_validate_allowlist.py
   python scripts/03_load_open_data.py --from-allowlist --download --dry-run
   python scripts/03_load_open_data.py --from-allowlist --download
   ```
   Or inspect a local file: `python scripts/03_load_open_data.py data/raw/opendata/play_area.geojson --inspect`
4. **HTML allowlist scraper (skeleton)** — robots + rate limit + cache under `data/raw/scrapes/`:
   ```bash
   python scripts/05_scrape_allowlist.py --list
   python scripts/05_scrape_allowlist.py --source-id visit_seattle_top10_family --dry-run
   ```
5. **Agree** `docs/labels.md` and fill `docs/team-charter.md`.
6. Track progress with `docs/FIRST_TASKS.md` and `docs/data_summary.md`.

### Catalog links (P0)

- Seattle Parks Play Area: https://catalog.data.gov/dataset/play-area
- Park Features by PMAID: https://catalog.data.gov/dataset/park-features-by-pmaid
- Seattle Public Libraries: https://data-seattlecitygis.opendata.arcgis.com/datasets/SeattleCityGIS::seattle-public-libraries-1

Full allowlist (official + blog seeds): `data/allowlist/seattle_kid_sources.yaml`.
Run and deploy instructions: [`web/README.md`](web/README.md). Quick version:

```bash
# one-time
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install -r web/requirements.txt
cp .env.example .env            # add GOOGLE_MAPS_API_KEY (and DATABASE_URL if you use Render)
cd web/frontend && npm install && npm run build && cd ../..

# run
uvicorn web.app:app --port 8000     # → http://127.0.0.1:8000
```

## Quick start (data pipeline)

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # DATABASE_URL (Render), GOOGLE_MAPS_API_KEY
python scripts/00_smoke_check.py   # no network, no DB
```

Rebuilding from scratch (the committed `data/processed/` already contains every output, so you
only need this to regenerate):

```bash
bash scripts/01_download_google_local.sh        # multi-GB; not committed
python scripts/02_extract_seattle.py
python scripts/06_split_wa_seattle_distance.py
python scripts/09_clean_21plus_negatives.py
python scripts/08_family_friendly_models.py
python scripts/10_curate_seattleattractions_labels.py
python scripts/11_scrape_seed_list_pages.py
python scripts/12_ingest_play_equipment_ages.py
python scripts/13_build_category_defaults.py
python scripts/27_match_kid_dining.py         # kid-friendly dining gold list -> Google businesses (positives)
python scripts/23_build_relevant_dataset.py   # filter once -> data/processed/relevant/
python scripts/24_build_review_text.py        # bag of words of ALL reviews per POI (needs the raw review dump)
python scripts/25_build_place_details.py      # offline place-card data for the explorer (needs the raw review dump)
python scripts/26_eda.py                       # exploratory data analysis -> data/processed/ml/eda.json, eda.md
python scripts/14_train_label_classifiers.py
python scripts/15_assign_seasonality.py
python scripts/16_accessibility_from_misc.py
python scripts/17_export_venue_labels.py
python scripts/18_classify_all_pois.py
python scripts/20_build_category_groups.py
python scripts/19_build_explorer_pois.py
```

(Database steps — `db/schema.sql`, `03`, `04`, `05`, `07` — need `DATABASE_URL`; see below.)

## Where data lives

| Data | Where | In Git? |
|---|---|---|
| Raw Google Local dumps (GB) | `data/raw/google_local/` | no — `01_download_google_local.sh` |
| Seattle review text corpus (~210 MB) | `data/processed/seattle_review.parquet` | no — GitHub 100 MB limit; rebuild with `02_extract_seattle.py` |
| Relevant-category business metadata + seeds (filtered once) | `data/processed/relevant/` | yes |
| Full Seattle / Outside WA business extracts (unfiltered) | `data/processed/*_WA.json.gz` | no — rebuild with `06_split_wa_seattle_distance.py` |
| Seattle business table | `data/processed/seattle_business.parquet` | yes |
| Open data, 21+ lists, scraped list pages | `data/raw/opendata/`, `data/raw/21plus_*.csv`, `data/raw/scrapes/` | yes |
| Seeds, models, predictions, reports | `data/processed/ml/` | yes |
| Explorer dataset + category groups | `data/processed/explorer/` | yes |
| Render DB export | `data/processed/render_export/` | yes |
| Shared business / list / label tables | Render Postgres via `DATABASE_URL` | – |
| Secrets | `.env` | **never** |

Shared DB host: Render Postgres in Oregon (database `kidtrip_sea`). Paste the External Database
URL into `.env` as `DATABASE_URL` (add `?sslmode=require`). Render free DBs expire after ~30 days.
Apply the schema with `psql "$DATABASE_URL" -f db/schema.sql` (and
`db/migrate_venue_label_types.sql` for the extra label types).

## Repository layout

```
db/            Postgres schema + migrations
scripts/       numbered pipeline scripts (00 … 27) and shared helpers (label_rules.py, lib/)
data/raw/      downloads, open data, scraped pages, 21+ lists
data/processed extracts, ML seeds/models/predictions, explorer dataset, Render export
docs/          label scheme, team charter, task list, data summary
project files/ scoping notes: child-friendly POI sources, data inventory, Seattle datasets
web/           FastAPI app + React frontend
```

## Data sources

- **Google Local Data (2021)**, UCSD McAuley Lab — Washington business metadata and reviews.
- **Seattle open data** — Parks Play Area, Park Features by PMAID, Play Equipment (age design),
  Seattle Public Libraries.
- **Curated lists** — Visit Seattle family list, kid-friendly dining list (`project files/kid_friendly_dining_wa.csv`), seattleattractions.com, ParentMap, Vibemap,
  LA Parent, Fox in a Box teen lists (see `project files/kid-poi-source-catalog (1).md`).
- **21+ lists** — city / state business licence data (alcohol, tobacco, cannabis) used only as
  negative seeds.
- **National Weather Service** (api.weather.gov) — hourly forecast.

The Google Local data is for academic use under its original terms; keep this repository private.

## Results at a glance

Full write-up: [`docs/report/team162report.pdf`](docs/report/team162report.pdf) (source:
`team162report.tex`). Headline findings (details and caveats in the report, Sec. 4–7):

- **Catalogue:** 32,106 family-relevant POIs (4,648 in Seattle) after the relevant-category,
  adult-only and duplicate filters; 9 category groups.
- **Labels:** a cascade of seeds → category defaults → TF-IDF + logistic regression → keywords reaches
  macro-F1 ≈ 0.86 for exposure and ≈ 0.52 for seasonality on curated seeds, but only ≈ 0.4 for age
  group (preschool / children have ≤ 23 seeds). ~78% of POIs inherit a category default.
- **Adult filter:** plain substring matching silently removed family attractions (e.g. the Space
  Needle via a secondary *Wine bar* category); word-boundary matching + primary-category logic fixes it.
- **Family-friendliness:** supervised models train on gold labels with those POIs' review bags of words (TF-IDF); unsupervised models (lexicon, k-means, GMM, NMF) use review text without labels. Category rules alone would waste that review signal. Seed-CV F1 is high but held-out recall on 60 kid-friendly restaurants is 40–45% (LR / SVC).
- **Weather rules:** heat-index and wind-chill formulas match NWS charts within 1 °F; unsafe weather
  (precip chance ≥ 50%, heat index ≥ 90 °F, wind chill ≤ 20 °F) moves indoor POIs to the top of the list
  (correctness check: top-10 indoor 40% → 100%). The 7-day card applies the same rules per day.
- **Independent audit & scenarios:** scripts `28`–`30` rebuild an audit of 150 held-out Seattle POIs
  (hybrid exposure macro-F1 ≈ .54; age ≈ .19), a 14-scenario ranking benchmark (filters/weather beat
  rating/distance baselines under an author rubric), and a 100-POI closure sample (≈24% permanently closed live).
- **Limitations:** seed-CV F1 is an upper bound (circular); single-author audit/rubric; age mostly `mixed_age`;
  family score unused in ranking; no parent user study; accessibility data only for Seattle.

Reproduce the numbers with:
`python scripts/21_evaluate_labels.py`, `python scripts/22_evaluate_app.py`,
`python scripts/26_eda.py`, then the review-driven suite
`python scripts/28_sample_audit.py && python scripts/28_label_audit.py && python scripts/28_audit_eval.py`,
`python scripts/29_scenario_eval.py`, and `python scripts/30_closure_sample.py`
(outputs under `data/processed/ml/audit_*`, `scenario_*`, `closure_sample.*`, `count_reconciliation.json`).

## Course submission (`team162final.zip`)

`bash scripts/package_final.sh` builds the archive required by the course (needs `web/frontend/dist`
built and `docs/report/team162report.pdf`): `README.txt` (user guide: description, installation,
execution, optional demo-video URL), `DOC/` (report PDF; add `team162poster.pdf` at
`docs/report/team162poster.pdf` first; the poster source is `docs/poster/team162poster.tex`, build it with
`pdflatex` twice, and `docs/poster/shots/capture.py` re-takes its explorer screenshots) and `CODE/` (scripts, web app with prebuilt frontend, DB
schema, and only the data needed to run the demo and the evaluation). `README.txt` is the concise
user guide; this file is the full project description.

## Team rules & status

Work through pull requests against `main` (no direct pushes). See
[`docs/team-charter.md`](docs/team-charter.md), [`docs/FIRST_TASKS.md`](docs/FIRST_TASKS.md) and
[`docs/data_summary.md`](docs/data_summary.md).

## Stack

Python 3 · pandas / scikit-learn / DuckDB / PyArrow · psycopg · Postgres (Render) ·
FastAPI + httpx · React 19 + TypeScript + Vite · `@vis.gl/react-google-maps` · NWS API.
