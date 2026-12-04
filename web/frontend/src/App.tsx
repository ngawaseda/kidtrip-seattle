import { useEffect, useMemo, useState } from "react";
import { fetchConfig, fetchPois, fetchWeather } from "./api";
import { FilterPanel } from "./components/FilterPanel";
import { MapPanel } from "./components/MapPanel";
import { PAGE_SIZES, PoiList } from "./components/PoiList";
import { WeatherCard } from "./components/WeatherCard";
import { distanceMiles, filterPois, sortPois } from "./lib/recommend";
import { useUserLocation } from "./lib/useUserLocation";
import type { Filters, Poi, TransportMode, WeatherPayload } from "./types";

const PAGE_SIZE_KEY = "kidtrip.pageSize";
const initialPageSize = (): number => {
  const v = Number(localStorage.getItem(PAGE_SIZE_KEY));
  return (PAGE_SIZES as readonly number[]).includes(v) ? v : 20;
};
// Google Directions allows 25 stops (origin + destination + 23 waypoints); keep a safe cap.
const MAX_SELECTED = 20;

const defaultFilters: Filters = {
  scope: "seattle",
  sortBy: "weather",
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
  const [mapsKey, setMapsKey] = useState<string | null>(null); // null = still loading
  const [configFailed, setConfigFailed] = useState(false);
  const [configTry, setConfigTry] = useState(0);
  const [weather, setWeather] = useState<WeatherPayload | null>(null);
  const [weatherError, setWeatherError] = useState<string | null>(null);
  const [weatherLoading, setWeatherLoading] = useState(true);
  const [plannedDate, setPlannedDate] = useState<string | null>(null);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(initialPageSize);
  const [panelOpen, setPanelOpen] = useState(false);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [transport, setTransport] = useState<TransportMode>("WALKING");
  const { loc, request: locate } = useUserLocation();
  const here = loc.status === "ok" ? { lat: loc.lat, lng: loc.lng } : null;

  // Ask for the position when it is first needed: distance sort, or building a route.
  useEffect(() => {
    if (loc.status === "idle" && (filters.sortBy === "distance" || selected.size > 0)) locate();
  }, [filters.sortBy, selected.size, loc.status, locate]);

  // The server may still be waking up (free hosting) or the request may fail once: retry a few times
  // before telling the user, and never confuse "could not load" with "key not set".
  useEffect(() => {
    let cancelled = false;
    setConfigFailed(false);
    (async () => {
      for (let i = 0; i < 4 && !cancelled; i++) {
        try {
          const c = await fetchConfig();
          if (!cancelled) setMapsKey(c.googleMapsApiKey || "");
          return;
        } catch {
          await new Promise((r) => setTimeout(r, 1500 * (i + 1)));
        }
      }
      if (!cancelled) setConfigFailed(true);
    })();
    return () => {
      cancelled = true;
    };
  }, [configTry]);

  useEffect(() => {
    setLoadingPois(true);
    setPoiError(null);
    fetchPois(filters.scope)
      .then((data) => {
        setPois(data);
        setSelected(new Set());
        setActiveId(null);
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

  // The weather the list is ranked for: now, or the day picked in the 7-day card.
  const planned = plannedDate ? (weather?.daily?.find((d) => d.date === plannedDate) ?? null) : null;
  const effectiveWeather = useMemo<WeatherPayload | null>(() => {
    if (!weather || !planned) return weather;
    return {
      ...weather,
      date: planned.date,
      temp_f: planned.high_f,
      precip_prob: planned.precip_prob,
      short_forecast: planned.short_forecast,
      heat_index_f: planned.heat_index_f,
      wind_chill_f: planned.wind_chill_f,
      is_rainy: planned.is_rainy,
      recommend_indoor: planned.recommend_indoor,
      reasons: planned.reasons,
    };
  }, [weather, planned]);

  const filtered = useMemo(() => {
    const f = filterPois(pois, filters);
    return sortPois(f, filters.sortBy, effectiveWeather, here);
  }, [pois, filters, effectiveWeather, here?.lat, here?.lng]);

  // Paging: back to page 1 whenever the list itself changes; keep the page in range.
  useEffect(() => setPage(1), [filters, plannedDate, pageSize]);
  const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize));
  const safePage = Math.min(page, pageCount);
  const visible = useMemo(
    () => filtered.slice((safePage - 1) * pageSize, safePage * pageSize),
    [filtered, safePage, pageSize],
  );
  const goToPage = (n: number) => {
    setPage(Math.min(Math.max(1, n), pageCount));
    document.querySelector(".col-mid")?.scrollTo({ top: 0 });
  };
  const changePageSize = (n: number) => {
    localStorage.setItem(PAGE_SIZE_KEY, String(n));
    setPageSize(n);
  };

  const distances = useMemo(() => {
    const m = new Map<string, number>();
    if (here) visible.forEach((p) => m.set(p.gmap_id, distanceMiles(here, { lat: p.lat, lng: p.lon })));
    return m;
  }, [visible, here?.lat, here?.lng]);

  const selectedPois = useMemo(() => {
    const byId = new Map(pois.map((p) => [p.gmap_id, p]));
    return [...selected]
      .map((id) => byId.get(id))
      .filter((p): p is Poi => Boolean(p));
  }, [selected, pois]);

  const activeFilterCount =
    filters.groups.length +
    filters.themes.length +
    filters.ageGroups.length +
    filters.seasonalities.length +
    filters.exposures.length +
    filters.accessibility.length +
    (filters.query.trim() ? 1 : 0) +
    (filters.sortBy !== "weather" ? 1 : 0);

  useEffect(() => {
    if (!panelOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setPanelOpen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [panelOpen]);

  const activePoi = useMemo(
    () => (activeId ? (pois.find((p) => p.gmap_id === activeId) ?? null) : null),
    [activeId, pois],
  );

  // One card at a time; opened from a list row or a map marker.
  const openPoi = (id: string) => {
    setActiveId(id);
    setPanelOpen(false);
    // Stacked (portrait) layout: bring the map into view; desktop: keep the row visible.
    requestAnimationFrame(() => {
      if (window.matchMedia("(orientation: portrait), (max-width: 640px)").matches) {
        document.querySelector(".col-right")?.scrollIntoView({ behavior: "smooth", block: "start" });
      } else {
        document.getElementById(`poi-${id}`)?.scrollIntoView({ block: "nearest" });
      }
    });
  };

  const reorderSelected = (ids: string[]) => setSelected(new Set(ids));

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
          <img className="brand-logo" src="/kidtrip-logo.png" alt="KidTrip Seattle" />
          <h1>Rain or shine, find the right stop for little explorers.</h1>
          <p className="lede">
            Filter kid-friendly places, pick a shortlist, route on the map, and let live
            weather nudge indoor options when outdoors are unsafe for children.
          </p>
        </div>
        <WeatherCard
          weather={weather}
          error={weatherError}
          loading={weatherLoading}
          plannedDate={plannedDate}
          onPlan={setPlannedDate}
        />
      </header>

      <div className="layout">
        <div className={`col col-left${panelOpen ? " open" : ""}`}>
          <FilterPanel
            filters={filters}
            onChange={setFilters}
            groupOptions={groupOptions}
            themeOptions={themeOptions}
            loc={loc}
            onLocate={locate}
          />
        </div>

        <div className="col col-mid">
          {loadingPois && <p className="muted">Loading POIs…</p>}
          {poiError && <p className="warn">{poiError}</p>}
          {!loadingPois && !poiError && (
            <PoiList
              pois={visible}
              totalFiltered={filtered.length}
              page={safePage}
              pageSize={pageSize}
              onPage={goToPage}
              onPageSize={changePageSize}
              selected={selected}
              weather={effectiveWeather}
              distances={distances}
              activeId={activeId}
              onOpen={openPoi}
              onToggle={toggle}
              maxSelected={MAX_SELECTED}
              onSelectVisible={() =>
                setSelected(new Set(visible.slice(0, MAX_SELECTED).map((p) => p.gmap_id)))
              }
              onClear={() => setSelected(new Set())}
            />
          )}
        </div>

        <div className="col col-right">
          <MapPanel
            apiKey={mapsKey}
            configFailed={configFailed}
            onRetryConfig={() => setConfigTry((n) => n + 1)}
            selectedPois={selectedPois}
            transport={transport}
            onTransportChange={setTransport}
            loc={loc}
            onLocate={locate}
            onReorder={reorderSelected}
            onRemove={toggle}
            browsePois={visible}
            activePoi={activePoi}
            onOpen={openPoi}
            onCloseCard={() => setActiveId(null)}
            onToggleRoute={toggle}
            routeFull={selected.size >= MAX_SELECTED}
            distances={distances}
          />
        </div>
      </div>
      <div
        className={`sheet-backdrop${panelOpen ? " open" : ""}`}
        onClick={() => setPanelOpen(false)}
        aria-hidden="true"
      />
      <button
        type="button"
        className="fab"
        aria-label={panelOpen ? "Close sort and filter" : "Open sort and filter"}
        aria-expanded={panelOpen}
        onClick={() => setPanelOpen((o) => !o)}
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
          <path d="M4 6h10M18 6h2M4 12h2M10 12h10M4 18h12M20 18h0" />
          <circle cx="16" cy="6" r="2" />
          <circle cx="8" cy="12" r="2" />
          <circle cx="18" cy="18" r="2" />
        </svg>
        {activeFilterCount > 0 && <span className="fab-badge">{activeFilterCount}</span>}
      </button>
    </div>
  );
}
