import { useFocusEffect } from 'expo-router';
import { useCallback, useState } from 'react';
import { ActivityIndicator, Alert, FlatList, Pressable, RefreshControl, Text, View } from 'react-native';
import { fetchMyEvents, MyEvents } from '../../lib/api';
import { Card, Chip } from '../../lib/EventCard';
import { pinInProgress } from '../../lib/eventView';
import { captureException } from '../../lib/sentry';
import { SignInGate } from '../../lib/SignInGate';
import { colors, fonts, type } from '../../lib/theme';

const Centered = ({ children }: { children: React.ReactNode }) =>
  <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 }}>{children}</View>;

type Seg = 'playing' | 'running';

function List() {
  const [data, setData] = useState<MyEvents>();
  const [failed, setFailed] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [seg, setSeg] = useState<Seg>();

  const load = useCallback(() => fetchMyEvents().then((d) => {
    setData(d);
    setFailed(false);
    setSeg((s) => s ?? (!d.playing.length && !d.waitlisted.length && d.running.length ? 'running' : 'playing'));
  }, (e) => { captureException(e); setFailed(true); }), []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  if (!data) {
    return failed
      ? <Centered><Pressable onPress={load} accessibilityRole="button">
          <Text style={[type.body, { color: colors.muted, textAlign: 'center' }]}>Couldn't load your events. Tap to retry.</Text>
        </Pressable></Centered>
      : <Centered><ActivityIndicator color={colors.matcha} /></Centered>;
  }

  const rows = seg === 'running'
    ? pinInProgress(data.running).map(({ e, live }) => ({ e, tag: live ? '● In progress' : undefined }))
    : [
        ...pinInProgress(data.playing).map(({ e, live }) => ({ e, tag: live ? '● In progress' : undefined })),
        ...data.waitlisted.map((e) => ({ e, tag: e.my_waitlist ? `Waitlist · #${e.my_waitlist.position}` : 'Waitlist' })),
      ];

  return (
    <View style={{ flex: 1 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', padding: 16, paddingBottom: 8 }}>
        <Chip label="Playing" on={seg !== 'running'} onPress={() => setSeg('playing')} />
        <Chip label="Running" on={seg === 'running'} onPress={() => setSeg('running')} />
        {seg === 'running' && (
          // Placeholder until the organizer create flow lands (its own ticket).
          <Pressable accessibilityRole="button" accessibilityLabel="Create event" hitSlop={8}
            onPress={() => Alert.alert('Create event', 'Coming soon to the app. For now, create events on the web.')}
            style={({ pressed }) => ({ marginLeft: 'auto', width: 36, height: 36, alignItems: 'center', justifyContent: 'center',
              backgroundColor: pressed ? colors.matcha : colors.keylineRing, borderWidth: 2, borderColor: colors.ink })}>
            <Text style={{ fontFamily: fonts.label, fontSize: 22, lineHeight: 26, color: colors.onFill }}>+</Text>
          </Pressable>
        )}
      </View>
      <FlatList data={rows} keyExtractor={(r) => r.e.id} renderItem={({ item }) => <Card e={item.e} tag={item.tag} />}
        contentContainerStyle={{ padding: 16, paddingTop: 8, flexGrow: 1 }}
        refreshControl={<RefreshControl refreshing={refreshing} tintColor={colors.matcha}
          onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} />}
        ListEmptyComponent={<Centered>
          <Text style={[type.title, { textAlign: 'center' }]}>{seg === 'running' ? 'Nothing running' : 'No events yet'}</Text>
          <Text style={[type.body, { color: colors.muted, textAlign: 'center' }]}>
            {seg === 'running' ? "Events you organize show up here." : 'Register for an event and it shows up here.'}
          </Text>
        </Centered>} />
    </View>
  );
}

export default function Screen() {
  return <SignInGate title="My Events" why="Sign in to see the events you've joined."><List /></SignInGate>;
}
