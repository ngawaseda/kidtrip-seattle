# Data size summary

Fill this after the Week 1–2 extracts (for the progress report).

| Source | Rows | Disk | Notes | Retrieved |
|---|---|---|---|---|
| Google Local WA meta (raw) | | | | |
| Google Local WA reviews (raw) | | | | |
| Seattle businesses (parquet) | | | from `extract_counts.json` | |
| Seattle reviews (parquet) | | | local only; not in Render | |
| `gl_business` (Render) | 0 | | | |
| `list_entry` by `source_id` | **1229** | | see breakdown below | 2026-10-20 |
| Matched venues (Week 2+) | | | | |
| Labels by type (Week 3+) | | | | |

## Track 1 open-data load (Render `list_entry`)

| `source_id` | Rows | Notes |
|---|---:|---|
| `seattle_parks_play_area` | 158 | GeoJSON play areas |
| `seattle_park_features_pmaid` | 1044 | CSV features (no lat/lon; key includes PMAID) |
| `spl_branches` | 27 | Library branch points |
| **Total** | **1229** | Idempotent upsert via `03_load_open_data.py --from-allowlist` |

Allowlist: `data/allowlist/seattle_kid_sources.yaml` (40 verified sources as of 2026-10-20).
