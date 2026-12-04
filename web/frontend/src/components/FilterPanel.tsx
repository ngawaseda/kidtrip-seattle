import type { Filters, Scope, SortBy } from "../types";
import type { LocState } from "../lib/useUserLocation";
import { MultiSelect } from "./MultiSelect";

interface Props {
  filters: Filters;
  onChange: (next: Filters) => void;
  groupOptions: { value: string; label: string }[];
  themeOptions: string[];
  loc: LocState;
  onLocate: () => void;
}

const SORTS: { value: SortBy; label: string }[] = [
  { value: "weather", label: "Weather-aware (default)" },
  { value: "name", label: "Name, A to Z" },
  { value: "name_desc", label: "Name, Z to A" },
  { value: "rating", label: "Rating, high to low" },
  { value: "distance", label: "Distance from my location" },
  { value: "indoor", label: "Indoor first" },
  { value: "outdoor", label: "Outdoor first" },
];

const AGE = ["preschoolers", "children", "youth", "mixed_age"];
const SEASON = ["summer", "winter", "yearround"];
const EXPOSURE = ["indoor", "outdoor", "mixed"];
// Only the wheelchair flag has data (Seattle POIs); the other flags matched nothing.
const ACCESS = [{ value: "wheelchair_friendly", label: "wheelchair friendly" }];

export function FilterPanel({
  filters,
  onChange,
  groupOptions,
  themeOptions,
  loc,
  onLocate,
}: Props) {
  const set = (patch: Partial<Filters>) => onChange({ ...filters, ...patch });
  const activeCount =
    filters.groups.length +
    filters.themes.length +
    filters.ageGroups.length +
    filters.seasonalities.length +
    filters.exposures.length +
    filters.accessibility.length +
    (filters.query.trim() ? 1 : 0);

  const reset = () =>
    onChange({
      ...filters,
      groups: [],
      themes: [],
      ageGroups: [],
      seasonalities: [],
      exposures: [],
      accessibility: [],
      query: "",
    });

  return (
    <aside className="panel filters">
      <h2 className="section-title">Sort</h2>
      <label className="field">
        <span>Sort results by</span>
        <select value={filters.sortBy} onChange={(e) => set({ sortBy: e.target.value as SortBy })}>
          {SORTS.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label}
            </option>
          ))}
        </select>
      </label>
      {filters.sortBy === "distance" && (
        <p className="muted sort-note">
          {loc.status === "ok" && "Nearest first, measured from your current location."}
          {(loc.status === "loading" || loc.status === "idle") && "Finding your location…"}
          {loc.status === "unavailable" && (
            <>
              {loc.message} Showing the default order.{" "}
              <button type="button" className="link" onClick={onLocate}>
                Try again
              </button>
            </>
          )}
        </p>
      )}

      <div className="filters-head">
        <h2>Filters</h2>
        {activeCount > 0 && (
          <button type="button" className="ghost small" onClick={reset}>
            Reset ({activeCount})
          </button>
        )}
      </div>

      <label className="field">
        <span>Scope</span>
        <select value={filters.scope} onChange={(e) => set({ scope: e.target.value as Scope })}>
          <option value="seattle">Seattle only</option>
          <option value="wa">WA-wide</option>
        </select>
      </label>

      <label className="field">
        <span>Search name</span>
        <input
          type="search"
          value={filters.query}
          placeholder="e.g. aquarium"
          onChange={(e) => set({ query: e.target.value })}
        />
      </label>

      <MultiSelect
        label="Category"
        options={groupOptions}
        selected={filters.groups}
        onChange={(groups) => set({ groups })}
      />
      <MultiSelect
        label="Theme"
        options={themeOptions}
        selected={filters.themes}
        onChange={(themes) => set({ themes })}
      />
      <MultiSelect
        label="Age group"
        options={AGE}
        selected={filters.ageGroups}
        onChange={(ageGroups) => set({ ageGroups })}
      />
      <MultiSelect
        label="Seasonality"
        options={SEASON}
        selected={filters.seasonalities}
        onChange={(seasonalities) => set({ seasonalities })}
      />
      <MultiSelect
        label="Indoor / outdoor"
        options={EXPOSURE}
        selected={filters.exposures}
        onChange={(exposures) => set({ exposures })}
      />
      <MultiSelect
        label="Accessibility"
        options={ACCESS}
        selected={filters.accessibility}
        onChange={(accessibility) => set({ accessibility })}
      />
    </aside>
  );
}
