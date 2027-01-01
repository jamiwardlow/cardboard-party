import { useState } from 'react';
import { Text, TextInput, View } from 'react-native';
import { apiBase, deleteAccount } from './api';
import { signOut } from './auth';
import { Button } from './Button';
import { colors, fonts, type } from './theme';

// Type DELETE, then delete; a refusal shows the API's reason. onDone runs after sign-out.
export function DeleteAccount({ onDone }: { onDone: () => void }) {
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const run = async () => {
    setBusy(true);
    setError('');
    try {
      await deleteAccount();
      await signOut(apiBase());
      onDone();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  };

  return (
    <View>
      <Text style={[type.body, { color: colors.muted, marginBottom: 12 }]}>
        Removes your profile, picture and linked sign-ins. Your past results stay in their events under your
        name, unlinked from any account. Events you own pass to a co-organizer. This can't be undone.
      </Text>
      <Text style={[type.section, { marginBottom: 6 }]}>Type DELETE to confirm</Text>
      <TextInput value={text} onChangeText={setText} autoCapitalize="characters" autoCorrect={false}
        accessibilityLabel="Type DELETE to confirm" placeholder="DELETE" placeholderTextColor={colors.border}
        style={{ fontFamily: fonts.body, fontSize: 16, color: colors.text, backgroundColor: colors.bg2,
          borderWidth: 2, borderColor: colors.ink, paddingHorizontal: 12, paddingVertical: 10, marginBottom: 12 }} />
      {!!error && <Text accessibilityRole="alert" style={[type.body, { color: colors.danger, marginBottom: 12 }]}>{error}</Text>}
      <View style={{ alignItems: 'flex-start' }}>
        <Button title={busy ? 'Deleting…' : 'Delete my account'} danger disabled={text !== 'DELETE' || busy} onPress={run} />
      </View>
    </View>
  );
}
