import { useRouter } from 'expo-router';
import { ScrollView, Text, View } from 'react-native';
import { Button } from '../lib/Button';
import { DeleteAccount } from '../lib/DeleteAccount';
import { colors, type } from '../lib/theme';

export default function Settings() {
  const router = useRouter();
  return (
    <ScrollView style={{ backgroundColor: colors.bg }} contentContainerStyle={{ padding: 16, paddingBottom: 48 }}
      keyboardShouldPersistTaps="handled">
      <Text style={[type.section, { marginBottom: 8 }]}>About</Text>
      <View style={{ alignItems: 'flex-start', marginBottom: 32 }}>
        <Button title="Legal & support" onPress={() => router.push('/legal')} />
      </View>
      <Text style={[type.section, { marginBottom: 8 }]}>Delete account</Text>
      <DeleteAccount onDone={() => router.back()} />
    </ScrollView>
  );
}
