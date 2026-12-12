# Sign in with Apple and Resend with Apple private-relay emails

Research for issue #11 (parent map #10). Primary sources only; each claim cites its source.
Where a fact is my inference rather than a documented statement, it is marked **(inference)**.

## Short answer

- Sign in with Apple (SIWA) is a third OAuth/OIDC provider. Key on the ID token user identifier (`sub`), never on email.
- Name and email arrive **only on the first authorization**. Persist them in the first callback or lose them. Email is in the ID token on every sign-in; name is not.
- If the user picks Hide My Email, the address is `...@privaterelay.appleid.com`. Mail only reaches it if our **outbound sender domains/addresses are registered** in the Apple developer account and authenticate with **SPF and/or DKIM**.
- Web flow (Services ID, `form_post`, return URLs) and native flow (bundle ID, `ASAuthorization`) differ in `client_id`/`aud` and delivery mechanism but give the same user identifier within a team.
- Account deletion in the app is mandatory (Guideline 5.1.1(v)); for SIWA users we must also call Apple's **revoke** endpoint, which needs a stored refresh/access token.
- Guideline 4.8 means the app **must** offer SIWA (or an equivalent) because it offers Google/Discord login. This confirms the map's "settled" decision.

## 1. Private relay email and Resend

Apple facts ([Communicating using the private email relay service][relay]):
- Relay addresses end in `@privaterelay.appleid.com` (the doc also lists `@private.icloud.com` and `@icloud.com`). They are the same for a user across all apps from one developer team.
- They stay active whether or not the app is installed; the user can manage/disable them in Settings > Sign in with Apple.
- **Daily limit of 100 emails per relay address**, counting developer-to-user mail and user replies.
- To send to relay addresses you "must register your outbound emails or email domains and use Sender Policy Framework (SPF) to authenticate" them.
- Replies are routed back to the address used in the original email (the relay rewrites it). If a user stops receiving email from the app, the relay rejects future mail to that address. The address is shared team-wide, so disabling it affects all the team's apps.

Registration details ([Configuring your environment for Sign in with Apple][env]):
- Register outbound domains, subdomains or single addresses as email sources in Certificates, Identifiers & Profiles. They are tied to the Team ID.
- Limits: organizations 100 email sources, **individuals 32** (we are an individual per the map).
- All registered domains must authenticate with SPF, DKIM, or both; Apple recommends **both** where possible. Apple emails team admins when it sees undelivered mail.

Resend facts:
- Resend sends only from a domain you own and verify; subdomains are recommended (e.g. `updates.example.com`) ([Verified Domains][rs-dom]). That matches the map's plan to send from a `cardboardparty.gg` subdomain.
- Adding a domain gives DKIM and SPF DNS records; the Return-Path defaults to a `send` subdomain and can be customised only at domain creation ([Add a domain][rs-add], [Custom Return Path][rs-rp]).
- Resend keeps a team-wide suppression list (hard bounces, spam complaints) and skips sends to those addresses ([Email Suppressions][rs-sup]).
- I found **no Resend page about Apple private relay** (the guessed URL 404s). Treat Resend as a normal sender.

Implications:
1. Register the sending subdomain (e.g. `mail.cardboardparty.gg`) as an Apple email source. **(inference)** Also register the Return-Path subdomain, since SPF is evaluated against the envelope sender and Resend's SPF record lives there. Apple does not say which domain it checks; confirm by sending a test to a real relay address.
2. Verify the Resend domain with both SPF and DKIM (Resend provides both) and add DMARC.
3. Do the registration before shipping SIWA, otherwise relay users silently get nothing.
4. The 100/day per-address cap is irrelevant for confirmations and announcements.
5. Subscribe to Apple's server-to-server `email-enabled` / `email-disabled` events (section 4) and stop emailing users who disabled forwarding.

## 2. Name and email only on first authorization

