"""
Google OAuth2 authentication routes.

Flow:
  /auth/login  → redirects to Google consent screen
  /auth/callback → exchanges code for token, stores user in session
  /auth/logout → clears session
"""

import base64
import hashlib
import hmac
import json
import re
import os
import secrets
import jwt
import requests
from itsdangerous import BadData, URLSafeTimedSerializer
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, urljoin, urlparse
from flask import (Blueprint, redirect, request, session,
                   url_for, jsonify, current_app, render_template)
from db import (effective_picture, get_admins, add_admin, remove_admin,
                get_user_profile, save_user_profile,
                find_user_by_discord_id, find_user_by_email,
                resolve_pending_co_organizer, merge_profiles, user_exists,
                get_auth_token, save_auth_token, delete_auth_token, delete_user_auth_tokens,
                find_user_by_google_sub, find_user_by_apple_id, save_auth_grant, consume_auth_grant)
from gcp_secrets import get_secret

from limiter import limiter

auth_bp = Blueprint('auth', __name__, url_prefix='/auth')
api_auth_bp = Blueprint('api_auth', __name__, url_prefix='/api/auth')

GOOGLE_AUTH_URL    = 'https://accounts.google.com/o/oauth2/v2/auth'
GOOGLE_TOKEN_URL   = 'https://oauth2.googleapis.com/token'
GOOGLE_USERINFO_URL = 'https://www.googleapis.com/oauth2/v3/userinfo'

# CLIENT_ID is public (sent to the browser) and lives in app.yaml env_variables.
# CLIENT_SECRET comes from Secret Manager in production, or an env var locally.
CLIENT_ID     = os.environ.get('GOOGLE_CLIENT_ID', '')
CLIENT_SECRET = get_secret('GOOGLE_CLIENT_SECRET')

# Discord OAuth2 (login). Client id = the app id (public, also used by the bot);
# the OAuth2 client secret is separate from the bot token and lives in Secret
# Manager as DISCORD_CLIENT_SECRET. Login is offered only when both are present.
DISCORD_AUTH_URL  = 'https://discord.com/oauth2/authorize'
DISCORD_TOKEN_URL = 'https://discord.com/api/oauth2/token'
DISCORD_USER_URL  = 'https://discord.com/api/users/@me'
DISCORD_CLIENT_ID     = get_secret('DISCORD_APP_ID')
DISCORD_CLIENT_SECRET = get_secret('DISCORD_CLIENT_SECRET')

def discord_login_enabled() -> bool:
    return bool(DISCORD_CLIENT_ID and DISCORD_CLIENT_SECRET)


# Sign in with Apple (web, #57). APPLE_CLIENT_ID is the Services ID; the .p8 signing
# key, Team ID and Key ID come from Secret Manager (env var locally). Offered only
# when all four are present. Read at call time so a missing secret just hides it.
APPLE_AUTH_URL  = 'https://appleid.apple.com/auth/authorize'
APPLE_TOKEN_URL = 'https://appleid.apple.com/auth/token'
APPLE_ISSUER    = 'https://appleid.apple.com'
_apple_jwks = jwt.PyJWKClient('https://appleid.apple.com/auth/keys')   # caches keys
APPLE_STATE_COOKIE = 'apple_oauth'


def apple_login_enabled() -> bool:
    return all(get_secret(n) for n in
               ('APPLE_CLIENT_ID', 'APPLE_TEAM_ID', 'APPLE_KEY_ID', 'APPLE_PRIVATE_KEY'))


TOKEN_TTL = timedelta(days=90)          # sliding: from last use
_TOUCH_EVERY = timedelta(hours=1)       # ponytail: last_used written at most hourly, so expiry slides in 1h steps
_B64URL = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_'   # PKCE code_challenge charset


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def issue_token(user_id: str) -> str:
    """Mint a per-device bearer token for user_id; only its hash is stored."""
    token = secrets.token_urlsafe(32)
    now = datetime.now(timezone.utc)
    save_auth_token(hash_token(token), {'user_id': user_id, 'created': now, 'last_used': now})
    return token


def _bearer_token() -> str | None:
    header = request.headers.get('Authorization', '')
    return header[7:].strip() if header[:7].lower() == 'bearer ' else None


def _user_from_token(token: str) -> dict | None:
    h = hash_token(token)
    rec = get_auth_token(h)
    if not rec:
        return None
    now = datetime.now(timezone.utc)
    if now - rec['last_used'] > TOKEN_TTL:
        delete_auth_token(h)
        return None
    profile = get_user_profile(rec['user_id'])
    if not profile:                     # account deleted
        return None
    if now - rec['last_used'] > _TOUCH_EVERY:
        save_auth_token(h, {'last_used': now})
    return {'id': rec['user_id'], 'name': profile.get('name', ''),
            'email': profile.get('email', ''),
            'picture': effective_picture(profile)}


