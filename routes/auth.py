"""
Google OAuth2 authentication routes.

Flow:
  /auth/login  → redirects to Google consent screen
  /auth/callback → exchanges code for token, stores user in session
  /auth/logout → clears session
"""

import hashlib
import os
import secrets
import requests
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode, urljoin, urlparse
from flask import (Blueprint, redirect, request, session,
                   url_for, jsonify, current_app, render_template)
from db import (get_admins, add_admin, remove_admin,
                get_user_profile, save_user_profile,
                find_user_by_discord_id, find_user_by_email,
                resolve_pending_co_organizer, merge_profiles, user_exists,
                get_auth_token, save_auth_token, delete_auth_token)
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


TOKEN_TTL = timedelta(days=90)          # sliding: from last use
_TOUCH_EVERY = timedelta(hours=1)       # ponytail: last_used written at most hourly, so expiry slides in 1h steps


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
            'picture': (profile.get('avatar_url') or profile.get('google_picture')
                        or profile.get('discord_picture') or '')}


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


def _begin_oauth(next_target: str) -> str:
    """Common start for any provider: mint+store a CSRF state nonce and stash a
    safe post-login destination. Returns the state to send to the provider."""
    state = secrets.token_urlsafe(32)
    session['oauth_state'] = state
    session['oauth_next'] = next_target if _is_safe_redirect(next_target) else None
    return state


@auth_bp.route('/login')
def login():
    """Provider chooser. Everything links here; it offers Google (and Discord, when
    configured), preserving the post-login `next` destination."""
    return render_template('login.html',
                           next=request.args.get('next', ''),
                           discord_enabled=discord_login_enabled())


@auth_bp.route('/login/google')
@limiter.limit('20 per minute')
def login_google():
    state = _begin_oauth(request.args.get('next', ''))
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
    session['oauth_link_account'] = get_current_user()['id'] if linking else None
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

    session.permanent = True   # persist login across browser/app restarts
    session['user'] = {
        'id':      user_info.get('sub'),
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
    session['user']['picture'] = profile.get('avatar_url') or google_pic

    next_url = session.pop('oauth_next', None) or url_for('events.index')
    return redirect(next_url)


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
        if not cur or cur['id'] != link_account:
            return render_template('login_error.html', next=''), 400
        did = str(discord_id)
        found = find_user_by_discord_id(did)
        other = found['google_id'] if (found and found['google_id'] != link_account) else None
        # If this Discord already backs a *different real* account, refuse — we
        # can't safely fold two claimed accounts together.
        if other and not other.startswith('discord:'):
            return render_template('login_error.html', next='',
                heading='That Discord is already linked',
                message='This Discord account is already linked to a different '
                        'Cardboard Party account.'), 400
        # If it's an unclaimed Discord-only account (from a bot registration), merge
        # its event history into this account — this is how a bot-registered player
        # claims their past events after signing in with Google and linking Discord.
        if other:
            merge_profiles(other, link_account)
        updates = {'discord_id': did, 'discord': username}
        if avatar:
            updates['discord_picture'] = avatar
        save_user_profile(link_account, updates)
        next_url = session.pop('oauth_next', None) or url_for('events.index')
        return redirect(next_url)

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
    session['user']['picture'] = (saved.get('avatar_url') or saved.get('google_picture')
                                  or saved.get('discord_picture') or '')

    next_url = session.pop('oauth_next', None) or url_for('events.index')
    return redirect(next_url)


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
    session.clear()
    return jsonify({'ok': True})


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
    pic = (profile.get('avatar_url') or profile.get('google_picture')
           or profile.get('discord_picture') or '')
    if 'user' in session and pic != user.get('picture'):
        session['user']['picture'] = pic
        session.modified = True
    return jsonify({'signed_in': True, 'user': user,
                    'is_admin': is_admin(user['id']),
                    'has_discord': bool((profile.get('discord') or '').strip()),
                    'discord_linked': bool(profile.get('discord_id')),
                    'discord_enabled': discord_login_enabled()})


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
