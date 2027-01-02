import { useState } from 'react';
import { KeyboardTypeOptions, Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { createEvent, updateEvent } from './api';
import { Button } from './Button';
import { EventDetail } from './eventView';
import { colors, fonts, radius, type } from './theme';

// Core fields only (#77); everything else stays on the web's edit page.
const FORMATS = ['Standard', 'Pioneer', 'Modern', 'Legacy', 'Vintage', 'Commander', 'Pauper', 'Draft', 'Sealed',
  'Premodern', 'Canlander', 'Custom'];
const TYPES = ['One-day', 'League'];
const CUTS = [0, 4, 8, 16];

type Form = {
  name: string; date: string; start_time: string; format: string; event_type: string; registration_cap: string;
  num_rounds: string; planned_cut_size: number; best_of: number; location: string; description: string;
};

const fromEvent = (e?: EventDetail): Form => ({
  name: e?.name ?? '', date: e?.date ?? '', start_time: e?.start_time ?? '', format: e?.format ?? 'Draft',
  event_type: e?.event_type ?? 'One-day', registration_cap: e?.registration_cap ? String(e.registration_cap) : '',
  num_rounds: e?.num_rounds ? String(e.num_rounds) : '',
  planned_cut_size: e?.structure === 'swiss_top_cut' ? e.planned_cut_size ?? 0 : 0,
  best_of: e?.best_of ?? 3, location: e?.location ?? '', description: e?.description ?? '',
});

// The API payload. Structure follows the cut: a cut means Swiss + Top Cut.
const toBody = (f: Form): Record<string, unknown> => ({
  ...f, name: f.name.trim(), registration_cap: Number(f.registration_cap) || 0, num_rounds: Number(f.num_rounds) || 0,
  structure: f.planned_cut_size ? 'swiss_top_cut' : 'swiss',
});

// Only what differs from the event as loaded, so an edit never overwrites fields it didn't touch.
export function changedFields(before: Record<string, unknown>, after: Record<string, unknown>) {
  return Object.fromEntries(Object.entries(after).filter(([k, v]) => before[k] !== v));
}

// The API returns one message per 400; its label says which field it is about.
export function fieldForError(msg: string): keyof Form | null {
  if (/^Event name/.test(msg)) return 'name';
  if (/^Match format/.test(msg)) return 'best_of';
  if (/^Format/.test(msg)) return 'format';
  if (/^Event type/.test(msg)) return 'event_type';
  if (/^Description/.test(msg)) return 'description';
  if (/rounds/i.test(msg)) return 'num_rounds';
  return null;
}

const inputStyle = {
  fontFamily: fonts.body, fontSize: 16, color: colors.text, backgroundColor: colors.bg2,
  borderWidth: 2, borderColor: colors.ink, paddingHorizontal: 12, paddingVertical: 10,
};

function Label({ children }: { children: string }) {
  return <Text style={{ fontFamily: fonts.label, fontSize: 12, letterSpacing: 0.5, textTransform: 'uppercase',
    color: colors.muted, marginTop: 6 }}>{children}</Text>;
}

function Choice({ label, on, onPress, disabled }: { label: string; on: boolean; onPress: () => void; disabled?: boolean }) {
  return (
    <Pressable onPress={onPress} disabled={disabled} accessibilityRole="radio" accessibilityState={{ selected: on, disabled }}
      style={{ paddingHorizontal: 12, paddingVertical: 8, borderWidth: 2, borderColor: colors.ink, borderRadius: radius.structural,
        backgroundColor: on ? colors.keylineRing : colors.bg2, opacity: disabled && !on ? 0.4 : 1 }}>
      <Text style={{ fontFamily: fonts.body, fontSize: 15, color: on ? colors.onFill : colors.text }}>{label}</Text>
    </Pressable>
  );
}

export function EventForm({ e, onClose, onSaved }:
  { e?: EventDetail; onClose: () => void; onSaved: (event: { id: string }) => void }) {
  const [initial] = useState(() => fromEvent(e));
  const [f, setF] = useState(initial);
  const [errors, setErrors] = useState<Partial<Record<keyof Form | 'general', string>>>({});
  const [busy, setBusy] = useState(false);
  const locked = !!e?.rounds.length; // the API refuses a match-format change once rounds are paired
  const set = <K extends keyof Form>(k: K) => (v: Form[K]) => setF((x) => ({ ...x, [k]: v }));

  const save = async () => {
    if (!f.name.trim()) { setErrors({ name: 'Event name is required' }); return; }
    const body = e ? changedFields(toBody(initial), toBody(f)) : { game: 'Magic: The Gathering', ...toBody(f) };
    if (e && !Object.keys(body).length) { onClose(); return; }
    setBusy(true);
    setErrors({});
    try {
      onSaved(e ? await updateEvent(e.id, body) : await createEvent(body));
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      setErrors({ [fieldForError(msg) ?? 'general']: msg });
    } finally {
      setBusy(false);
    }
  };

  const err = (k: keyof Form) => errors[k] && <Text style={[type.body, { color: colors.danger }]}>{errors[k]}</Text>;
  const text = (k: keyof Form, label: string, opts: { placeholder?: string; keyboardType?: KeyboardTypeOptions; multiline?: boolean } = {}) => (
    <>
      <Label>{label}</Label>
      <TextInput value={String(f[k])} onChangeText={set(k) as (v: string) => void} accessibilityLabel={label}
        placeholderTextColor={colors.muted} autoCorrect={k === 'description'} {...opts}
        style={[inputStyle, opts.multiline && { minHeight: 100, textAlignVertical: 'top' }]} />
      {err(k)}
    </>
  );
  const row = { flexDirection: 'row' as const, flexWrap: 'wrap' as const, gap: 8 };

  return (
    <ScrollView style={{ backgroundColor: colors.bg }} contentContainerStyle={{ padding: 20, gap: 6, paddingBottom: 60 }}
        keyboardShouldPersistTaps="handled">
        <Text style={type.section}>{e ? 'Edit event' : 'Create event'}</Text>
        {text('name', 'Name')}
        <View style={{ flexDirection: 'row', gap: 10 }}>
          <View style={{ flex: 1 }}>{text('date', 'Date', { placeholder: 'YYYY-MM-DD' })}</View>
          <View style={{ flex: 1 }}>{text('start_time', 'Start time', { placeholder: 'HH:MM' })}</View>
        </View>
        <Label>Format</Label>
        <View style={row}>{FORMATS.map((x) => <Choice key={x} label={x} on={f.format === x} onPress={() => set('format')(x)} />)}</View>
        {err('format')}
        <Label>Type</Label>
        <View style={row}>{TYPES.map((x) => <Choice key={x} label={x} on={f.event_type === x} onPress={() => set('event_type')(x)} />)}</View>
        {err('event_type')}
        <Label>Match format</Label>
        <View style={row}>
          {[3, 1].map((n) => <Choice key={n} label={`Best of ${n}`} on={f.best_of === n} disabled={locked} onPress={() => set('best_of')(n)} />)}
        </View>
        {locked && <Text style={[type.body, { color: colors.muted }]}>Locked once rounds are paired.</Text>}
        {err('best_of')}
        <View style={{ flexDirection: 'row', gap: 10 }}>
          <View style={{ flex: 1 }}>{text('registration_cap', 'Player cap', { placeholder: 'No cap', keyboardType: 'number-pad' })}</View>
          <View style={{ flex: 1 }}>{text('num_rounds', 'Rounds', { placeholder: 'Auto', keyboardType: 'number-pad' })}</View>
        </View>
        <Label>Playoff cut</Label>
        <View style={row}>
          {CUTS.map((n) => <Choice key={n} label={n ? `Top ${n}` : 'None'} on={f.planned_cut_size === n} onPress={() => set('planned_cut_size')(n)} />)}
        </View>
        {text('location', 'Location', { placeholder: 'Store name or address' })}
        {text('description', 'Description', { multiline: true })}
        {errors.general && <Text style={[type.body, { color: colors.danger }]}>{errors.general}</Text>}
        <View style={{ flexDirection: 'row', gap: 10, marginTop: 12 }}>
          <Button hero title={busy ? 'Saving…' : e ? 'Save' : 'Create'} onPress={save} disabled={busy} />
          <Button danger title="Cancel" onPress={onClose} disabled={busy} />
        </View>
    </ScrollView>
  );
}