def _resolve_user() -> tuple[dict | None, bool]:
    """(user, rejected): bearer token first, then cookie session. `rejected` means a
    credential was sent but is unknown, expired or for a deleted account."""
    token = _bearer_token()
    if token is not None:
        user = _user_from_token(token)
        return user, user is None
    user = session.get('user')
    if user and not user_exists(user['id']):
        session.clear()
        return None, True
    return user, False


def get_current_user() -> dict | None:
    """Return the signed-in user dict (bearer token or cookie session), or None."""
    # Cached per request (not on g, which outlives a request inside an outer app context).
    if 'cbp.auth' not in request.environ:
        request.environ['cbp.auth'] = _resolve_user()
    return request.environ['cbp.auth'][0]


def _is_safe_redirect(target: str) -> bool:
    """True only for redirects back to this same host (blocks open redirects)."""
    if not target:
        return False
    test = urlparse(urljoin(request.host_url, target))
    ref  = urlparse(request.host_url)
    return test.scheme in ('http', 'https') and test.netloc == ref.netloc


def login_required(f):
    """Decorator: 401 for a rejected token/stale session, else redirect to
    /auth/login if not signed in."""
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not get_current_user():
            if request.environ.get('cbp.auth', (None, False))[1]:
                return jsonify({'error': 'Not signed in.'}), 401
            return redirect(url_for('auth.login', next=request.url))
        return f(*args, **kwargs)
    return decorated


def _begin_oauth(next_target: str, app_auth: dict | None = None) -> str:
    """Common start for any provider: mint+store a CSRF state nonce and stash a
    safe post-login destination. Returns the state to send to the provider.
    app_auth ({challenge, link_user}) marks an app sign-in (#48); a web start
    clears any abandoned one."""
    state = secrets.token_urlsafe(32)
    session['oauth_state'] = state
    session['oauth_next'] = next_target if _is_safe_redirect(next_target) else None
    session['app_auth'] = app_auth
    return state


def _grant(kind: str, user_id: str | None, ttl: timedelta, **extra) -> str:
    """Store a single-use auth_grants record (app code or link nonce); return its value."""
    value = secrets.token_urlsafe(32)
    save_auth_grant(hash_token(value), {'kind': kind, 'user_id': user_id,
                                        'expires': datetime.now(timezone.utc) + ttl, **extra})
    return value


def _take_grant(value: str, kind: str) -> dict | None:
    """Consume a grant (gone even if invalid); return it only if right kind and unexpired."""
    rec = consume_auth_grant(hash_token(value)) if value else None
    if rec and rec.get('kind') == kind and rec['expires'] > datetime.now(timezone.utc):
        return rec
    return None


def _finish(account_id: str, link: dict | None = None):
    """End of a provider callback: the app gets a 60 s one-time code on its custom
    scheme; the web goes to its post-login destination. An app link's writes ride in
    the code and are applied at /api/auth/token under the account's own bearer, so a
    link nonce sent to someone else can't attach their identity (link CSRF)."""
    app_auth = session.pop('app_auth', None)
    if app_auth:
        session.pop('oauth_next', None)
        code = _grant('code', account_id, timedelta(seconds=60),
                      challenge=app_auth['challenge'], link=link)
        return redirect(f'cardboardparty://auth?{urlencode({"code": code})}')
    return redirect(session.pop('oauth_next', None) or url_for('events.index'))


def _apply_link(account_id: str, link: dict):
    """Write a provider link: fold in an unclaimed account, then save the profile fields."""
    if link.get('merge'):
        merge_profiles(link['merge'], account_id)
    if link.get('updates'):
        save_user_profile(account_id, link['updates'])


# Terms gate (#52). Bump TERMS_VERSION when terms.html changes materially: everyone
# is asked again. Acceptance is users/<id>.terms_accepted_at.
TERMS_VERSION = '2026-12-31'
_TERMS_SINCE = datetime.fromisoformat(TERMS_VERSION).replace(tzinfo=timezone.utc)
# Reachable while the gate is up, so nobody (owner and admins included) is locked out.
_GATE_OPEN_PREFIXES = ('/auth/', '/api/auth/', '/static/', '/_ah/', '/discord', '/.well-known/')
_GATE_OPEN_PAGES = ('/terms', '/privacy', '/legal', '/favicon.ico')


def _terms_ok(profile: dict | None) -> bool:
    at = (profile or {}).get('terms_accepted_at')
    return bool(at) and at >= _TERMS_SINCE


def terms_accepted(user_id: str) -> bool:
    return _terms_ok(get_user_profile(user_id))


def accept_terms(user_id: str) -> datetime:
    now = datetime.now(timezone.utc)
    save_user_profile(user_id, {'terms_accepted_at': now})
    return now


