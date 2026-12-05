"""Estimate catalogue staleness on a random sample of 100 Seattle POIs.

Uses the offline place_details status field when present, and optionally the
live Google Places API (New) when GOOGLE_MAPS_API_KEY is set in the environment
or project .env. The key is never printed or written to outputs.

Writes:
  data/processed/ml/closure_sample.json
  data/processed/ml/closure_sample.md
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ML = ROOT / "data" / "processed" / "ml"
EXP = ROOT / "data" / "processed" / "explorer"
SEED = 6242
N = 100


def load_key() -> str:
    key = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
    if key:
        return key
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if line.startswith("GOOGLE_MAPS_API_KEY="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def places_search(name: str, lat: float, lon: float, key: str) -> dict | None:
    """Places API (New) text search; returns businessStatus if found."""
    payload = {
        "textQuery": name,
        "locationBias": {
            "circle": {"center": {"latitude": lat, "longitude": lon}, "radius": 200.0}
        },
        "pageSize": 1,
    }
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": key,
        "X-Goog-FieldMask": "places.displayName,places.businessStatus,places.id",
    }
    try:
        import requests

        resp = requests.post(
            "https://places.googleapis.com/v1/places:searchText",
            json=payload,
            headers=headers,
            timeout=15,
        )
        if resp.status_code >= 400:
            return {"error": f"HTTP {resp.status_code}"}
        data = resp.json()
    except Exception:
        body = json.dumps(payload).encode()
        req = urllib.request.Request(
            "https://places.googleapis.com/v1/places:searchText",
            data=body,
            headers=headers,
            method="POST",
        )
        try:
            import ssl

            ctx = ssl.create_default_context()
            with urllib.request.urlopen(req, timeout=15, context=ctx) as resp:
                data = json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            return {"error": f"HTTP {e.code}"}
        except Exception as e:
            return {"error": type(e).__name__}
    places = data.get("places") or []
    if not places:
        return {"businessStatus": "NOT_FOUND"}
    return {"businessStatus": places[0].get("businessStatus")}


def main() -> None:
    rng = np.random.default_rng(SEED)
    df = pd.read_parquet(EXP / "pois.parquet")
    df = df[df["region"] == "seattle"].copy()
    idx = rng.choice(df.index.to_numpy(), size=min(N, len(df)), replace=False)
    sample = df.loc[idx]

    import gzip

    with gzip.open(EXP / "place_details.json.gz") as f:
        details = json.load(f)

    offline = {"open": 0, "closed": 0, "unknown": 0}
    rows = []
    for r in sample.itertuples():
        d = details.get(str(r.gmap_id)) or {}
        st = d.get("status")
        # Dataset sometimes encodes closed in features / status strings.
        feats = " ".join(d.get("features") or []).lower()
        closed_hint = False
        if isinstance(st, str) and "close" in st.lower():
            closed_hint = True
        if "permanently closed" in feats or "temporarily closed" in feats:
            closed_hint = True
        if closed_hint:
            offline["closed"] += 1
            label = "closed"
        elif st is None and not feats:
            offline["unknown"] += 1
            label = "unknown"
        else:
            offline["open"] += 1
            label = "open_or_unflagged"
        rows.append(
            {
                "gmap_id": str(r.gmap_id),
                "name": r.name,
                "offline_status": label,
                "dataset_status": st,
            }
        )

    key = load_key()
    live = {"OPERATIONAL": 0, "CLOSED_TEMPORARILY": 0, "CLOSED_PERMANENTLY": 0, "NOT_FOUND": 0, "error": 0, "skipped": 0}
    if key:
        for i, r in enumerate(sample.itertuples()):
            res = places_search(str(r.name), float(r.lat), float(r.lon), key)
            rows[i]["live"] = res
            st = (res or {}).get("businessStatus")
            if (res or {}).get("error"):
                live["error"] += 1
            elif st in live:
                live[st] += 1
            elif st is None:
                live["NOT_FOUND"] += 1
            else:
                live[st] = live.get(st, 0) + 1
    else:
        live["skipped"] = N

    n = len(sample)
    out = {
        "n": n,
        "seed": SEED,
        "offline_place_details": offline,
        "offline_closed_rate": round(offline["closed"] / n, 3),
        "catalogue_closed_flag_note": "Explorer build reports ~9% closed flags on the full catalogue; this sample uses place_details status/features.",
        "live_places_api": live,
        "live_queried": bool(key),
        "live_closed_rate": None
        if not key
        else round((live.get("CLOSED_PERMANENTLY", 0) + live.get("CLOSED_TEMPORARILY", 0)) / max(n - live.get("error", 0), 1), 3),
        "note": "API key used from env/.env if present; never written to this file. Live validation of top candidates before ranking remains future work.",
    }
    # Do not store live matched names to keep output small / avoid accidental PII dumps of key material.
    (ML / "closure_sample.json").write_text(json.dumps(out, indent=2))
    md = [
        "# Closure / staleness sample",
        "",
        f"n={n}, seed={SEED}",
        "",
        f"Offline closed rate: {out['offline_closed_rate']}",
        f"Live queried: {out['live_queried']}, live closed rate: {out['live_closed_rate']}",
        "",
        "```",
        json.dumps({k: out[k] for k in out if k != "note"}, indent=2),
        "```",
        "",
        out["note"],
    ]
    (ML / "closure_sample.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
