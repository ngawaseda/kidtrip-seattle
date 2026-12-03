import type { Poi } from "../types";

/** The one-line labels shown under a place's name in the list and on the map card. */
export function poiMeta(p: Poi, distanceMiles?: number): string {
  return [
    p.exposure,
    p.age_group,
    p.seasonality,
    p.theme || null,
    p.avg_rating != null ? `★ ${p.avg_rating.toFixed(1)}` : null,
    distanceMiles != null ? `${distanceMiles.toFixed(1)} mi` : null,
  ]
    .filter(Boolean)
    .join(" · ");
}
