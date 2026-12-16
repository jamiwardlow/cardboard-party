# App Review Guidelines digest for Cardboard Party (issue #14, map #10)

Fetched 2026-12-11 from Apple primary sources. Seeds the QA plan. Each item: what to verify, then the source.

Sources (all developer.apple.com):
- G = /app-store/review/guidelines/ (section numbers below)
- AR = /help/app-store-connect/reference/app-information/age-ratings-values-and-definitions
- SAR = /help/app-store-connect/manage-app-information/set-an-app-age-rating
- PL = /help/app-store-connect/manage-app-information/manage-app-privacy
- PD = /app-store/app-privacy-details/
- CR = /help/app-review/before-submitting-for-review/complete-review
- EC = /help/app-store-connect/manage-app-information/overview-of-export-compliance

Context: free, iPhone-only, no IAP; Google + Discord + Apple login; UGC (names, avatars, decklists); push + Resend email; players and organizers.

## A. User-generated content (G 1.2, 1.5)
1. **Filter before posting (G 1.2).** Objectionable-content filter on every UGC field other users can see: display name, event name/description, avatar upload, decklist/deck names. Decide what ours is (word list at minimum, plus an avatar review path).
2. **In-app report mechanism (G 1.2).** Report action on user-visible UGC (profiles/avatars, event names/descriptions) with a timely-response process behind it (who reads reports, SLA).
3. **Block abusive users (G 1.2).** Block control in the app. Decide what block means (hide from my views, prevent registering to my events, stop Discord DMs).
4. **Published contact info (G 1.2, 1.5).** Easy contact in the app (settings/about) and in the Support URL (the `cardboardparty.gg` address).
5. **Remove violating content on notice (G 1.2).** Organizer/admin tool to remove a name, avatar or event; we are responsible if we fail to act after notice.
6. **Creator-content rules (G 1.2.1(a)) likely N/A.** Applies to moderated creator communities. Do not market organizers as creators.
7. **Imported content.** Decklists imported from Scryfall/Moxfield and Discord handles shown in-app are third-party-sourced; give them the same report path (our inference from G 1.2).

## B. Completeness and reviewer access (G 2.1, 2.3, CR)
8. **Final build, no placeholders, no dead URLs (G 2.1(a)).** Privacy, support and marketing URLs live; no "coming soon" screens; flag-hidden features (Moxfield import) must not show dead controls.
9. **Backend live during review (G 2.1(a)).** Production API must be up with data. Never submit a staging-pointed build (EAS `production` profile = prod API).
10. **Demo credentials that work at submission (G 2.1(a), CR).** Reviewer cannot rely on Google/Discord/Apple OAuth, so we need a working path: a pre-created reviewer account reachable without third-party OAuth, or a built-in demo mode. G 2.1(a) says a demo mode in place of an account needs Apple's prior approval; CR positions demo mode for sensitive/regulated apps, so expect to justify it. Highest-risk open decision.
11. **Separate credentials per role (CR).** Player and organizer accounts in Notes for Review; the organizer account needs a seeded event so pairing, results and waitlist can be exercised.
12. **Sign-in codes supplied in advance (CR).** If any login sends a one-time code, put it in Notes; otherwise Apple may call, typically 3-5 business days (CR).
13. **Notes for Review content (G 2.3.1, CR).** Concept and business model (free), audience, devices/OS tested, external services providing core function (Google, Discord, Apple sign-in, Resend, Scryfall, GCP), regional differences (none). Describe changes specifically on each update (G 2.3.1).
14. **Explain the Discord dependency (CR).** Bot is a complement; state that no feature requires a Discord account.
15. **Rights documentation (CR, G 5.2.1).** CR lists trademark/rights documentation for apps using third-party IP; see item 50.
16. **Screen recording.** CR requires video only for hardware-dependent apps; the map's recording is an optional aid, not a requirement.
17. **App Review contact fields.** Fill contact name/phone/email in App Store Connect. The pages fetched did not list the fields; confirm in the UI.

