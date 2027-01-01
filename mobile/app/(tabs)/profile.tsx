import * as ImagePicker from 'expo-image-picker';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Alert, Image, Pressable, RefreshControl, ScrollView, Text, View } from 'react-native';
import { apiBase, fetchMe, fetchPlayer, Me, PlayerProfile, uploadAvatar } from '../../lib/api';
import { linkAccount, signOut, useToken } from '../../lib/auth';
import { HistoryCard } from '../../lib/EventCard';
import { captureException } from '../../lib/sentry';
import { SignInGate } from '../../lib/SignInGate';
import { colors, fonts, type } from '../../lib/theme';

const label = { fontFamily: fonts.label, textTransform: 'uppercase', letterSpacing: 0.5 } as const;

function Button({ title, onPress, danger }: { title: string; onPress: () => void; danger?: boolean }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button"
      style={({ pressed }) => ({ borderWidth: 2, borderColor: colors.ink, paddingHorizontal: 16, paddingVertical: 8,
        backgroundColor: danger ? (pressed ? colors.bg3 : colors.bg2) : pressed ? colors.matcha : colors.keylineRing })}>
      <Text style={[label, { color: danger ? colors.danger : colors.onFill }]}>{title}</Text>
    </Pressable>
  );
}

function Account() {
  const token = useToken();
  const [me, setMe] = useState<Me>();
  const [p, setP] = useState<PlayerProfile | null>();
  const [busy, setBusy] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try {
      const m = await fetchMe();
      setMe(m);
      if (m.user) setP(await fetchPlayer(m.user.id));
    } catch (e) { captureException(e); }
  }, []);
  useEffect(() => { load(); }, [load, token]);

  // PHPicker runs out of process, so no photo-library permission is asked for.
  const pickAvatar = async () => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], allowsEditing: true, aspect: [1, 1], quality: 0.8 });
    if (r.canceled) return;
    setBusy(true);
    try {
      const url = await uploadAvatar(r.assets[0].uri);
      setP((v) => v && { ...v, picture: url });
    } catch (e) { Alert.alert('Upload failed', e instanceof Error ? e.message : String(e)); }
    setBusy(false);
  };

  const link = async (provider: 'google' | 'discord') => {
    try { if (await linkAccount(provider, apiBase())) await load(); }
    catch (e) { Alert.alert('Linking failed', 'That account may already belong to another Cardboard Party profile.'); }
  };

  if (!me?.user) return <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}><ActivityIndicator color={colors.matcha} /></View>;
  const history = p?.event_history ?? [];
  const sum = (k: 'wins' | 'losses' | 'draws') => history.reduce((n, h) => n + (h[k] ?? 0), 0);
  const accounts = [
    // ponytail: ids without a prefix are Google accounts; a google_sub on discord:/apple: accounts isn't exposed by /auth/me.
    { provider: 'google' as const, name: 'Google', linked: !me.user.id.includes(':') },
    ...(me.discord_enabled ? [{ provider: 'discord' as const, name: 'Discord', linked: !!me.discord_linked }] : []),
  ];

  return (
    <ScrollView style={{ backgroundColor: colors.bg }} contentContainerStyle={{ padding: 16, paddingBottom: 48 }}
      refreshControl={<RefreshControl refreshing={refreshing} tintColor={colors.matcha}
        onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} />}>
      <View style={{ flexDirection: 'row', alignItems: 'center', marginBottom: 16 }}>
        <Pressable onPress={pickAvatar} disabled={busy} accessibilityRole="button" accessibilityLabel="Change profile picture">
          {p?.picture
            ? <Image source={{ uri: p.picture }} style={{ width: 72, height: 72, borderRadius: 36, borderWidth: 2, borderColor: colors.ink }} />
            : <View style={{ width: 72, height: 72, borderRadius: 36, backgroundColor: colors.bg3 }} />}
          <Text style={[label, { fontSize: 11, color: colors.matcha, textAlign: 'center', marginTop: 4 }]}>{busy ? 'Uploading…' : 'Edit'}</Text>
        </Pressable>
        <View style={{ marginLeft: 14, flex: 1 }}>
          <Text style={{ fontFamily: fonts.bodyBold, fontSize: 24, color: colors.text }}>{me.user.name}</Text>
          <Text style={[type.body, { color: colors.muted }]}>{sum('wins')}-{sum('losses')}-{sum('draws')} (W-L-D)</Text>
        </View>
      </View>

      <Text style={[type.section, { marginVertical: 8 }]}>Linked accounts</Text>
      {accounts.map((a) => (
        <View key={a.provider} style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingVertical: 6 }}>
          <Text style={type.body}>{a.name}</Text>
          {a.linked
            ? <Text style={[label, { color: colors.matcha }]}>Linked</Text>
            : <Button title={`Link ${a.name}`} onPress={() => link(a.provider)} />}
        </View>
      ))}

      <Text style={[type.section, { marginTop: 16, marginBottom: 8 }]}>Events · {history.length}</Text>
      {history.length === 0 && <Text style={[type.body, { color: colors.muted }]}>No events yet.</Text>}
      {history.map((h) => <HistoryCard key={h.id} h={h} />)}

      <View style={{ alignItems: 'center', marginTop: 24 }}>
        <Button title="Sign out" danger onPress={() => signOut(apiBase())} />
      </View>
    </ScrollView>
  );
}

export default function Screen() {
  return <SignInGate title="Profile" why="Sign in to see your profile."><Account /></SignInGate>;
}
