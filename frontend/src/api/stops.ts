import { apiFetch } from "./client";

export interface Stop {
  id: string;
  seq: number;
  arrived_at: string;
  left_at: string | null;
  lat: number;
  lng: number;
  accuracy_m: number;
  address: string;
  source: "manual" | "auto";
  saved_location_id?: string;
}

export interface Leg {
  id: string;
  from_stop_id: string;
  to_stop_id: string;
  miles: string;
  method: "routing" | "haversine";
  drove_via?: DroveViaAddress[];
}

export interface DroveViaAddress {
  address: string;
  lat: number;
  lng: number;
  recorded_at: string;
}

export interface SavedLocation {
  id: string;
  seq: number;
  lat: number;
  lng: number;
  address: string;
  source: "manual" | "auto_dwell" | "stop_start";
  arrived_at: string;
  left_at: string | null;
  last_seen_at: string | null;
}

export interface Workday {
  id: string;
  date: string;
  started_at: string;
  ended_at: string | null;
  stops: Stop[];
  legs: Leg[];
  saved_locations?: SavedLocation[];
  total_on_site_minutes: number;
  total_miles: string;
  active_stop: Stop | null;
}

export async function startStop(
  lat: number,
  lng: number,
  accuracy_m: number,
  extra?: {
    arrived_at?: string;
    local_date?: string;
    redirectOn401?: boolean;
  }
): Promise<Stop> {
  return apiFetch<Stop>("/stops/start", {
    method: "POST",
    redirectOn401: extra?.redirectOn401,
    body: JSON.stringify({
      lat,
      lng,
      accuracy_m,
      ...(extra?.arrived_at ? { arrived_at: extra.arrived_at } : {}),
      ...(extra?.local_date ? { local_date: extra.local_date } : {}),
    }),
  });
}

export async function stopStop(
  stopId: string,
  extra?: { left_at?: string; redirectOn401?: boolean }
): Promise<Stop> {
  const query = extra?.left_at
    ? `?left_at=${encodeURIComponent(extra.left_at)}`
    : "";
  return apiFetch<Stop>(`/stops/${stopId}/stop${query}`, {
    method: "POST",
    redirectOn401: extra?.redirectOn401,
  });
}

export async function getToday(): Promise<Workday | null> {
  return apiFetch<Workday | null>("/days/today");
}

export interface SaveLocationResponse {
  message: string;
  location: SavedLocation;
}

export interface SaveLocationError {
  code: "moving_too_fast";
  message: string;
  speed_mph?: number;
  threshold_mph?: number;
}

export async function saveLocation(
  lat: number,
  lng: number,
  accuracy_m: number,
  speed_mps?: number
): Promise<SaveLocationResponse> {
  const response = await fetch(
    `${import.meta.env.VITE_API_URL || ""}/v1/stops/save-location`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${localStorage.getItem("access_token")}`,
      },
      body: JSON.stringify({ lat, lng, accuracy_m, speed_mps }),
    }
  );

  if (!response.ok) {
    if (response.status === 422) {
      const data = await response.json();
      const err = new Error(data.detail?.message || "Moving too fast");
      (err as Error & { cause?: SaveLocationError }).cause = data.detail;
      throw err;
    }
    const data = await response.json();
    throw new Error(data.detail || "Failed to save location");
  }

  return response.json();
}