@auth_bp.before_app_request
def _terms_gate():
    """Web sessions see the Terms gate before anything else. Bearer (app) clients
    aren't gated here: the app reads terms_accepted from /auth/me and shows its own (#74)."""
    if _bearer_token() is not None or 'user' not in session:
        return None
    if request.path.startswith(_GATE_OPEN_PREFIXES) or request.path in _GATE_OPEN_PAGES:
        return None
    user = get_current_user()
    if not user:
        return None
    ok = f"{user['id']}:{TERMS_VERSION}"
    if session.get('terms') == ok:
        return None
    if terms_accepted(user['id']):
        session['terms'] = ok               # one profile read per session, not per request
        return None
    if request.method == 'GET' and not request.path.startswith('/api/'):
        return redirect(url_for('auth.terms_gate', next=request.full_path))
    return jsonify({'error': 'terms_not_accepted'}), 403


@auth_bp.route('/terms', methods=['GET', 'POST'])
@login_required
def terms_gate():
    user = get_current_user()
    nxt = request.values.get('next', '')
    dest = nxt if _is_safe_redirect(nxt) else url_for('events.index')
    if request.method == 'POST':
        if request.form.get('agree') != 'on':
            return render_template('terms_gate.html', user=user, next=nxt,
                                   error='Tick the box to accept the Terms.'), 400
        accept_terms(user['id'])
        session['terms'] = f"{user['id']}:{TERMS_VERSION}"
        return redirect(dest)
    if terms_accepted(user['id']):
        return redirect(dest)
    return render_template('terms_gate.html', user=user, next=nxt)


@api_auth_bp.route('/terms', methods=['GET', 'POST'])
@login_required
def api_terms():
    """Terms acceptance for the app: GET reads it, POST records it (#52)."""
    uid = get_current_user()['id']
    if request.method == 'POST':
        at = accept_terms(uid)
        return jsonify({'terms_accepted': True, 'terms_accepted_at': at.isoformat(),
                        'terms_version': TERMS_VERSION})
    return jsonify({'terms_accepted': terms_accepted(uid), 'terms_version': TERMS_VERSION})


@auth_bp.route('/login')
def login():
    """Provider chooser. Everything links here; it offers Google (and Discord, when
    configured), preserving the post-login `next` destination."""
    return render_template('login.html',
                           next=request.args.get('next', ''),
                           discord_enabled=discord_login_enabled(),
                           apple_enabled=apple_login_enabled())


@auth_bp.route('/login/google')
@limiter.limit('20 per minute')
def login_google():
    return _google_redirect(_begin_oauth(request.args.get('next', '')))


def _google_redirect(state: str):
    params = {
        'client_id':     CLIENT_ID,
        'redirect_uri':  url_for('auth.callback', _external=True),
        'response_type': 'code',
        'scope':         'openid email profile',
        'access_type':   'online',
        'state':         state,
    }
    return redirect(f'{GOOGLE_AUTH_URL}?{urlencode(params)}')


@auth_bp.route('/login/discord')
@limiter.limit('20 per minute')
def login_discord():
    if not discord_login_enabled():
        return 'Discord login is not configured.', 503
    state = _begin_oauth(request.args.get('next', ''))
    # Link mode (?link=1): a signed-in user attaching Discord to their existing
    # account, rather than signing in. Remember which account to attach it to.
    linking = bool(request.args.get('link') and get_current_user())
    return _discord_redirect(state, get_current_user()['id'] if linking else None)


def _discord_redirect(state: str, link_account: str | None):
    linking = bool(link_account)
    session['oauth_link_account'] = link_account
    params = {
        'client_id':     DISCORD_CLIENT_ID,
        'redirect_uri':  url_for('auth.discord_callback', _external=True),
        'response_type': 'code',
        # Sign-in matches accounts by email, so it needs the email scope; linking
        # attaches to the current account, so it only needs identify (lighter consent).
        'scope':         'identify' if linking else 'identify email',
        'state':         state,
    }
    return redirect(f'{DISCORD_AUTH_URL}?{urlencode(params)}')


@auth_bp.route('/app/login/<provider>')
@limiter.limit('20 per minute')
def app_login(provider):
    """App sign-in (#48), opened in ASWebAuthenticationSession. Runs the normal
    server-side OAuth, then hands the app a one-time code bound to its PKCE S256
    code_challenge. With link_nonce (from /api/auth/link-start) the provider is
    linked to the nonce's account instead."""
    if provider not in ('google', 'discord'):
        return 'Unknown provider.', 404
    if provider == 'discord' and not discord_login_enabled():
        return 'Discord login is not configured.', 503
    challenge = request.args.get('code_challenge', '')
    if len(challenge) != 43 or challenge.strip(_B64URL):
        return 'Missing or invalid code_challenge.', 400
    link_user = None
    if 'link_nonce' in request.args:
        rec = _take_grant(request.args['link_nonce'], 'link')
        if not rec:
            return render_template('login_error.html', next=''), 400
        link_user = rec['user_id']
    state = _begin_oauth('', {'challenge': challenge, 'link_user': link_user})
    if provider == 'google':
        return _google_redirect(state)
    return _discord_redirect(state, link_user)


