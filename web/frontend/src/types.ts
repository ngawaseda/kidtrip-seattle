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

export type WeatherIcon = "sun" | "partly" | "cloudy" | "rain" | "snow" | "storm" | "fog";

/** One day of the NWS 7-day forecast (GET /api/weather -> daily), with that day's indoor rule. */
export interface DailyForecast {
  date: string; // YYYY-MM-DD, local date of the forecast
  name?: string | null;
  high_f: number | null;
  low_f: number | null;
  precip_prob: number | null;
  short_forecast: string;
  icon: WeatherIcon | string;
  wind_mph: number | null;
  heat_index_f: number | null;
  wind_chill_f: number | null;
  is_rainy: boolean;
  recommend_indoor: boolean;
  reasons: string[];
}

export interface WeatherPayload {
  /** Set only on the "planned day" copy built in App: the day the list is ranked for. */
  date?: string;
  icon?: WeatherIcon | string;
  daily?: DailyForecast[];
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

/** Offline details from the Google Local dataset (GET /api/place/{gmap_id}). */
export interface DatasetPlace {
  address: string | null;
  price: string | null;
  description: string | null;
  hours: [string, string][] | null;
  features: string[];
  status: "permanently_closed" | "temporarily_closed" | null;
  rating: number | null;
  n_reviews: number | null;
  reviews: { author: string; rating: number; text: string; date: string | null }[];
  /** Reviewer photo URLs without a size suffix; append "=w640". */
  photos: string[];
}

export interface PlaceReview {
  author: string;
  authorUrl?: string;
  rating: number | null;
  text: string;
  when?: string;
}

export interface PlacePhoto {
  url: string;
  credit?: string;
}

/** One normalised source (Google Places live, or the offline dataset) rendered by the card. */
export interface PlaceInfo {
  source: "google" | "dataset";
  address?: string;
  phone?: string;
  website?: string;
  mapsUrl?: string;
  rating?: number | null;
  ratingCount?: number | null;
  summary?: string;
  price?: string;
  status?: "permanently_closed" | "temporarily_closed" | null;
  hours?: string[];
  features?: string[];
  photos: PlacePhoto[];
  reviews: PlaceReview[];
}
