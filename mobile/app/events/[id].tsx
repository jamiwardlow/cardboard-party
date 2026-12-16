import { useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { ActivityIndicator, Text, View } from 'react-native';
import { AppEvent, fetchEvent } from '../../lib/api';
import { captureException } from '../../lib/sentry';

export default function EventScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const [state, setState] = useState<AppEvent | null | undefined>(undefined);

  const [failed, setFailed] = useState(false);

  useEffect(() => {
    fetchEvent(id).then(setState, (e) => {
      captureException(e); // no-op until EXPO_PUBLIC_SENTRY_DSN is set
      setFailed(true);
    });
  }, [id]);

  return (
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
      {failed ? <Text>Couldn't load event</Text> : state === undefined ? <ActivityIndicator /> : <Text>{state ? state.name : 'Event not found'}</Text>}
    </View>
  );
}
