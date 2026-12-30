"""App sign-in via ASWebAuthenticationSession + one-time code (#48).
Providers are mocked at the HTTP boundary (requests.post / requests.get)."""
import base64
import hashlib
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

import pytest

import routes.auth as auth

VERIFIER = 'v' * 64
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b'=').decode()


@pytest.fixture()
def stores(monkeypatch, token_store):
    """In-memory auth_grants and users collections."""
    grants, users = {}, {'test_uid': {'name': 'Test User'}}
    monkeypatch.setattr(auth, 'save_auth_grant', lambda h, d: grants.__setitem__(h, d))
    monkeypatch.setattr(auth, 'consume_auth_grant', lambda h: grants.pop(h, None))
    monkeypatch.setattr(auth, 'get_user_profile', lambda uid: dict(users.get(uid, {})))
    monkeypatch.setattr(auth, 'save_user_profile',
                        lambda uid, d: users.setdefault(uid, {}).update(d))
    monkeypatch.setattr(auth, 'user_exists', lambda uid: uid in users)
    monkeypatch.setattr(auth, 'find_user_by_google_sub', lambda sub: next(
        ({**p, 'google_id': uid} for uid, p in users.items() if p.get('google_sub') == sub), None))
    monkeypatch.setattr(auth, 'find_user_by_discord_id', lambda did: next(
        ({**p, 'google_id': uid} for uid, p in users.items() if p.get('discord_id') == did), None))
    monkeypatch.setattr(auth, 'find_user_by_email', lambda e: None)
    monkeypatch.setattr(auth, 'get_admins', lambda: [])
    monkeypatch.setattr(auth, 'resolve_pending_co_organizer', lambda *a: None)
    monkeypatch.setattr(auth, 'DISCORD_CLIENT_ID', 'dcid')
    monkeypatch.setattr(auth, 'DISCORD_CLIENT_SECRET', 'dsecret')
    return {'grants': grants, 'users': users, 'tokens': token_store}


def _json(data):
    return MagicMock(json=MagicMock(return_value=data))


GOOGLE_USER = {'sub': 'g-123', 'email': 'a@example.com', 'name': 'Ann', 'picture': ''}
DISCORD_USER = {'id': '999', 'username': 'ann', 'global_name': 'Ann', 'verified': False}


def _provider_round_trip(client, provider, query):
    """Start the app flow, then play the provider's redirect back to our callback."""
    r = client.get(f'/auth/app/login/{provider}?{query}')
    assert r.status_code == 302, r.data
    state = parse_qs(urlparse(r.location).query)['state'][0]
    callback = '/auth/callback' if provider == 'google' else '/auth/discord/callback'
    user = GOOGLE_USER if provider == 'google' else DISCORD_USER
    with patch('routes.auth.requests.post', return_value=_json({'access_token': 'at'})), \
         patch('routes.auth.requests.get', return_value=_json(user)):
        return client.get(f'{callback}?state={state}&code=provider-code')


def _app_code(resp):
    assert resp.status_code == 302, resp.data
    loc = urlparse(resp.location)
    assert (loc.scheme, loc.netloc) == ('cardboardparty', 'auth')
    return parse_qs(loc.query)['code'][0]


def _exchange(client, code, verifier=VERIFIER, token=None):
    headers = {'Authorization': f'Bearer {token}'} if token else {}
    return client.post('/api/auth/token', json={'code': code, 'code_verifier': verifier}, headers=headers)


def _token_user(stores, token):
    return stores['tokens'][auth.hash_token(token)]['user_id']


@pytest.mark.parametrize('provider, account', [('google', 'g-123'), ('discord', 'discord:999')])
def test_sign_in_returns_token_for_web_account(client, stores, provider, account):
    code = _app_code(_provider_round_trip(client, provider, f'code_challenge={CHALLENGE}'))
    r = _exchange(client, code)
    assert r.status_code == 200
    assert _token_user(stores, r.get_json()['token']) == account


def test_replayed_code_is_rejected(client, stores):
    code = _app_code(_provider_round_trip(client, 'google', f'code_challenge={CHALLENGE}'))
    assert _exchange(client, code).status_code == 200
    r = _exchange(client, code)
    assert r.status_code == 400 and 'token' not in r.get_json()
    assert len(stores['tokens']) == 1


def test_expired_code_is_rejected(client, stores):
    code = _app_code(_provider_round_trip(client, 'google', f'code_challenge={CHALLENGE}'))
    stores['grants'][auth.hash_token(code)]['expires'] = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert _exchange(client, code).status_code == 400
    assert not stores['tokens']


def test_code_lives_60_seconds(client, stores):
    code = _app_code(_provider_round_trip(client, 'google', f'code_challenge={CHALLENGE}'))
    left = stores['grants'][auth.hash_token(code)]['expires'] - datetime.now(timezone.utc)
    assert timedelta(seconds=55) < left <= timedelta(seconds=60)


def test_bad_verifier_is_rejected_and_burns_code(client, stores):
    code = _app_code(_provider_round_trip(client, 'google', f'code_challenge={CHALLENGE}'))
    assert _exchange(client, code, verifier='w' * 64).status_code == 400
    assert _exchange(client, code).status_code == 400
    assert not stores['tokens']


def test_missing_challenge_is_rejected(client, stores):
    assert client.get('/auth/app/login/google').status_code == 400


def test_unknown_provider_is_404(client, stores):
    assert client.get(f'/auth/app/login/myspace?code_challenge={CHALLENGE}').status_code == 404


