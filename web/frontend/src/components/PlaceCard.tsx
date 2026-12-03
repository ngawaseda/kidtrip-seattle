import { useEffect, useMemo, useState } from "react";
import { useMapsLibrary } from "@vis.gl/react-google-maps";
import { usePlaceCard } from "../lib/usePlaceCard";
import type { PlacePhoto, PlaceReview, Poi } from "../types";

interface Props {
  poi: Poi;
  /** Labels shown under the name, same text as in the results list. */
  meta: string;
  routeIndex: number | null; // 1-based stop number when the place is in the route
  routeFull: boolean;
  onToggleRoute: () => void;
  onClose: () => void;
}

const stars = (n: number | null | undefined) => {
  const k = Math.round(n ?? 0);
  return "★★★★★".slice(0, k) + "☆☆☆☆☆".slice(0, 5 - k);
};

function cidUrl(gmapId: string): string | null {
  try {
    return `https://maps.google.com/?cid=${BigInt("0x" + gmapId.split(":")[1]).toString()}`;
  } catch {
    return null;
  }
}

function Photos({ photos, loading, name }: { photos: PlacePhoto[] | null; loading: boolean; name: string }) {
  const [i, setI] = useState(0);
  const [bad, setBad] = useState<Set<string>>(new Set());
  const ok = useMemo(() => (photos ?? []).filter((p) => !bad.has(p.url)), [photos, bad]);

  if (photos === null && loading) return <div className="pc-photo pc-skeleton" aria-busy="true" />;
  if (ok.length === 0) return <div className="pc-photo pc-nophoto">No photos available</div>;
  const idx = Math.min(i, ok.length - 1);
  const cur = ok[idx];
  const go = (d: number) => setI((idx + d + ok.length) % ok.length);
  return (
    <div className="pc-photo">
      <img
        key={cur.url}
        src={cur.url}
        alt={`${name}, photo ${idx + 1} of ${ok.length}`}
        loading="lazy"
        referrerPolicy="no-referrer"
        onError={() => setBad((s) => new Set(s).add(cur.url))}
      />
      {ok.length > 1 && (
        <>
          <button type="button" className="pc-nav pc-prev" aria-label="Previous photo" onClick={() => go(-1)}>
            ‹
          </button>
          <button type="button" className="pc-nav pc-next" aria-label="Next photo" onClick={() => go(1)}>
            ›
          </button>
          <span className="pc-dots" aria-hidden="true">
            {ok.slice(0, 12).map((_, k) => (
              <span key={k} className={k === idx ? "on" : undefined} />
            ))}
          </span>
        </>
      )}
      {cur.credit && <span className="pc-credit">Photo: {cur.credit}</span>}
    </div>
  );
}

function Reviews({ reviews, live }: { reviews: PlaceReview[]; live: boolean }) {
  const [all, setAll] = useState(false);
  const shown = all ? reviews : reviews.slice(0, 2);
  if (reviews.length === 0) return <p className="muted">No review text available.</p>;
  return (
    <>
      <ul className="pc-reviews">
        {shown.map((r, k) => (
          <li key={k}>
            <div className="pc-rev-head">
              <strong>
                {r.authorUrl ? (
                  <a href={r.authorUrl} target="_blank" rel="noreferrer">
                    {r.author}
                  </a>
                ) : (
                  r.author
                )}
              </strong>
              {r.rating != null && (
                <span className="pc-stars" aria-label={`${r.rating} out of 5`}>
                  {stars(r.rating)}
                </span>
              )}
              {r.when && <span className="muted">{r.when}</span>}
            </div>
            <p>{r.text}</p>
          </li>
        ))}
      </ul>
      {reviews.length > 2 && (
        <button type="button" className="link" onClick={() => setAll((a) => !a)}>
          {all ? "Show fewer reviews" : `Show ${reviews.length - 2} more`}
        </button>
      )}
      <p className="pc-source muted">
        {live
          ? "Photos and reviews from Google Maps."
          : "Photos and reviews shared by Google Maps users (offline dataset, 2010–2021; may be out of date)."}
      </p>
    </>
  );
}

