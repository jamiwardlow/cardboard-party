import type { ExpoConfig } from 'expo/config';

const config: ExpoConfig = {
  name: 'CParty',
  slug: 'cardboard-party',
  version: '1.0.0', // bumped by hand; build number is remote-managed by EAS
  scheme: 'cardboardparty',
  orientation: 'portrait',
  icon: './assets/icon.png',
  userInterfaceStyle: 'light',
  runtimeVersion: { policy: 'fingerprint' },
  updates: { checkAutomatically: 'ON_LOAD', fallbackToCacheTimeout: 0 }, // download on launch, apply next launch
  ios: {
    bundleIdentifier: 'gg.cardboardparty.app',
    supportsTablet: false,
    associatedDomains: ['applinks:cardboardparty.gg'],
    infoPlist: { ITSAppUsesNonExemptEncryption: false },
  },
  plugins: [
    'expo-router',
    ['@sentry/react-native/expo', { organization: process.env.SENTRY_ORG, project: process.env.SENTRY_PROJECT }],
  ],
  experiments: { typedRoutes: true },
};

export default config;
