import { Link } from 'expo-router';
import { Pressable, Text, View } from 'react-native';
import { EventSummary, HistoryRow } from './api';
import { colors, fonts, keyline, radius, type } from './theme';

const when = (e: EventSummary) => [e.date, e.start_time].filter(Boolean).join(' · ');

export function Chip({ label, on, onPress }: { label: string; on: boolean; onPress: () => void }) {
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
export function Card({ e, tag }: { e: EventSummary; tag?: string }) {
  const n = (e.players ?? []).filter((p) => !p.dropped).length;
  return (
    <Link href={{ pathname: '/events/[id]', params: { id: e.id } }} asChild>
      <Pressable accessibilityRole="button" style={{ marginBottom: 14, borderWidth: 2, borderColor: colors.ink }}>
        {({ pressed }) => (
          <View style={{ borderWidth: pressed ? keyline.smActive.violet : keyline.sm.violet, borderColor: pressed ? colors.matcha : colors.keylineRing }}>
            <View style={{ borderWidth: keyline.sm.ink, borderColor: colors.ink, backgroundColor: colors.bg2, padding: 14 }}>
              {!!tag && <Text style={[type.section, { color: colors.matcha, marginBottom: 2 }]}>{tag}</Text>}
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

export function HistoryCard({ h }: { h: HistoryRow }) {
  return (
    <Link href={{ pathname: '/events/[id]', params: { id: h.id } }} asChild>
      <Pressable accessibilityRole="button" style={{ marginBottom: 10, borderWidth: 2, borderColor: colors.ink }}>
        {({ pressed }) => (
          <View style={{ borderWidth: pressed ? keyline.smActive.violet : keyline.sm.violet, borderColor: pressed ? colors.matcha : colors.keylineRing }}>
            <View style={{ borderWidth: keyline.sm.ink, borderColor: colors.ink, backgroundColor: colors.bg2, padding: 12 }}>
              <Text style={{ fontFamily: fonts.bodyBold, fontSize: 16, color: colors.text }}>{h.champion ? '🏆 ' : ''}{h.name}</Text>
              <Text style={[type.body, { color: colors.muted }]}>
                {[h.date, h.format, h.rank ? `${h.rank} of ${h.total}` : null,
                  `${h.wins ?? 0}-${h.losses ?? 0}-${h.draws ?? 0}`].filter(Boolean).join(' · ')}
              </Text>
            </View>
          </View>
        )}
      </Pressable>
    </Link>
  );
}
