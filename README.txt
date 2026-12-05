KidTrip Seattle — Team 162 (CSE 6242, Fall 2026)
Weather-aware family outing explorer with learned POI labels

DESCRIPTION
-----------
KidTrip Seattle turns the public Google Local dataset (121K Washington businesses,
16.5M reviews), Seattle open data and a few curated kid lists into a labelled catalogue
of 32,106 family-relevant places (4,648 in Seattle). Each place has an exposure
(indoor / outdoor / mixed), age group, seasonality, accessibility flag and one of nine
category groups (Restaurant, Cafe & sweets, Nature, Physical activity, Recreation,
Sightseeing, Shopping, Tours & rentals, Services). Adult-only venues are removed.

The web explorer (React + FastAPI) lets a parent filter the catalogue (Seattle only or
WA-wide; category group, theme, age, season, indoor/outdoor, accessibility), tick a
shortlist, see it on an embedded Google Map with walking / driving / transit / bicycling
directions, and re-rank results from the live National Weather Service forecast: indoor
places rise to the top when it rains, the heat index is >= 90 F or the wind chill is
<= 20 F (pediatric guidance).

The package contains (a) the explorer, with the prebuilt catalogue and frontend so it runs
immediately, and (b) the numbered data/ML pipeline (scripts/01 ... 30) that produced the
catalogue, plus the evaluation scripts behind the report. See DOC/team162report.pdf.

INSTALLATION
------------
Requirements: Python 3.11+. (Node.js 20+ only if you want to rebuild the frontend.)

  cd CODE
  python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
  pip install -r web/requirements.txt                    # enough for the demo
  # pip install -r requirements.txt                      # only for re-running the pipeline
  cp .env.example .env
  # edit .env and set GOOGLE_MAPS_API_KEY=<your key>
  #   (Maps JavaScript API + Routes API enabled). Without a key everything works
  #   except the map. Never commit .env.

EXECUTION
---------
Demo (uses the shipped data/processed/explorer/*.json and web/frontend/dist):

  cd CODE
  uvicorn web.app:app --port 8000
  # open http://127.0.0.1:8000
  # 1) pick "Seattle only", choose Category = Physical activity, Indoor/outdoor = outdoor
  # 2) tick a few places -> the map shows them; switch walking/driving/transit/bicycling
  # 3) the weather strip shows the live NWS forecast; when it recommends indoor
  #    (rain / heat index >= 90 F / wind chill <= 20 F) indoor places are listed first

Rebuild the frontend (optional):   cd web/frontend && npm install && npm run build

Reproduce the evaluation (needs only the shipped data):
  pip install -r requirements.txt
  python scripts/21_evaluate_labels.py     # label-source comparison, landmark + adult audits
  python scripts/22_evaluate_app.py        # weather formulas/rules, ranking, API latency
  python scripts/28_sample_audit.py && python scripts/28_label_audit.py && python scripts/28_audit_eval.py
  python scripts/29_scenario_eval.py       # scenario ranking benchmark
  python scripts/30_closure_sample.py      # 100-POI closure / staleness sample

Rebuild the catalogue from the raw Google Local dump (multi-GB download; see README.md):
  bash scripts/01_download_google_local.sh
  python scripts/02_extract_seattle.py && python scripts/06_split_wa_seattle_distance.py
  python scripts/27_match_kid_dining.py           # kid-friendly dining gold list -> positives
  python scripts/23_build_relevant_dataset.py     # keep relevant categories once
  python scripts/24_build_review_text.py          # bag of words of ALL reviews per POI (label + family models)
  python scripts/25_build_place_details.py        # offline place-card data (hours, reviews, photos)
  python scripts/26_eda.py                        # exploratory data analysis (eda.json / eda.md)
  # then scripts/08 ... 20 and finally scripts/19 (order listed in README.md)

DEMO
----------
Interactive website is live at https://kidtrip.consen.ai/
