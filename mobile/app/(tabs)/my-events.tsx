import { Text, View } from 'react-native';
import { SignInGate } from '../../lib/SignInGate';
import { colors, type } from '../../lib/theme';

// Signed-in content is filled in by a later app issue.
export default function Screen() {
  return (
    <SignInGate title="My Events" why="Sign in to see the events you've joined.">
      <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.bg, padding: 24 }}>
        <Text style={[type.title, { textAlign: 'center' }]}>My Events</Text>
        <Text style={[type.body, { color: colors.muted, textAlign: 'center' }]}>Your events will show here.</Text>
      </View>
    </SignInGate>
  );
}
