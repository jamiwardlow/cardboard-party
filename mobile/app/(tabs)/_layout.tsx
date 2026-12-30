import { Tabs } from 'expo-router';
import { colors, fonts } from '../../lib/theme';

export default function TabsLayout() {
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
      <Tabs.Screen name="my-events" options={{ title: 'My Events' }} />
      <Tabs.Screen name="profile" options={{ title: 'Profile' }} />
    </Tabs>
  );
}
