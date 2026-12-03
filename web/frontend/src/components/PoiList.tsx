import type { Poi, WeatherPayload } from "../types";
import { outdoorDimmed } from "../lib/recommend";

interface Props {
  pois: Poi[];
  totalFiltered: number;
  selected: Set<string>;
  maxSelected: number;
  weather: WeatherPayload | null;
  /** Miles from the user's location, by gmap_id (empty when location is unknown). */
  distances: Map<string, number>;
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
            <li key={p.gmap_id} className={dim ? "dim" : undefined} title={dim ? weather?.reasons?.join("; ") : undefined}>
              <label className="poi-row">
                <input
                  type="checkbox"
                  checked={selected.has(p.gmap_id)}
                  disabled={full && !selected.has(p.gmap_id)}
                  title={full && !selected.has(p.gmap_id) ? `Max ${maxSelected} places` : undefined}
                  onChange={() => onToggle(p.gmap_id)}
                />
                <span className="poi-main">
                  <strong>{p.name}</strong>
                  <span className="meta">
                    {p.exposure} · {p.age_group} · {p.seasonality}
                    {p.theme ? ` · ${p.theme}` : ""}
                    {p.avg_rating != null ? ` · ★ ${p.avg_rating.toFixed(1)}` : ""}
                    {distances.has(p.gmap_id) ? ` · ${distances.get(p.gmap_id)!.toFixed(1)} mi` : ""}
                  </span>
                </span>
              </label>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
