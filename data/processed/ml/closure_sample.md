# Closure / staleness sample

n=100, seed=6242

Offline closed rate: 0.18
Live queried: True, live closed rate: 0.24

```
{
  "n": 100,
  "seed": 6242,
  "offline_place_details": {
    "open": 72,
    "closed": 18,
    "unknown": 10
  },
  "offline_closed_rate": 0.18,
  "catalogue_closed_flag_note": "Explorer build reports ~9% closed flags on the full catalogue; this sample uses place_details status/features.",
  "live_places_api": {
    "OPERATIONAL": 76,
    "CLOSED_TEMPORARILY": 0,
    "CLOSED_PERMANENTLY": 24,
    "NOT_FOUND": 0,
    "error": 0,
    "skipped": 0
  },
  "live_queried": true,
  "live_closed_rate": 0.24
}
```

API key used from env/.env if present; never written to this file. Live validation of top candidates before ranking remains future work.