# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Cardboard Party is a Swiss-system tournament/league organizer for trading-card-game
events, built as a Flask app on Google App Engine with Firestore as the datastore.
It runs in GCP project `cardboard-party` (region us-west2) at
https://cardboard-party.wl.r.appspot.com.

## Workflow

After completing any meaningful unit of work:

1. **Commit to git** with a clean, descriptive commit message summarizing *why* the change was made (not just what).
2. **Push to GitHub** (`git push origin main`).
3. **Verify** before considering the task done:
   - Backend/web change → deploy to staging (`gcloud app deploy staging.yaml --project=cardboard-party-staging`) and check it there.
   - `mobile/` change → run it in the iOS Simulator and look at it (see **iOS app** below). Staging deploy only if the backend changed too.

### Parallel tasks

Default is one task, one agent, on `main`. When running 2–3 at once:

- **One git worktree per task** (`git worktree add ../cbp-<task> -b <task>`, or the app's worktree option), merged to `main` when done. Keep tasks on disjoint files (backend vs `mobile/` usually is).
- **Ports:** Flask `PORT=808x python main.py`, Metro `npx expo start --port 808y`. Never share one.
- **Simulators:** one device per task (`xcrun simctl list devices available`), so tasks don't fight over one screen.
- **Staging is one shared project.** Only one task deploys to it at a time, or use `--version=<task> --no-promote` and open `https://<task>-dot-cardboard-party-staging.<region>.r.appspot.com`. Staging data is shared either way.
- A new worktree has no `venv/` or `node_modules/`: reuse `/Users/wardlowj/cbp/venv/bin/python`, and run `npm install` in `mobile/`.

### Visual changes

Any CSS/layout/visual change must be **looked at**, not inferred. Before reporting one
done, screenshot the affected element and compare it against the intent:

```bash
python3 scripts/mobile_preview.py /events/e2e-test-event-001 /tmp/after.png
```

That script runs the app in-process (no OAuth, no live Firestore, same pattern as
`tests/e2e/conftest.py`) and shoots an iPhone-13 viewport. For desktop or interactive
states — modals, accordions, hover — drive the app with the browser tools instead.

Describing a pixel bug in prose and guessing at CSS is how one mis-centred `vs` label
turned into three commits and three deploys. Do not report a visual fix you have not seen.
The same rule holds for `mobile/`: screenshot the Simulator (the `mcp__Claude_Code_iOS_Simulator__control`
tool's `screenshot`/`inspect`) before calling a screen done.

Do not batch unrelated changes into one commit. Do not deploy to prod, submit to TestFlight, or
submit to the App Store unless explicitly asked.

## Commands

```bash
# Setup
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt

# OAuth credentials must be in the environment before running (Google login)
export GOOGLE_CLIENT_ID=...
export GOOGLE_CLIENT_SECRET=...

# Run locally (http://localhost:8080, debug mode)
python main.py

# Add the first global admin (run once, before that account ever signs in).
# bootstrap_admin.py writes to Firestore via the default project, so set it:
GOOGLE_CLOUD_PROJECT=cardboard-party python bootstrap_admin.py your@gmail.com "Your Name"

# Deploy to App Engine (project cardboard-party → cardboard-party.wl.r.appspot.com)
gcloud app deploy --project=cardboard-party
gcloud app browse --project=cardboard-party

# Staging (separate project, isolated Firestore/bucket) — see DEPLOYING.md
gcloud app deploy staging.yaml --project=cardboard-party-staging

# Re-register Discord slash commands (run per env whenever the command set changes;
# reads DISCORD_BOT_TOKEN / DISCORD_APP_ID like the app does)
python register_commands.py

# Seed staging Firestore with sample events (safe — refuses to run against prod)
GOOGLE_CLOUD_PROJECT=cardboard-party-staging python seed_staging.py

# Reset the App Review demo world (demo-reviewer + 3 demo events; #67). Idempotent,
# touches only demo docs. --project is required: staging first, prod right before each App Store submission
python seed_demo.py --project=cardboard-party-staging
```

There is **no linter or build step**. The app runs directly from source.
Local runs hit live Firestore unless you set `FIRESTORE_EMULATOR_HOST` and run the
Firestore emulator.

**Test suite** — `pytest` with `pytest-flask`. Install deps and run:

```bash
pip install -r requirements-test.txt
python -m pytest tests/ -v
python -m pytest tests/ --cov=. --cov-report=term-missing   # with coverage
python -m pytest tests/test_swiss.py -v                      # single file
python -m pytest tests/ -k "test_pair" -v                    # single test pattern
```

Tests live in `tests/`. The `conftest.py` provides fixtures `app` (Flask
test app), `client` (unauthenticated test client), `auth_client` (pre-seeded
with a signed-in session whose user ID is `'test_uid'`) and `bearer_client` (sends
`Authorization: Bearer <c.token>` for `'test_uid'`, backed by the in-memory `token_store`).
An autouse fixture stubs `routes.auth.user_exists` to `True`, so session users count as
live; patch it to `False` to test a deleted account. There is also a
`minimal_event(**overrides)` helper that returns a minimal valid event dict.
Firestore is never hit — mock `routes.events.get_event`, `routes.events.save_event`,
etc. with `unittest.mock.patch` as needed. `GOOGLE_CLOUD_PROJECT` is unset at test
startup so `gcp_secrets.get_secret` returns `''` without calling Secret Manager.

`tests/e2e/` holds Playwright browser tests. They require `playwright install` (done
once after `pip install -r requirements-test.txt`) and spin up a live in-process Flask
server. CI **excludes** them (`--ignore=tests/e2e`); run locally with
`python -m pytest tests/e2e -v`.

**Environments:** prod and staging run the *same code*, differing only by
environment config — `AVATARS_BUCKET` (GCS bucket, `storage.py`), `CANONICAL_HOST`
(set only in prod's `app.yaml`), `APP_STORE_ID` (Smart App Banner on event pages; prod only, once the app is live), and the per-project OAuth client + Secret Manager
secrets. Never hardcode environment-specific values; read them from the environment.
See **DEPLOYING.md** for the full setup and the `--no-promote` safe-deploy flow.

## iOS app (`mobile/`)

**Status: scaffolded (#29); no real screens yet.** An Expo / React Native app in `mobile/` of this repo,
talking to the same Flask JSON API. Read the `expo:*` skills (start with `expo:expo-overview`)
before writing it. Don't run `expo prebuild` into a root `ios/` folder; keep everything under `mobile/`.

**Mac tooling:** Xcode 27 replaced Simulator.app with **Device Hub**
(`/Applications/Xcode.app/Contents/Applications/DeviceHub.app`). The simulators themselves are
unchanged: `xcrun simctl list devices available` lists them (iOS 26.5 and 27.0 runtimes installed),
and Expo, `simctl` and Claude's iOS Simulator tool all use them. A plugged-in iPhone shows in
`xcrun devicectl list devices`. Call the control tool's `attach` first so the user can watch.

**Test loop, cheapest first — stop at the first step that answers your question:**
1. `cd mobile && npx expo start`, press `i`. Simulator with fast refresh; iterate here.
2. Local native build in the Simulator, only for native-module/config changes. Needs Xcode ≥ 27.1
   (27.0 can't compile `expo-dev-launcher`). On Xcode 27, `npx expo run:ios` fails with "No code signing
   certificates" because `devicectl` now lists simulators and Expo takes one for a physical device, so
   build with `xcodebuild` and launch the `.app` with the Simulator tool:
   ```bash
   cd mobile && export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8   # CocoaPods crashes without a UTF-8 locale
   npx expo prebuild --platform ios --clean                   # ios/ is generated + gitignored; fixes stale Pods
   xcodebuild -workspace ios/Cparty.xcworkspace -scheme Cparty -configuration Debug -sdk iphonesimulator \
     -derivedDataPath ios/build CODE_SIGN_IDENTITY=- CODE_SIGNING_REQUIRED=NO build # ad-hoc sign: Keychain needs it → ios/build/Build/Products/Debug-iphonesimulator/Cparty.app
   EXPO_PUBLIC_API_URL=https://cardboard-party-staging.wl.r.appspot.com npx expo start --dev-client
   ```
   In the dev launcher, enter `localhost:8081`. `cardboardparty://events/<id>` deep-links to an event.
3. `eas build --platform ios --profile preview|production`, then `eas submit --platform ios` → TestFlight.
   Slow and shared with the outside world: only when 1–2 look right and the user asks.
   JS-only fixes after that can go out with `eas update`.

**Environments:** same principle as the backend: the app reads its API base URL from build config
(`EXPO_PUBLIC_API_URL` per EAS profile), never hardcoded. Dev and `preview` → staging API; `production` → prod.

**Release pipeline (decided in #21):** bundle ID `gg.cardboardparty.app`, home-screen name `Cparty`, one bundle
ID for all profiles (`development`/`preview` via internal distribution, `production` via TestFlight). Universal links
are `cardboardparty.gg/events/*` only; Flask serves the universal-links file. Sentry is for crashes only, no analytics.
OTA updates use `runtimeVersion: fingerprint` and apply on next launch, never forced. **`/api` changes are additive
only**: installed builds live for months, so never remove or rename a field the app reads.

**Open decisions (record the answer here when made):**
- *Auth.* Decided (#17). **Bearer auth is built (#47):** `get_current_user()`/`login_required` take
  `Authorization: Bearer <token>` first, then the cookie; tokens live hashed in `auth_tokens` (90-day sliding
  expiry, `issue_token()` mints one), `POST /api/auth/logout` drops the calling device's token, and a token or
  cookie for a deleted profile gets 401. **Issuance is built (#48):** `/auth/app/login/<google|discord>?code_challenge=`
  (PKCE S256) ends at `cardboardparty://auth?code=` (60 s, single use, `auth_grants`), `POST /api/auth/token`
  swaps code + `code_verifier` for a token, `POST /api/auth/link-start` gives a 5-min `link_nonce`. Google linked
  into a non-Google account is stored as `users.google_sub`. **App side is built (#70):** `mobile/lib/auth.ts`
  keeps the token in the Keychain (`expo-secure-store`) and clears it on any 401. The web keeps cookies.
  Google/Discord sign-in runs through `ASWebAuthenticationSession` and a one-time code to `cardboardparty://auth`.
  Sign in with Apple is a third provider on web and app (`apple:<sub>` accounts, auto-link only on a verified
  non-relay email).
- *Design.* Resolved (#19): the Gig Poster theme and its native mapping are in `DESIGN.md` ("Native mapping").
- *CI.* Decided (#21): a `mobile` job path-filtered to `mobile/**` (`npm ci`, `tsc --noEmit`, `expo-doctor`, Jest); no EAS builds in CI.

## Architecture

For UI work, `DESIGN.md` (visual system: Gig Poster theme, tokens) and `PRODUCT.md`
(product context) are the source of truth — read them before changing styles.
**IP posture** (`PRODUCT.md`, #24): Scryfall-derived features stay free forever, no card images,
no "Magic"/"MTG" in app name/subtitle/icon/keywords, Fan Content disclaimer on `/legal` and in-app.

All HTML is rendered server-side via Jinja templates and driven client-side by `fetch()`
calls to a JSON API.

- **`main.py`** — Flask app; registers `auth_bp`, `events_bp`, `discord_bp`. Fails
  closed at startup if `FLASK_SECRET_KEY` is missing or the dev placeholder in production.
- **`db.py`** — all Firestore access (`events`, `users`, `invites` collections, plus
  singleton `config/admins` and `config/settings` docs).
- **`swiss.py`** — pure pairing/standings/bracket functions; no I/O, no Flask. The
  only part with self-contained, testable logic.
- **`routes/auth.py`** — Google + Discord OAuth2 (manual flows, no library). Provides
  `login_required` and `get_current_user()`.
- **`routes/events.py`** — everything else: pages, `/api/...` endpoints, registration,
  pairing, results, admin/profile management. Also exposes helpers `routes/discord.py` calls.
- **`routes/discord.py`** — Discord bot via HTTP Interactions (no gateway); verifies
  Ed25519 signatures. Thin HTTP layer only — delegates mutations/queries to `discord_actions.py`.
- **`discord_actions.py`** — mutations/queries triggered by Discord interactions. Pure
  functions over plain dicts (no HTTP/Flask context) — split out from `routes/events.py`
  so they're directly unit-testable.
- **`discord_api.py`** — outbound Discord REST calls (channel posts, DMs).
- **`discord_notify.py`** — round-label helpers (`_round_label`, `fmt_time`) shared by
  the web app and the bot.
- **`discord_identity.py`** — matches a Discord user to a Cardboard Party account (by
  stored numeric `discord_id`, then normalised handle). `resolve_discord_identity` is the
  entry point any Discord interaction uses to identify its invoker.
- **`discord_match.py`** — open-match lookup and result reporting for Discord; resolves
  the reporter via `discord_identity` before touching a match.
- **`player_lifecycle.py`** — transport-free player lifecycle; owns the full check, waitlist
  fallback and waitlist-entry shape. Self-service (`register_player`, `unregister_player`,
  `join_waitlist`, `leave_waitlist`) load + save by event id; organizer (`add_player`,
  `remove_player`, `set_fixed_table`, `set_seat`, `shuffle_seats`) take an already-loaded event
  and do not persist — the caller saves. All return `(result, None)` or `(None, error_str)`.
  Transport-specific side effects (DMs, announcements, logging) stay with the caller.
- **`round_actions.py`** — transport-free round starting (pair / cut / repair): completion
  check, player selection, tables, timer, pairings delivery. Saves the event itself; returns
  `(result, None)` or `(None, error_str)`. Web and Discord handlers only do auth + response.
- **`result_actions.py`** — transport-free result recording: bounds, bye/intentional-draw
  rules, score validation, persistence and the Discord result card. Returns
  `(match, None)` or `(None, error_str)`; callers write their own log line.
- **One-off scripts, not app code:** `backfill_discord_profiles.py`, `fix_discord_handles.py`
  (idempotent Firestore migrations), `gen_favicon.py` (favicon rasters from the palette).
- **`event_state.py`** — pure predicates/utilities over the event dict (slugify,
  fullness checks, result validation, player-entry building, auto check-in). Lives here,
  not in `routes/events.py`, so `discord_actions.py` can import it without a circular import.
- **`event_announcements.py`** — posts/refreshes the Discord event-card (Register
  button); no Flask context.
- **`event_view.py`** — `build_event_view(event, current_user)` enriches an event
  before any API endpoint returns it: standings, strips sensitive fields, applies
  visibility rules, computes `can_manage`/`is_full`/etc. Every route returning event
  state to clients should call this.
- **`event_queries.py`** — semantic query functions over `db.list_events()`; prefer
  these over inline filters.
- **`routes/event_fields.py`** — `clean_event_fields(raw, partial=False)` validates/
  normalises event fields, returns `(cleaned, errors)`.
- **`decklist.py`** — network-free `parse_decklist` + Scryfall-calling `validate_decklist`;
  Moxfield import via `import_moxfield`.
- **`storage.py`** — GCS avatar upload (validate/center-crop/resize via Pillow).
- **`limiter.py`** — per-IP rate limiting (`flask-limiter`, in-process memory — effective
  global limit ≈ instances × per-instance limit). No blanket default; decorate endpoints individually.
- **`gcp_secrets.py`** — `get_secret(name)`: env var → Secret Manager fallback, `@lru_cache`d.

### The event document is the unit of state

One aggregate: `events/<id>`, holding `players` and `rounds` (list of match dicts:
`player1_id`/`player2_id`, `winner_id` (`None` = unplayed), `result` (score like
`'2-1-0'`, `'draw'`, or `'2-0-0'` for a bye), `is_bye`). Mutations read-modify-write via
`save_event(id, {field: value})` (Firestore `merge=True`) — no optimistic locking, so
concurrent writers can clobber each other.

Firestore can't store arrays of arrays, so `rounds` is flattened on write / unflattened
on read (`_flatten_rounds`/`_unflatten_rounds` in `db.py`, transparent through
`create_event`/`save_event`/`get_event`/`list_events`). Always use those helpers; treat
`rounds` as list-of-lists everywhere else.

### Player identity is twofold

`players[].id` is a per-event slug, used only within that event's matches/standings.
`players[].google_id` links to a real account (`None` for organizer-added "ghost"
players) and is what cross-event identity (profiles, history) keys on — `users/<google_id>`
is the source of truth for display name/Discord handle; per-event entries are just
registration-time snapshots. A Google identity linked into a non-Google (`discord:`)
account is stored as `users.google_sub`, and Google sign-in resolves through it first.

### Permission model

`_can_manage(event)` = global admin, the event's `owner_id`, or listed in
`co_organizer_ids` — used for organizer actions (pairing, editing results/pairings,
adding/dropping players). Registered players may report results for **their own**
matches only (matched by `google_id`). Anyone can view events and standings.

### Admin bootstrapping via "pending" entries

Admins/co-organizers can be added by **email** before the person ever signs in, stored
as `pending:<email>` (in the admins config doc, or in `co_organizer_ids`). On next OAuth
login, `_resolve_pending_admin` (`auth.py`) / `resolve_pending_co_organizer` (`db.py`)
swap the entry for their real Google ID.

### Waitlist

When an event hits its player cap, new registrants are added to `event.waitlist` (a
list of waitlist-entry dicts with `id`, `status`, `name`, `google_id`, `discord_id`,
etc.). Promotion to `players` is done by the organizer and is transactional in
`db.promote_waitlist_entry` to prevent double-promotion.

### Event types

- **One-day** — standard Swiss, all rounds in one session.
- **League** — Swiss, but skips the "previous round must be complete" check so rounds
  can be paired before all results are in.
- **Draft** — first round paired by pod seat via `pair_draft_r1`; subsequent rounds are
  standard Swiss. Optionally followed by a single-elimination bracket cut.

### Swiss / bracket logic (`swiss.py`)

Swiss: greedy pairing — sort active players by points (win=3, draw=1) desc, pair each
with the highest unpaired player they haven't faced (falls back to a repeat match if
forced). Odd count → lowest-ranked player without a prior bye gets a bye (scored as a
2-0-0 win against `BYE_PLAYER_ID == '__bye__'`). Standings use USCF tiebreakers (OMW%,
GW%, OGW%) with the standard 1/3 floor.

Playoff bracket: `make_bracket` seeds the top-N players into single-elimination;
`next_bracket_round` advances winners. Bracket matches are tagged `stage == 'bracket'`
in the match dict and appended to `rounds`; `_round_label` in `discord_notify.py`
renders them as "Finals/Semifinals/Quarterfinals/Top N".

## Secrets

All secrets live in Google Secret Manager (project `cardboard-party` or
`cardboard-party-staging`). `gcp_secrets.py` prefers a same-named env var (local dev)
and falls back to Secret Manager in production. All fetched values are `@lru_cache`d —
**a new secret version requires a redeploy/restart to take effect**.

| Secret name | Used by |
|---|---|
| `GOOGLE_CLIENT_SECRET` | Google OAuth login |
| `DISCORD_PUBLIC_KEY` | Ed25519 signature verification (`routes/discord.py`) |
| `DISCORD_BOT_TOKEN` | Outbound Discord REST (`discord_api.py`) |
| `DISCORD_APP_ID` | Discord OAuth login + bot identity |
| `DISCORD_CLIENT_SECRET` | Discord OAuth login |
| `MOXFIELD_USER_AGENT` | Moxfield deck import (`decklist.py`) |
| `MAPS_API_KEY` | Google Maps autocomplete on event location field |
| `RESEND_API_KEY` | Outbound email via Resend; sends from `noreply@mail.cardboardparty.gg` (DNS at GoDaddy). No code uses it yet |
| `DEMO_ACCOUNT_PASSWORD` | App Review sign-in: `POST /api/auth/demo` (username + this password, `demo: true` accounts only, 5/min per IP). Unset → 404 |
| `APPLE_CLIENT_ID` | Sign in with Apple: the **Services ID** (web). Login button hidden until all four Apple secrets exist |
| `APPLE_TEAM_ID` / `APPLE_KEY_ID` / `APPLE_PRIVATE_KEY` | Sign in with Apple: Team ID, Key ID and the `.p8` key (PEM) that signs the ES256 client secret |

- `GOOGLE_CLIENT_ID` stays in `app.yaml` env_variables — it's public (sent to browsers).
- Discord prod uses command name `cparty`; staging uses `cpstaging` (set via
  `DISCORD_COMMAND_NAME` in `staging.yaml`).
- Rotate by adding a new version (`gcloud secrets versions add ...` or the Console UI),
  then redeploy.

## Avatar storage (GCS)

Custom profile pictures live in the public-read Cloud Storage bucket
`cardboard-party-avatars` (us-west2). `storage.py` validates/center-crops/resizes
uploads with Pillow and writes a unique object per upload; the App Engine service
account `cardboard-party@appspot.gserviceaccount.com` has `roles/storage.objectAdmin`
on the bucket, and `allUsers` has `objectViewer` (avatars are public). A user's
effective avatar = `users/<id>.avatar_url` (custom) or `.google_picture` (captured at
login); the client-side cropper in `player.html` sends a pre-cropped 512² JPEG.

## Frontend security conventions

The dynamic pages (`index.html`, `static/js/event.js`) render by building HTML strings and
assigning to `innerHTML`. Player names, discord handles, and event names/formats are all
free-text, so **any interpolation of user data into `innerHTML` must go through
`escapeHtml()`** (defined in `static/js/app.js`) — otherwise you reintroduce stored XSS.
Server-rendered Jinja (`player.html`, `admin.html`, etc.) auto-escapes, so it's safe by
default there. The OAuth flow uses a `state` nonce (CSRF) and only honors a post-login
`next` if `_is_safe_redirect` says it's same-host (no open redirects); session cookies are
`HttpOnly` + `SameSite=Lax`, and `Secure` in production.

## Agent skills

### Issue tracker

Issues live in GitHub Issues for jamiwardlow/cardboard-party (via `gh`). See `docs/agents/issue-tracker.md`.

### Triage labels

Default vocabulary: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.

## Sign in with Apple (web, #57)

`GET /auth/login/apple` → Apple → `POST /auth/apple/callback` (form_post). Apple's callback is a cross-site POST, so
state/nonce/`next` ride in a separate signed `SameSite=None; Secure` cookie, not the Lax session. Accounts are
`apple:<sub>` with `apple_id`; auto-link into an existing account only on a verified, non-relay email. `apple_refresh_token`
and `apple_client_id` are stored on the user and must never appear in an API response.
`POST /auth/apple/notifications` (#60) takes Apple's signed server events (JWS checked against Apple's JWKS, aud = bundle ID
or Services ID, iss Apple): `email-disabled`/`email-enabled` set `users.apple_email_disabled` (`notify()` then sends no email);
`consent-revoked`/`account-delete` set `users.apple_revoked` and delete all the user's `auth_tokens` (app sign-out; web
cookie sessions are not revocable). The next Apple sign-in clears `apple_revoked`.

Before launch (console steps only the owner can do, per environment):
- Apple Developer: create a Services ID with return URL `https://<host>/auth/apple/callback`, plus a Sign in with Apple key (.p8); note Key ID and Team ID.
- Add the four `APPLE_*` secrets to Secret Manager, then redeploy.
- Apple Developer → the primary App ID (`gg.cardboardparty.app`) → Sign in with Apple → **Server-to-Server Notification Endpoint**:
  `https://<host>/auth/apple/notifications` (prod `https://cardboardparty.gg/auth/apple/notifications`). Without it, the handler below never fires.
- Register the mail sending domain (`mail.cardboardparty.gg`) with Apple's private email relay, or mail to relay addresses bounces.
- Known gap: admins/co-organizers added by email (`pending:<email>`) never resolve for Apple private-relay addresses.
