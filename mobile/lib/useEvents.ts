import { File, Paths } from 'expo-file-system';
import { useCallback, useEffect, useState } from 'react';
import { EventSummary, fetchEvents } from './api';

const file = new File(Paths.document, 'events-cache-v1.json');
type Cached = { events: EventSummary[]; at: number };

// Disk-persisted last-known list. ponytail: one key, whole-list replace; swap for react-query persist when more endpoints need caching.
export function useEvents() {
  const [data, setData] = useState<Cached | null>(null);
  const [offline, setOffline] = useState(false);
  const [loading, setLoading] = useState(true); // first load, nothing to show yet
  const [refreshing, setRefreshing] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const events = await fetchEvents();
      const next = { events, at: Date.now() };
      setData(next);
      setOffline(false);
      try { file.create({ overwrite: true }); file.write(JSON.stringify(next)); } catch {}
    } catch {
      setOffline(true);
    }
  }, []);

  useEffect(() => {
    (async () => {
      try { if (file.exists) setData(JSON.parse(await file.text())); } catch {}
      await refresh();
      setLoading(false);
    })();
  }, [refresh]);

  const pull = async () => { setRefreshing(true); await refresh(); setRefreshing(false); };
  return { data, offline, loading, refreshing, refresh: pull, retry: async () => { setLoading(true); await refresh(); setLoading(false); } };
}
