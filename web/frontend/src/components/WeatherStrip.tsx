import type { WeatherPayload } from "../types";

interface Props {
  weather: WeatherPayload | null;
  error: string | null;
  loading: boolean;
}

export function WeatherStrip({ weather, error, loading }: Props) {
  if (loading) return <div className="weather">Loading Seattle weather…</div>;
  if (error) return <div className="weather warn">Weather unavailable: {error}</div>;
  if (!weather) return null;

  return (
    <div className={`weather ${weather.recommend_indoor ? "prefer-indoor" : ""}`}>
      <div className="weather-main">
        <strong>{weather.temp_f != null ? `${Math.round(weather.temp_f)}°F` : "—"}</strong>
        <span>{weather.short_forecast}</span>
        <span className="muted">
          precip {weather.precip_prob != null ? `${weather.precip_prob}%` : "—"}
          {weather.heat_index_f != null ? ` · HI ${Math.round(weather.heat_index_f)}°F` : ""}
          {weather.wind_chill_f != null ? ` · WC ${Math.round(weather.wind_chill_f)}°F` : ""}
        </span>
      </div>
      {weather.recommend_indoor && (
        <div className="badge" title={weather.reasons.join("\n")}>
          Prefer indoor
        </div>
      )}
    </div>
  );
}
