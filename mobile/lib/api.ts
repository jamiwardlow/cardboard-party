import { apiFetch } from './auth';
import type { EventDetail } from './eventView';

export type AppEvent = EventDetail;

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

export type Me = {
  signed_in: boolean; user?: { id: string; name?: string; email?: string; picture?: string };
  discord_linked?: boolean; google_linked?: boolean; discord_enabled?: boolean;
};

export async function fetchMe(base = apiBase()): Promise<Me> {
  const res = await apiFetch(`${base}/auth/me`);
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

export type HistoryRow = {
  id: string; name: string; date?: string | null; format?: string | null; finished?: boolean;
  rank?: number | null; total?: number; wins?: number; losses?: number; draws?: number; champion?: boolean;
};
export type PlayerProfile = {
  id: string; name: string; picture?: string | null; pronouns?: string | null; pronunciation?: string | null;
  about?: string | null; discord?: string | null; event_history: HistoryRow[];
};

// null = no such player (404).
export async function fetchPlayer(id: string, base = apiBase()): Promise<PlayerProfile | null> {
  const res = await apiFetch(`${base}/api/players/${encodeURIComponent(id)}`);
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

// GET /api/me/events (#50): current lists come in-progress first from the server.
export type MyEvents = { playing: AppEvent[]; waitlisted: AppEvent[]; running: AppEvent[]; past: AppEvent[] };

export async function fetchMyEvents(base = apiBase()): Promise<MyEvents> {
  const res = await apiFetch(`${base}/api/me/events`);
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}

// Multipart upload of a local image URI; returns the new avatar URL.
export async function uploadAvatar(uri: string, base = apiBase()): Promise<string> {
  const body = new FormData();
  body.append('avatar', { uri, name: 'avatar.jpg', type: 'image/jpeg' } as unknown as Blob);
  const res = await apiFetch(`${base}/api/profile/avatar`, { method: 'POST', body });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(json.error ?? `API ${res.status}`);
  return json.avatar_url;
}
