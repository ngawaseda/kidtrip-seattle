import type { Filters, Poi, SortBy, WeatherPayload } from "../types";

export interface LatLng {
  lat: number;
  lng: number;
}

const EARTH_RADIUS_MI = 3958.8;

/** Great-circle distance in miles. */
export function distanceMiles(a: LatLng, b: LatLng): number {
  const rad = (d: number) => (d * Math.PI) / 180;
  const dLat = rad(b.lat - a.lat);
  const dLng = rad(b.lng - a.lng);
  const h =
    Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLng / 2) ** 2;
  return 2 * EARTH_RADIUS_MI * Math.asin(Math.sqrt(h));
}

const EXPOSURE_RANK: Record<string, number> = {
  indoor: 0,
  mixed: 1,
  outdoor: 2,
};

function seasonSoftPenalty(seasonality: string, month: number): number {
  // month 1–12
  const winter = month === 12 || month <= 2;
  const summer = month >= 6 && month <= 8;
  if (seasonality === "yearround") return 0;
  if (winter && seasonality === "summer") return 3;
  if (summer && seasonality === "winter") return 3;
  if (winter && seasonality === "winter") return 0;
  if (summer && seasonality === "summer") return 0;
  return 1;
}

export function filterPois(pois: Poi[], f: Filters): Poi[] {
  const q = f.query.trim().toLowerCase();
  return pois.filter((p) => {
    if (q && !p.name.toLowerCase().includes(q)) return false;
    if (f.groups.length) {
      const g = p.groups ?? [];
      if (!f.groups.some((x) => g.includes(x))) return false;
    }
    if (f.themes.length && !f.themes.includes(p.theme || "")) return false;
    if (f.ageGroups.length && !f.ageGroups.includes(p.age_group)) return false;
    if (f.seasonalities.length && !f.seasonalities.includes(p.seasonality)) return false;
    if (f.exposures.length && !f.exposures.includes(p.exposure)) return false;
    if (f.accessibility.length) {
      const acc = new Set(p.accessibility || []);
      if (!f.accessibility.every((a) => acc.has(a))) return false;
    }
    return true;
  });
}

export function sortForWeather(pois: Poi[], weather: WeatherPayload | null): Poi[] {
  // Rank for the planned day when one is chosen (season penalty follows that day's month).
  const month = (weather?.date ? new Date(`${weather.date}T12:00:00`) : new Date()).getMonth() + 1;
  const preferIndoor = Boolean(weather?.recommend_indoor);
  return [...pois].sort((a, b) => {
    if (preferIndoor) {
      const ea = EXPOSURE_RANK[a.exposure] ?? 9;
      const eb = EXPOSURE_RANK[b.exposure] ?? 9;
      if (ea !== eb) return ea - eb;
    }
    const sa = seasonSoftPenalty(a.seasonality, month);
    const sb = seasonSoftPenalty(b.seasonality, month);
    if (sa !== sb) return sa - sb;
    const ra = a.avg_rating ?? 0;
    const rb = b.avg_rating ?? 0;
    return rb - ra;
  });
}

export function sortPois(
  pois: Poi[],
  sortBy: SortBy,
  weather: WeatherPayload | null,
  here: LatLng | null = null,
): Poi[] {
  const rating = (p: Poi) => p.avg_rating ?? 0;
  switch (sortBy) {
    case "rating":
      return [...pois].sort((a, b) => rating(b) - rating(a) || a.name.localeCompare(b.name));
    case "name":
      return [...pois].sort((a, b) => a.name.localeCompare(b.name));
    case "name_desc":
      return [...pois].sort((a, b) => b.name.localeCompare(a.name));
    case "distance": {
      // Without a position there is nothing to measure from; keep the weather-aware order.
      if (!here) return sortForWeather(pois, weather);
      const d = new Map(pois.map((p) => [p.gmap_id, distanceMiles(here, { lat: p.lat, lng: p.lon })]));
      return [...pois].sort((a, b) => d.get(a.gmap_id)! - d.get(b.gmap_id)!);
    }
    case "indoor":
    case "outdoor": {
      const dir = sortBy === "indoor" ? 1 : -1;
      return [...pois].sort(
        (a, b) =>
          dir * ((EXPOSURE_RANK[a.exposure] ?? 9) - (EXPOSURE_RANK[b.exposure] ?? 9)) ||
          rating(b) - rating(a),
      );
    }
    default:
      return sortForWeather(pois, weather);
  }
}

export function outdoorDimmed(poi: Poi, weather: WeatherPayload | null): boolean {
  return Boolean(weather?.recommend_indoor && poi.exposure === "outdoor");
}
