import { useEffect, useState } from "react";
import { fetchPlace } from "../api";
import type { DatasetPlace, PlaceInfo, Poi } from "../types";

export type LiveState = "loading" | "ok" | "nomatch" | "error";

export interface PlaceCardData {
  dataset: PlaceInfo | null;
  datasetLoading: boolean;
  google: PlaceInfo | null;
  googleState: LiveState;
}

const DAY_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

function fromDataset(d: DatasetPlace): PlaceInfo {
  const hours = d.hours
    ? [...d.hours]
        .sort((a, b) => DAY_ORDER.indexOf(a[0]) - DAY_ORDER.indexOf(b[0]))
        .map(([day, h]) => `${day}: ${h}`)
    : undefined;
  return {
    source: "dataset",
    address: d.address ?? undefined,
    rating: d.rating,
    ratingCount: d.n_reviews,
    summary: d.description ?? undefined,
    price: d.price ?? undefined,
    status: d.status,
    hours,
    features: d.features,
    photos: d.photos.map((u) => ({ url: `${u}=w640` })),
    reviews: d.reviews.map((r) => ({
      author: r.author === "Unknown" ? "Google user" : r.author,
      rating: r.rating,
      text: r.text,
      when: r.date ?? undefined,
    })),
  };
}

// ---- matching a Places result to our record ---------------------------------------------------

const norm = (s: string) =>
  s
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[^a-z0-9 ]+/g, " ")
    .split(/\s+/)
    .filter((w) => w && !["the", "of", "and", "a", "at", "in", "seattle"].includes(w));

function metres(a: { lat: number; lng: number }, b: { lat: number; lng: number }): number {
  const R = 6371000;
  const rad = (x: number) => (x * Math.PI) / 180;
  const dLat = rad(b.lat - a.lat);
  const dLng = rad(b.lng - a.lng);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

/** Same business? Close by, and the names share most of their words (or are very close by). */
export function isSamePlace(poi: Poi, name: string, lat: number, lng: number): boolean {
  const d = metres({ lat: poi.lat, lng: poi.lon }, { lat, lng });
  if (d > 350) return false;
  const a = new Set(norm(poi.name));
  const b = new Set(norm(name));
  if (a.size === 0 || b.size === 0) return d < 40;
  const shared = [...a].filter((w) => b.has(w)).length;
  const overlap = shared / Math.min(a.size, b.size);
  return overlap >= 0.6 || (d < 60 && shared >= 1);
}

// ---- Google Places (live) ---------------------------------------------------------------------

// Places results are kept for the session only (not persisted), as the Google terms require.
const liveCache = new Map<string, PlaceInfo | null>();

const FIELDS = [
  "displayName",
  "formattedAddress",
  "location",
  "rating",
  "userRatingCount",
  "photos",
  "reviews",
  "regularOpeningHours",
  "nationalPhoneNumber",
  "websiteURI",
  "googleMapsURI",
  "editorialSummary",
  "businessStatus",
];

const PRICE: Record<string, string> = {
  INEXPENSIVE: "$",
  MODERATE: "$$",
  EXPENSIVE: "$$$",
  VERY_EXPENSIVE: "$$$$",
};

async function fetchLive(poi: Poi, lib: google.maps.PlacesLibrary): Promise<PlaceInfo | null> {
  const { places } = await lib.Place.searchByText({
    textQuery: `${poi.name}, ${poi.region === "seattle" ? "Seattle, WA" : "Washington"}`,
    fields: FIELDS,
    locationBias: { center: { lat: poi.lat, lng: poi.lon }, radius: 400 },
    maxResultCount: 3,
  });
  const hit = places.find((p) => {
    const loc = p.location;
    return loc && isSamePlace(poi, p.displayName ?? "", loc.lat(), loc.lng());
  });
  if (!hit) return null;

  const status =
    hit.businessStatus === "CLOSED_PERMANENTLY"
      ? "permanently_closed"
      : hit.businessStatus === "CLOSED_TEMPORARILY"
        ? "temporarily_closed"
        : null;
  return {
    source: "google",
    address: hit.formattedAddress ?? undefined,
    phone: hit.nationalPhoneNumber ?? undefined,
    website: hit.websiteURI ?? undefined,
    mapsUrl: hit.googleMapsURI ?? undefined,
    rating: hit.rating,
    ratingCount: hit.userRatingCount,
    summary: hit.editorialSummary ?? undefined,
    price: hit.priceLevel ? PRICE[String(hit.priceLevel)] : undefined,
    status,
    hours: hit.regularOpeningHours?.weekdayDescriptions,
    photos: (hit.photos ?? []).slice(0, 10).map((ph) => ({
      url: ph.getURI({ maxWidth: 640 }),
      credit: ph.authorAttributions?.[0]?.displayName,
    })),
    reviews: (hit.reviews ?? []).map((r) => ({
      author: r.authorAttribution?.displayName ?? "Google user",
      authorUrl: r.authorAttribution?.uri ?? undefined,
      rating: r.rating,
      text: r.text ?? "",
      when: r.relativePublishTimeDescription ?? undefined,
    })),
  };
}

/** Loads both sources on demand when `poi` changes: the offline dataset right away, Google live. */
export function usePlaceCard(poi: Poi | null, placesLib: google.maps.PlacesLibrary | null): PlaceCardData {
  const id = poi?.gmap_id ?? null;
  const [dataset, setDataset] = useState<PlaceInfo | null>(null);
  const [datasetLoading, setDatasetLoading] = useState(false);
  const [google, setGoogle] = useState<PlaceInfo | null>(null);
  const [googleState, setGoogleState] = useState<LiveState>("loading");

  useEffect(() => {
    setDataset(null);
    if (!id) return;
    let cancelled = false;
    setDatasetLoading(true);
    fetchPlace(id)
      .then((d) => !cancelled && setDataset(d ? fromDataset(d) : null))
      .catch(() => !cancelled && setDataset(null))
      .finally(() => !cancelled && setDatasetLoading(false));
    return () => {
      cancelled = true;
    };
  }, [id]);

  useEffect(() => {
    setGoogle(null);
    if (!poi) return;
    if (liveCache.has(poi.gmap_id)) {
      const hit = liveCache.get(poi.gmap_id) ?? null;
      setGoogle(hit);
      setGoogleState(hit ? "ok" : "nomatch");
      return;
    }
    setGoogleState("loading");
    if (!placesLib) {
      // Stays "loading" until the library arrives (this effect then re-runs); give up after 8 s.
      const t = setTimeout(() => setGoogleState((s) => (s === "loading" ? "error" : s)), 8000);
      return () => clearTimeout(t);
    }
    let cancelled = false;
    fetchLive(poi, placesLib)
      .then((info) => {
        liveCache.set(poi.gmap_id, info);
        if (cancelled) return;
        setGoogle(info);
        setGoogleState(info ? "ok" : "nomatch");
      })
      .catch(() => {
        if (!cancelled) setGoogleState("error");
      });
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, placesLib]);

  return { dataset, datasetLoading, google, googleState };
}
