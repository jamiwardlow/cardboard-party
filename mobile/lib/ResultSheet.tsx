import { useState } from 'react';
import { Modal, Pressable, ScrollView, Text, View } from 'react-native';
import { reportResult } from './api';
import { Button } from './Button';
import { EventDetail, Match, resultOptions } from './eventView';
import { colors, fonts, radius, type } from './theme';

// Report your own match. A failed write keeps the sheet open with the pick and offers Retry.
export function ResultSheet({ e, m, onClose, onDone }:
  { e: EventDetail; m: Match; onClose: () => void; onDone: () => void }) {
  const opts = resultOptions(e, m);
  const [pick, setPick] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const chosen = opts.find((o) => o.key === pick);

  const submit = async () => {
    if (!chosen) return;
    setBusy(true);
    setError(null);
    try {
      const last = e.rounds[e.rounds.length - 1];
      await reportResult(e.id, e.rounds.length, last.indexOf(m), chosen.winner_id, chosen.result);
      onDone();
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal visible animationType="slide" presentationStyle="pageSheet" onRequestClose={onClose}>
      <ScrollView style={{ backgroundColor: colors.bg }} contentContainerStyle={{ padding: 20, gap: 10 }}>
        <Text style={type.section}>Report result</Text>
        {opts.map((o) => (
          <Pressable key={o.key} onPress={() => setPick(o.key)} accessibilityRole="radio"
            accessibilityState={{ selected: o.key === pick }}
            style={{ padding: 12, borderWidth: 2, borderColor: colors.ink, borderRadius: radius.structural,
              backgroundColor: o.key === pick ? colors.keylineRing : colors.bg2 }}>
            <Text style={{ fontFamily: fonts.body, fontSize: 16, color: o.key === pick ? colors.onFill : colors.text }}>{o.label}</Text>
          </Pressable>
        ))}
        {error && <Text style={[type.body, { color: colors.danger }]}>Couldn't save: {error}</Text>}
        <View style={{ flexDirection: 'row', gap: 10, marginTop: 8 }}>
          <Button hero title={busy ? 'Saving…' : error ? 'Retry' : 'Submit'} onPress={submit} disabled={!chosen || busy} />
          <Button danger title="Cancel" onPress={onClose} disabled={busy} />
        </View>
      </ScrollView>
    </Modal>
  );
}
