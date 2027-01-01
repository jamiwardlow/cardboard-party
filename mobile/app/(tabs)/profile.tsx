import { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { apiBase, fetchMe, Me } from '../../lib/api';
import { signOut, useToken } from '../../lib/auth';
import { SignInGate } from '../../lib/SignInGate';
import { colors, fonts, type } from '../../lib/theme';

function Account() {
  const token = useToken();
  const [me, setMe] = useState<Me['user']>();
  useEffect(() => { fetchMe().then((m) => setMe(m.user), () => {}); }, [token]);
  return (
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.bg, padding: 24 }}>
      <Text style={[type.title, { textAlign: 'center' }]}>Profile</Text>
      <Text style={[type.body, { textAlign: 'center' }]}>{me?.name ?? ''}</Text>
      <Text style={[type.body, { color: colors.muted, textAlign: 'center', marginBottom: 24 }]}>{me?.email ?? ''}</Text>
      {/* Danger tier: bg2 fill, danger text (DESIGN.md). */}
      <Pressable onPress={() => signOut(apiBase())} accessibilityRole="button"
        style={({ pressed }) => ({ backgroundColor: pressed ? colors.bg3 : colors.bg2, borderWidth: 2, borderColor: colors.ink,
          paddingHorizontal: 24, paddingVertical: 12 })}>
        <Text style={{ fontFamily: fonts.label, textTransform: 'uppercase', letterSpacing: 0.5, color: colors.danger }}>Sign out</Text>
      </Pressable>
    </View>
  );
}

export default function Screen() {
  return <SignInGate title="Profile" why="Sign in to see your profile."><Account /></SignInGate>;
}