- Web: "Apple only returns the user object the first time the user authorizes the app. Validate and persist this information... Subsequent authorization requests do not contain the user object, however, the user's email is provided in the identity token for all requests" ([Configuring your webpage][web]).
- Native: info is shared with the app the first time; on another device it is not asked again, and is re-collected "only if the user stops using Sign in with Apple and later reconnects" ([Authenticating users][auth]). Apple advises storing it immediately in case of process or network failure.
- The name is passed straight from the browser/system UI and is **not in the ID token**; sanitize it before storing ([Receiving a user's identity token][idtok]).
- The user may edit the name, and can choose a real or relay email.

Implication: the callback/token endpoint must write `name` and `email` to the `users` doc together with account creation, and tolerate a missing name later (fall back to "Player", as the Discord flow does). A failed first write cannot be recovered unless the user removes the app in Apple settings and signs in again.

`form_post` is needed on web when requesting `name`/`email` scopes ([Incorporating into other platforms][other]), so the callback must be a **POST** route. Session cookies are `SameSite=Lax`, so the state cookie may not be sent on Apple's cross-site POST. **(inference)** Test this; options are `SameSite=None` on a short-lived state cookie, or server-side state storage.

## 3. Web (Services ID) vs native flow

Web ([Configuring your environment][env], [Incorporating into other platforms][other]):
- Needs an existing App ID with SIWA enabled, a **Services ID** used as `client_id`, a private key (max 2 per primary app), and registered, verified domains and return URLs. Return URLs must be absolute (scheme, host, path). Individuals can register up to 10 website URLs per Services ID. The JS config does not accept IP addresses or localhost as host ([Configuring your webpage][web]), so staging needs a real hostname.
- We hand-roll OAuth today (no library), so the manual flow (authorize URL, `form_post`, server-side code exchange) fits `routes/auth.py`.
- Server verifies the ID token ([Verifying a user][verify]): signature with Apple's public key, `iss` is Apple, `aud` is our client id, not expired. The code is exchanged at the token endpoint with a `client_secret` JWT signed ES256 with our private key ([Generate and validate tokens][tokens], [Creating a client secret][secret]).
- Refresh-token validation may be throttled beyond about once a day ([Verifying a user][verify]).

Native (Expo app) ([Authenticating users][auth], [Verifying a user][verify]):
- Uses `AuthenticationServices`; the app sends the ID token and authorization code to our server. `aud` is the **bundle ID**, not the Services ID. Native sign-in only allows the signed-in iCloud user; web allows any Apple Account.
- Our session is a Flask cookie and the map already lists a token API separately, so native needs a JSON endpoint taking `identityToken` + `authorizationCode` and returning an app token.
- Grouping apps and the website under one primary App ID means the user consents once ([Authenticating users][auth]).

Implication: the verifier must accept two audiences (Services ID and bundle ID), and the revoke call must use the **same client id** that obtained the token, so store which one alongside the refresh token. **(inference)** `expo-apple-authentication` wraps the native flow; confirm in Expo docs when that ticket is cut.

## 4. Account deletion and token revocation

- Guideline 5.1.1(v): "If your app supports account creation, you must also offer account deletion within the app" ([App Review Guidelines][guide]). Applies regardless of SIWA.
- For SIWA users, revoke on deletion: POST to the revoke endpoint with `client_id`, `client_secret`, `token`, `token_type_hint`. Apple returns 200 with no body on success or if the token was already invalid. You need a valid refresh or access token; if you do not have one, generate tokens by validating an authorization code ([Revoke tokens][revoke]).
- So: **exchange the code at sign-in and store the refresh token** server-side as a secret ([TokenResponse][tokresp]). **(inference)** For users without a stored token, ask them to re-authenticate with Apple at deletion time to get a fresh code.
- Server-to-server notifications ([Processing changes][notif]): register one TLS 1.2+ endpoint per app group. Events cover email forwarding enabled/disabled, consent revoked, and account deleted. Payloads are JWS signed by Apple and must be verified. When an Apple Account is permanently deleted, Apple invalidates all tokens and disables forwarding. Native apps get no system callback for this; use these notifications.
- The repo has `db.delete_user_profile`, used by an organizer/admin merge-or-delete path in `routes/events.py`, but **no self-service deletion**. That is a prerequisite ticket for the app regardless of Apple.

## 5. Keying Apple identities into our account model

Current model (`routes/auth.py`, `db.py`): `users/<id>` where id is the Google `sub`, or `discord:<discord_id>` for Discord-first accounts. Discord login links into an existing account first by stored `discord_id`, else by **verified email** (`_resolve_account_for_discord`). `find_user_by_email` scans the whole collection.

Apple guidance:
- "Use the user identifier instead of an email address to identify the user. The user identifier remains unique and static for your developer team" ([Receiving a user's identity token][idtok]).
- The email may not match the one used for an existing account; offer linking to existing accounts ([Authenticating users][auth]).
- Managed Apple Accounts return a real email; school-managed ones may have none ([Receiving a user's identity token][idtok]).

Recommended mapping:
- Store `apple_id` (the identifier) as a field on the user doc, mirroring `discord_id`, with a targeted `where('apple_id', '==', ...)` lookup like `find_user_by_discord_id`.
- A new Apple-only account gets doc id `apple:<sub>`, parallel to `discord:<id>`. Never use the bare value, to avoid colliding with a Google `sub`. The `startswith('discord:')` checks in `routes/auth.py` need an equivalent decision for `apple:`.
- Sign-in link order: `apple_id` match, then a verified email match only when the email is real (not a relay address), else create. Apple verifies the email works ([Receiving a user's identity token][idtok]).
- **(inference)** Relay emails never match an existing account, so those users would get a duplicate account. Add an explicit "link Apple" action from a signed-in session (same pattern as Discord link mode) and a "do you already have an account?" prompt on first Apple sign-in.
- Store `email` plus a relay flag so notification code and email-matching know the address is a relay (100/day cap, user can disable). Track forwarding state from the S2S events.
- Pending admin/co-organizer resolution (`_resolve_pending_admin`, `resolve_pending_co_organizer`) matches by email and will never fire for relay addresses; those organizers need manual or link-flow matching.
- `merge_profiles` should treat `apple_id` like `discord_id`.

## 6. Guideline 4.8 (why SIWA is required)

Apps that use a third-party login to set up or authenticate the primary account must also offer an equivalent login service that limits data to name and email, lets users keep their email private, and does not collect app interactions for advertising without consent. Not required if the app exclusively uses its own account system ([App Review Guidelines 4.8][guide]). Google and Discord logins in the app trigger it.

## Open questions to settle by testing on staging

1. Does the relay check SPF on the From domain or the Return-Path domain? Register both until shown otherwise.
2. Does the `SameSite=Lax` session/state cookie survive Apple's cross-site `form_post` callback in Safari and DuckDuckGo (memory notes DuckDuckGo already drops the session cookie)?
3. Does Apple's domain verification accept the staging `appspot.com` host, or does staging need a custom domain?
4. How Expo's native flow exposes `authorizationCode`, and whether the bundle-ID `client_id` exchange works from our server with the same key.

## Sources

[auth]: https://developer.apple.com/documentation/signinwithapple/authenticating-users-with-sign-in-with-apple
[idtok]: https://developer.apple.com/documentation/signinwithapple/receiving-a-users-identity-token
[verify]: https://developer.apple.com/documentation/signinwithapple/verifying-a-user
[env]: https://developer.apple.com/documentation/signinwithapple/configuring-your-environment-for-sign-in-with-apple
[web]: https://developer.apple.com/documentation/signinwithapple/configuring-your-webpage-for-sign-in-with-apple
[other]: https://developer.apple.com/documentation/signinwithapple/incorporating-sign-in-with-apple-into-other-platforms
[relay]: https://developer.apple.com/documentation/signinwithapple/communicating-using-the-private-email-relay-service
[notif]: https://developer.apple.com/documentation/signinwithapple/processing-changes-for-sign-in-with-apple-accounts
[tokens]: https://developer.apple.com/documentation/signinwithapplerestapi/generate-and-validate-tokens
[revoke]: https://developer.apple.com/documentation/signinwithapplerestapi/revoke-tokens
[tokresp]: https://developer.apple.com/documentation/signinwithapplerestapi/tokenresponse
[secret]: https://developer.apple.com/documentation/accountorganizationaldatasharing/creating-a-client-secret
[guide]: https://developer.apple.com/app-store/review/guidelines/
[rs-dom]: https://resend.com/docs/dashboard/domains/introduction
[rs-add]: https://resend.com/docs/add-a-domain
[rs-rp]: https://resend.com/docs/dashboard/domains/custom-return-path
[rs-sup]: https://resend.com/docs/dashboard/emails/email-suppressions

Caveat: Apple's doc pages are JavaScript-rendered. I read their text from developer.apple.com's documentation JSON feed, which omits inline code spans (parameter and claim names such as `sub`, `is_private_email`, event type names). Those names come from my recollection and should be checked on the live pages when building.
