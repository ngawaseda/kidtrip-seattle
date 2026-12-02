import { useEffect, useMemo, useRef, useState } from "react";
import {
  APIProvider,
  Map,
  Marker,
  useMap,
  useMapsLibrary,
} from "@vis.gl/react-google-maps";
import type { Poi, TransportMode } from "../types";

const SEATTLE_CENTER = { lat: 47.6205, lng: -122.3493 };

interface Props {
  apiKey: string;
  selectedPois: Poi[];
  transport: TransportMode;
  onTransportChange: (m: TransportMode) => void;
}

function DirectionsLayer({ pois, mode }: { pois: Poi[]; mode: TransportMode }) {
  const map = useMap();
  const routesLib = useMapsLibrary("routes");
  const rendererRef = useRef<google.maps.DirectionsRenderer | null>(null);
  const [info, setInfo] = useState("");

  useEffect(() => {
    if (!map || !routesLib || pois.length === 0) {
      rendererRef.current?.setMap(null);
      setInfo("");
      return;
    }

    const service = new routesLib.DirectionsService();
    if (!rendererRef.current) {
      rendererRef.current = new routesLib.DirectionsRenderer({
        suppressMarkers: true,
        map,
      });
    } else {
      rendererRef.current.setMap(map);
    }

    const req: google.maps.DirectionsRequest = {
      origin:
        pois.length === 1
          ? SEATTLE_CENTER
          : { lat: pois[0].lat, lng: pois[0].lon },
      destination: { lat: pois[pois.length - 1].lat, lng: pois[pois.length - 1].lon },
      travelMode: mode as google.maps.TravelMode,
    };
    if (pois.length > 2) {
      req.waypoints = pois.slice(1, -1).map((p) => ({
        location: { lat: p.lat, lng: p.lon },
        stopover: true,
      }));
    }

    service.route(req, (result, status) => {
      if (status === "OK" && result) {
        rendererRef.current?.setDirections(result);
        const legs = result.routes[0]?.legs || [];
        const mins = legs.reduce((s, l) => s + (l.duration?.value || 0), 0) / 60;
        const km = legs.reduce((s, l) => s + (l.distance?.value || 0), 0) / 1000;
        setInfo(`${mode.toLowerCase()}: ~${mins.toFixed(0)} min · ${km.toFixed(1)} km`);
      } else {
        setInfo(`Directions unavailable (${status})`);
      }
    });

    return () => {
      rendererRef.current?.setMap(null);
    };
  }, [map, routesLib, pois, mode]);

  return info ? <div className="route-info">{info}</div> : null;
}

function FitSelected({ pois }: { pois: Poi[] }) {
  const map = useMap();
  useEffect(() => {
    if (!map || pois.length === 0 || !window.google?.maps) return;
    if (pois.length === 1) {
      map.setCenter({ lat: pois[0].lat, lng: pois[0].lon });
      map.setZoom(14);
      return;
    }
    const bounds = new google.maps.LatLngBounds();
    pois.forEach((p) => bounds.extend({ lat: p.lat, lng: p.lon }));
    map.fitBounds(bounds, 64);
  }, [map, pois]);
  return null;
}

export function MapPanel({ apiKey, selectedPois, transport, onTransportChange }: Props) {
  const mapsUrl = useMemo(() => {
    if (selectedPois.length === 0) return null;
    const path = selectedPois.map((p) => `${p.lat},${p.lon}`).join("/");
    return `https://www.google.com/maps/dir/${SEATTLE_CENTER.lat},${SEATTLE_CENTER.lng}/${path}`;
  }, [selectedPois]);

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
    <section className="panel map-panel">
      <div className="map-toolbar">
        <label>
          Transport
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
        {mapsUrl && (
          <a className="ext" href={mapsUrl} target="_blank" rel="noreferrer">
            Open in Google Maps
          </a>
        )}
        <span className="muted">{selectedPois.length} selected</span>
      </div>
      <div className="map-canvas">
        <APIProvider apiKey={apiKey}>
          <Map
            defaultCenter={SEATTLE_CENTER}
            defaultZoom={12}
            gestureHandling="greedy"
          >
            {selectedPois.map((p) => (
              <Marker
                key={p.gmap_id}
                position={{ lat: p.lat, lng: p.lon }}
                title={p.name}
              />
            ))}
            <FitSelected pois={selectedPois} />
            {selectedPois.length > 0 && (
              <DirectionsLayer pois={selectedPois} mode={transport} />
            )}
          </Map>
        </APIProvider>
      </div>
    </section>
  );
}
