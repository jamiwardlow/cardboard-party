import { Text, View } from 'react-native';
import { colors, type } from '../../lib/theme';

// Placeholder: filled in by a later app issue.
export default function Screen() {
  return (
    <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.bg, padding: 24 }}>
      <Text style={[type.title, { textAlign: 'center' }]}>My Events</Text>
      <Text style={[type.body, { color: colors.muted, textAlign: 'center' }]}>Sign in to see the events you've joined.</Text>
    </View>
  );
}