@auth_bp.route('/callback')
@limiter.limit('20 per minute')
def callback():
    state = request.args.get('state')
    if not state or state != session.pop('oauth_state', None):
        return render_template('login_error.html'), 400

    code = request.args.get('code')
    if not code:
        return 'Login failed: no code received.', 400

    redirect_uri = url_for('auth.callback', _external=True)
    try:
        token_resp = requests.post(GOOGLE_TOKEN_URL, data={
            'code':          code,
            'client_id':     CLIENT_ID,
            'client_secret': CLIENT_SECRET,
            'redirect_uri':  redirect_uri,
            'grant_type':    'authorization_code',
        }, timeout=10)
        token_data = token_resp.json()
    except Exception:
        return render_template('login_error.html',
                               heading='Sign-in failed',
                               message='Could not reach Google. Please try again.'), 503
    access_token = token_data.get('access_token')
    if not access_token:
        return 'Login failed: could not get access token.', 400

    try:
        user_resp = requests.get(
            GOOGLE_USERINFO_URL,
            headers={'Authorization': f'Bearer {access_token}'},
            timeout=10
        )
        user_info = user_resp.json()
    except Exception:
        return render_template('login_error.html',
                               heading='Sign-in failed',
                               message='Could not fetch your Google profile. Please try again.'), 503

    sub = user_info.get('sub')
    link = (session.get('app_auth') or {}).get('link_user')
    if link:
        # App link: attach this Google identity to the nonce's account. A Google-first
        # account is keyed by its sub, so only a non-Google account (discord:…) can
        # take one, via google_sub. Refuse if the sub already backs another account
        # (ponytail: no merge, since merge_profiles doesn't move event ownership).
        existing = link if ':' not in link else get_user_profile(link).get('google_sub')
        holder = (find_user_by_google_sub(sub) or {}).get('google_id') or (sub if user_exists(sub) else None)
        if (existing and existing != sub) or (holder and holder != link):
            session.pop('app_auth', None)
            return render_template('login_error.html', next='',
                heading='That Google account is already linked',
                message='This Google account is already linked to a different '
                        'Cardboard Party account.'), 400
        return _finish(link, link={'updates': {'google_sub': sub} if ':' in link else {}})

    session.permanent = True   # persist login across browser/app restarts
    session['user'] = {
        'id':      (find_user_by_google_sub(sub) or {}).get('google_id') or sub,
        'email':   user_info.get('email'),
        'name':    user_info.get('name'),
        'picture': user_info.get('picture'),
    }

    # Resolve any pending admin or co-organizer entry added by email before first sign-in
    _resolve_pending_admin(session['user'])
    resolve_pending_co_organizer(session['user']['email'], session['user']['id'])

    # Capture email + Google picture into the user directory, and refresh the
    # display name from Google on every login — Google is the source of truth
    # for display names (they're not editable in-app).
    profile = get_user_profile(session['user']['id'])
    google_pic = session['user'].get('picture', '')
    updates = {
        'email':          session['user']['email'],
        'google_picture': google_pic,
        'name':           session['user']['name'],
    }
    save_user_profile(session['user']['id'], updates)

    # The nav shows session['user']['picture']; use the custom avatar if set.
    session['user']['picture'] = effective_picture({**profile, **updates})
    return _finish(session['user']['id'])


def _resolve_account_for_discord(discord_id: str, email: str):
    """Find an existing account to link a Discord login into: by a numeric Discord
    ID already stored on a profile (e.g. from prior bot use), else by a verified
    matching email. Returns the account id (the users-doc id, which is a Google
    sub for Google accounts) or None to create a fresh Discord account."""
    by_discord = find_user_by_discord_id(str(discord_id))
    if by_discord:
        return by_discord['google_id']
    if email:
        by_email = find_user_by_email(email.strip())
        if by_email:
            return by_email['google_id']
    return None


