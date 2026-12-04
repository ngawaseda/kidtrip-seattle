import type { DailyForecast, WeatherPayload } from "../types";

interface Props {
  weather: WeatherPayload | null;
  error: string | null;
  loading: boolean;
  /** Date (YYYY-MM-DD) the list is planned for; null = now. */
  plannedDate: string | null;
  onPlan: (date: string | null) => void;
}

function Icon({ kind }: { kind: string }) {
  const common = { viewBox: "0 0 32 32", width: 30, height: 30, "aria-hidden": true, fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round" as const, strokeLinejoin: "round" as const };
  const cloud = <path d="M9 22h14a5 5 0 0 0 .6-9.96A7 7 0 0 0 10 11.5 5.3 5.3 0 0 0 9 22z" />;
  switch (kind) {
    case "sun":
      return (
        <svg {...common} className="wx-ic sun">
          <circle cx="16" cy="16" r="5" />
          <path d="M16 4v3M16 25v3M4 16h3M25 16h3M7.5 7.5l2 2M22.5 22.5l2 2M7.5 24.5l2-2M22.5 9.5l2-2" />
        </svg>
      );
    case "partly":
      return (
        <svg {...common} className="wx-ic sun">
          <circle cx="11" cy="11" r="4" />
          <path d="M11 3v2M3 11h2M5.5 5.5l1.4 1.4M16.5 5.5l-1.4 1.4" />
          <path className="cloud" d="M12 26h12a4.5 4.5 0 0 0 .5-8.97A6 6 0 0 0 13.5 18 4.6 4.6 0 0 0 12 26z" />
        </svg>
      );
    case "rain":
      return (
        <svg {...common} className="wx-ic rain">
          {cloud}
          <path d="M11 25l-1.5 3M17 25l-1.5 3M23 25l-1.5 3" />
        </svg>
      );
    case "snow":
      return (
        <svg {...common} className="wx-ic snow">
          {cloud}
          <path d="M11 26h.01M16 28h.01M21 26h.01M13.5 24.5h.01M18.5 24.5h.01" strokeWidth={3} />
        </svg>
      );
    case "storm":
      return (
        <svg {...common} className="wx-ic storm">
          {cloud}
          <path d="M16 22l-3 5h4l-2 4" />
        </svg>
      );
    case "fog":
      return (
        <svg {...common} className="wx-ic cloudy">
          <path d="M6 12h20M4 17h22M8 22h18" />
        </svg>
      );
    default:
      return (
        <svg {...common} className="wx-ic cloudy">
          {cloud}
        </svg>
      );
  }
}

const dow = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString("en-US", { weekday: "short" });
const md = (iso: string) => new Date(`${iso}T12:00:00`).toLocaleDateString("en-US", { month: "short", day: "numeric" });

export function WeatherCard({ weather, error, loading, plannedDate, onPlan }: Props) {
  if (loading) return <div className="wx">Loading Seattle weather…</div>;
  if (error) return <div className="wx warn">Weather unavailable: {error}</div>;
  if (!weather) return null;

  const daily: DailyForecast[] = weather.daily ?? [];
  const lows = daily.map((d) => d.low_f ?? d.high_f).filter((v): v is number => v != null);
  const highs = daily.map((d) => d.high_f).filter((v): v is number => v != null);
  const wmin = Math.min(...lows, ...highs);
  const wmax = Math.max(...lows, ...highs);
  const span = Math.max(1, wmax - wmin);
  const planned = plannedDate ? daily.find((d) => d.date === plannedDate) ?? null : null;

  return (
    <div className={`wx ${weather.recommend_indoor ? "prefer-indoor" : ""}`}>
      {daily.length === 0 && (
      <div className="wx-top">
        <div className="wx-now">
          <Icon kind={String(weather.icon ?? "cloudy")} />
          <div className="weather-main">
            <strong>{weather.temp_f != null ? `${Math.round(weather.temp_f)}°F` : "—"}</strong>
            <span>{weather.short_forecast}</span>
            <span className="muted">
              rain chance {weather.precip_prob != null ? `${weather.precip_prob}%` : "—"}
              {weather.heat_index_f != null && weather.heat_index_f !== weather.temp_f ? ` · heat index ${Math.round(weather.heat_index_f)}°F` : ""}
              {weather.wind_chill_f != null && weather.wind_chill_f !== weather.temp_f ? ` · wind chill ${Math.round(weather.wind_chill_f)}°F` : ""}
            </span>
          </div>
        </div>
        {weather.recommend_indoor && (
          <div className="badge" title={weather.reasons.join("\n")}>
            Prefer indoor
          </div>
        )}
      </div>
      )}

      {daily.length > 0 && (
        <>
          <div className="wx-days" role="group" aria-label="7-day forecast: choose a day to plan for">
            {daily.map((d, i) => {
              const isNow = i === 0;
              const sel = isNow ? plannedDate === null : plannedDate === d.date;
              const lo = d.low_f ?? d.high_f ?? wmin;
              const hi = d.high_f ?? lo;
              const left = ((lo - wmin) / span) * 100;
              const width = Math.max(6, ((hi - lo) / span) * 100);
              const p = d.precip_prob ?? 0;
              return (
                <button
                  key={d.date}
                  type="button"
                  className={["wx-day", sel ? "sel" : "", d.recommend_indoor ? "indoor" : ""].filter(Boolean).join(" ")}
                  aria-pressed={sel}
                  title={`${d.short_forecast}${d.reasons.length ? `\n${d.reasons.join("\n")}` : ""}`}
                  onClick={() => onPlan(isNow ? null : d.date)}
                >
                  <span className="wx-dow">{isNow ? "Today" : dow(d.date)}</span>
                  <span className="wx-date">{isNow && weather.temp_f != null ? `now ${Math.round(weather.temp_f)}°` : md(d.date)}</span>
                  <Icon kind={d.icon} />
                  <span className="wx-hi">{d.high_f != null ? `${d.high_f}°` : "–"}</span>
                  <span className="wx-lo">{d.low_f != null ? `${d.low_f}°` : "–"}</span>
                  <span className="wx-range" aria-hidden="true">
                    <i style={{ left: `${left}%`, width: `${width}%` }} />
                  </span>
                  <span className="wx-rain" aria-label={`${p}% chance of precipitation`}>
                    <i style={{ height: `${Math.max(4, p)}%` }} />
                    <b>{d.precip_prob != null ? `${d.precip_prob}%` : "–"}</b>
                  </span>
                  <span className={`wx-tag${d.recommend_indoor ? " on" : ""}`}>{d.recommend_indoor ? "Indoor" : "OK"}</span>
                </button>
              );
            })}
          </div>
          <p className="wx-plan">
            {planned ? (
              <>
                Planning for <strong>{dow(planned.date)} {md(planned.date)}</strong>:{" "}
                {planned.recommend_indoor ? `prefer indoor (${planned.reasons.join("; ")})` : "no weather limits for children"}.{" "}
                <button type="button" className="link" onClick={() => onPlan(null)}>
                  Back to today
                </button>
              </>
            ) : (
              <span className="muted">
                Click a day to plan for it: the list re-ranks with that day's rules.
              </span>
            )}
          </p>
        </>
      )}
    </div>
  );
}
