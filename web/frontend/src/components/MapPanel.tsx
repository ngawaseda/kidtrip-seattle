import { useEffect, useMemo, useState } from "react";
import {
  APIProvider,
  Map,
  Marker,
  useApiIsLoaded,
  useMap,
  useMapsLibrary,
} from "@vis.gl/react-google-maps";
import { PlaceCard } from "./PlaceCard";
import { poiMeta } from "../lib/format";
import type { LocState } from "../lib/useUserLocation";
import type { Poi, TransportMode } from "../types";

const SEATTLE_CENTER = { lat: 47.6205, lng: -122.3493 };

interface Origin {
  name: string;
  lat: number;
  lng: number;
  /** true when this is the browser's real position, false for the Seattle Center fallback */
  live: boolean;
}

interface Props {
  apiKey: string | null; // null while the config is loading
  configFailed: boolean;
  onRetryConfig: () => void;
  selectedPois: Poi[];
  transport: TransportMode;
  onTransportChange: (m: TransportMode) => void;
  loc: LocState;
  onLocate: () => void;
  /** Called with the new order of selected gmap_ids. */
  onReorder: (ids: string[]) => void;
  onRemove: (id: string) => void;
  /** Places shown as browse markers (the results list). */
  browsePois: Poi[];
  /** The one place whose card is open (null = no card). */
  activePoi: Poi | null;
  onOpen: (id: string) => void;
  onCloseCard: () => void;
  onToggleRoute: (id: string) => void;
  routeFull: boolean;
  distances: Map<string, number>;
}

export interface RouteStep {
  text: string;
  distance: string;
}

export interface RouteLegInfo {
  from: string;
  to: string;
  minutes: number;
  km: number;
  steps: RouteStep[];
}

export interface RouteResult {
  status: "idle" | "loading" | "ok" | "error";
  message?: string;
  legs: RouteLegInfo[];
}

const IDLE: RouteResult = { status: "idle", legs: [] };

const fmtKm = (m: number) => `${(m / 1000).toFixed(m < 1000 ? 2 : 1)} km`;

function plainText(html: string): string {
  return new DOMParser().parseFromString(html, "text/html").body.textContent ?? "";
}

/**
 * Uses the Routes library (Routes API), not the legacy Directions Service, which new
 * Google Cloud projects cannot enable. One request per leg works for every travel
 * mode (transit does not support intermediate stops).
 */
