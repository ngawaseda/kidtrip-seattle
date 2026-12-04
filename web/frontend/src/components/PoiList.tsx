import type { Poi, WeatherPayload } from "../types";
import { outdoorDimmed } from "../lib/recommend";
import { poiMeta } from "../lib/format";

export const PAGE_SIZES = [10, 20, 50] as const;

interface Props {
  /** The places on the current page. */
  pois: Poi[];
  totalFiltered: number;
  page: number; // 1-based
  pageSize: number;
  onPage: (page: number) => void;
  onPageSize: (size: number) => void;
  selected: Set<string>;
  maxSelected: number;
  weather: WeatherPayload | null;
  /** Miles from the user's location, by gmap_id (empty when location is unknown). */
  distances: Map<string, number>;
  /** gmap_id of the place whose card is open on the map. */
  activeId: string | null;
  onOpen: (id: string) => void;
  onToggle: (id: string) => void;
  onSelectVisible: () => void;
  onClear: () => void;
}

export function PoiList({
  pois,
  totalFiltered,
  page,
  pageSize,
  onPage,
  onPageSize,
  selected,
  maxSelected,
  weather,
  distances,
  activeId,
  onOpen,
  onToggle,
  onSelectVisible,
  onClear,
}: Props) {
  const full = selected.size >= maxSelected;
  const pageCount = Math.max(1, Math.ceil(totalFiltered / pageSize));
  const first = totalFiltered === 0 ? 0 : (page - 1) * pageSize + 1;
  const last = (page - 1) * pageSize + pois.length;
  return (
    <section className="panel list">
      <div className="list-head">
        <h2>
          Places{" "}
          <span className="muted">
            ({totalFiltered > pois.length ? `${first}–${last} of ${totalFiltered}` : totalFiltered})
          </span>
        </h2>
        <div className="list-actions">
          <button type="button" onClick={onSelectVisible}>
            Select this page ({Math.min(maxSelected, pois.length)})
          </button>
          <button type="button" className="ghost" onClick={onClear}>
            Clear ({selected.size}/{maxSelected})
          </button>
        </div>
      </div>
      {full && <p className="muted">Maximum of {maxSelected} places selected.</p>}
      <nav className="pager" aria-label="Result pages">
        <button type="button" onClick={() => onPage(1)} disabled={page <= 1} aria-label="First page" title="First page">
          «
        </button>
        <button type="button" onClick={() => onPage(page - 1)} disabled={page <= 1} aria-label="Previous page" title="Previous page">
          ‹
        </button>
        <span className="pager-info" aria-live="polite">
          Page {page} of {pageCount}
        </span>
        <button type="button" onClick={() => onPage(page + 1)} disabled={page >= pageCount} aria-label="Next page" title="Next page">
          ›
        </button>
        <button type="button" onClick={() => onPage(pageCount)} disabled={page >= pageCount} aria-label="Last page" title="Last page">
          »
        </button>
        <label className="pager-size">
          <span>Per page</span>
          <select value={pageSize} onChange={(e) => onPageSize(Number(e.target.value))} aria-label="Places per page">
            {PAGE_SIZES.map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </label>
      </nav>
      <ul className="poi-ul">
        {pois.map((p) => {
          const dim = outdoorDimmed(p, weather);
          return (
            <li
              key={p.gmap_id}
              id={`poi-${p.gmap_id}`}
              className={[dim ? "dim" : "", activeId === p.gmap_id ? "active" : ""].filter(Boolean).join(" ") || undefined}
              title={dim ? weather?.reasons?.join("; ") : undefined}
            >
              <div className="poi-row">
                <input
                  type="checkbox"
                  aria-label={`Add ${p.name} to route`}
                  checked={selected.has(p.gmap_id)}
                  disabled={full && !selected.has(p.gmap_id)}
                  title={full && !selected.has(p.gmap_id) ? `Max ${maxSelected} places` : "Add to route"}
                  onChange={() => onToggle(p.gmap_id)}
                />
                <button
                  type="button"
                  className="poi-main"
                  aria-pressed={activeId === p.gmap_id}
                  onClick={() => onOpen(p.gmap_id)}
                >
                  <strong>{p.name}</strong>
                  <span className="meta">{poiMeta(p, distances.get(p.gmap_id))}</span>
                </button>
              </div>
            </li>
          );
        })}
      </ul>
      {totalFiltered === 0 && <p className="muted">No places match these filters.</p>}
    </section>
  );
}
