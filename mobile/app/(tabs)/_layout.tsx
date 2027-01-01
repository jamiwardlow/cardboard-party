import { Tabs, useRouter } from 'expo-router';
import { requireSignIn } from '../../lib/auth';
import { colors, fonts } from '../../lib/theme';

export default function TabsLayout() {
  const router = useRouter();
  // Signed-in tabs open the sign-in sheet on press, not on focus: dismissing the sheet re-focuses the tab.
  const gate = { tabPress: () => { requestAnimationFrame(() => requireSignIn(router)); } }; // after the tab switch, or the push swallows it
  return (
    <Tabs screenOptions={{
      headerStyle: { backgroundColor: colors.bg2 }, headerTintColor: colors.text,
      headerTitleStyle: { fontFamily: fonts.display, fontSize: 26 },
      sceneStyle: { backgroundColor: colors.bg },
      tabBarStyle: { backgroundColor: colors.bg2, borderTopColor: colors.ink, borderTopWidth: 2 },
      tabBarActiveTintColor: colors.matcha, tabBarInactiveTintColor: colors.muted,
      tabBarLabelStyle: { fontFamily: fonts.label, textTransform: 'uppercase', letterSpacing: 0.5, fontSize: 11 },
      tabBarIconStyle: { display: 'none' }, // ponytail: text-only tabs until the icon set is chosen
    }}>
      <Tabs.Screen name="index" options={{ title: 'Events' }} />
      <Tabs.Screen name="my-events" options={{ title: 'My Events' }} listeners={gate} />
      <Tabs.Screen name="profile" options={{ title: 'Profile' }} listeners={gate} />
    </Tabs>
  );
}
