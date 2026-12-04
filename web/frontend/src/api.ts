import type { Poi, Scope, WeatherPayload } from "./types";

export async function fetchConfig(): Promise<{ googleMapsApiKey: string; hasMapsKey: boolean }> {
  const r = await fetch("/api/config");
  if (!r.ok) throw new Error("Failed to load config");
  return r.json();
}

export async function fetchPois(scope: Scope): Promise<Poi[]> {
  const r = await fetch(`/api/pois?scope=${scope}`);
  if (!r.ok) throw new Error("Failed to load POIs");
  const data = await r.json();
  // The catalogue can contain a few repeated gmap_ids; keep the first so selection and keys are unique.
  const seen = new Set<string>();
  return (data.pois as Poi[]).filter((p) => !seen.has(p.gmap_id) && seen.add(p.gmap_id));
}

export async function fetchWeather(lat?: number, lon?: number): Promise<WeatherPayload> {
  const qs =
    lat != null && lon != null ? `?lat=${lat}&lon=${lon}` : "";
  const r = await fetch(`/api/weather${qs}`);
  if (!r.ok) throw new Error("Failed to load weather");
  return r.json();
}

export async function fetchPlace(gmapId: string): Promise<import("./types").DatasetPlace | null> {
  const r = await fetch(`/api/place/${encodeURIComponent(gmapId)}`);
  if (r.status === 404) return null;
  if (!r.ok) throw new Error("Failed to load place details");
  return r.json();
}
