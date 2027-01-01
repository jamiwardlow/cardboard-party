import { useLocalSearchParams } from 'expo-router';
import { useCallback, useEffect, useState } from 'react';
import { ActivityIndicator, Image, RefreshControl, ScrollView, Text, View } from 'react-native';
import { PlayerProfile, fetchPlayer } from '../../lib/api';
import { HistoryCard } from '../../lib/EventCard';
import { captureException } from '../../lib/sentry';
import { colors, fonts, type } from '../../lib/theme';

const Centered = ({ children }: { children: React.ReactNode }) =>
  <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 }}>{children}</View>;

export default function PlayerScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const [p, setP] = useState<PlayerProfile | null | undefined>(undefined);
  const [failed, setFailed] = useState(false);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(() => fetchPlayer(id).then((v) => { setP(v); setFailed(false); }, (e) => {
    captureException(e);
    setFailed(true);
  }), [id]);
  useEffect(() => { load(); }, [load]);

  if (failed && !p) return <Centered><Text style={type.body}>Couldn't load this player.</Text></Centered>;
  if (p === undefined) return <Centered><ActivityIndicator color={colors.matcha} /></Centered>;
  if (p === null) return <Centered><Text style={[type.body, { color: colors.muted }]}>This player isn't available</Text></Centered>;

  return (
    <ScrollView contentContainerStyle={{ padding: 16, paddingBottom: 48 }}
      refreshControl={<RefreshControl refreshing={refreshing} tintColor={colors.matcha}
        onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} />}>
      <View style={{ flexDirection: 'row', alignItems: 'center', marginBottom: 12 }}>
        {p.picture
          ? <Image source={{ uri: p.picture }} style={{ width: 72, height: 72, borderRadius: 36, borderWidth: 2, borderColor: colors.ink }} />
          : <View style={{ width: 72, height: 72, borderRadius: 36, backgroundColor: colors.bg3 }} />}
        <View style={{ marginLeft: 14, flex: 1 }}>
          <Text style={{ fontFamily: fonts.bodyBold, fontSize: 24, color: colors.text }}>{p.name}</Text>
          {[p.pronouns, p.pronunciation && `“${p.pronunciation}”`, p.discord && `@${p.discord}`].filter(Boolean).map((t) => (
            <Text key={String(t)} style={[type.body, { color: colors.muted }]}>{t}</Text>
          ))}
        </View>
      </View>
      {!!p.about && <Text style={[type.body, { marginBottom: 12 }]}>{p.about}</Text>}
      <Text style={[type.section, { marginVertical: 8 }]}>Events · {p.event_history.length}</Text>
      {p.event_history.length === 0 && <Text style={[type.body, { color: colors.muted }]}>No events yet.</Text>}
      {p.event_history.map((h) => (
        <HistoryCard key={h.id} h={h} />
      ))}
    </ScrollView>
  );
}
