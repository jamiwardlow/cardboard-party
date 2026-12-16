import { Stack } from 'expo-router';
import { initSentry, wrap } from '../lib/sentry';

initSentry();

function RootLayout() {
  return (
    <Stack>
      <Stack.Screen name="index" options={{ title: 'Cardboard Party' }} />
      <Stack.Screen name="events/[id]" options={{ title: 'Event' }} />
      <Stack.Screen name="+not-found" options={{ title: 'Not found' }} />
    </Stack>
  );
}
export default wrap(RootLayout);
