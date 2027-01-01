import { apiFetch } from './auth';

export type AppEvent = { id: string; name: string; [k: string]: unknown };

// Slim row from GET /api/events (see _LIST_FIELDS in routes/events.py). `complete` = finished.
export type EventSummary = {
  id: string; name: string; game?: string | null; format?: string | null; event_type?: string | null;
  date?: string | null; start_time?: string | null; location?: string | null; complete?: boolean;
  players?: { dropped?: boolean }[]; registration_cap?: number | null;
};

// The one place the host comes from: the EAS profile's EXPO_PUBLIC_API_URL.
export const apiBase = () => process.env.EXPO_PUBLIC_API_URL ?? '';

export async function fetchEvents(base = apiBase()): Promise<EventSummary[]> {
  const res = await apiFetch(`${base}/api/events`);
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

// null = unknown or hidden event (the API 404s for both).
export async function fetchEvent(id: string, base = apiBase()): Promise<AppEvent | null> {
  const res = await apiFetch(`${base}/api/events/${encodeURIComponent(id)}`);
  if (res.status === 404 || res.status === 403) return null;
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

export type Me = { signed_in: boolean; user?: { id: string; name?: string; email?: string; picture?: string } };

export async function fetchMe(base = apiBase()): Promise<Me> {
  const res = await apiFetch(`${base}/auth/me`);
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}
