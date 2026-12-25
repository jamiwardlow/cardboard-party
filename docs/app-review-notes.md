# App Review notes (iOS)

What we tell App Review, decided in #27. Three parts:

1. **Notes for Review**: the text pasted into App Store Connect → App Review Information → Notes.
   Release QA row 13 checks the pasted text matches this file. Keep it under Apple's 4,000-character limit.
2. **Recording**: the script for the required screen recording (QA row 16).
3. **Demo walkthrough**: what QA step 3 (simulator, staging) and rows 10–11 (device, prod) run.

The listing text itself is `mobile/store.config.json`, pushed with `eas metadata:push`.
The demo account and its events come from `seed_demo.py` (#25). The demo password is the
`DEMO_ACCOUNT_PASSWORD` secret and is typed into App Store Connect by hand (row 17), never written here.

## 1. Notes for Review

Fill in the two `[…]` fields per submission, then paste everything between the rules.

---

Cardboard Party runs Swiss-system tournaments and leagues for trading card game nights. Players see their pairing, table and round clock, report results and follow standings. Organizers create events, pair rounds and fix results. Audience: players and organizers at local game stores and clubs, all ages.

The app is free. There are no in-app purchases, subscriptions, ads or tracking. Entry-fee fields an organizer may fill in are informational only; no money is collected anywhere. The app works the same in every territory.

SIGN-IN
Tap "Demo sign-in" on the sign-in sheet and use the demo credentials in the fields above. No one-time code is needed. The demo account is both a player and an organizer:
- Demo League: you have an open match. Open it and report a result.
- Demo Night: you are the organizer. Use the "Pair next round" button, then tap any match to edit its result.
- Demo Upcoming: tap Register.
- Demo Troublemaker (a player in Demo League): use the ⋯ menu to Report or Block. Blocked users are listed under Profile → Settings, where you can unblock them.
Account deletion: Profile → Settings → Delete account.
Events, pairings and standings can be browsed without signing in.

ACCOUNTS AND THIRD-PARTY SERVICES
Sign in with Apple, Google or Discord. Google and Discord tokens are used once at sign-in and not stored. Only the Apple refresh token is stored, so it can be revoked when the account is deleted.
No feature needs a Discord account. Discord is optional: results reported in the app can also be posted to an organizer's Discord channel, and organizers connect their Discord server on our website, not in the app.
Other services: Google Cloud (hosting), Sentry (crash reports, no personal data), Expo push notifications, Resend (email), Scryfall (card-name lookup for decklist checks, on our server).

CONTENT RIGHTS (Guideline 5.2.2)
Card names are shown as plain text; the app contains no card images, logos or set symbols. Card data comes from Scryfall's free public API, used under its terms: https://scryfall.com/docs/api. The app mentions Magic: The Gathering as unofficial Fan Content under Wizards of the Coast's Fan Content Policy, which permits free fan projects: https://company.wizards.com/en/legal/fancontentpolicy. The required disclaimer is in the app (Profile → Legal), on https://cardboardparty.gg/legal and at the end of the App Store description.

USER-GENERATED CONTENT
Display names and event names and descriptions are filtered against a word list. Any player, profile, event or public decklist can be reported from its ⋯ menu, and any player blocked. Reports reach us at support@cardboardparty.gg and are reviewed within 24 hours; we can hide content and suspend accounts.

A screen recording of account creation, sign-in, deletion, reporting and blocking is attached.

Tested on: [iPhone model], iOS [version].
Changes in this version: [First release. / list of changes]

---

## 2. Recording

Apple asks for a recording on a physical device running the latest OS, starting at app launch and showing the
typical flow, account registration, login and deletion, and UGC reporting and blocking.

- The owner records it on their iPhone, on the latest public iOS, running the TestFlight `production` build against prod.
- **Before each take:** check that Cardboard Party isn't listed under iOS Settings → Apple Account → Sign in with Apple,
  so step 2 creates a genuinely new account. Re-seed the demo data (`seed_demo.py --project=cardboard-party`).
- One take, no cuts, no voiceover:
  1. Cold launch from the home screen.
  2. Sign in with Apple creates a **new** account.
  3. Terms gate.
  4. The new account's empty My Events.
  5. Delete that account (Profile → Settings → Delete account).
  6. Demo sign-in.
  7. *Demo League*: report the open match.
  8. Report "Demo Troublemaker", then Block, then Unblock in Settings.
  9. *Demo Night*: pair the next round and edit a result.
  10. *Demo Upcoming*: Register.
- Upload it as an App Review Information attachment. Put a copy and the iOS version in the Release QA issue, not the repo.
- Re-record only when a screen in the walkthrough changed, or a new major iOS version shipped.
- Steps 2 and 5 depend on Apple token revocation on deletion (row 25). Don't record until that passes.

## 3. Demo walkthrough

Run after seeding (`seed_demo.py --project=cardboard-party-staging` for T1, `--project=cardboard-party` for T2).
It is the recording minus steps 1–5:

1. Demo sign-in lands on the Terms gate, then My Events (row 10).
2. *Demo League*: report the open match (row 11).
3. Report and block "Demo Troublemaker"; unblock in Settings (rows 2, 3).
4. *Demo Night*: pair the next round, edit a result (row 11).
5. *Demo Upcoming*: Register.

Re-seed prod afterwards (QA step 6): the walkthrough changes the demo events.

## Rights evidence

Each QA run, Claude takes a fresh, dated screenshot of https://scryfall.com/docs/api and attaches it to the run issue (row 15).
