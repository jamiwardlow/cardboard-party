import { router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator } from 'react-native';
import { fetchEvent } from '../lib/api';
import { EventForm } from '../lib/EventForm';
import { EventDetail } from '../lib/eventView';

// Create (no id) or edit (id) an event. A plain pushed screen: RN <Modal> and presentation: 'modal' draw nothing in this dev build.
export default function EventFormScreen() {
  const { id } = useLocalSearchParams<{ id?: string }>();
  const [e, setE] = useState<EventDetail>();
  useEffect(() => { if (id) fetchEvent(id).then((v) => v ? setE(v) : router.back(), () => router.back()); }, [id]);
  if (id && !e) return <ActivityIndicator style={{ flex: 1 }} />;
  return <EventForm e={e} onClose={() => router.back()}
    onSaved={(ev) => id ? router.back() : router.replace({ pathname: '/events/[id]', params: { id: ev.id } })} />;
}