## C. Minimum functionality and originality (G 4.1, 4.2)
18. **More than a website wrapper (G 4.2).** Native navigation, push, native pairing and result entry; avoid a WebView of the site. The organizer loop must really work in-app.
19. **Not a marketing or link-collection app (G 4.2.2).** Marketing belongs on the website.
20. **Standalone (G 4.2.3).** No required extra download or desktop step.
21. **Original, no impersonation (G 4.1, 5.2.5).** No mimicry of Apple UI; do not embed Apple emoji.

## D. Login services and accounts (G 4.8, 5.1.1(v))
22. **Sign in with Apple required (G 4.8).** Google/Discord are third-party logins, so we must offer an equivalent that collects only name+email, allows hiding email, and does no ad tracking without consent. Offer it everywhere Google/Discord are offered. Exempt only if we used our own account system alone (we do not).
23. **Private relay addresses.** Backend must accept Apple relay emails, and Resend's sending domain must be registered with Apple for relay delivery. Not in the guidelines text; verify in Sign in with Apple docs.
24. **Account deletion in-app (G 5.1.1(v)).** "If your app supports account creation, you must offer account deletion within the app." Define what is deleted vs retained (event history, player entries in others' events, ghost-player links) and state it in the privacy policy (G 5.1.1(i)).
25. **Revoke Sign in with Apple tokens on deletion.** Apple requires this per its developer news (2022); not on the guidelines page. Verify in the Sign in with Apple REST API docs.
26. **Try without login unless accounts are core (G 5.1.1(v)).** Registration and reporting are account-bound; consider public read-only event/standings browsing to be safe.
27. **Social credentials (G 5.1.1(v)).** Provide in-app way to revoke social credentials/disconnect data sharing; do not store social tokens off-device. Our Discord link stores IDs server-side; confirm exactly what is stored (tokens vs IDs) and note it in review notes.
28. **No unnecessary personal info (G 5.1.1(v), (x)).** Contact fields optional.

## E. Privacy (G 5.1.1, 5.1.2, PL, PD)
29. **Privacy policy URL in App Store Connect and in the app (G 5.1.1(i), PL).** State data collected, uses, third parties (Google, Discord, Apple, Resend, Scryfall, GCP), retention/deletion, how to revoke consent. URL required for iOS (PL).
30. **Consent and purpose strings (G 5.1.1(ii), (iii)).** Push prompt and any photo access need clear purpose strings; prefer the out-of-process photo picker for avatar upload.
31. **Respect refusals (G 5.1.1(iv), 5.1.2(i)).** Denied push/photos must not block core function; do not require enabling push to access features.
32. **Data minimization (G 5.1.1(iii)).** No Contacts or Location unless needed (Maps "near me" is web-only today).
33. **Third-party AI (G 5.1.2(i)).** Disclose and get explicit permission if any third-party AI processes personal data (none planned).
34. **ATT (G 5.1.2(i), PD).** Tracking = linking app data with third-party data for ads/measurement, or sharing with data brokers (PD). With no such SDK, no ATT prompt and no `NSUserTrackingUsageDescription`. Audit every SDK (Observe/Sentry, analytics): PD says an SDK that combines data across apps for ads counts as tracking even if we do not use it that way.
35. **App Privacy label (PL, PD).** Editable by Account Holder/Admin/App Manager; must include third-party SDK collection. Expected declarations (confirm at build): Contact Info (name, email), User Content (Other User Content; Photos if avatar upload; Gameplay Content for results/decklists), Identifiers (User ID; push token not addressed on PD, treat as an identifier and verify), Usage Data (if analytics), Diagnostics (if crash/perf SDK). Linked to user, not used for tracking. Optional-disclosure exemption (PD) unlikely applies since collection is core. Keep current on every practice change.
36. **Privacy choices URL (PL).** Optional; could point at notification settings.
37. **No repurposing (G 5.1.2(ii)).** Registration names/emails not used for marketing without consent.

## F. Notifications and email (G 4.5.3, 4.5.4, 5.1.1(ii))
38. **Push not required for core function (G 4.5.4).** Pairings/results also visible in-app and via Discord.
39. **No sensitive info in push (G 4.5.4).** No decklist contents or emails in payloads.
40. **Promotional push needs explicit opt-in and in-app opt-out (G 4.5.4).** Event announcements count as promotional-style: off by default, toggle in notification settings. Transactional pairing/result alerts are not promotional.
41. **No spam via Apple services (G 4.5.3).** Rate-limit organizer announcements.
42. **Email consent.** No explicit email rule in the guidelines text fetched; covered by G 5.1.1(ii) and the privacy policy. Announcements opt-in matches the map. CAN-SPAM/GDPR are outside this research.

## G. Age rating and metadata (G 2.3.x, AR, SAR)
43. **Answer the questionnaire honestly (G 2.3.6, SAR).** App Information > Set Up Age Ratings. Likely: UGC yes; messaging/chat no (verify whether announcements count); parental controls and age assurance no; unrestricted web access no (AR: 16+; open external links in Safari rather than an in-app browser); no gambling/contests; avoid social-media positioning (AR: 13+). Per AR, UGC alone is allowed at 4+, so 4+ is the expected result; confirm in the questionnaire (full question list not returned by fetch).
44. **Rating required (SAR).** Unrated cannot be published. If our terms set a minimum age above the computed rating, override upward (SAR).
45. **Metadata suits a 4+ audience (G 2.3.8).** Icon, screenshots, previews; no "For Kids" wording.
46. **Name and keywords (G 2.3.7).** Name max 30 characters; no trademarks or other app names in name/subtitle/keywords (card-game brand names especially; see G 5.2.1).
47. **Screenshots show the app in use (G 2.3.3); previews are real captures (G 2.3.4).**
48. **Category (G 2.3.5).** Pick the most appropriate; Apple may reassign.
49. **Accurate description (G 2.3.1).** Do not advertise web-only/admin features the app lacks.

## H. Intellectual property (G 5.2)
50. **Trademarks and art (G 5.2.1).** Card-game names, set/mana symbols and card art belong to publishers; no logos or card art in icon/screenshots/UI without permission. Text references to format names need case-by-case review.
51. **Third-party service terms (G 5.2.2).** Discord API/branding, Google Sign-In branding, Sign in with Apple button HIG, Scryfall and Moxfield terms. Apple can ask for proof of authorization. Keep Moxfield import hidden unless terms permit.
52. **No implied Apple endorsement (G 5.2.4).**

## I. Payments (G 3.1.1)
53. **Free, no IAP.** Do not add any paid tier, tipping, donations or in-app entry-fee collection. Keep organizer cost/prize fields informational. (Apple's digital-unlock rule is G 3.1.1; applying it to entry fees is our inference.)

## J. Export compliance (EC)
54. **Encryption answer.** The app uses standard HTTPS. Determine exemption in App Store Connect guided questions; if no documentation is required, set `ITSAppUsesNonExemptEncryption` to `false` in `app.json` (`ios.infoPlist`) so questions are not repeated each submission. EC does not name the key, only links Xcode docs; verify there. We are liable for an inaccurate answer (EC).
55. **France.** EC notes encryption import controls; confirm standard-HTTPS-only apps need no extra step before enabling France.

## K. Conduct and quality (G 5.6)
56. **Accurate developer identity (G 5.6.2).** Individual account details and support address true and current.
57. **Reviews (G 5.6.1).** Use only the system review prompt API.
58. **Quality (G 2.1(a), 5.6.4).** Crash-free on-device TestFlight run before submission; complaints and refund requests count against the account.

## Gaps and caveats
- Guideline text was read via a fetch tool that summarizes; verify exact wording on the live page before quoting in tickets. The G page was read in two chunks; 5.2 start through 5.2.5 and 5.6 were covered.
- Not returned by the fetches: App Review Information contact fields, the full age-rating question list, ATT string rules. Confirm in App Store Connect.
- Items 23, 25, 27 (token detail), 35 (push token) and 53 rest on Apple material outside the fetched pages or on inference; flagged inline.
