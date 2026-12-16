# Finishing the iOS setup (#31)

These are the steps for issue #31 that need your accounts. Run every command from `mobile/`.
Already done: the `mobile` CI job passed on GitHub; `/api` answers on `https://cardboardparty.gg` and on staging
with no redirect; `eas.json` validates; event fetch failures are sent to Sentry.

## 1. Link the EAS project

```bash
npx eas-cli@latest init --account partyco        # or jamiwardlow: decide who owns the app
npx eas-cli@latest update:configure
```

`app.config.ts` is TypeScript, so both commands **print** values instead of writing them. Add them to the config:

```ts
extra: { eas: { projectId: '<uuid>' } },
updates: { url: 'https://u.expo.dev/<uuid>', checkAutomatically: 'ON_LOAD', fallbackToCacheTimeout: 0 },
```

## 2. Sentry

1. In Sentry, create a React Native project. Note its **org slug**, **project slug** and **DSN**.
2. Make an auth token (Settings → Auth Tokens, scopes `project:releases` and `org:read`), then store it as an EAS secret:
   ```bash
   npx eas-cli@latest env:create --name SENTRY_AUTH_TOKEN --value <token> --visibility secret --environment preview --environment production
   ```
3. In `eas.json`, add the following to the `env` of both `preview` and `production` (none of these values are secret):
   ```json
   "EXPO_PUBLIC_SENTRY_DSN": "<dsn>", "SENTRY_ORG": "<org-slug>", "SENTRY_PROJECT": "<project-slug>"
   ```
   Leave the DSN out of `development`. An empty string fails `eas.json` validation.

## 3. Dev client in the Simulator (local Xcode 27.0 can't build it)

```bash
npx eas-cli@latest build --profile development-simulator --platform ios
```

When the build finishes, let it install on the booted Simulator (or download the `.app` and drag it onto the
Simulator). Then run `npx expo start --dev-client` and open the app. To test a deep link, use an event id from staging:

```bash
xcrun simctl openurl booted "cardboardparty://events/<staging-event-id>"
```

It should show the event name. A made-up id should show "Event not found".

## 4. Sentry test event

With a DSN in your shell, point the dev client at a host that won't resolve and open any event:

```bash
EXPO_PUBLIC_SENTRY_DSN=<dsn> EXPO_PUBLIC_API_URL=https://invalid.example npx expo start --dev-client
```

The screen says "Couldn't load event", and a `TypeError: Network request failed` shows up in Sentry within a minute.

## 5. Universal links (prod deploy needed first)

`https://cardboardparty.gg/.well-known/apple-app-site-association` returns **404 on prod** today. Staging already
serves it, because the #28 route was never deployed to prod. Deploy prod (or ask Claude to), then check:

```bash
curl -s https://cardboardparty.gg/.well-known/apple-app-site-association
```

Universal links work only on a signed device build, not in the Simulator:

```bash
npx eas-cli@latest device:create                         # register your iPhone once
npx eas-cli@latest build --profile preview --platform ios
```

Install the build from the QR code. In Notes, paste `https://cardboardparty.gg/events/<prod-event-id>` and tap it:
it should open CParty, not Safari. Apple's CDN caches the AASA file, so allow up to a day after the prod deploy.

## 6. Privacy manifest in the .ipa

Download the `.ipa` from the preview build, then:

```bash
unzip -l CParty.ipa | grep PrivacyInfo.xcprivacy
```

You should see `Payload/CParty.app/PrivacyInfo.xcprivacy`. If it is missing, add `ios.privacyManifests` to
`app.config.ts` (#26 row 59).

## 7. App Store Connect (no submission yet)

1. In App Store Connect, go to **Apps → + → New App**: bundle ID `gg.cardboardparty.app`, name **Cardboard Party**
   (the store name; `CParty` stays the home-screen name). Copy the numeric **Apple ID** of the app record.
2. Under **Users and Access → Integrations → App Store Connect API**, create a key with the **App Manager** role.
   Then upload it to EAS with `npx eas-cli@latest credentials` → iOS → production → App Store Connect API Key.
3. In `eas.json`, set `"submit": { "production": { "ios": { "ascAppId": "<apple-id>" } } }`.

Don't run `eas submit` until you've decided to ship to TestFlight.
