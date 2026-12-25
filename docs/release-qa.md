# Release QA plan: App Review Guidelines

The plan for checking an iOS build against Apple's App Review Guidelines before submitting it.
Decided in #26. The rows come from the guidelines digest written for #14 (items 1–58), plus item 59 and step 0.
Digest: `research/app-review-digest.md` on branch `research/app-review-digest`.

## How to use it

- Each submission gets one **Release QA vX.Y.Z** issue, created from the `release-qa` issue template.
  Tick the rows there and put evidence in comments: test names, screenshot links, and App Store Connect screenshots.
- **First submission:** run every row.
  **Later submissions:** run the ★ rows, plus every row tagged with an area the update changes
  (`ugc`, `auth`, `privacy`, `push`, `meta`, `ip`).
- **OTA updates (`eas update`):** no QA run. An OTA update must not add a feature the listing doesn't describe (row 49).
- When Apple rejects a build, add a row for the lesson (see Rejections).

### Verifier tiers

Each row uses the cheapest tier that actually proves it.

| Tier | What | Who |
|---|---|---|
| T0 | Automated: pytest (backend), Jest (`mobile/`), CI green | Claude |
| T1 | Simulator, `preview` build against **staging**, demo data seeded with `seed_demo.py --project=cardboard-party-staging` | Claude |
| T2 | Physical iPhone, `production` build from TestFlight against **prod** | Owner |
| T3 | App Store Connect, by hand | Owner |
| T4 | Reading documents: privacy policy, Terms, `/legal`, `docs/app-review-notes.md`, `docs/app-privacy.md` | Claude drafts, owner signs off |

Push, Sign in with Apple and the demo sign-in against prod can only be tested at T2.
Expo push tokens and a real Apple ID both need a real device.

A row passes only if its pass criterion is met **and** the evidence is in the run issue.
"Looks fine" doesn't count as evidence.

## Pre-submission checklist

Do the steps in order. Each one blocks the next.

0. ★ **Live guidelines.** Open https://developer.apple.com/app-store/review/guidelines/ and record its "last updated" date in the run issue.
   If it changed since the last run, re-read the changed sections against the rows below.