@auth_bp.route('/discord/callback')
@limiter.limit('20 per minute')
def discord_callback():
    if not discord_login_enabled():
        return 'Discord login is not configured.', 503
    state = request.args.get('state')
    if not state or state != session.pop('oauth_state', None):
        return render_template('login_error.html'), 400
    code = request.args.get('code')
    if not code:
        return 'Login failed: no code received.', 400

    try:
        token_data = requests.post(DISCORD_TOKEN_URL, data={
            'client_id':     DISCORD_CLIENT_ID,
            'client_secret': DISCORD_CLIENT_SECRET,
            'grant_type':    'authorization_code',
            'code':          code,
            'redirect_uri':  url_for('auth.discord_callback', _external=True),
        }, headers={'Content-Type': 'application/x-www-form-urlencoded'}, timeout=10).json()
    except Exception:
        return render_template('login_error.html',
                               heading='Sign-in failed',
                               message='Could not reach Discord. Please try again.'), 503
    access_token = token_data.get('access_token')
    if not access_token:
        return 'Login failed: could not get access token.', 400

    try:
        du = requests.get(DISCORD_USER_URL,
                          headers={'Authorization': f'Bearer {access_token}'}, timeout=10).json()
    except Exception:
        return render_template('login_error.html',
                               heading='Sign-in failed',
                               message='Could not fetch your Discord profile. Please try again.'), 503
    discord_id = du.get('id')
    if not discord_id:
        return 'Login failed: could not read Discord profile.', 400
    username = du.get('username') or ''
    display  = du.get('global_name') or username or 'Player'
    email    = du.get('email') if du.get('verified') else None
    avatar   = (f"https://cdn.discordapp.com/avatars/{discord_id}/{du['avatar']}.png"
                if du.get('avatar') else '')

    # Link mode: attach this Discord to the signed-in account that started the flow
    # (rather than signing in / switching accounts). The captured handle becomes the
    # account's Discord handle — this is how handles get set now (no free-text edit).
    link_account = session.pop('oauth_link_account', None)
    if link_account:
        cur = get_current_user()
        # The app proves who is linking at /api/auth/token; the web needs the session.
        if not session.get('app_auth') and (not cur or cur['id'] != link_account):
            return render_template('login_error.html', next=''), 400
        did = str(discord_id)
        found = find_user_by_discord_id(did)
        other = found['google_id'] if (found and found['google_id'] != link_account) else None
        # If this Discord already backs a *different real* account, refuse — we
        # can't safely fold two claimed accounts together.
        if other and not other.startswith(('discord:', 'apple:')):
            return render_template('login_error.html', next='',
                heading='That Discord is already linked',
                message='This Discord account is already linked to a different '
                        'Cardboard Party account.'), 400
        # If it's an unclaimed Discord-only account (from a bot registration), merge
        # its event history into this account — this is how a bot-registered player
        # claims their past events after signing in with Google and linking Discord.
        updates = {'discord_id': did, 'discord': username}
        if avatar:
            updates['discord_picture'] = avatar
        link = {'merge': other, 'updates': updates}
        if session.get('app_auth'):
            return _finish(link_account, link=link)
        _apply_link(link_account, link)
        return _finish(link_account)

    # Link into an existing account if we recognise them, else make a new one.
    account_id = _resolve_account_for_discord(discord_id, email)
    if account_id is None:
        account_id = f'discord:{discord_id}'
    saved = get_user_profile(account_id)

    updates = {'discord_id': str(discord_id)}
    if username:
        updates['discord'] = username           # the captured @handle is authoritative
    if avatar:
        updates['discord_picture'] = avatar
    if email and not saved.get('email'):
        updates['email'] = email
    if not (saved.get('name') or '').strip():
        updates['name'] = display               # keep an existing (e.g. Google) name
    save_user_profile(account_id, updates)

    session.permanent = True   # persist login across browser/app restarts
    session['user'] = {
        'id':      account_id,
        'email':   saved.get('email') or email,
        'name':    saved.get('name') or display,
        'picture': '',
    }
    if session['user']['email']:
        _resolve_pending_admin(session['user'])
        resolve_pending_co_organizer(session['user']['email'], session['user']['id'])
    saved = get_user_profile(account_id)
    session['user']['picture'] = effective_picture(saved)
    return _finish(account_id)


# ── Sign in with Apple (#57) ─────────────────────────────────────────────────
# Apple answers with a cross-site form POST, so the SameSite=Lax session cookie is
# NOT sent to the callback. State, nonce and `next` ride in a separate signed,
# short-lived SameSite=None; Secure cookie instead.

def _apple_cookie_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.secret_key, salt='apple-oauth')


@auth_bp.route('/login/apple')
@limiter.limit('20 per minute')
def login_apple():
    if not apple_login_enabled():
        return 'Apple login is not configured.', 503
    state, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    nxt = request.args.get('next', '')
    params = {
        'client_id':     get_secret('APPLE_CLIENT_ID'),
        'redirect_uri':  url_for('auth.apple_callback', _external=True),
        'response_type': 'code',
        'response_mode': 'form_post',      # required by Apple when asking for name/email
        'scope':         'name email',
        'state':         state,
        'nonce':         nonce,
    }
    resp = redirect(f'{APPLE_AUTH_URL}?{urlencode(params)}')
    resp.set_cookie(APPLE_STATE_COOKIE,
                    _apple_cookie_serializer().dumps(
                        {'s': state, 'n': nonce, 'next': nxt if _is_safe_redirect(nxt) else None}),
                    max_age=600, secure=True, httponly=True, samesite='None')
    return resp


def _apple_client_secret(client_id: str) -> str:
    """Apple's client secret is a short-lived ES256 JWT signed with the .p8 key."""
    now = datetime.now(timezone.utc)
    return jwt.encode({'iss': get_secret('APPLE_TEAM_ID'), 'iat': now,
                       'exp': now + timedelta(minutes=5), 'aud': APPLE_ISSUER,
                       'sub': client_id},
                      get_secret('APPLE_PRIVATE_KEY'), algorithm='ES256',
                      headers={'kid': get_secret('APPLE_KEY_ID')})


