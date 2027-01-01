import * as Linking from 'expo-linking';
import * as WebBrowser from 'expo-web-browser';
import { ScrollView, Text } from 'react-native';
import { apiBase } from '../lib/api';
import { colors, type } from '../lib/theme';

// Mirrors templates/legal.html; the disclaimer wording is fixed by PRODUCT.md (#24).
const open = (url: string) => (url.startsWith('mailto:') ? Linking.openURL(url) : WebBrowser.openBrowserAsync(url));

function A({ href, children }: { href: string; children: string }) {
  return <Text accessibilityRole="link" onPress={() => open(href)}
    style={{ color: colors.violetText, textDecorationLine: 'underline' }}>{children}</Text>;
}

const h2 = [type.section, { marginTop: 24, marginBottom: 8 }];

export default function Legal() {
  return (
    <ScrollView style={{ backgroundColor: colors.bg }} contentContainerStyle={{ padding: 16, paddingBottom: 48 }}>
      <Text style={type.title}>Legal &amp; support</Text>

      <Text style={h2}>Support</Text>
      <Text style={type.body}>
        Questions, problems, or something to report? Email <A href="mailto:support@cardboardparty.gg">support@cardboardparty.gg</A>.
      </Text>

      <Text style={h2}>Fan Content</Text>
      <Text style={type.body}>
        Cardboard Party is unofficial Fan Content permitted under the{' '}
        <A href="https://company.wizards.com/en/legal/fancontentpolicy">Fan Content Policy</A>. Not
        approved/endorsed by Wizards. Portions of the materials used are property of Wizards of the Coast.
        ©Wizards of the Coast LLC. Card data is provided by <A href="https://scryfall.com/docs/api">Scryfall</A>.
        Cardboard Party is not produced by or endorsed by Scryfall.
      </Text>
      <Text style={[type.body, { marginTop: 12 }]}>Cardboard Party is free to use, and card data appears as text only.</Text>

      <Text style={h2}>Policies</Text>
      <Text style={type.body}><A href={`${apiBase()}/terms`}>Terms of Service</A></Text>
      <Text style={[type.body, { marginTop: 8 }]}><A href={`${apiBase()}/privacy`}>Privacy Policy</A></Text>
    </ScrollView>
  );
}