export function PlaceCard({ poi, meta, routeIndex, routeFull, onToggleRoute, onClose }: Props) {
  const placesLib = useMapsLibrary("places");
  const { dataset: ds, datasetLoading, google: live, googleState } = usePlaceCard(poi, placesLib);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const liveLoading = googleState === "loading";
  const photos = live?.photos.length ? live.photos : liveLoading ? null : (ds?.photos ?? []);
  const reviews = live?.reviews.length ? live.reviews : liveLoading ? null : (ds?.reviews ?? []);
  const reviewsAreLive = Boolean(live?.reviews.length);

  const address = live?.address ?? ds?.address;
  const rating = live?.rating ?? ds?.rating;
  const ratingCount = live?.ratingCount ?? ds?.ratingCount;
  const status = live?.status ?? ds?.status;
  const hours = live?.hours ?? ds?.hours;
  const summary = live?.summary ?? ds?.summary;
  const price = live?.price ?? ds?.price;
  const mapsUrl = live?.mapsUrl ?? cidUrl(poi.gmap_id) ?? `https://www.google.com/maps/search/?api=1&query=${poi.lat},${poi.lon}`;

  return (
    <aside className="place-card" role="dialog" aria-label={poi.name}>
      <button type="button" className="pc-close" aria-label="Close place card" onClick={onClose}>
        ✕
      </button>
      <Photos photos={photos} loading={liveLoading || datasetLoading} name={poi.name} />
      <div className="pc-body">
        <h3>{poi.name}</h3>
        <p className="meta">{meta}</p>
        {status && (
          <p className="pc-closed">
            {status === "permanently_closed" ? "Permanently closed" : "Temporarily closed"}
          </p>
        )}
        {(rating != null || price) && (
          <p className="pc-rating">
            {rating != null && (
              <>
                <strong>{rating.toFixed(1)}</strong> <span className="pc-stars">{stars(rating)}</span>
                {ratingCount != null && (
                  <span className="muted">
                    {" "}
                    ({ratingCount.toLocaleString()}
                    {live ? " Google reviews" : " reviews"})
                  </span>
                )}
              </>
            )}
            {price && <span className="muted"> · {price}</span>}
          </p>
        )}
        {address && <p className="pc-address">📍 {address}</p>}
        {summary && <p className="pc-summary">{summary}</p>}

        {ds?.features && ds.features.length > 0 && (
          <ul className="pc-chips" aria-label="Features">
            {ds.features.slice(0, 8).map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        )}

        {hours && hours.length > 0 && (
          <details className="pc-hours">
            <summary>Opening hours</summary>
            <ul>
              {hours.map((h) => (
                <li key={h}>{h}</li>
              ))}
            </ul>
          </details>
        )}

        <div className="pc-actions">
          <button
            type="button"
            className={routeIndex ? "ghost" : undefined}
            disabled={!routeIndex && routeFull}
            onClick={onToggleRoute}
          >
            {routeIndex ? `Remove from route (stop ${routeIndex})` : "Add to route"}
          </button>
          <a className="pc-link" href={mapsUrl} target="_blank" rel="noreferrer">
            Open in Google Maps
          </a>
          {live?.website && (
            <a className="pc-link" href={live.website} target="_blank" rel="noreferrer">
              Website
            </a>
          )}
          {live?.phone && (
            <a className="pc-link" href={`tel:${live.phone}`}>
              {live.phone}
            </a>
          )}
        </div>
        {!routeIndex && routeFull && <p className="muted">Route is full; remove a stop first.</p>}

        <h4>Reviews</h4>
        {reviews === null ? (
          <p className="muted">Loading reviews…</p>
        ) : (
          <Reviews reviews={reviews} live={reviewsAreLive} />
        )}
        {(googleState === "nomatch" || googleState === "error") && (
          <p className="pc-source muted">
            {googleState === "nomatch"
              ? "No matching Google listing found; showing dataset information."
              : "Live Google details are unavailable right now; showing dataset information."}
          </p>
        )}
      </div>
    </aside>
  );
}