def _apple_flag(value) -> bool:
    """Apple sends email_verified / is_private_email as bools or "true" strings."""
    return value is True or value == 'true'


def _resolve_account_for_apple(apple_id: str, email: str | None):
    """Existing account for an Apple login: by stored apple_id, else by a verified,
    non-relay email. Relay addresses (privaterelay.appleid.com) are per-app aliases,
    so they never auto-link. Returns the account id or None (create `apple:<sub>`)."""
    by_apple = find_user_by_apple_id(apple_id)
    if by_apple:
        return by_apple['google_id']
    if email:
        by_email = find_user_by_email(email)
        if by_email:
            return by_email['google_id']
    return None


def _apple_exchange(code: str, client_id: str, **extra) -> dict:
    """Swap an authorization code for Apple's tokens (raises if Apple is unreachable)."""
    return requests.post(APPLE_TOKEN_URL, data={
        'client_id': client_id, 'client_secret': _apple_client_secret(client_id),
        'grant_type': 'authorization_code', 'code': code, **extra}, timeout=10).json()


def _apple_claims(id_token: str, audience: str) -> dict:
    """Verify an Apple identity token's signature, audience, issuer and expiry."""
    return jwt.decode(id_token, _apple_jwks.get_signing_key_from_jwt(id_token).key,
                      algorithms=['RS256'], audience=audience, issuer=APPLE_ISSUER)


def _apple_identity(claims: dict, display: str, refresh_token: str | None, client_id: str) -> dict:
    """What an Apple sign-in knows about the person; also the pending_apple record."""
    raw_email = (claims.get('email') or '').strip()
    return {'sub': claims['sub'], 'email': raw_email,
            'verified': _apple_flag(claims.get('email_verified')),
            'relay': _apple_flag(claims.get('is_private_email')),
            'name': display, 'refresh_token': refresh_token or '', 'client_id': client_id}


def _apple_link_email(ident: dict) -> str | None:
    return ident['email'] if ident['email'] and ident['verified'] and not ident['relay'] else None


def _save_apple(account_id: str, ident: dict) -> dict:
    """Write the Apple identity onto account_id (creating it if new), resolve pending
    admin/co-organizer entries, and return the signed-in user dict."""
    profile = get_user_profile(account_id)
    updates = {'apple_id': ident['sub'],
               # Stored for #60 (revoke / S2S notifications); private: no API returns it.
               'apple_refresh_token': ident['refresh_token'] or profile.get('apple_refresh_token', ''),
               'apple_client_id': ident['client_id'],
               'apple_revoked': None}   # signing in again re-consents (#60)
    if ident['email'] and ident['verified'] and not profile.get('email'):
        updates['email'] = ident['email']
    if not (profile.get('name') or '').strip():
        updates['name'] = ident['name']
    save_user_profile(account_id, updates)
    user = {'id': account_id, 'email': profile.get('email') or updates.get('email'),
            'name': profile.get('name') or ident['name'], 'picture': ''}
    if user['email']:
        _resolve_pending_admin(user)
        resolve_pending_co_organizer(user['email'], account_id)
    user['picture'] = effective_picture(get_user_profile(account_id))
    return user


@auth_bp.route('/apple/callback', methods=['POST'])
@limiter.limit('20 per minute')
def apple_callback():
    if not apple_login_enabled():
        return 'Apple login is not configured.', 503
    try:
        saved_state = _apple_cookie_serializer().loads(
            request.cookies.get(APPLE_STATE_COOKIE, ''), max_age=600)
    except BadData:
        saved_state = None
    fail = render_template('login_error.html'), 400
    if not saved_state or not request.form.get('state') \
            or not hmac.compare_digest(request.form['state'], saved_state['s']):
        return fail
    code = request.form.get('code')
    if not code:
        return 'Login failed: no code received.', 400

    client_id = get_secret('APPLE_CLIENT_ID')
    try:
        token_data = _apple_exchange(code, client_id,
                                     redirect_uri=url_for('auth.apple_callback', _external=True))
    except Exception:
        return render_template('login_error.html', heading='Sign-in failed',
                               message='Could not reach Apple. Please try again.'), 503
    id_token = token_data.get('id_token')
    if not id_token:
        return 'Login failed: could not get id token.', 400
    try:
        claims = _apple_claims(id_token, client_id)
    except Exception:
        return fail
    if not hmac.compare_digest(str(claims.get('nonce', '')), saved_state['n']):
        return fail
    if not claims.get('sub'):
        return 'Login failed: could not read Apple profile.', 400

    # `user` (name, email) is sent only on a person's first authorization.
    try:
        name = (json.loads(request.form.get('user') or '{}').get('name') or {})
    except ValueError:
        name = {}
    display = ' '.join(filter(None, (name.get('firstName'), name.get('lastName')))).strip() or 'Player'
    ident = _apple_identity(claims, display, token_data.get('refresh_token'), client_id)
    account_id = _resolve_account_for_apple(ident['sub'], _apple_link_email(ident)) or f'apple:{ident["sub"]}'

    session.permanent = True
    session['user'] = _save_apple(account_id, ident)
    session['oauth_next'] = saved_state.get('next')
    resp = _finish(account_id)
    resp.delete_cookie(APPLE_STATE_COOKIE, secure=True, samesite='None')
    return resp


