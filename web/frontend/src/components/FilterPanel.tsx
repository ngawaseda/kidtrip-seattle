import type { Filters, Scope } from "../types";
import { MultiSelect } from "./MultiSelect";

interface Props {
  filters: Filters;
  onChange: (next: Filters) => void;
  groupOptions: { value: string; label: string }[];
  themeOptions: string[];
}

const AGE = ["preschoolers", "children", "youth", "mixed_age"];
const SEASON = ["summer", "winter", "yearround", "seasonal_other"];
const EXPOSURE = ["indoor", "outdoor", "mixed"];
const ACCESS = [
  { value: "wheelchair_friendly", label: "wheelchair friendly" },
  { value: "stroller_friendly", label: "stroller friendly" },
  { value: "transit_accessible", label: "transit accessible" },
  { value: "parking_available", label: "parking available" },
];

export function FilterPanel({
  filters,
  onChange,
  groupOptions,
  themeOptions,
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
