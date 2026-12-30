import { Link } from 'expo-router';
import { useMemo, useState } from 'react';
import { ActivityIndicator, FlatList, Pressable, RefreshControl, Text, TextInput, View } from 'react-native';
import { EventSummary } from '../../lib/api';
import { colors, fonts, keyline, radius, type } from '../../lib/theme';
import { useEvents } from '../../lib/useEvents';

const when = (e: EventSummary) => [e.date, e.start_time].filter(Boolean).join(' · ');

function Chip({ label, on, onPress }: { label: string; on: boolean; onPress: () => void }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityState={{ selected: on }}
      style={{ paddingHorizontal: 12, paddingVertical: 6, borderRadius: radius.pill, marginRight: 8,
        backgroundColor: on ? colors.keylineRing : colors.bg3, borderWidth: 2, borderColor: colors.ink }}>
      <Text style={{ fontFamily: fonts.label, fontSize: 12, textTransform: 'uppercase', letterSpacing: 0.5,
        color: on ? colors.onFill : colors.text }}>{label}</Text>
    </Pressable>
  );
}

// Ink frame, keyline ring, ink inner: PosterBox from DESIGN.md "Native mapping".
function Card({ e }: { e: EventSummary }) {
  const n = (e.players ?? []).filter((p) => !p.dropped).length;
  return (
    <Link href={{ pathname: '/events/[id]', params: { id: e.id } }} asChild>
      <Pressable accessibilityRole="button" style={{ marginBottom: 14, borderWidth: 2, borderColor: colors.ink }}>
        {({ pressed }) => (
          <View style={{ borderWidth: pressed ? keyline.smActive.violet : keyline.sm.violet, borderColor: pressed ? colors.matcha : colors.keylineRing }}>
            <View style={{ borderWidth: keyline.sm.ink, borderColor: colors.ink, backgroundColor: colors.bg2, padding: 14 }}>
              <Text style={{ fontFamily: fonts.bodyBold, fontSize: 18, color: colors.text }}>{e.name}</Text>
              <Text style={[type.body, { color: colors.muted }]}>
                {[e.format, e.game].filter(Boolean).join(' · ')}
              </Text>
              <Text style={[type.body, { color: colors.violetText }]}>{when(e)}</Text>
              <Text style={[type.body, { color: colors.muted }]}>
                {[e.location, `${n}${e.registration_cap ? `/${e.registration_cap}` : ''} players`].filter(Boolean).join(' · ')}
              </Text>
            </View>
          </View>
        )}
      </Pressable>
    </Link>
  );
}

function Centered({ children }: { children: React.ReactNode }) {
  return <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 }}>{children}</View>;
}

export default function Events() {
  const { data, offline, loading, refreshing, refresh, retry } = useEvents();
  const [q, setQ] = useState('');
  const [fmt, setFmt] = useState<string | null>(null);

  const open = useMemo(() => (data?.events ?? []).filter((e) => !e.complete), [data]);
  const formats = useMemo(() => [...new Set(open.map((e) => e.format).filter(Boolean) as string[])], [open]);
  const shown = useMemo(
    () => open.filter((e) => (!fmt || e.format === fmt) && e.name.toLowerCase().includes(q.trim().toLowerCase())),
    [open, q, fmt]);

  if (loading && !data) return <Centered><ActivityIndicator color={colors.matcha} /></Centered>;
  if (!data) {
    return (
      <Centered>
        <Text style={[type.title, { textAlign: 'center' }]}>Can't reach Cparty</Text>
        <Text style={[type.body, { color: colors.muted, textAlign: 'center', marginVertical: 12 }]}>
          You're offline and there's nothing saved yet.
        </Text>
        <Pressable onPress={retry} accessibilityRole="button"
          style={{ backgroundColor: colors.yellow, borderWidth: 2, borderColor: colors.ink, paddingHorizontal: 24, paddingVertical: 12 }}>
          <Text style={{ fontFamily: fonts.label, textTransform: 'uppercase', letterSpacing: 0.5, color: colors.onFill }}>Retry</Text>
        </Pressable>
      </Centered>
    );
  }

  return (
    <View style={{ flex: 1 }}>
      {offline && (
        <View style={{ backgroundColor: colors.bg3, padding: 8 }}>
          <Text style={{ fontFamily: fonts.body, fontSize: 13, color: colors.danger, textAlign: 'center' }}>
            Last updated {new Date(data.at).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })} · offline
          </Text>
        </View>
      )}
      <View style={{ padding: 16, paddingBottom: 8 }}>
        <TextInput value={q} onChangeText={setQ} placeholder="Search events" placeholderTextColor={colors.muted}
          autoCorrect={false} clearButtonMode="while-editing" accessibilityLabel="Search events"
          style={{ fontFamily: fonts.body, fontSize: 16, color: colors.text, backgroundColor: colors.bg3,
            borderWidth: 2, borderColor: colors.ink, paddingHorizontal: 12, paddingVertical: 10 }} />
        {formats.length > 1 && (
          <View style={{ flexDirection: 'row', flexWrap: 'wrap', marginTop: 10, rowGap: 8 }}>
            <Chip label="All" on={!fmt} onPress={() => setFmt(null)} />
            {formats.map((f) => <Chip key={f} label={f} on={fmt === f} onPress={() => setFmt(fmt === f ? null : f)} />)}
          </View>
        )}
      </View>
      <FlatList data={shown} keyExtractor={(e) => e.id} renderItem={({ item }) => <Card e={item} />}
        contentContainerStyle={{ padding: 16, paddingTop: 8, flexGrow: 1 }} keyboardShouldPersistTaps="handled"
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={refresh} tintColor={colors.matcha} />}
        ListEmptyComponent={<Centered>
          <Text style={[type.title, { textAlign: 'center' }]}>No events</Text>
          <Text style={[type.body, { color: colors.muted, textAlign: 'center' }]}>
            {q || fmt ? 'Nothing matches your search.' : 'No upcoming or in-progress events right now.'}
          </Text>
        </Centered>} />
    </View>
  );
}
