export type Scope = "seattle" | "wa";

export type Exposure = "indoor" | "outdoor" | "mixed";
export type AgeGroup = "preschoolers" | "children" | "youth" | "mixed_age";
export type Seasonality = "summer" | "winter" | "yearround";
export type TransportMode = "WALKING" | "DRIVING" | "TRANSIT" | "BICYCLING";

export interface Poi {
  gmap_id: string;
  name: string;
  lat: number;
  lon: number;
  categories: string[];
  groups: string[];
  theme: string;
  age_group: AgeGroup | string;
  seasonality: Seasonality | string;
  exposure: Exposure | string;
  accessibility: string[];
  region: string;
  avg_rating: number | null;
}

export interface WeatherPayload {
  lat: number;
  lon: number;
  start_time?: string;
  temp_f: number | null;
  precip_prob: number | null;
  wind_mph: number | null;
  humidity: number | null;
  short_forecast: string;
  heat_index_f: number | null;
  wind_chill_f: number | null;
  is_rainy: boolean;
  recommend_indoor: boolean;
  reasons: string[];
  upcoming?: Array<{
    startTime?: string;
    temperature_f?: number;
    precip_prob?: number | null;
    short_forecast?: string;
  }>;
}

export type SortBy =
  | "weather"
  | "name"
  | "name_desc"
  | "rating"
  | "distance"
  | "indoor"
  | "outdoor";

export interface Filters {
  scope: Scope;
  sortBy: SortBy;
  groups: string[];
  themes: string[];
  ageGroups: string[];
  seasonalities: string[];
  exposures: string[];
  accessibility: string[];
  query: string;
}
