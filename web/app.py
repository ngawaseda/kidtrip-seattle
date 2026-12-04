"""FastAPI backend for the KidTrip Seattle POI explorer."""
from __future__ import annotations

import gzip
import json
import math
import os
import re
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

ROOT = Path(__file__).resolve().parents[1]
EXPLORER = ROOT / "data" / "processed" / "explorer"
DIST = Path(__file__).resolve().parent / "frontend" / "dist"

load_dotenv(ROOT / ".env")

app = FastAPI(title="KidTrip Seattle POI Explorer")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_cache: dict[str, list] = {}
NWS_UA = "(KidTripSeattleExplorer/1.0; academic CSE6242 project)"
SEATTLE_LAT = 47.6062
SEATTLE_LON = -122.3321


def load_pois(scope: str) -> list:
    key = "seattle" if scope == "seattle" else "wa"
    if key in _cache:
        return _cache[key]
    path = EXPLORER / ("pois_seattle.json" if key == "seattle" else "pois_wa.json")
    if not path.exists():
        raise HTTPException(
            503,
            f"Missing {path.name}. Run: python scripts/19_build_explorer_pois.py",
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    _cache[key] = data
    return data


def heat_index_f(temp_f: float, rh: float | None) -> float:
    """Rothfusz regression; falls back to temp when RH missing or formula out of range."""
    if rh is None or temp_f < 80:
        return temp_f
    T, R = temp_f, rh
    hi = (
        -42.379
        + 2.04901523 * T
        + 10.14333127 * R
        - 0.22475541 * T * R
        - 6.83783e-3 * T * T
        - 5.481717e-2 * R * R
        + 1.22874e-3 * T * T * R
        + 8.5282e-4 * T * R * R
        - 1.99e-6 * T * T * R * R
    )
    return hi


def wind_chill_f(temp_f: float, wind_mph: float | None) -> float:
    if wind_mph is None or wind_mph < 3 or temp_f > 50:
        return temp_f
    V = wind_mph
    T = temp_f
    return 35.74 + 0.6215 * T - 35.75 * (V ** 0.16) + 0.4275 * T * (V ** 0.16)


def weather_rules(
    temp_f: float | None,
    precip_prob: float | None,
    short_forecast: str,
    wind_mph: float | None,
    humidity: float | None,
) -> dict:
    reasons: list[str] = []
    is_rainy = False
    sf = (short_forecast or "").lower()
    # Wet or severe weather counts only when the chance is 50% or more. The forecast words name the
    # event for the message; they never trigger the rule alone (e.g. "Chance Light Rain" at 37%).
    # Only if the service gives no probability at all do we fall back to the words.
    event_m = re.search(r"tornado|hurricane|blizzard|thunderstorm|storm|hail|sleet|freezing|snow|shower|rain", sf)
    event = event_m.group(0) if event_m else "precipitation"
    if precip_prob is not None:
        if precip_prob >= 50:
            is_rainy = True
            reasons.append(f"Chance of {event} {precip_prob:.0f}% ≥ 50%")
    elif event_m:
        is_rainy = True
        reasons.append(f"No probability given; forecast says: {short_forecast}")

    hi = heat_index_f(temp_f, humidity) if temp_f is not None else None
    wc = wind_chill_f(temp_f, wind_mph) if temp_f is not None else None

    hot = hi is not None and hi >= 90
    cold = wc is not None and wc <= 20
    if hot:
        reasons.append(f"Heat index {hi:.0f}°F ≥ 90°F (pediatric indoor guideline)")
    if cold:
        reasons.append(f"Wind chill {wc:.0f}°F ≤ 20°F (pediatric indoor guideline)")

    recommend_indoor = bool(is_rainy or hot or cold)
    return {
        "is_rainy": is_rainy,
        "heat_index_f": None if hi is None or math.isnan(hi) else round(hi, 1),
        "wind_chill_f": None if wc is None or math.isnan(wc) else round(wc, 1),
        "recommend_indoor": recommend_indoor,
        "reasons": reasons,
    }


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/config")
def config():
    key = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
    return {"googleMapsApiKey": key, "hasMapsKey": bool(key)}


@app.get("/api/pois")
def pois(scope: str = Query("seattle", pattern="^(seattle|wa)$")):
    data = load_pois(scope)
    return {"scope": scope, "n": len(data), "pois": data}


_details: dict | None = None


def load_details() -> dict:
    """Offline place-card data (scripts/25_build_place_details.py), loaded on first use."""
    global _details
    if _details is None:
        path = EXPLORER / "place_details.json.gz"
        if not path.exists():
            _details = {}
        else:
            with gzip.open(path, "rt", encoding="utf-8") as f:
                _details = json.load(f)
    return _details


@app.get("/api/place/{gmap_id}")
def place(gmap_id: str):
    """Fallback details (address, hours, review snippets, reviewer photos) for the place card."""
    d = load_details().get(gmap_id)
    if d is None:
        raise HTTPException(404, "No offline details for this place")
    return JSONResponse(d, headers={"Cache-Control": "public, max-age=3600"})


def to_fahrenheit(value, unit):
    """NWS periods report temperature in `temperatureUnit` ("F" or "C"); the UI expects °F."""
    if value is None:
        return None
    if str(unit or "F").upper() == "C":
        return round(value * 9 / 5 + 32, 1)
    return value


def icon_kind(short_forecast: str) -> str:
    """Coarse icon category for a forecast text: storm, snow, rain, fog, partly, cloudy or sun."""
    t = (short_forecast or "").lower()
    if re.search(r"thunder|storm|tornado", t):
        return "storm"
    if re.search(r"snow|sleet|ice|flurr|blizzard", t):
        return "snow"
    if re.search(r"rain|shower|drizzle", t):
        return "rain"
    if re.search(r"fog|haze|smoke|mist", t):
        return "fog"
    if re.search(r"partly|mostly sunny|mostly clear|few clouds|scattered clouds", t):
        return "partly"
    if re.search(r"cloud|overcast", t):
        return "cloudy"
    return "sun"


def _max_wind_mph(text) -> float | None:
    nums = [float(n) for n in re.findall(r"\d+", str(text or ""))]
    return max(nums) if nums else None


def build_daily(daily_periods: list[dict], hourly_periods: list[dict], days: int = 7) -> list[dict]:
    """One entry per calendar day from the NWS 12-hour forecast periods (up to 7 days).

    High/low come from the day/night periods; the rain chance is the larger of the two. Rules use the
    daytime high as the temperature (a child outing happens in the daytime) with the wind of that
    period and the relative humidity of the warmest midday hour from the hourly feed when the hourly
    feed reaches that day (the 12-hour forecast has no humidity, so otherwise heat index = temperature).
    """
    by_date: dict[str, dict] = {}
    for p in daily_periods:
        st = str(p.get("startTime") or "")
        if len(st) < 10:
            continue
        d = by_date.setdefault(st[:10], {"day": None, "night": None})
        d["day" if p.get("isDaytime") else "night"] = p

    # hourly feed -> {date: [(hour, temp_f, rh)]}
    hours: dict[str, list[tuple[int, float, float | None]]] = {}
    for h in hourly_periods:
        st = str(h.get("startTime") or "")
        t = to_fahrenheit(h.get("temperature"), h.get("temperatureUnit"))
        if len(st) < 13 or t is None:
            continue
        rh = (h.get("relativeHumidity") or {}).get("value")
        hours.setdefault(st[:10], []).append((int(st[11:13]), t, None if rh is None else float(rh)))

    out = []
    for date in sorted(by_date)[:days]:
        day, night = by_date[date]["day"], by_date[date]["night"]
        temps = [to_fahrenheit(x.get("temperature"), x.get("temperatureUnit")) for x in (day, night) if x]
        temps = [t for t in temps if t is not None]
        day_t = to_fahrenheit(day.get("temperature"), day.get("temperatureUnit")) if day else None
        night_t = to_fahrenheit(night.get("temperature"), night.get("temperatureUnit")) if night else None
        mid = [x for x in hours.get(date, []) if 9 <= x[0] <= 18]
        if day_t is None and mid:  # today after sunset: no daytime period left
            day_t = max(x[1] for x in mid)
        high = day_t if day_t is not None else (max(temps) if temps else None)
        low = night_t  # None when the forecast has no night period for that date (last day)
        probs = [
            (x.get("probabilityOfPrecipitation") or {}).get("value")
            for x in (day, night)
            if x
        ]
        probs = [v for v in probs if v is not None]
        precip = max(probs) if probs else None
        main = day or night or {}
        short = main.get("shortForecast") or ""
        wind = max(
            [w for w in (_max_wind_mph(x.get("windSpeed")) for x in (day, night) if x) if w is not None],
            default=None,
        )
        rh = None
        if mid:
            warmest = max(mid, key=lambda x: x[1])
            rh = warmest[2]
        rules = weather_rules(high, precip, short, wind, rh)
        out.append({
            "date": date,
            "name": (day or night or {}).get("name"),
            "high_f": None if high is None else round(high),
            "low_f": None if low is None else round(low),
            "precip_prob": precip,
            "short_forecast": short,
            "icon": icon_kind(short),
            "wind_mph": wind,
            "heat_index_f": rules["heat_index_f"],
            "wind_chill_f": rules["wind_chill_f"],
            "is_rainy": rules["is_rainy"],
            "recommend_indoor": rules["recommend_indoor"],
            "reasons": rules["reasons"],
        })
    return out


_weather_cache: dict[tuple[float, float], tuple[float, dict]] = {}
WEATHER_TTL_S = 300


@app.get("/api/weather")
async def weather(
    lat: float = Query(SEATTLE_LAT),
    lon: float = Query(SEATTLE_LON),
):
    key = (round(lat, 2), round(lon, 2))
    hit = _weather_cache.get(key)
    if hit and time.time() - hit[0] < WEATHER_TTL_S:
        return hit[1]

    headers = {"User-Agent": NWS_UA, "Accept": "application/geo+json"}
    async with httpx.AsyncClient(timeout=20.0, headers=headers) as client:
        try:
            pts = await client.get(f"https://api.weather.gov/points/{lat:.4f},{lon:.4f}")
            pts.raise_for_status()
            props = pts.json()["properties"]
            hourly_req = client.get(props["forecastHourly"])
            daily_req = client.get(props["forecast"]) if props.get("forecast") else None
            hourly = await hourly_req
            hourly.raise_for_status()
            periods = hourly.json()["properties"]["periods"]
        except Exception as e:
            raise HTTPException(502, f"NWS weather fetch failed: {e}") from e
        daily: list[dict] = []
        if daily_req is not None:
            try:
                dr = await daily_req
                dr.raise_for_status()
                daily = build_daily(dr.json()["properties"]["periods"], periods)
            except Exception:
                daily = []  # the 7-day strip is optional; current weather still works

    if not periods:
        raise HTTPException(502, "NWS returned no hourly periods")

    cur = periods[0]
    temp_f = to_fahrenheit(cur.get("temperature"), cur.get("temperatureUnit"))
    precip = cur.get("probabilityOfPrecipitation", {}) or {}
    precip_prob = precip.get("value")
    wind_raw = cur.get("windSpeed") or ""
    wind_m = re.search(r"(\d+)", str(wind_raw))
    wind_mph = float(wind_m.group(1)) if wind_m else None
    humidity = None
    rh = cur.get("relativeHumidity") or {}
    if isinstance(rh, dict) and rh.get("value") is not None:
        humidity = float(rh["value"])

    short = cur.get("shortForecast") or ""
    rules = weather_rules(temp_f, precip_prob, short, wind_mph, humidity)

    upcoming = []
    for p in periods[:12]:
        upcoming.append({
            "startTime": p.get("startTime"),
            "temperature_f": to_fahrenheit(p.get("temperature"), p.get("temperatureUnit")),
            "precip_prob": (p.get("probabilityOfPrecipitation") or {}).get("value"),
            "short_forecast": p.get("shortForecast"),
        })

    payload = {
        "lat": lat,
        "lon": lon,
        "fetched_for": "nws_hourly",
        "start_time": cur.get("startTime"),
        "temp_f": temp_f,
        "precip_prob": precip_prob,
        "wind_mph": wind_mph,
        "humidity": humidity,
        "short_forecast": short,
        "icon": icon_kind(short),
        "upcoming": upcoming,
        "daily": daily,
        **rules,
    }
    _weather_cache[key] = (time.time(), payload)
    return payload


@app.get("/")
def spa_root():
    index = DIST / "index.html"
    if not index.exists():
        raise HTTPException(
            503,
            "Frontend not built. Run: cd web/frontend && npm install && npm run build",
        )
    return FileResponse(index, headers={"Cache-Control": "no-cache"})


@app.get("/{full_path:path}")
def spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(404)
    assets_dir = DIST / "assets"
    if full_path.startswith("assets/") and assets_dir.exists():
        candidate = DIST / full_path
        if candidate.is_file():
            return FileResponse(candidate)
    candidate = DIST / full_path
    if full_path and candidate.is_file():
        return FileResponse(candidate)
    index = DIST / "index.html"
    if index.exists():
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
    raise HTTPException(
        503,
        "Frontend not built. Run: cd web/frontend && npm install && npm run build",
    )
