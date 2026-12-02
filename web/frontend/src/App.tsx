import { useEffect, useMemo, useState } from "react";
import { fetchConfig, fetchPois, fetchWeather } from "./api";
import { FilterPanel } from "./components/FilterPanel";
import { MapPanel } from "./components/MapPanel";
import { PoiList } from "./components/PoiList";
import { WeatherStrip } from "./components/WeatherStrip";
import { filterPois, sortForWeather } from "./lib/recommend";
import type { Filters, Poi, TransportMode, WeatherPayload } from "./types";

const LIST_CAP = 250;
// Google Directions allows 25 stops (origin + destination + 23 waypoints); keep a safe cap.
const MAX_SELECTED = 20;

const defaultFilters: Filters = {
  scope: "seattle",
  groups: [],
  themes: [],
  ageGroups: [],
  seasonalities: [],
  exposures: [],
  accessibility: [],
  query: "",
};

export default function App() {
  const [filters, setFilters] = useState<Filters>(defaultFilters);
  const [pois, setPois] = useState<Poi[]>([]);
  const [loadingPois, setLoadingPois] = useState(true);
  const [poiError, setPoiError] = useState<string | null>(null);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [mapsKey, setMapsKey] = useState("");
  const [weather, setWeather] = useState<WeatherPayload | null>(null);
  const [weatherError, setWeatherError] = useState<string | null>(null);
  const [weatherLoading, setWeatherLoading] = useState(true);
  const [transport, setTransport] = useState<TransportMode>("WALKING");

  useEffect(() => {
    fetchConfig()
      .then((c) => setMapsKey(c.googleMapsApiKey || ""))
      .catch(() => setMapsKey(""));
  }, []);

  useEffect(() => {
    setLoadingPois(true);
    setPoiError(null);
    fetchPois(filters.scope)
      .then((data) => {
        setPois(data);
        setSelected(new Set());
      })
      .catch((e: Error) => setPoiError(e.message))
      .finally(() => setLoadingPois(false));
  }, [filters.scope]);

  useEffect(() => {
    setWeatherLoading(true);
    fetchWeather()
      .then((w) => {
        setWeather(w);
        setWeatherError(null);
      })
      .catch((e: Error) => setWeatherError(e.message))
      .finally(() => setWeatherLoading(false));
  }, []);

  const groupOptions = useMemo(() => {
    const counts = new Map<string, number>();
    pois.forEach((p) => p.groups?.forEach((g) => counts.set(g, (counts.get(g) ?? 0) + 1)));
    const order = [
      "Restaurant",
      "Cafe & sweets",
      "Nature",
      "Physical activity",
      "Recreation",
      "Sightseeing",
      "Shopping",
      "Tours & rentals",
      "Services",
    ];
    return order
      .filter((g) => counts.has(g))
      .map((g) => ({ value: g, label: `${g} (${counts.get(g)})` }));
  }, [pois]);

  const themeOptions = useMemo(() => {
    const t = new Set<string>();
    pois.forEach((p) => {
      if (p.theme) t.add(p.theme);
    });
    return [...t].sort();
  }, [pois]);

  const filtered = useMemo(() => {
    const f = filterPois(pois, filters);
    return sortForWeather(f, weather);
  }, [pois, filters, weather]);

  const visible = filtered.slice(0, LIST_CAP);

  const selectedPois = useMemo(() => {
    const byId = new Map(pois.map((p) => [p.gmap_id, p]));
    return [...selected]
      .map((id) => byId.get(id))
      .filter((p): p is Poi => Boolean(p));
  }, [selected, pois]);

  const toggle = (id: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else if (next.size < MAX_SELECTED) next.add(id);
      return next;
    });
  };

  return (
    <div className="app">
      <header className="hero">
        <div>
          <p className="brand">KidTrip Seattle</p>
          <h1>Family POI explorer</h1>
          <p className="lede">
            Filter kid-friendly places, pick a shortlist, route on the map, and let live
            weather nudge indoor options when outdoors are unsafe for children.
          </p>
        </div>
        <WeatherStrip weather={weather} error={weatherError} loading={weatherLoading} />
      </header>

      <div className="layout">
        <FilterPanel
          filters={filters}
          onChange={setFilters}
          groupOptions={groupOptions}
          themeOptions={themeOptions}
        />

        <div className="mid">
          {loadingPois && <p className="muted">Loading POIs…</p>}
          {poiError && <p className="warn">{poiError}</p>}
          {!loadingPois && !poiError && (
            <PoiList
              pois={visible}
              totalFiltered={filtered.length}
              selected={selected}
              weather={weather}
              onToggle={toggle}
              maxSelected={MAX_SELECTED}
              onSelectVisible={() =>
                setSelected(new Set(visible.slice(0, MAX_SELECTED).map((p) => p.gmap_id)))
              }
              onClear={() => setSelected(new Set())}
            />
          )}
        </div>

        <MapPanel
          apiKey={mapsKey}
          selectedPois={selectedPois}
          transport={transport}
          onTransportChange={setTransport}
        />
      </div>
    </div>
  );
}
