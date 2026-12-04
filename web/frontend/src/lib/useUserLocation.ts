import { useCallback, useState } from "react";

export type LocState =
  | { status: "idle" | "loading" }
  | { status: "ok"; lat: number; lng: number }
  | { status: "unavailable"; message: string };

/** Asks the browser for the user's position (prompts once; call from a user-relevant moment). */
export function useUserLocation() {
  const [loc, setLoc] = useState<LocState>({ status: "idle" });
  const request = useCallback(() => {
    if (!("geolocation" in navigator)) {
      setLoc({ status: "unavailable", message: "Location is not supported by this browser." });
      return;
    }
    setLoc({ status: "loading" });
    navigator.geolocation.getCurrentPosition(
      (pos) => setLoc({ status: "ok", lat: pos.coords.latitude, lng: pos.coords.longitude }),
      (err) =>
        setLoc({
          status: "unavailable",
          message:
            err.code === err.PERMISSION_DENIED
              ? "Location permission denied."
              : "Could not determine your location.",
        }),
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 5 * 60 * 1000 },
    );
  }, []);
  return { loc, request };
}