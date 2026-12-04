"""Evaluate the web app's weather rules and API performance.

  A1  Heat index / wind chill vs NWS reference chart values
  A2  Rule behaviour on scenarios (rain / heat / cold / calm)
  A3  Effect of weather on ranking (share of indoor POIs in top-10, same scoring as the UI)
  A4  API latency and payload size (in-process FastAPI TestClient; no network)

Outputs: data/processed/ml/app_eval.json, app_eval.md
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "data" / "processed" / "ml"

from web import app as webapp  # noqa: E402

# NWS reference values (heat index chart / wind chill chart), degrees F
HEAT_REF = [(90, 70, 105), (90, 50, 95), (95, 50, 105), (100, 40, 109), (85, 60, 90)]
CHILL_REF = [(30, 15, 19), (20, 10, 9), (40, 10, 34), (10, 20, -9), (0, 15, -19)]

SCENARIOS = [
    ("clear mild", dict(temp_f=65, precip_prob=5, short_forecast="Sunny", wind_mph=5, humidity=50), False),
    ("rain likely", dict(temp_f=50, precip_prob=80, short_forecast="Rain", wind_mph=8, humidity=90), True),
    ("light-rain chance 37% (below 50%)", dict(temp_f=46, precip_prob=37, short_forecast="Chance Light Rain", wind_mph=5, humidity=80), False),
    ("hot humid (HI>=90)", dict(temp_f=92, precip_prob=0, short_forecast="Sunny", wind_mph=3, humidity=60), True),
    ("hot dry (HI<90)", dict(temp_f=88, precip_prob=0, short_forecast="Sunny", wind_mph=5, humidity=20), False),
    ("bitter wind chill", dict(temp_f=22, precip_prob=0, short_forecast="Clear", wind_mph=20, humidity=60), True),
    ("cold but calm", dict(temp_f=30, precip_prob=0, short_forecast="Clear", wind_mph=2, humidity=60), False),
]


def a1() -> dict:
    heat = [(t, rh, ref, round(webapp.heat_index_f(t, rh), 1)) for t, rh, ref in HEAT_REF]
    chill = [(t, v, ref, round(webapp.wind_chill_f(t, v), 1)) for t, v, ref in CHILL_REF]
    return {
        "heat": [{"T": t, "RH": rh, "nws": ref, "ours": got, "abs_err": round(abs(got - ref), 1)} for t, rh, ref, got in heat],
        "chill": [{"T": t, "wind": v, "nws": ref, "ours": got, "abs_err": round(abs(got - ref), 1)} for t, v, ref, got in chill],
        "max_abs_err_heat": max(abs(g - r) for _, _, r, g in heat),
        "max_abs_err_chill": max(abs(g - r) for _, _, r, g in chill),
    }


def a2() -> list[dict]:
    rows = []
    for name, kw, expect in SCENARIOS:
        r = webapp.weather_rules(**kw)
        rows.append({
            "scenario": name, "expected_indoor": expect, "got_indoor": r["recommend_indoor"],
            "ok": r["recommend_indoor"] == expect, "heat_index": r["heat_index_f"], "wind_chill": r["wind_chill_f"],
        })
    return rows


def a2b() -> list[dict]:
    """7-day strip: day/night periods -> one entry per date, with that day's indoor rule."""
    def per(name, start, day, t, prob, wind, text):
        return {"name": name, "startTime": start, "isDaytime": day, "temperature": t, "temperatureUnit": "F",
                "probabilityOfPrecipitation": {"value": prob}, "windSpeed": wind, "shortForecast": text}
    periods = [
        per("Tonight", "2026-12-04T18:00:00-08:00", False, 41, 60, "5 mph", "Rain Likely"),      # today: night only
        per("Saturday", "2026-12-05T06:00:00-08:00", True, 49, 20, "5 to 10 mph", "Mostly Cloudy"),
        per("Saturday Night", "2026-12-05T18:00:00-08:00", False, 38, 30, "5 mph", "Chance Light Rain"),
        per("Sunday", "2026-12-06T06:00:00-08:00", True, 50, 70, "10 mph", "Rain"),               # last day: no night
    ]
    got = {d["date"]: d for d in webapp.build_daily(periods, [])}
    want = [("2026-12-04", True, 60), ("2026-12-05", False, 30), ("2026-12-06", True, 70)]
    return [{"date": d, "expected_indoor": e, "got_indoor": got[d]["recommend_indoor"],
             "precip_max": got[d]["precip_prob"], "expected_precip_max": pm, "low_f": got[d]["low_f"],
             "ok": got[d]["recommend_indoor"] == e and got[d]["precip_prob"] == pm} for d, e, pm in want]


def a3() -> dict:
    pois = webapp.load_pois("seattle")
    rank = {"indoor": 0, "mixed": 1, "outdoor": 2}
    # same ordering as web/frontend/src/lib/recommend.ts sortForWeather (exposure first when unsafe)
    base = sorted(pois, key=lambda p: -(p.get("avg_rating") or 0))[:10]
    wx = sorted(pois, key=lambda p: (rank.get(p["exposure"], 9), -(p.get("avg_rating") or 0)))[:10]
    share = lambda xs: round(sum(p["exposure"] == "indoor" for p in xs) / len(xs), 2)  # noqa: E731
    all_share = round(sum(p["exposure"] == "indoor" for p in pois) / len(pois), 3)
    return {
        "n_pois": len(pois), "indoor_share_all": all_share,
        "indoor_share_top10_default": share(base), "indoor_share_top10_unsafe_weather": share(wx),
    }


def a4() -> dict:
    from fastapi.testclient import TestClient

    c = TestClient(webapp.app)
    out = {}
    for scope in ("seattle", "wa"):
        ts, size = [], 0
        for i in range(6):
            t0 = time.perf_counter()
            r = c.get(f"/api/pois?scope={scope}")
            ts.append((time.perf_counter() - t0) * 1000)
            size = len(r.content)
        out[scope] = {
            "first_ms": round(ts[0], 1), "warm_median_ms": round(statistics.median(ts[1:]), 1),
            "payload_mb": round(size / 1e6, 2), "n": r.json()["n"],
        }
    return out


def main() -> None:
    res = {"A1_formulas": a1(), "A2_rules": a2(), "A2b_daily": a2b(), "A3_ranking": a3(), "A4_api": a4()}
    (OUT / "app_eval.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    L = ["# App evaluation\n", "## A1 formulas vs NWS charts\n", "```", json.dumps(res["A1_formulas"], indent=1), "```\n",
         "## A2 rule scenarios\n", "| scenario | expected | got | ok |", "|---|---|---|---|"]
    L += [f"| {r['scenario']} | {r['expected_indoor']} | {r['got_indoor']} | {r['ok']} |" for r in res["A2_rules"]]
    L += ["\n## A2b 7-day strip (day/night periods merged per date)\n", "| date | expected indoor | got | max rain chance | ok |", "|---|---|---|---|---|"]
    L += [f"| {r['date']} | {r['expected_indoor']} | {r['got_indoor']} | {r['precip_max']} | {r['ok']} |" for r in res["A2b_daily"]]
    L += ["\n## A3 ranking\n", "```", json.dumps(res["A3_ranking"], indent=1), "```\n",
          "## A4 API\n", "```", json.dumps(res["A4_api"], indent=1), "```\n"]
    (OUT / "app_eval.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
