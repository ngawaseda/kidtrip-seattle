import type { Poi, WeatherPayload } from "../types";
import { outdoorDimmed } from "../lib/recommend";
import { poiMeta } from "../lib/format";

interface Props {
  pois: Poi[];
  totalFiltered: number;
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
  return (
    <section className="panel list">
      <div className="list-head">
        <h2>
          Places{" "}
          <span className="muted">
            ({pois.length}
            {totalFiltered > pois.length ? ` of ${totalFiltered}` : ""})
          </span>
        </h2>
        <div className="list-actions">
          <button type="button" onClick={onSelectVisible}>
            Select first {Math.min(maxSelected, pois.length)}
          </button>
          <button type="button" className="ghost" onClick={onClear}>
            Clear ({selected.size}/{maxSelected})
          </button>
        </div>
      </div>
      {full && <p className="muted">Maximum of {maxSelected} places selected.</p>}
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
    </section>
  );
}
