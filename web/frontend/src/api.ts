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
  return data.pois as Poi[];
}

export async function fetchWeather(lat?: number, lon?: number): Promise<WeatherPayload> {
  const qs =
    lat != null && lon != null ? `?lat=${lat}&lon=${lon}` : "";
  const r = await fetch(`/api/weather${qs}`);
  if (!r.ok) throw new Error("Failed to load weather");
  return r.json();
}
