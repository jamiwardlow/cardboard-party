import { useRouter } from 'expo-router';
import { Pressable, Text, View } from 'react-native';
import { requireSignIn, useToken } from './auth';
import { colors, fonts, type } from './theme';

// Wraps a signed-in-only tab: while signed out, shows a prompt to open the sign-in sheet
// (the tab bar opens the sheet itself on tab press; see app/(tabs)/_layout.tsx).
export function SignInGate({ title, why, children }: { title: string; why: string; children: React.ReactNode }) {
  const token = useToken();
  const router = useRouter();
  if (token) return <>{children}</>;
  return (
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.bg, padding: 24 }}>
      <Text style={[type.title, { textAlign: 'center' }]}>{title}</Text>
      <Text style={[type.body, { color: colors.muted, textAlign: 'center', marginBottom: 16 }]}>{why}</Text>
      {token === null && (
        <Pressable onPress={() => requireSignIn(router)} accessibilityRole="button"
          style={({ pressed }) => ({ backgroundColor: pressed ? colors.matcha : colors.yellow, borderWidth: 2,
            borderColor: colors.ink, paddingHorizontal: 24, paddingVertical: 12 })}>
          <Text style={{ fontFamily: fonts.label, textTransform: 'uppercase', letterSpacing: 0.5, color: colors.onFill }}>Sign in</Text>
        </Pressable>
      )}
    </View>
  );
}
