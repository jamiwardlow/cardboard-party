# Push delivery: Flask on App Engine to an Expo iOS app

Issue: #13 (map #10). Researched 2026-12-11.

## Recommendation

**Use the Expo push service** (`exp.host`) from Flask, via the `exponent_server_sdk` Python package or plain HTTPS. Do not talk to APNs directly in v1.

Why:
- The app is iOS-only and uses EAS Build, which creates and stores the APNs key. Expo's service needs no extra credentials on the backend. Direct APNs adds a `.p8` key in Secret Manager, JWT signing and rotation, HTTP/2 connection handling, and sandbox/production token routing, all for no v1 feature.
- Expo's limits fit this app. Max 100 messages per request and 600 notifications/s per project are far above pairing/result alerts for local game events.
- The switch cost is low. `expo-notifications` is push-service agnostic and has `getDevicePushTokenAsync` for native APNs tokens. Store the token with a `kind` field (`expo` | `apns`) so a later move to direct APNs is additive.

Revisit direct APNs only if Expo's lack of an SLA (below) becomes a problem or you need Apple-only features Expo does not expose.

## Comparison

| | Expo push service | Direct APNs |
|---|---|---|
| Token | `ExpoPushToken` via `getExpoPushTokenAsync({projectId})` | Native token via `getDevicePushTokenAsync` |
| Endpoint | `POST https://exp.host/--/api/v2/push/send` | `POST /3/device/{token}` on `api.push.apple.com` (prod) / `api.sandbox.push.apple.com` (dev), HTTP/2 |
| Auth | None by default; optional "enhanced push security" bearer token | ES256 JWT from `.p8` key, Key ID, Team ID |
| Env handling | Hidden | You choose host per token (dev builds = sandbox) |
| Batching | Up to 100 messages/request | One request per device |
| Receipts | Tickets then receipts (below) | Immediate HTTP status per request |
| SLA | None stated | Apple's |

Sources: Expo send API [1]; Expo custom FCM/APNs page [2]; Apple APNs request docs [6].

## Details

### Token registration and rotation
- Call `Notifications.getExpoPushTokenAsync({ projectId })`, with `projectId` from `Constants.expoConfig.extra.eas.projectId` or `Constants.easConfig.projectId` [3]. Add the `expo-notifications` config plugin [3].
- The Expo token stays the same across app upgrades and, on iOS, across uninstall/reinstall. It changes if the bundle id or experience id changes, and Expo says it never expires [4].
- "In rare situations" the token can change while the app runs. `addPushTokenListener` fires so you can re-register [5]. `getExpoPushTokenAsync` calls Expo's servers and can reject on network failure, so wrap it in try/catch with retry [5].
- Suggested backend design (my inference, not from the docs): a `users/<id>/devices/<token>` subcollection or array with `token`, `platform`, `last_seen`, and an `enabled` flag. The app upserts on every launch and on the token listener, and deletes on logout. Remove a token when Expo reports `DeviceNotRegistered`.

### Permission prompt timing
- `requestPermissionsAsync` shows the system prompt. iOS options include `allowProvisional` (quiet delivery without a prompt) and `provideAppNotificationSettings` [5]. Check `ios.status`, not the root `status` [5].
- Apple's general guidance (not verified against Apple's page, which did not render for the fetcher; confirm at [7]): ask in context after the user has seen value, since the prompt shows once and a denial needs a trip to Settings.
- Recommendation: do not prompt at first launch. Ask when the user registers for an event or joins as a player ("Get pairings and results alerts?"), after an in-app explainer. This matches the per-user, per-channel notification settings in the map: the in-app toggle is the source of truth and the OS permission is the gate. Optionally use provisional authorization for low-priority announcements.

### Categories
- Expo exposes `setNotificationCategoryAsync(identifier, actions, options)` for action buttons. Avoid `:` and `-` in identifiers [5].
- The Expo send API doc fetched here did not list per-message category fields; confirm the `categoryId` message field in the send docs [1] before use.
- v1 need: probably none. Tapping a notification should deep link to the event or match (put `eventId` and `matchId` in `data`). Consider a "Report result" action later.

### Receipts and error handling
- The send response is a `data` array in message order. Each ticket is `ok` (with receipt `id`) or `error`. `ok` means Expo received it, not the device [1].
- Fetch receipts about 15 minutes later via `POST .../push/getReceipts` (max 1000 ids); receipts are cleared after 24 hours [1]. On App Engine this fits a Cloud Tasks delayed task or a cron-triggered endpoint. Don't sleep in a request.
- `DeviceNotRegistered` (ticket or receipt): delete the token. `MessageTooBig`: payload over 4096 bytes. `MessageRateExceeded`: back off. `InvalidCredentials`: fix the push key. Request errors include `TOO_MANY_REQUESTS` (over 600/s), `PUSH_TOO_MANY_NOTIFICATIONS` (over 100) [1].
- Retry 429 and 5xx with exponential backoff. Never retry 400 [1].
- Delivery is at-least-once, so duplicates are possible and misses are rare; final delivery depends on Apple [1][4]. Make handlers idempotent.

### EAS credentials
- iOS push needs a paid Apple Developer account. During `eas build`, say yes to push and let EAS generate an APNs key; otherwise use `eas credentials` [3].
- Expo stores the key and uses it for the Expo push service. If it is revoked, delivery fails; regenerate via `eas credentials` [4].
- "No valid aps-environment entitlement" means no push key for the project [4]. Direct APNs would need the `aps-environment` entitlement too [2].
- Expo Go (SDK 53 and later) does not support push; use a development build [2][4]. The iOS Simulator works for testing on Xcode 14+ / iOS 16+ [3].
- Per the map, nothing is submitted to TestFlight without an explicit ask. Production vs. sandbox token routing is Expo's problem, not ours, on this path.

### Operational limits
- 600 notifications/s per project, 100 per send request, 1000 receipt ids per request, 4096-byte payload, ttl default 4 weeks [1][4].
- Expo states no SLA [1].
- Optional enhanced push security: enable it and send `Authorization: Bearer <token>`; store the token in Secret Manager like the other secrets (`gcp_secrets.get_secret`) [1].
- Flask integration fits the existing shape: a `push_notify.py` beside `discord_notify.py`, called from the same pairing/result code paths, honouring the per-user push preference. A batch of 100 is one HTTP call; defer receipt checks to a Cloud Task.

## Caveats on sources
- Apple developer pages [6][7] render client-side and the fetch tool returned only titles, so Apple-specific details (JWT 20-60 min reuse, 410 `Unregistered`, 4 KB payload, headers) are from general knowledge and are NOT verified here. They matter only if direct APNs is later adopted; verify then.
- Expo pages were read through a summarizing fetch tool; figures in [1] and [4] agree with each other (600/s, 4 KB).

## Sources
1. https://docs.expo.dev/push-notifications/sending-notifications/
2. https://docs.expo.dev/push-notifications/sending-notifications-custom/
3. https://docs.expo.dev/push-notifications/push-notifications-setup/
4. https://docs.expo.dev/push-notifications/faq/
5. https://docs.expo.dev/versions/latest/sdk/notifications/
6. https://developer.apple.com/documentation/usernotifications/sending-notification-requests-to-apns
7. https://developer.apple.com/documentation/usernotifications/asking-permission-to-use-notifications
