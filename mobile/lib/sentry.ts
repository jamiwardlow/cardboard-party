import * as Sentry from '@sentry/react-native';

// Crashes and errors only: no tracing, no replay, no PII, no user context.
export function initSentry() {
  const dsn = process.env.EXPO_PUBLIC_SENTRY_DSN;
  if (!dsn) return;
  Sentry.init({
    dsn,
    environment: process.env.EXPO_PUBLIC_APP_ENV,
    sendDefaultPii: false,
    tracesSampleRate: 0,
  });
}
export const { wrap, captureException } = Sentry;
