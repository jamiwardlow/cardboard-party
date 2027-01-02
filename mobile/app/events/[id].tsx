import { router, useFocusEffect, useLocalSearchParams } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ActionSheetIOS, ActivityIndicator, Alert, AppState, Linking, Pressable, RefreshControl, ScrollView, Text, TextInput, View } from 'react-native';
import { apiBase, deleteEvent, fetchEvent, fetchMe, joinWaitlist, leaveWaitlist, register, unregister } from '../../lib/api';
import { requireSignIn, useToken } from '../../lib/auth';
import { Button } from '../../lib/Button';
import { ResultSheet } from '../../lib/ResultSheet';
import {
  EventDetail, Match, SECTION_ORDER, Section, Standing, eventStage, isBracketRound, isDone, isDrawResult, myMatch, myPlayer, pct,
  roundLabel, seatGames, tableHeading,
} from '../../lib/eventView';
import { captureException } from '../../lib/sentry';
import { colors, fonts, keyline, radius, type } from '../../lib/theme';

const POLL_MS = 30_000;
const DECK_STATUS: Record<string, string> = {
  valid: 'Submitted · legal', warnings: 'Submitted · has warnings', errors: 'Submitted · has errors', none: 'Not submitted',
};

function Centered({ children }: { children: React.ReactNode }) {
  return <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', padding: 24 }}>{children}</View>;
}

// PosterBox from DESIGN.md "Native mapping": ink frame, keyline ring, ink inner.
function Box({ children, hero }: { children: React.ReactNode; hero?: boolean }) {
  return (
    <View style={{ borderWidth: 2, borderColor: colors.ink, marginBottom: 12 }}>
      <View style={{ borderWidth: keyline.sm.violet, borderColor: hero ? colors.yellow : colors.keylineRing }}>
        <View style={{ borderWidth: keyline.sm.ink, borderColor: colors.ink, backgroundColor: colors.bg2, padding: 12 }}>
          {children}
        </View>
      </View>
    </View>
  );
}

function Heading({ children }: { children: React.ReactNode }) {
  return <Text style={[type.section, { marginTop: 16, marginBottom: 8 }]}>{children}</Text>;
}

const Muted = ({ children }: { children: React.ReactNode }) =>
  <Text style={[type.body, { color: colors.muted }]}>{children}</Text>;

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

// A player's name, linking to their public profile when they have an account.
function Name({ e, id, bold }: { e: EventDetail; id: string; bold?: boolean }) {
  const p = e.players.find((x) => x.id === id);
  const seed = e.cut_seeds?.[id];
  const label = `${seed ? `#${seed} ` : ''}${p?.name ?? id}`;
  const style = { fontFamily: bold ? fonts.bodyBold : fonts.body, fontSize: 16, color: colors.text };
  if (!p?.google_id) return <Text style={style}>{label}</Text>;
  return (
    <Text accessibilityRole="link" onPress={() => router.push({ pathname: '/players/[id]', params: { id: p.google_id! } })}
      style={{ ...style, textDecorationLine: 'underline', textDecorationColor: colors.keylineRing }}>{label}</Text>
  );
}

function MatchRow({ e, m }: { e: EventDetail; m: Match }) {
  const side = (id: string) => {
    const g = seatGames(m, id);
    return (
      <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
        <Name e={e} id={id} bold={m.winner_id === id} />
        {g != null && <Text style={[type.body, { color: colors.muted }]}>{g}</Text>}
      </View>
    );
  };
  return (
    <View style={{ paddingVertical: 8, borderTopWidth: 1, borderTopColor: colors.border }}>
      <Text style={{ fontFamily: fonts.label, fontSize: 11, letterSpacing: 0.5, textTransform: 'uppercase', color: colors.violetText }}>
        {tableHeading(e, m)}{isDrawResult(m.result) ? ' · Draw' : isDone(m) ? '' : ' · In progress'}
      </Text>
      {side(m.player1_id)}
      {!m.is_bye && side(m.player2_id)}
    </View>
  );
}