@auth_bp.route('/apple/notifications', methods=['POST'])
@limiter.limit('60 per minute')
def apple_notifications():
    """Apple's server-to-server events (#60). Body: {"payload": <JWS signed by Apple>},
    whose `events` claim (a JSON string) is {type, sub, email?, event_time}.
    Registered on the primary App ID, so aud is the bundle ID (or the web Services ID)."""
    try:
        claims = _apple_claims(str((request.get_json(silent=True) or {}).get('payload') or ''),
                               [APPLE_BUNDLE_ID, get_secret('APPLE_CLIENT_ID') or APPLE_BUNDLE_ID])
        ev = claims['events']
        ev = json.loads(ev) if isinstance(ev, str) else ev
        kind, sub = ev['type'], ev['sub']
    except Exception:
        return jsonify({'error': 'invalid payload'}), 400
    account = find_user_by_apple_id(sub)
    if not account:
        return jsonify({'ok': True})    # not ours (yet): nothing to update
    uid = account['google_id']
    if kind in ('email-disabled', 'email-enabled'):
        save_user_profile(uid, {'apple_email_disabled': kind == 'email-disabled'})
    elif kind in ('consent-revoked', 'account-delete'):
        save_user_profile(uid, {'apple_revoked': kind})
        delete_user_auth_tokens(uid)
    current_app.logger.info('Apple notification %s for %s', kind, uid)
    return jsonify({'ok': True})


@auth_bp.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return redirect('/')


@api_auth_bp.route('/logout', methods=['POST'])
def api_logout():
    """App sign-out: delete only the calling device's token."""
    token = _bearer_token()
    if token:
        delete_auth_token(hash_token(token))
        from db import delete_push_devices_where
        delete_push_devices_where('auth_token_hash', hash_token(token))   # #65
    session.clear()
    return jsonify({'ok': True})


@api_auth_bp.route('/token', methods=['POST'])
@limiter.limit('20 per minute')
def api_token():
    """Exchange an app sign-in code + its PKCE verifier for a bearer token. The code
    is consumed first, so a wrong verifier burns it too."""
    body = request.get_json(silent=True) or {}
    rec = _take_grant(str(body.get('code') or ''), 'code')
    verifier = str(body.get('code_verifier') or '')
    expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
    if not rec or not verifier or not hmac.compare_digest(expected, rec['challenge']):
        return jsonify({'error': 'invalid_grant'}), 400
    if rec.get('link') is not None:
        cur = get_current_user()
        if not cur or cur['id'] != rec['user_id']:
            return jsonify({'error': 'invalid_grant'}), 400
        _apply_link(rec['user_id'], rec['link'])
    return jsonify({'token': issue_token(rec['user_id'])})


@api_auth_bp.route('/link-start', methods=['POST'])
@limiter.limit('20 per minute')
@login_required
def api_link_start():
    """A signed-in app gets a 5-minute single-use nonce to link another provider via
    /auth/app/login/<provider>?link_nonce=…"""
    nonce = _grant('link', get_current_user()['id'], timedelta(minutes=5))
    return jsonify({'link_nonce': nonce, 'expires_in': 300})


APPLE_BUNDLE_ID = 'gg.cardboardparty.app'    # one bundle ID for every EAS profile (#21)
PENDING_APPLE_TTL = timedelta(minutes=10)