def test_web_login_after_abandoned_app_login_stays_on_web(client, stores):
    client.get(f'/auth/app/login/google?code_challenge={CHALLENGE}')
    r = client.get('/auth/login/google')
    state = parse_qs(urlparse(r.location).query)['state'][0]
    with patch('routes.auth.requests.post', return_value=_json({'access_token': 'at'})), \
         patch('routes.auth.requests.get', return_value=_json(GOOGLE_USER)):
        r = client.get(f'/auth/callback?state={state}&code=x')
    assert not r.location.startswith('cardboardparty:')


# ── Linking from the signed-in app ──────────────────────────────────────────

def _link_nonce(bearer_client):
    r = bearer_client.post('/api/auth/link-start')
    assert r.status_code == 200
    return r.get_json()['link_nonce']


def test_link_start_nonce_is_five_minute_single_use(bearer_client, stores):
    nonce = _link_nonce(bearer_client)
    rec = stores['grants'][auth.hash_token(nonce)]
    assert rec['user_id'] == 'test_uid'
    left = rec['expires'] - datetime.now(timezone.utc)
    assert timedelta(minutes=4, seconds=55) < left <= timedelta(minutes=5)
    q = f'code_challenge={CHALLENGE}&link_nonce={nonce}'
    assert bearer_client.get(f'/auth/app/login/discord?{q}').status_code == 302
    assert bearer_client.get(f'/auth/app/login/discord?{q}').status_code == 400


def test_link_start_requires_sign_in(client, stores):
    assert client.post('/api/auth/link-start').status_code == 302   # login_required redirects


def test_expired_link_nonce_is_rejected(bearer_client, stores):
    nonce = _link_nonce(bearer_client)
    stores['grants'][auth.hash_token(nonce)]['expires'] = datetime.now(timezone.utc) - timedelta(seconds=1)
    q = f'code_challenge={CHALLENGE}&link_nonce={nonce}'
    assert bearer_client.get(f'/auth/app/login/discord?{q}').status_code == 400


def test_link_discord_attaches_to_calling_account(bearer_client, stores):
    nonce = _link_nonce(bearer_client)
    app = bearer_client.application.test_client()       # the auth browser: no bearer, no cookie
    code = _app_code(_provider_round_trip(app, 'discord', f'code_challenge={CHALLENGE}&link_nonce={nonce}'))
    assert 'discord_id' not in stores['users']['test_uid']   # applied at exchange, not callback
    r = bearer_client.post('/api/auth/token', json={'code': code, 'code_verifier': VERIFIER})
    assert _token_user(stores, r.get_json()['token']) == 'test_uid'
    assert stores['users']['test_uid']['discord_id'] == '999'


def test_link_nonce_sent_to_someone_else_links_nothing(bearer_client, stores):
    """Link CSRF: an attacker's nonce completed by a victim must not attach the
    victim's Discord to the attacker. The victim's app can't exchange without the
    attacker's bearer (and verifier), so the link is never written."""
    nonce = _link_nonce(bearer_client)                     # attacker = test_uid
    victim = bearer_client.application.test_client()
    code = _app_code(_provider_round_trip(victim, 'discord', f'code_challenge={CHALLENGE}&link_nonce={nonce}'))
    assert _exchange(victim, code).status_code == 400
    assert 'discord_id' not in stores['users']['test_uid']


def _discord_account_nonce(client, stores):
    """(link nonce, bearer) for a Discord-first account (Google-first ones are keyed by their sub)."""
    stores['users']['discord:777'] = {'name': 'Dee'}
    with client.application.test_request_context():
        token = auth.issue_token('discord:777')
    r = client.post('/api/auth/link-start', headers={'Authorization': f'Bearer {token}'})
    return r.get_json()['link_nonce'], token


def test_link_google_attaches_to_calling_account(client, stores):
    nonce, token = _discord_account_nonce(client, stores)
    code = _app_code(_provider_round_trip(client, 'google', f'code_challenge={CHALLENGE}&link_nonce={nonce}'))
    assert _token_user(stores, _exchange(client, code, token=token).get_json()['token']) == 'discord:777'
    assert stores['users']['discord:777']['google_sub'] == 'g-123'
    # Later Google sign-ins land on the linked account, not a new g-123 one.
    code = _app_code(_provider_round_trip(client, 'google', f'code_challenge={CHALLENGE}'))
    assert _token_user(stores, _exchange(client, code).get_json()['token']) == 'discord:777'
    assert 'g-123' not in stores['users']


def test_link_google_refuses_a_different_existing_google_account(client, stores):
    stores['users']['g-123'] = {'name': 'Ann'}
    nonce, _ = _discord_account_nonce(client, stores)
    r = _provider_round_trip(client, 'google', f'code_challenge={CHALLENGE}&link_nonce={nonce}')
    assert r.status_code == 400
    assert 'google_sub' not in stores['users']['discord:777']


def test_link_google_to_a_google_account_is_refused(bearer_client, stores):
    stores['users']['g-555'] = {'name': 'Gee'}
    with bearer_client.application.test_request_context():
        token = auth.issue_token('g-555')
    nonce = bearer_client.post('/api/auth/link-start',
                               headers={'Authorization': f'Bearer {token}'}).get_json()['link_nonce']
    app = bearer_client.application.test_client()
    assert _provider_round_trip(app, 'google', f'code_challenge={CHALLENGE}&link_nonce={nonce}').status_code == 400
