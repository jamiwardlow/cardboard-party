import type { ExpoConfig } from 'expo/config';

const config: ExpoConfig = {
  name: 'Cparty',
  slug: 'cardboard-party',
  owner: 'jamiwardlow',
  version: '1.0.0', // bumped by hand; build number is remote-managed by EAS
  scheme: 'cardboardparty',
  orientation: 'portrait',
  icon: './assets/icon.png',
  userInterfaceStyle: 'dark',
  runtimeVersion: { policy: 'fingerprint' },
  updates: {
    url: 'https://u.expo.dev/f96f4c54-da02-4640-83bc-bb1d14048534',
    checkAutomatically: 'ON_LOAD', // download on launch, apply next launch
    fallbackToCacheTimeout: 0,
  },
  ios: {
    bundleIdentifier: 'gg.cardboardparty.app',
    supportsTablet: false,
    associatedDomains: ['applinks:cardboardparty.gg'],
    // EXDevMenuShowFloatingActionButton: the dev-menu gear's overlay window stops RN <Modal> and
    // modal routes from drawing in dev builds. Shake or Cmd+D still opens the menu.
    infoPlist: { ITSAppUsesNonExemptEncryption: false, EXDevMenuShowFloatingActionButton: false },
  },
  plugins: [
    'expo-router',
    'expo-secure-store',
    'expo-web-browser',
    // PHPicker only: no photo/camera/mic usage strings, so iOS never prompts.
    ['expo-image-picker', { photosPermission: false, cameraPermission: false, microphonePermission: false }],
    ['@sentry/react-native/expo', { organization: process.env.SENTRY_ORG, project: process.env.SENTRY_PROJECT }],
  ],
  experiments: { typedRoutes: true },
  extra: { eas: { projectId: 'f96f4c54-da02-4640-83bc-bb1d14048534' } },
};

export default config;