function YourMatch({ e, m, onReport }: { e: EventDetail; m: Match; onReport: () => void }) {
  const pts = (id: string) => e.standings?.find((s) => s.id === id)?.points ?? 0;
  const [a, b] = [pts(m.player1_id), pts(m.player2_id)];
  return (
    <Box hero>
      <Text style={type.section}>Your match · {roundLabel(e, e.rounds.length - 1)}</Text>
      <Text style={[type.body, { color: colors.violetText }]}>{tableHeading(e, m)}</Text>
      <View style={{ marginVertical: 6 }}>
        <Name e={e} id={m.player1_id} bold />
        <Muted>vs</Muted>
        <Name e={e} id={m.player2_id} bold />
      </View>
      {!e.standings_hidden && <Muted>{a === b ? `Both on ${a} pts` : `${a} vs ${b} pts`}</Muted>}
      <View style={{ marginTop: 10, alignSelf: 'flex-start' }}><Button title="Report result" onPress={onReport} /></View>
    </Box>
  );
}

function StandingsTable({ e, rows }: { e: EventDetail; rows: Standing[] }) {
  const cut = e.structure === 'swiss_top_cut' ? (e.cut_size || e.planned_cut_size || 0) : 0;
  return (
    <Box>
      {rows.map((s, i) => (
        <View key={s.id} style={{ flexDirection: 'row', alignItems: 'center', paddingVertical: 6,
          borderTopWidth: i === 0 ? 0 : i === cut ? 2 : 1, borderTopColor: i === cut ? colors.yellow : colors.border }}>
          <Text style={[type.body, { width: 32, color: colors.muted }]}>{i + 1}</Text>
          <View style={{ flex: 1 }}>
            <Name e={e} id={s.id} />
            <Text style={{ fontFamily: fonts.body, fontSize: 12, color: colors.muted }}>
              {`${s.wins ?? 0}-${s.losses ?? 0}-${s.draws ?? 0} · OMW ${pct(s.omw)} · GW ${pct(s.gw)}${s.dropped ? ' · Dropped' : ''}`}
            </Text>
          </View>
          <Text style={{ fontFamily: fonts.bodyBold, fontSize: 16, color: colors.text }}>{s.points}</Text>
        </View>
      ))}
    </Box>
  );
}

