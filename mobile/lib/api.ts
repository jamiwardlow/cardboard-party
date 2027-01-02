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

// A JSON write; throws the server's `error` message so the UI can show it.
async function send(method: string, path: string, body: object = {}, base = apiBase()) {
  const res = await apiFetch(`${base}${path}`, {
    method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(json.error ?? `API ${res.status}`);
  return json;
}
const post = (path: string, body: object = {}) => send('POST', path, body);

// Self-service deletion (#30). A 400 carries why it is refused (e.g. the only admin).
export const deleteAccount = () => send('DELETE', '/api/account', { confirm: 'DELETE' });

const ev = (id: string) => `/api/events/${encodeURIComponent(id)}`;
// Organizer CRUD (#77). A 400's `error` is the first validation message; EventForm maps it to a field.
export const createEvent = (body: object): Promise<{ id: string }> => send('POST', '/api/events', body);
export const updateEvent = (id: string, body: object) => send('PUT', ev(id), body);
export const deleteEvent = (id: string) => send('DELETE', ev(id));
export const register = (id: string, entry_code = '') => post(`${ev(id)}/register`, { entry_code });
export const unregister = (id: string) => post(`${ev(id)}/unregister`);
export const joinWaitlist = (id: string, entry_code = '') => post(`${ev(id)}/waitlist`, { entry_code });
export const leaveWaitlist = (id: string) => post(`${ev(id)}/waitlist/leave`);
// round is 1-based; result is from player1's side ('2-1', 'draw', ...).
export const reportResult = (id: string, round: number, match_index: number, winner_id: string | null, result: string) =>
  post(`${ev(id)}/rounds/${round}/results`, { match_index, winner_id, result });
