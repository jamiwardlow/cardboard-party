export type AppEvent = { id: string; name: string; [k: string]: unknown };

// null = unknown or hidden event (the API 404s for both).
export async function fetchEvent(id: string, base = process.env.EXPO_PUBLIC_API_URL): Promise<AppEvent | null> {
  const res = await fetch(`${base}/api/events/${encodeURIComponent(id)}`);
  if (res.status === 404 || res.status === 403) return null;
  if (!res.ok) throw new Error(`API ${res.status}`);
  return res.json();
}
