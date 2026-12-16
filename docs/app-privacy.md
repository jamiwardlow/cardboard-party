# App Privacy declarations (iOS app)

The privacy label we declare in App Store Connect, written down so it can be compared with the real label.
Release QA row 35 checks that these four sources agree line for line: the App Store Connect label, this file,
`/privacy`, and the SDK list in `mobile/package.json`. Update this file in the same commit as any SDK or
data-practice change. Status: **draft**, to be confirmed when `mobile/` is built (#29).

## Data types

None of these data types is used for tracking.

| App Store category | Data type | Collected | Linked to user | Purpose | Source |
|---|---|---|---|---|---|
| Contact Info | Name | Yes | Yes | App functionality | Sign-in (Google, Discord, Apple), profile |
| Contact Info | Email address | Yes | Yes | App functionality | Sign-in; confirmation and announcement email |
| User Content | Photos | Yes | Yes | App functionality | Avatar upload |
| User Content | Gameplay content | Yes | Yes | App functionality | Results, registrations |
| User Content | Other user content | Yes | Yes | App functionality | Event names and descriptions, reports, bio |
| Identifiers | User ID | Yes | Yes | App functionality | Account ID, Discord ID, Apple user ID |
| Identifiers | Device ID | Yes (push token, treated as an identifier) | Yes | App functionality | `users/<id>/devices` (#18) |
| Diagnostics | Crash data | Yes | No | App functionality | Sentry, `sendDefaultPii: false`, no user context (#21) |
| Usage Data | — | No | — | — | No analytics (#21) |
| Location | — | No | — | — | "Near me" is web-only |

## SDKs

| Package | Collects | Tracking? | Privacy manifest |
|---|---|---|---|
| `@sentry/react-native` | Crash data | No | Ships its own; check it is in the build |
| `expo-notifications` | Push token | No | Expo's own |
| `expo-secure-store` | Nothing sent | No | Expo's own |

Add a row for every new native dependency. Any SDK that combines data across apps for advertising counts as
**tracking** even if we don't use it that way (digest item 34). Such an SDK would need an ATT prompt, so don't add one.

## Required-reason APIs

Fill this in from the EAS build's merged `PrivacyInfo.xcprivacy` (release QA row 59).