1. **Privacy consistency**, when `mobile/package.json` dependencies changed or for a first submission: rows 35 and 59.
2. ★ **CI green** (T0).
3. ★ **Simulator pass (T1).** Build `preview`, seed demo data on staging, then run the T1 rows and the demo walkthrough from `docs/app-review-notes.md`.
4. ★ **Device pass (T2).** Build `production`, send it to the internal TestFlight group, then run the T2 rows against prod.
5. **First submission only:** the external "Organizers" TestFlight group runs one real event (#29).
6. ★ **Re-seed prod demo data** right before submitting:
   `seed_demo.py --project=cardboard-party`. Then sign in with the demo account once on the device to confirm it works.
7. ★ **App Store Connect pass (T3).**
   - `eas metadata:push`
   - screenshots
   - age rating
   - privacy label
   - export compliance
   - App Review contact
   - demo credentials
   - Notes for Review pasted from `docs/app-review-notes.md`
8. **Submit.** Version release: **Manually release this version**. No phased release on v1; consider it for later updates.

## Rows

★ = in the gate subset, run on every submission. Tag = area that triggers a re-run on an update.

### A. User-generated content (G 1.2, 1.5): tag `ugc`

| # | Check | Tier | Pass | Owner |
|---|---|---|---|---|
| 1 | Word-list filter on display names and on event name and description. Avatars are covered by report-and-hide instead. | T0, T1 | A save containing a listed word is rejected with a message, both in the app and through the API. A test covers both fields. | #23 (reopened) |
| 2 | Report from the ⋯ menu on a player row, player profile, event and public deck | T1 | Reporting Demo Troublemaker creates a `reports` doc. A non-demo report emails the support address (T0 test). | #23 |
| 3 ★ | Block from the ⋯ menu; Unblock list in Settings | T1 | The blocked player shows as "Blocked user" with no avatar. Pairings and standings are unchanged. Unblock restores the player. | #23 |
| 4 | Contact information inside the app and on the Support URL | T1, T4 | The Legal/About screen shows `support@cardboardparty.gg`. The Support URL (`/legal`) is live and shows the same address. | #20, #27 |
| 5 | Admin can hide content and suspend an account | T1 (web admin on staging) | Hiding a report target removes it from the app on refresh. A suspended user sees the contact message. | #23 |
| 6 | Creator-content rules (1.2.1(a)) | n/a | Not applicable: organizers aren't marketed as creators. Row 49 enforces that. | |
| 7 | Imported content (decklists, Discord handles) can be reported like any other content | T1 | A public deck has Report in its ⋯ menu. | #23 |

### B. Completeness and reviewer access (G 2.1, 2.3): tag `meta`, `auth`

| # | Check | Tier | Pass | Owner |
|---|---|---|---|---|
| 8 ★ | No placeholders, no dead links, no dead controls | T2 | Every screen in #20 is reached with no "coming soon". Privacy, support and marketing URLs return 200. Moxfield import is absent. | #20 |
| 9 ★ | The build points at prod | T2 | The `production` profile's `EXPO_PUBLIC_API_URL` is the prod API. Events seen on the device match prod. | #29 |
| 10 ★ | Demo sign-in works | T2 | After the re-seed, **Demo sign-in** with `demo-reviewer` lands on the Terms gate, then on My Events. | #25 |
| 11 ★ | Both roles can be exercised with seeded data | T2 | Player: report the open match in *Demo League*. Organizer: pair the next round in *Demo Night* and edit a result. | #25 |
| 12 | No one-time codes needed for review | T2 | Demo sign-in asks for no code. | #25 |
| 13 ★ | Notes for Review are complete | T4 | `docs/app-review-notes.md` covers: concept, free, audience, devices and OS tested, external services, no regional differences, and specific changes for an update. The text pasted into App Store Connect matches the file. | #25 |
| 14 | The Discord dependency is explained | T4 | The notes say no feature needs a Discord account. | #25 |
| 15 ★ | Rights documentation | T4 | The notes link Scryfall's API terms and WotC's Fan Content Policy. Claude takes a fresh, dated screenshot of Scryfall's terms this run and attaches it to the run issue. | #27 |
| 16 | Recording: screen recording for App Review (required) | T2, T3 | The owner records the script in `docs/app-review-notes.md` → Recording, on a physical iPhone on the latest public iOS with this run's TestFlight build, and attaches it under App Review Information. The run issue has a copy and the iOS version. Re-run only when a walkthrough screen changed or a new major iOS shipped. Needs row 25 to pass first. | #27, owner |
| 17 ★ | App Review contact fields | T3 | Name, phone and support email are filled in. Demo username and password are entered and match the `DEMO_ACCOUNT_PASSWORD` secret. | owner |

### C. Minimum functionality (G 4.1, 4.2)

| # | Check | Tier | Pass | Owner |
|---|---|---|---|---|
| 18 | Native, not a website wrapper | T1 | The only web view is the print page. Pairing, results and registration are native screens. | #20 |
| 19 | Not a marketing app | T4 | No marketing screens in the app. | #20 |
| 20 | Standalone | T2 | A fresh install works with no other download or desktop step. | |
| 21 | Original UI, no Apple emoji or imagery | T1 | Visual check against #19's design. | #19 |

### D. Login and accounts (G 4.8, 5.1.1(v)): tag `auth`

| # | Check | Tier | Pass | Owner |
|---|---|---|---|---|
| 22 ★ | Sign in with Apple is offered wherever Google and Discord are | T2 | Every sign-in sheet shows Apple, following the button HIG. Signing in with a real Apple ID creates an `apple:<sub>` account. | #17 |
| 23 | Apple private-relay email works | T2 | Signing in with "Hide My Email" succeeds. A confirmation email to the relay address arrives, so the `mail.` sending domain is registered with Apple. | #11, #17 |
| 24 ★ | In-app account deletion | T1 (staging account), T2 (demo account on prod, then re-seed) | Profile → Delete account → type DELETE → signed out. The anonymised entries show "Deleted player". Blockers (owning an unfinished event, last admin) are explained. Pending reports survive (T0). | #22, #30 |
| 25 ★ | Apple token revoked on deletion | T0, T2 | A test asserts the revoke call happens before any delete, and that nothing is deleted if the revoke fails. On the device, the app disappears from Settings → Apple ID → Sign in with Apple after deletion. | #22 |
| 26 | Browsing works without signing in | T1 | Signed out, the Events list, event detail, pairings and standings all load. The sign-in sheet appears only on Register, Report, My Events and Profile. | #20 |
| 27 | Social credentials | T4 | Google and Discord tokens are used once and not stored (`routes/auth.py`). Only `apple_refresh_token` is stored, for revocation. The notes say so. Linked accounts can be unlinked in the app. | #17 |
| 28 | No unnecessary personal information | T1 | Every contact or profile field other than name is optional. | #20 |

### E. Privacy (G 5.1.1, 5.1.2): tag `privacy`

| # | Check | Tier | Pass | Owner |
|---|---|---|---|---|
| 29 ★ | Privacy policy URL in App Store Connect and in the app | T3, T1, T4 | Both point at `/privacy`. The policy lists Google, Discord, Apple, Resend, Scryfall, GCP, Sentry and Expo push, plus deletion and the "Deleted player" retention text (#22). | #22, #28 |
| 30 | Purpose strings and photo picker | T1 | Avatar upload uses the system photo picker, so no photo-library permission is asked. The push prompt appears at event registration, not on first launch. | #18 |
| 31 ★ | Refused permissions don't block anything | T1 | With push denied, registration still works and Notification prefs shows "Turn on in iOS Settings". | #18 |
| 32 | No location or contacts access | T0 | The built `Info.plist` has no `NSLocation*` or `NSContacts*` key. | #29 |
| 33 | Third-party AI | n/a | None used. Revisit if an AI SDK is ever added. | |
| 34 ★ | No ATT prompt | T0, T4 | There is no `NSUserTrackingUsageDescription`. No SDK in `mobile/package.json` combines data across apps for ads (see `docs/app-privacy.md` SDK table). | #29 |
| 35 | App Privacy label matches reality | T3, T4 | The four sources agree line for line: App Store Connect label, `docs/app-privacy.md`, `/privacy`, and the SDK list. | #27 |
| 36 | Privacy choices URL | T3 | Optional. Leave empty, or point it at notification settings help. | #27 |
| 37 | No repurposing of data | T4 | Registration emails are used only for confirmations and opted-in announcements. | #18 |
| 59 | Privacy manifests | T0 | The built `.ipa` contains `PrivacyInfo.xcprivacy` for the app and for each SDK that needs one, including Sentry. The EAS build log shows no privacy-manifest warnings. The required-reason APIs it declares are listed in `docs/app-privacy.md`. | #29 |

### F. Notifications and email (G 4.5.3, 4.5.4): tag `push`

| # | Check | Tier | Pass | Owner |
|---|---|---|---|---|
| 38 | Push isn't needed for core use | T1 | With push off, pairings and results are still visible in the app. | #18 |
| 39 | No sensitive data in push | T0 | A test asserts that push payloads hold only the event name, round, table and opponent display name. No email address, no decklist. | #18 |
| 40 ★ | Announcements are opt-in, with an in-app opt-out | T0, T2 | Announcements are off by default. The toggle is in Notification prefs. On the device, an announcement push arrives only after opting in. | #18 |
| 41 | Announcements are rate-limited | T0 | A test proves the announce endpoint enforces its limit per event. | #18 |
| 42 | Email consent | T0, T4 | Announcement emails carry `List-Unsubscribe`, and `/unsubscribe/<token>` turns the preference off. Confirmations are transactional. | #18 |

### G. Age rating and metadata (G 2.3): tag `meta`

| # | Check | Tier | Pass | Owner |
|---|---|---|---|---|
| 43 | Age-rating answers | T3 | UGC: **Yes**. Messaging/chat: **No** (one-way announcements, no replies). Unrestricted web access: **No** (the print page opens `cardboardparty.gg` only, other links go to Safari). No gambling or contests. Expected result: **4+**. Each reason is recorded in the run issue. Never change an answer to get a lower rating; if the result isn't 4+, stop and decide. | #27 |
| 44 | A rating is set | T3 | The rating is shown in App Store Connect and isn't below any minimum age in the Terms. | #27 |
| 45 | Metadata suits 4+ | T3 | No "For Kids" wording. Icon and screenshots are suitable for 4+. | #27 |
| 46 ★ | Name and keywords | T0 | A grep of `store.config.json` name, subtitle and keywords finds no "Magic", "MTG", "Wizards", "Scryfall", "Discord" or other app names. Name ≤ 30 characters. | #24, #27 |
| 47 | Screenshots come from the app in use | T2, T3 | Taken from **this** production build on the demo account. Any screen that changed in this build is re-shot, and the run issue lists the re-shot screenshots. | #27 |
| 48 | Category | T3 | Matches #27's choice. | #27 |
| 49 ★ | The description is accurate | T4 | Every feature the description names maps to a #20 screen present in the build. No web-only feature is claimed (decklist review, Discord setup, global admin). It ends with the verbatim Fan Content disclaimer and Scryfall credit. | #27 |

### H. Intellectual property (G 5.2): tag `ip`

| # | Check | Tier | Pass | Owner |
|---|---|---|---|---|
| 50 | No publisher logos, symbols or card art | T1, T3 | None in the icon, screenshots or UI. Card data is text only. | #24 |
| 51 | Third-party terms | T4 | Discord and Google button branding follow their guidelines. Scryfall terms are cited (row 15). Moxfield import is hidden (row 8). | #24 |
| 52 | No implied Apple endorsement | T3 | Nothing in the listing implies Apple endorses the app. | #27 |

### I–K. Payments, export, conduct

| # | Check | Tier | Pass | Owner |
|---|---|---|---|---|
| 53 | Free, no IAP | n/a, T1 | No purchase, tip, donation or entry-fee collection anywhere. Organizer fee fields are informational only. | |
| 54 ★ | Export compliance | T0, T3 | `app.json` sets `ios.infoPlist.ITSAppUsesNonExemptEncryption: false`. App Store Connect asks no encryption questions on upload. | #29 |
| 55 | Territories | T3 | All territories enabled, including France (standard HTTPS only). | #27 |
| 56 | Developer identity | T3 | The individual account's details and the support address are current. | owner |
| 57 | Reviews | T0 | The only review prompt comes from `expo-store-review` (or there is none). | #29 |
| 58 ★ | Quality | T2 | No crash during the full T2 pass. Sentry shows no new crash for the build. | #29 |

## Rejections

Apple allows one rejection's worth of buffer (map #10). A second rejection means stop and re-plan, not resubmit again.

1. **Same day:** read the Resolution Center message. Paste it into the run issue and add the `app-review` label.
2. **Classify it:**
   - **Misunderstanding:** reply in the Resolution Center with clearer steps, and update `docs/app-review-notes.md`. No new build.
   - **Metadata only:** fix it in App Store Connect or `store.config.json`, then resubmit without a build.
   - **Real defect:** fix it, make a new `production` build, re-run the rows for that guideline plus the ★ rows, re-seed the demo data, then resubmit.
3. **Appeal** to the App Review Board only after one reply round, and only when the rejection misreads a guideline.
4. **Learn:** add a row here, or sharpen an existing row's pass criterion, so the same rejection can't happen twice.
