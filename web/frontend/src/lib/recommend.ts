import type { Filters, Poi, WeatherPayload } from "../types";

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
  if (seasonality === "seasonal_other") return 1;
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
  const month = new Date().getMonth() + 1;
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

export function outdoorDimmed(poi: Poi, weather: WeatherPayload | null): boolean {
  return Boolean(weather?.recommend_indoor && poi.exposure === "outdoor");
}