@api_auth_bp.route('/apple', methods=['POST'])
@limiter.limit('20 per minute')
def api_apple():
    """Native Sign in with Apple (#59). Body: identityToken, authorizationCode, fullName
    ({givenName, familyName}, first authorization only). Verifies the token for the
    bundle ID and exchanges the code for the refresh token. Same linking rules as the
    web: a known or auto-linkable account gets {token}; otherwise {pending_id} for the
    New here (/api/auth/apple/create) / I already have an account choice (#58).
    With a bearer token it links Apple to that account instead (#17 Q12)."""
    if not all(get_secret(n) for n in ('APPLE_TEAM_ID', 'APPLE_KEY_ID', 'APPLE_PRIVATE_KEY')):
        return jsonify({'error': 'Apple sign-in is not configured.'}), 503
    body = request.get_json(silent=True) or {}
    code = str(body.get('authorizationCode') or '')
    try:
        claims = _apple_claims(str(body.get('identityToken') or ''), APPLE_BUNDLE_ID)
    except Exception:
        claims = {}
    if not claims.get('sub') or not code:
        return jsonify({'error': 'invalid_token'}), 400
    try:
        token_data = _apple_exchange(code, APPLE_BUNDLE_ID)
    except Exception:
        return jsonify({'error': 'Could not reach Apple. Please try again.'}), 503
    try:   # the code must belong to the same Apple user as the identity token
        same_user = jwt.decode(token_data['id_token'],
                               options={'verify_signature': False})['sub'] == claims['sub']
    except Exception:
        same_user = False
    if not same_user:
        return jsonify({'error': 'invalid_grant'}), 400

    name = body.get('fullName') if isinstance(body.get('fullName'), dict) else {}
    display = ' '.join(filter(None, (str(name.get('givenName') or '').strip(),
                                     str(name.get('familyName') or '').strip()))) or 'Player'
    ident = _apple_identity(claims, display, token_data.get('refresh_token'), APPLE_BUNDLE_ID)

    if _bearer_token() is not None:
        cur = get_current_user()
        if not cur:
            return jsonify({'error': 'Not signed in.'}), 401
        holder = (find_user_by_apple_id(ident['sub']) or {}).get('google_id')
        mine = get_user_profile(cur['id']).get('apple_id')
        if (holder and holder != cur['id']) or (mine and mine != ident['sub']):
            return jsonify({'error': 'That Apple ID is already linked to a different account.'}), 409
        _save_apple(cur['id'], ident)
        return jsonify({'linked': True})

    account_id = _resolve_account_for_apple(ident['sub'], _apple_link_email(ident))
    if not account_id:
        pending = _grant('pending_apple', None, PENDING_APPLE_TTL, apple=ident)
        return jsonify({'pending_id': pending, 'expires_in': int(PENDING_APPLE_TTL.total_seconds())})
    _save_apple(account_id, ident)
    return jsonify({'token': issue_token(account_id)})


@api_auth_bp.route('/apple/create', methods=['POST'])
@limiter.limit('20 per minute')
def api_apple_create():
    """"New here": turn a pending Apple sign-in into its own `apple:<sub>` account."""
    rec = _take_grant(str((request.get_json(silent=True) or {}).get('pending_id') or ''), 'pending_apple')
    if not rec:
        return jsonify({'error': 'invalid_grant'}), 400
    ident = rec['apple']
    account_id = _resolve_account_for_apple(ident['sub'], None) or f'apple:{ident["sub"]}'
    _save_apple(account_id, ident)
    return jsonify({'token': issue_token(account_id)})


@auth_bp.route('/me')
def me():
    user = get_current_user()
    if not user:
        return jsonify({'signed_in': False})
    # Whether they already have a Discord handle on file, so the registration
    # form can skip asking for it again.
    from db import is_admin
    profile = get_user_profile(user['id'])
    # The session's picture is a login-time snapshot; another device may have
    # since changed or removed the avatar (and deleted its GCS object), so
    # refresh it from the profile, which every page hits via this endpoint.
    pic = effective_picture(profile)
    if 'user' in session and pic != user.get('picture'):
        session['user']['picture'] = pic
        session.modified = True
    return jsonify({'signed_in': True, 'user': user,
                    'is_admin': is_admin(user['id']),
                    'has_discord': bool((profile.get('discord') or '').strip()),
                    'discord_linked': bool(profile.get('discord_id')),
                    # Bare ids are Google accounts; discord:/apple: ones link Google via google_sub.
                    'google_linked': ':' not in user['id'] or bool(profile.get('google_sub')),
                    'discord_enabled': discord_login_enabled(),
                    'terms_accepted': _terms_ok(profile),
                    'terms_version': TERMS_VERSION})


def _resolve_pending_admin(user: dict):
    """
    When a user signs in, check if they were added as an admin by email
    (before their first sign-in). If so, replace the pending entry with
    their real Google ID.
    """
    admins = get_admins()
    pending_key = f"pending:{user['email'].lower()}"
    entry = next((a for a in admins if a['id'] == pending_key), None)
    if entry:
        remove_admin(pending_key)
        add_admin(user['id'], user['email'], user['name'])


_DEMO_USERNAME = re.compile(r'^demo-[a-z0-9-]{1,40}$')


@api_auth_bp.route('/demo', methods=['POST'])
@limiter.limit('5 per minute')
def api_demo():
    """App Reviewer sign-in (#25, #67): username + the DEMO_ACCOUNT_PASSWORD secret, for
    `demo: true` accounts only. App-only (no web page); 404 when the secret is unset."""
    secret = get_secret('DEMO_ACCOUNT_PASSWORD')
    if not secret:
        return jsonify({'error': 'Not found.'}), 404
    body = request.get_json(silent=True) or {}
    username = str(body.get('username') or '').strip().lower()
    ok = hmac.compare_digest(str(body.get('password') or '').encode(), secret.encode())
    profile = get_user_profile(username) if ok and _DEMO_USERNAME.match(username) else None
    if not (profile or {}).get('demo'):
        return jsonify({'error': 'Wrong username or password.'}), 401
    return jsonify({'token': issue_token(username)})
