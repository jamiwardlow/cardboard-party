import { useRouter } from 'expo-router';
import { useState } from 'react';
import { ActivityIndicator, Pressable, Text, View } from 'react-native';
import { apiBase } from '../lib/api';
import { Provider, signIn } from '../lib/auth';
import { colors, fonts, type } from '../lib/theme';

// Presented as a form sheet (root layout). Hero = yellow, secondary = keyline violet (DESIGN.md buttons).
function Btn({ label, hero, disabled, onPress }: { label: string; hero?: boolean; disabled: boolean; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} disabled={disabled} accessibilityRole="button"
      style={({ pressed }) => ({ backgroundColor: pressed ? colors.matcha : hero ? colors.yellow : colors.keylineRing,
        borderWidth: 2, borderColor: colors.ink, paddingVertical: 14, alignItems: 'center', marginTop: 12,
        opacity: disabled ? 0.6 : 1 })}>
      <Text style={{ fontFamily: fonts.label, textTransform: 'uppercase', letterSpacing: 0.5, fontSize: 15, color: colors.onFill }}>
        {label}
      </Text>
    </Pressable>
  );
}

export default function SignIn() {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const go = async (p: Provider) => {
    setBusy(true); setError('');
    try {
      if (await signIn(p, apiBase())) router.back();
    } catch {
      setError("Sign-in didn't work. Try again.");
    }
    setBusy(false);
  };

  return (
    <View style={{ flex: 1, backgroundColor: colors.bg2, padding: 24, borderTopWidth: 2, borderColor: colors.ink }}>
      <Text style={type.title}>Sign in</Text>
      <Text style={[type.body, { color: colors.muted, marginBottom: 8 }]}>
        Use the same account as on the website to register, report results and see your events.
      </Text>
      <Btn label="Continue with Google" hero disabled={busy} onPress={() => go('google')} />
      <Btn label="Continue with Discord" disabled={busy} onPress={() => go('discord')} />
      {busy && <ActivityIndicator color={colors.matcha} style={{ marginTop: 16 }} />}
      {!!error && <Text style={[type.body, { color: colors.danger, marginTop: 16 }]}>{error}</Text>}
    </View>
  );
}
