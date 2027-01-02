import { Archivo_400Regular, Archivo_700Bold, useFonts as useArchivo } from '@expo-google-fonts/archivo';
import { GrenzeGotisch_800ExtraBold } from '@expo-google-fonts/grenze-gotisch';
import { SpaceGrotesk_700Bold } from '@expo-google-fonts/space-grotesk';
import { Stack, useRouter } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import { loadToken, setOnUnauthorized } from '../lib/auth';
import { initSentry, wrap } from '../lib/sentry';
import { colors, fonts } from '../lib/theme';

initSentry();

function RootLayout() {
  const [loaded] = useArchivo({ Archivo_400Regular, Archivo_700Bold, GrenzeGotisch_800ExtraBold, SpaceGrotesk_700Bold });
  const router = useRouter();
  useEffect(() => {
    loadToken();
    setOnUnauthorized(() => router.push('/sign-in')); // any 401: token is gone, ask again
  }, [router]);
  if (!loaded) return null;
  return (
    <>
      <StatusBar style="light" />
      <Stack screenOptions={{
        headerStyle: { backgroundColor: colors.bg2 }, headerTintColor: colors.text,
        headerTitleStyle: { fontFamily: fonts.label }, headerBackButtonDisplayMode: 'minimal', contentStyle: { backgroundColor: colors.bg },
      }}>
        <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
        <Stack.Screen name="events/[id]" options={{ title: 'Event' }} />
        <Stack.Screen name="players/[id]" options={{ title: 'Player' }} />
        <Stack.Screen name="settings" options={{ title: 'Settings' }} />
        <Stack.Screen name="legal" options={{ title: 'Legal' }} />
        <Stack.Screen name="sign-in" options={{ presentation: 'formSheet', headerShown: false,
          sheetAllowedDetents: [0.45], sheetGrabberVisible: true, contentStyle: { backgroundColor: colors.bg2 } }} />
        <Stack.Screen name="event-form" options={{ title: 'Event' }} />
        <Stack.Screen name="+not-found" options={{ title: 'Not found' }} />
      </Stack>
    </>
  );
}
export default wrap(RootLayout);
