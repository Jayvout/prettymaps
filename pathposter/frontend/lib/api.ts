// Browser: same-origin via Next rewrite. SSR in Docker: API_INTERNAL_URL → http://api:8000
const API_URL =
  typeof window !== "undefined"
    ? ""
    : process.env.API_INTERNAL_URL ||
      process.env.NEXT_PUBLIC_API_URL ||
      "http://localhost:8000";

async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
  });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export type Activity = {
  id: string;
  strava_activity_id: number;
  name: string;
  sport_type: string | null;
  distance_m: number | null;
  moving_time_s: number | null;
  start_date: string | null;
  has_route: boolean;
};

export type Render = {
  id: string;
  activity_id: string;
  preset: string;
  route_color: string;
  route_width: number;
  status: string;
  preview_url: string | null;
  error: string | null;
};

export const apiClient = {
  me: () => api<{ id: string; email: string | null }>("/api/auth/me"),
  syncActivities: () => api<{ synced: number; fetched: number }>("/api/activities/sync", { method: "POST" }),
  listActivities: () => api<Activity[]>("/api/activities"),
  listPresets: () => api<{ presets: string[] }>("/api/renders/presets"),
  createRender: (body: {
    activity_id: string;
    preset: string;
    route_color: string;
    route_width: number;
  }) => api<{ id: string; status: string }>("/api/renders", { method: "POST", body: JSON.stringify(body) }),
  getRender: (id: string) => api<Render>(`/api/renders/${id}`),
  // Same origin as the app so the session cookie works after OAuth (port 3000, not 8000)
  stravaLoginUrl: () => "/api/auth/strava",
};

export { API_URL };