export default function EventScreen() {
  const { id, section } = useLocalSearchParams<{ id: string; section?: string }>();
  const token = useToken();
  const [e, setE] = useState<EventDetail | null | undefined>(undefined);
  const [failed, setFailed] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [uid, setUid] = useState<string | null>(null);
  const [picked, setPicked] = useState<number | null>(null); // null = latest round
  const [reporting, setReporting] = useState(false);
  const [code, setCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const scroll = useRef<React.ComponentRef<typeof ScrollView>>(null);
  const scrolled = useRef(false);

  const load = useCallback(() => fetchEvent(id).then((v) => { setE(v); setFailed(false); }, (err) => {
    captureException(err);
    setFailed(true);
  }), [id]);

  useFocusEffect(useCallback(() => { load(); }, [load])); // also picks up edits from the event-form modal
  useEffect(() => {
    if (!token) { setUid(null); return; }
    fetchMe().then((m) => setUid(m.user?.id ?? null), () => {});
  }, [token]);

  const stage = e ? eventStage(e) : undefined;
  // Poll while this screen is focused, the app is foregrounded and rounds are live.
  useFocusEffect(useCallback(() => {
    if (stage !== 'inprogress') return;
    const t = setInterval(() => { if (AppState.currentState === 'active') load(); }, POLL_MS);
    return () => clearInterval(t);
  }, [stage, load]));

  // Register / withdraw / waitlist: on failure keep the entry code and show the error next to the button.
  const act = async (fn: () => Promise<unknown>) => {
    if (!requireSignIn(router)) return;
    setBusy(true);
    setActionError(null);
    try { await fn(); setCode(''); await load(); } catch (err) { setActionError(err instanceof Error ? err.message : String(err)); }
    setBusy(false);
  };
  const withdraw = () => Alert.alert('Withdraw from this event?', undefined, [
    { text: 'Cancel', style: 'cancel' },
    { text: 'Withdraw', style: 'destructive', onPress: () => act(() => unregister(id)) },
  ]);

  // Organizer menu (#77): core edits in-app, the rest on the web.
  const confirmDelete = () => Alert.alert('Delete this event?', 'Players, rounds and results are removed for good.', [
    { text: 'Cancel', style: 'cancel' },
    { text: 'Delete', style: 'destructive', onPress: async () => {
      try { await deleteEvent(id); router.back(); }
      catch (err) { Alert.alert("Couldn't delete", err instanceof Error ? err.message : String(err)); }
    } },
  ]);
  const manage = () => ActionSheetIOS.showActionSheetWithOptions(
    { options: ['Edit event', 'More settings on web', 'Delete event', 'Cancel'], destructiveButtonIndex: 2, cancelButtonIndex: 3 },
    (i) => {
      if (i === 0) router.push({ pathname: '/event-form', params: { id } });
      if (i === 1) Linking.openURL(`${apiBase()}/events/${encodeURIComponent(id)}/edit`);
      if (i === 2) confirmDelete();
    },
  );

  const refresh = async () => { setRefreshing(true); await load(); setRefreshing(false); };

  if (failed && !e) {
    return (
      <Centered>
        <Text style={[type.body, { textAlign: 'center', marginBottom: 12 }]}>Couldn't load this event.</Text>
        <Chip label="Retry" on onPress={load} />
      </Centered>
    );
  }
  if (e === undefined) return <Centered><ActivityIndicator color={colors.matcha} /></Centered>;
  if (e === null) {
    return (
      <Centered>
        <Text style={[type.body, { textAlign: 'center', color: colors.muted }]}>This event isn't available</Text>
      </Centered>
    );
  }

  const order = SECTION_ORDER[stage!];
  const swissIdx = e.rounds.map((r, i) => (isBracketRound(r) ? -1 : i)).filter((i) => i >= 0);
  const bracketIdx = e.rounds.map((r, i) => (isBracketRound(r) ? i : -1)).filter((i) => i >= 0);
  const shownRound = picked ?? swissIdx[swissIdx.length - 1];
  const mine = myMatch(e, uid);
  const active = e.players.filter((p) => !p.dropped);
  const me = myPlayer(e, uid);

  // What the viewer can do about their place in the event; null when nothing applies.
  const canJoin = stage === 'notstarted' && !me && !e.my_waitlist;
  const actions = canJoin || me || e.my_waitlist ? (
    <Box hero={canJoin}>
      {canJoin && e.entry_code_required && (
        <TextInput value={code} onChangeText={setCode} placeholder="Entry code" placeholderTextColor={colors.muted}
          autoCapitalize="none" autoCorrect={false}
          style={[type.body, { borderWidth: 2, borderColor: colors.ink, backgroundColor: colors.bg3, padding: 10, marginBottom: 10 }]} />
      )}
      {me && <Text style={[type.body, { marginBottom: 10 }]}>You're registered as {me.name}.</Text>}
      {canJoin && e.is_full && <Text style={[type.body, { marginBottom: 10 }]}>This event is full.</Text>}
      {me && e.requires_decklists && (
        <View style={{ marginBottom: 10 }}>
          <Text style={type.body}>Decklist: {DECK_STATUS[me.decklist_status ?? (me.has_decklist ? 'valid' : 'none')] ?? 'Submitted'}</Text>
          <Text accessibilityRole="link" onPress={() => Linking.openURL(`${apiBase()}/events/${encodeURIComponent(id)}`)}
            style={[type.body, { color: colors.violetText, textDecorationLine: 'underline' }]}>Submit or edit on the web</Text>
        </View>
      )}
      <View style={{ alignSelf: 'flex-start' }}>
        {canJoin && !e.is_full && <Button hero title="Register" disabled={busy} onPress={() => act(() => register(id, code))} />}
        {canJoin && e.is_full && <Button hero title="Join waitlist" disabled={busy} onPress={() => act(() => joinWaitlist(id, code))} />}
        {me && stage !== 'completed' && <Button danger title="Withdraw" disabled={busy} onPress={withdraw} />}
        {e.my_waitlist && <Button danger title="Leave waitlist" disabled={busy} onPress={() => act(() => leaveWaitlist(id))} />}
      </View>
      {actionError && <Text style={[type.body, { color: colors.danger, marginTop: 8 }]}>{actionError}</Text>}
    </Box>
  ) : null;

  const onLayout = (s: Section) => (ev: { nativeEvent: { layout: { y: number } } }) => {
    if (section === s && !scrolled.current) {
      scrolled.current = true;
      setTimeout(() => scroll.current?.scrollTo({ y: ev.nativeEvent.layout.y, animated: true }), 0);
    }
  };

  const blocks: Record<Section, React.ReactNode> = {
    info: (
      <>
        <Heading>Info</Heading>
        <Box>
          {[[e.date, e.start_time].filter(Boolean).join(' · '), e.location, [e.format, e.game].filter(Boolean).join(' · '),
            e.entry_cost && `Entry: ${e.entry_cost}`, e.owner_name && `Organized by ${e.owner_name}`]
            .filter(Boolean).map((line) => <Text key={String(line)} style={type.body}>{line}</Text>)}
          {!!e.description && <Text style={[type.body, { color: colors.muted, marginTop: 8 }]}>{e.description}</Text>}
        </Box>
      </>
    ),
    players: (
      <>
        <Heading>Players · {active.length}{e.registration_cap ? `/${e.registration_cap}` : ''}</Heading>
        <Box>
          {active.length ? active.map((p) => <Name key={p.id} e={e} id={p.id} />) : <Muted>No one has registered yet.</Muted>}
        </Box>
      </>
    ),
    waitlist: e.my_waitlist || e.waitlist_count ? (
      <>
        <Heading>Waitlist</Heading>
        <Box>
          {e.my_waitlist
            ? <Text style={type.body}>You're #{e.my_waitlist.position} of {e.my_waitlist.total} on the waitlist.</Text>
            : <Muted>{e.waitlist_count} waiting</Muted>}
        </Box>
      </>
    ) : null,
    rounds: swissIdx.length ? (
      <>
        <Heading>{picked == null && stage === 'inprogress' ? 'Current round' : 'Rounds'}</Heading>
        {mine && picked == null && <YourMatch e={e} m={mine} onReport={() => setReporting(true)} />}
        {swissIdx.length > 1 && (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginBottom: 10 }}>
            {swissIdx.map((i) => (
              <Chip key={i} label={roundLabel(e, i)} on={i === shownRound}
                onPress={() => setPicked(i === swissIdx[swissIdx.length - 1] ? null : i)} />
            ))}
          </ScrollView>
        )}
        <Box>
          <Text style={type.section}>{roundLabel(e, shownRound)}</Text>
          {e.pairings_hidden
            ? <Muted>Pairings haven't been posted yet — check back soon.</Muted>
            : e.rounds[shownRound].map((m, k) => <MatchRow key={k} e={e} m={m} />)}
        </Box>
      </>
    ) : null,
    standings: e.rounds.length ? (
      <>
        <Heading>Standings{picked != null ? ` · after ${roundLabel(e, picked)}` : ''}</Heading>
        {e.standings_hidden
          ? <Box><Muted>Standings haven't been posted yet — check back soon.</Muted></Box>
          // round_standings[i] = standings after round i+1, for every round but the last.
          : <StandingsTable e={e} rows={(picked != null && e.round_standings?.[picked]) || e.standings || []} />}
      </>
    ) : null,
    bracket: bracketIdx.length ? (
      <>
        <Heading>Bracket</Heading>
        {bracketIdx.map((i) => (
          <Box key={i}>
            <Text style={type.section}>{roundLabel(e, i)}</Text>
            {e.rounds[i].map((m, k) => <MatchRow key={k} e={e} m={m} />)}
          </Box>
        ))}
      </>
    ) : null,
  };

  return (
    <ScrollView ref={scroll} contentContainerStyle={{ padding: 16, paddingBottom: 48 }}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={refresh} tintColor={colors.matcha} />}>
      <View style={{ flexDirection: 'row', alignItems: 'flex-start', gap: 10 }}>
        <Text style={{ flex: 1, fontFamily: fonts.bodyBold, fontSize: 24, color: colors.text }}>{e.name}</Text>
        {e.can_manage && <Button title="Manage" onPress={manage} />}
      </View>
      {failed && <Muted>Couldn't refresh — showing the last loaded data.</Muted>}
      <View style={{ marginTop: 12 }}>{actions}</View>
      {order.map((s) => blocks[s] && <View key={s} onLayout={onLayout(s)}>{blocks[s]}</View>)}
      {reporting && mine && (
        <ResultSheet e={e} m={mine} onClose={() => setReporting(false)} onDone={() => { setReporting(false); load(); }} />
      )}
    </ScrollView>
  );
}