function DirectionsLayer({
  pois,
  mode,
  origin,
  ready,
  onResult,
}: {
  pois: Poi[];
  mode: TransportMode;
  origin: Origin | null;
  ready: boolean;
  onResult: (r: RouteResult) => void;
}) {
  const map = useMap();
  const routesLib = useMapsLibrary("routes");

  useEffect(() => {
    if (!map || !routesLib || pois.length === 0) {
      onResult(IDLE);
      return;
    }

    onResult({ status: "loading", legs: [] });
    if (!ready) return;

    let cancelled = false;
    const polylines: google.maps.Polyline[] = [];

    // With a live position the route starts there; otherwise it starts at the first place.
    const stops = [
      ...(origin ? [{ name: origin.name, lat: origin.lat, lng: origin.lng }] : []),
      ...pois.map((p) => ({ name: p.name, lat: p.lat, lng: p.lon })),
    ];
    if (stops.length < 2) {
      onResult({ status: "ok", legs: [] });
      return;
    }

    Promise.all(
      stops.slice(1).map(async (to, i) => {
        const from = stops[i];
        const { routes } = await routesLib.Route.computeRoutes({
          origin: { lat: from.lat, lng: from.lng },
          destination: { lat: to.lat, lng: to.lng },
          travelMode: mode as google.maps.TravelModeString,
          fields: ["path", "distanceMeters", "durationMillis", "legs"],
        });
        const route = routes?.[0];
        if (!route) throw new Error(`No ${mode.toLowerCase()} route to ${to.name}`);
        return { from, to, route };
      }),
    )
      .then((parts) => {
        if (cancelled) return;
        parts.forEach(({ route }) => {
          route.createPolylines().forEach((pl) => {
            pl.setMap(map);
            polylines.push(pl);
          });
        });
        onResult({
          status: "ok",
          legs: parts.map(({ from, to, route }) => ({
            from: from.name,
            to: to.name,
            minutes: (route.durationMillis ?? 0) / 60000,
            km: (route.distanceMeters ?? 0) / 1000,
            steps: (route.legs ?? []).flatMap((l) =>
              l.steps.map((st) => ({
                text: plainText(st.instructions ?? ""),
                distance: fmtKm(st.distanceMeters),
              })),
            ),
          })),
        });
      })
      .catch((e: Error) => {
        if (!cancelled) onResult({ status: "error", message: e.message, legs: [] });
      });

    return () => {
      cancelled = true;
      polylines.forEach((pl) => pl.setMap(null));
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, routesLib, pois, mode, origin?.lat, origin?.lng, ready]);

  return null;
}


// Space the open card covers (kept in sync with .place-card in index.css).
const CARD_W = 316;
const CARD_PORTRAIT_SHARE = 0.62;
const NARROW_MAP = 560; // below this width the card is a bottom sheet (see @container in index.css)

/** Centres the open place in the part of the map the card does not cover. */
function PanToActive({ poi }: { poi: Poi | null }) {
  const map = useMap();
  const id = poi?.gmap_id;
  useEffect(() => {
    if (!map || !poi || !window.google?.maps) return;
    if ((map.getZoom() ?? 0) < 15) map.setZoom(15);
    const target = new google.maps.LatLng(poi.lat, poi.lon);
    // The map resizes when the card opens (.has-card); wait a frame so its size is final.
    const t = setTimeout(() => {
      const el = map.getDiv();
      const W = el.clientWidth;
      const H = el.clientHeight;
      const proj = map.getProjection();
      if (!proj || !W || !H) {
        map.panTo(target);
        return;
      }
      const free = W < NARROW_MAP
        ? { x: W / 2, y: (H * (1 - CARD_PORTRAIT_SHARE)) / 2 }
        : { x: CARD_W + (W - CARD_W) / 2, y: H / 2 };
      const scale = 2 ** (map.getZoom() ?? 15);
      const wp = proj.fromLatLngToPoint(target)!;
      const centre = proj.fromPointToLatLng(
        new google.maps.Point(wp.x - (free.x - W / 2) / scale, wp.y - (free.y - H / 2) / scale),
      );
      if (centre) map.panTo(centre);
    }, 60);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map, id]);
  return null;
}

function BrowseMarkers({
  pois,
  hideIds,
  activeId,
  onOpen,
}: {
  pois: Poi[];
  hideIds: Set<string>;
  activeId: string | null;
  onOpen: (id: string) => void;
}) {
  const loaded = useApiIsLoaded();
  if (!loaded || !window.google?.maps) return null;
  const icon = (active: boolean): google.maps.Symbol => ({
    path: google.maps.SymbolPath.CIRCLE,
    scale: active ? 11 : 6,
    fillColor: active ? "#e65747" : "#90dcca",
    fillOpacity: 1,
    strokeColor: active ? "#ffffff" : "#1d4a42",
    strokeWeight: active ? 3 : 1.5,
  });
  return (
    <>
      {pois
        .filter((p) => !hideIds.has(p.gmap_id))
        .map((p) => (
          <Marker
            key={p.gmap_id}
            position={{ lat: p.lat, lng: p.lon }}
            title={p.name}
            icon={icon(p.gmap_id === activeId)}
            zIndex={p.gmap_id === activeId ? 1000 : 1}
            onClick={() => onOpen(p.gmap_id)}
          />
        ))}
    </>
  );
}

function FitSelected({ pois, origin }: { pois: Poi[]; origin: Origin | null }) {
  const map = useMap();
  useEffect(() => {
    if (!map || pois.length === 0 || !window.google?.maps) return;
    if (pois.length === 1 && !origin) {
      map.setCenter({ lat: pois[0].lat, lng: pois[0].lon });
      map.setZoom(14);
      return;
    }
    const bounds = new google.maps.LatLngBounds();
    pois.forEach((p) => bounds.extend({ lat: p.lat, lng: p.lon }));
    if (origin) bounds.extend({ lat: origin.lat, lng: origin.lng });
    map.fitBounds(bounds, 64);
  }, [map, pois, origin]);
  return null;
}

function RoutePanel({
  route,
  pois,
  transport,
  onTransportChange,
  mapsUrl,
  loc,
  origin,
  onLocate,
  onReorder,
  onRemove,
}: {
  route: RouteResult;
  pois: Poi[];
  transport: TransportMode;
  onTransportChange: (m: TransportMode) => void;
  mapsUrl: string | null;
  loc: LocState;
  origin: Origin | null;
  onLocate: () => void;
  onReorder: (ids: string[]) => void;
  onRemove: (id: string) => void;
}) {
  const [dragId, setDragId] = useState<string | null>(null);
  const ids = pois.map((p) => p.gmap_id);
  const move = (from: number, to: number) => {
    if (to < 0 || to >= ids.length || from === to) return;
    const next = [...ids];
    const [x] = next.splice(from, 1);
    next.splice(to, 0, x);
    onReorder(next);
  };
  const dropOn = (targetId: string) => {
    if (dragId && dragId !== targetId) move(ids.indexOf(dragId), ids.indexOf(targetId));
    setDragId(null);
  };
  const totalMin = route.legs.reduce((s, l) => s + l.minutes, 0);
  const totalKm = route.legs.reduce((s, l) => s + l.km, 0);
  return (
    <section className="panel route-panel">
      <div className="route-head">
        <h2>Route</h2>
        <label className="route-mode">
          <span>Transport</span>
          <select
            value={transport}
            onChange={(e) => onTransportChange(e.target.value as TransportMode)}
          >
            <option value="WALKING">Walking</option>
            <option value="DRIVING">Driving</option>
            <option value="TRANSIT">Transit</option>
            <option value="BICYCLING">Bicycling</option>
          </select>
        </label>
      </div>

      <p className="route-origin muted">
        {loc.status === "loading" && "Finding your location…"}
        {origin && "Starting from your current location."}
        {loc.status === "unavailable" && (
          <>
            {loc.message} The route starts at the first place.{" "}
            <button type="button" className="link" onClick={onLocate}>
              Try again
            </button>
          </>
        )}
        {loc.status === "idle" && (
          <>
            Starts from your current location.{" "}
            <button type="button" className="link" onClick={onLocate}>
              Use my location
            </button>
          </>
        )}
      </p>
      {pois.length === 0 && (
        <p className="muted">Tick places in the list to plan a route.</p>
      )}
      {pois.length > 0 && (
        <ol className="route-stops" aria-label="Order of stops">
          {origin && (
            <li className="stop stop-origin">
              <span className="stop-num">●</span>
              <span className="stop-name">Your location</span>
            </li>
          )}
          {pois.map((p, i) => (
            <li
              key={p.gmap_id}
              className={`stop${dragId === p.gmap_id ? " dragging" : ""}`}
              draggable
              onDragStart={() => setDragId(p.gmap_id)}
              onDragOver={(e) => e.preventDefault()}
              onDrop={() => dropOn(p.gmap_id)}
              onDragEnd={() => setDragId(null)}
            >
              <span className="stop-grip" aria-hidden="true">
                ⋮⋮
              </span>
              <span className="stop-num">{i + 1}</span>
              <span className="stop-name" title={p.name}>
                {p.name}
              </span>
              <span className="stop-btns">
                <button
                  type="button"
                  className="ghost small"
                  disabled={i === 0}
                  onClick={() => move(i, i - 1)}
                  aria-label={`Move ${p.name} up`}
                >
                  ↑
                </button>
                <button
                  type="button"
                  className="ghost small"
                  disabled={i === pois.length - 1}
                  onClick={() => move(i, i + 1)}
                  aria-label={`Move ${p.name} down`}
                >
                  ↓
                </button>
                <button
                  type="button"
                  className="ghost small"
                  onClick={() => onRemove(p.gmap_id)}
                  aria-label={`Remove ${p.name}`}
                >
                  ✕
                </button>
              </span>
            </li>
          ))}
        </ol>
      )}
      {route.status === "ok" && route.legs.length === 0 && pois.length > 0 && (
        <p className="muted">Pick another place, or allow location, to get directions.</p>
      )}
      {route.status === "loading" && <p className="muted">Finding route…</p>}
      {route.status === "error" && <p className="warn">{route.message}</p>}

      {route.status === "ok" && route.legs.length > 0 && (
        <>
          <p className="route-total">
            <strong>
              {totalMin.toFixed(0)} min · {totalKm.toFixed(1)} km
            </strong>{" "}
            <span className="muted">
              {transport.toLowerCase()} · {pois.length} stop{pois.length === 1 ? "" : "s"}
            </span>
            {mapsUrl && (
              <>
                {" "}
                <a className="ext" href={mapsUrl} target="_blank" rel="noreferrer">
                  Open in Google Maps
                </a>
              </>
            )}
          </p>
          <ol className="route-legs">
            {route.legs.map((leg, i) => (
              <li key={i}>
                <details>
                  <summary>
                    <span className="leg-stop">
                      {leg.from} → {leg.to}
                    </span>
                    <span className="muted">
                      {leg.minutes.toFixed(0)} min · {leg.km.toFixed(1)} km
                    </span>
                  </summary>
                  <ul className="route-steps">
                    {leg.steps.length === 0 && <li className="muted">No step detail returned.</li>}
                    {leg.steps.map((st, j) => (
                      <li key={j}>
                        {st.text || "Continue"}
                        <span className="muted"> ({st.distance})</span>
                      </li>
                    ))}
                  </ul>
                </details>
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  );
}

export function MapPanel({
  apiKey,
  configFailed,
  onRetryConfig,
  selectedPois,
  transport,
  onTransportChange,
  loc,
  onLocate: locate,
  onReorder,
  onRemove,
  browsePois,
  activePoi,
  onOpen,
  onCloseCard,
  onToggleRoute,
  routeFull,
  distances,
}: Props) {
  const [route, setRoute] = useState<RouteResult>(IDLE);

  // Live position when available; otherwise the route simply starts at the first place.
  const origin: Origin | null = useMemo(
    () =>
      loc.status === "ok"
        ? { name: "Your location", lat: loc.lat, lng: loc.lng, live: true }
        : null,
    [loc],
  );

  const mapsUrl = useMemo(() => {
    const pts = [
      ...(origin ? [`${origin.lat},${origin.lng}`] : []),
      ...selectedPois.map((p) => `${p.lat},${p.lon}`),
    ];
    return pts.length < 2 ? null : `https://www.google.com/maps/dir/${pts.join("/")}`;
  }, [selectedPois, origin]);

  const selectedIds = useMemo(() => new Set(selectedPois.map((p) => p.gmap_id)), [selectedPois]);
  // The open place keeps its marker even when a filter change drops it from the results list.
  const browseWithActive = useMemo(
    () =>
      activePoi && !browsePois.some((p) => p.gmap_id === activePoi.gmap_id)
        ? [...browsePois, activePoi]
        : browsePois,
    [browsePois, activePoi],
  );

  if (apiKey === null) {
    return (
      <section className="panel map-panel">
        {configFailed ? (
          <p className="warn">
            Could not load the map settings from the server.{" "}
            <button type="button" className="ghost" onClick={onRetryConfig}>
              Try again
            </button>
          </p>
        ) : (
          <p className="muted">Loading map…</p>
        )}
      </section>
    );
  }

  if (!apiKey) {
    return (
      <section className="panel map-panel">
        <p className="warn">
          Google Maps API key missing. Set <code>GOOGLE_MAPS_API_KEY</code> in the project{" "}
          <code>.env</code> and restart the API server.
        </p>
      </section>
    );
  }

  return (
    <>
      <section className="panel map-panel">
        <div className={`map-canvas${activePoi ? " has-card" : ""}`}>
          <APIProvider apiKey={apiKey}>
            <Map defaultCenter={SEATTLE_CENTER} defaultZoom={12} gestureHandling="greedy">
              <BrowseMarkers
                pois={browseWithActive}
                hideIds={selectedIds}
                activeId={activePoi?.gmap_id ?? null}
                onOpen={onOpen}
              />
              {selectedPois.map((p, i) => (
                <Marker
                  key={p.gmap_id}
                  position={{ lat: p.lat, lng: p.lon }}
                  title={`${i + 1}. ${p.name}`}
                  label={String(i + 1)}
                  zIndex={p.gmap_id === activePoi?.gmap_id ? 1000 : 500}
                  onClick={() => onOpen(p.gmap_id)}
                />
              ))}
              {origin && window.google?.maps && (
                <Marker
                  position={{ lat: origin.lat, lng: origin.lng }}
                  title="Your location"
                  icon={{
                    path: google.maps.SymbolPath.CIRCLE,
                    scale: 8,
                    fillColor: "#4285f4",
                    fillOpacity: 1,
                    strokeColor: "#ffffff",
                    strokeWeight: 2,
                  }}
                />
              )}
              <FitSelected pois={selectedPois} origin={origin} />
              <PanToActive poi={activePoi} />
              <DirectionsLayer
                pois={selectedPois}
                mode={transport}
                origin={origin}
                ready={loc.status !== "loading" && loc.status !== "idle"}
                onResult={setRoute}
              />
            </Map>
            {activePoi && (
              <PlaceCard
                key={activePoi.gmap_id}
                poi={activePoi}
                meta={poiMeta(activePoi, distances.get(activePoi.gmap_id))}
                routeIndex={
                  selectedIds.has(activePoi.gmap_id)
                    ? selectedPois.findIndex((p) => p.gmap_id === activePoi.gmap_id) + 1
                    : null
                }
                routeFull={routeFull}
                onToggleRoute={() => onToggleRoute(activePoi.gmap_id)}
                onClose={onCloseCard}
              />
            )}
          </APIProvider>
        </div>
      </section>
      <RoutePanel
        route={route}
        pois={selectedPois}
        transport={transport}
        onTransportChange={onTransportChange}
        mapsUrl={mapsUrl}
        loc={loc}
        origin={origin}
        onLocate={locate}
        onReorder={onReorder}
        onRemove={onRemove}
      />
    </>
  );
}
