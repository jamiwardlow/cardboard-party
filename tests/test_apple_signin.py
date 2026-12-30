"""Sign in with Apple on the web (#57). Apple's token endpoint and JWKS are mocked."""
import json
import time
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlparse

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa

import routes.auth as auth

CLIENT_ID = 'gg.cardboardparty.web'
RSA_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
EC_PEM = ec.generate_private_key(ec.SECP256R1()).private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption()).decode()
SECRETS = {'APPLE_CLIENT_ID': CLIENT_ID, 'APPLE_TEAM_ID': 'TEAM123456',
           'APPLE_KEY_ID': 'KEY1234567', 'APPLE_PRIVATE_KEY': EC_PEM}
REFRESH = 'r.secret-refresh-token'


@pytest.fixture()
def users(monkeypatch):
    store = {'g-1': {'name': 'Gail', 'email': 'gail@example.com'}}
    monkeypatch.setattr(auth, 'get_secret', lambda n: SECRETS.get(n, ''))
    monkeypatch.setattr(auth, 'get_user_profile', lambda uid: dict(store.get(uid, {})))
    monkeypatch.setattr(auth, 'save_user_profile', lambda uid, d: store.setdefault(uid, {}).update(d))
    monkeypatch.setattr(auth, 'user_exists', lambda uid: uid in store)
    monkeypatch.setattr(auth, 'find_user_by_apple_id', lambda a: next(
        ({**p, 'google_id': u} for u, p in store.items() if p.get('apple_id') == a), None))
    monkeypatch.setattr(auth, 'find_user_by_email', lambda e: next(
        ({**p, 'google_id': u} for u, p in store.items()
         if (p.get('email') or '').lower() == e.lower()), None))
    monkeypatch.setattr(auth, 'get_admins', lambda: [])
    monkeypatch.setattr(auth, 'resolve_pending_co_organizer', lambda *a: None)
    monkeypatch.setattr(auth, '_apple_jwks', SimpleNamespace(
        get_signing_key_from_jwt=lambda t: SimpleNamespace(key=RSA_KEY.public_key())))
    return store


def _login(client, **claims):
    """Start at /auth/login/apple, then play Apple's form_post back to the callback."""
    r = client.get('/auth/login/apple?next=/events/x')
    assert r.status_code == 302 and r.location.startswith(auth.APPLE_AUTH_URL)
    q = parse_qs(urlparse(r.location).query)
    cookie = r.headers['Set-Cookie']
    assert 'SameSite=None' in cookie and 'Secure' in cookie
    id_token = jwt.encode({'iss': auth.APPLE_ISSUER, 'aud': CLIENT_ID, 'exp': int(time.time()) + 300,
                           'sub': 'apple-sub-1', 'nonce': q['nonce'][0], **claims},
                          RSA_KEY, algorithm='RS256')
    token_resp = MagicMock(json=MagicMock(return_value={'id_token': id_token, 'refresh_token': REFRESH}))
    with patch('routes.auth.requests.post', return_value=token_resp) as post:
        resp = client.post('/auth/apple/callback',
                           data={'state': q['state'][0], 'code': 'c',
                                 'user': json.dumps({'name': {'firstName': 'Ann', 'lastName': 'Apple'}})})
    return resp, post


def test_new_account(client, users):
    resp, post = _login(client, email='ann@example.com', email_verified='true')
    assert resp.status_code == 302 and resp.location.endswith('/events/x')
    p = users['apple:apple-sub-1']
    assert p['name'] == 'Ann Apple' and p['apple_id'] == 'apple-sub-1'
    assert p['apple_refresh_token'] == REFRESH and p['apple_client_id'] == CLIENT_ID
    # client secret sent to Apple is an ES256 JWT carrying team/key/client
    sent = post.call_args.kwargs['data']['client_secret']
    assert jwt.get_unverified_header(sent)['kid'] == 'KEY1234567'
    assert jwt.decode(sent, options={'verify_signature': False})['iss'] == 'TEAM123456'
    with client.session_transaction() as s:
        assert s['user']['id'] == 'apple:apple-sub-1'


def test_missing_name_falls_back_to_player(client, users):
    r = client.get('/auth/login/apple')
    q = parse_qs(urlparse(r.location).query)
    tok = jwt.encode({'iss': auth.APPLE_ISSUER, 'aud': CLIENT_ID, 'exp': int(time.time()) + 300,
                      'sub': 's2', 'nonce': q['nonce'][0]}, RSA_KEY, algorithm='RS256')
    with patch('routes.auth.requests.post', return_value=MagicMock(json=lambda: {'id_token': tok})):
        client.post('/auth/apple/callback', data={'state': q['state'][0], 'code': 'c'})
    assert users['apple:s2']['name'] == 'Player'


def test_verified_email_auto_links(client, users):
    resp, _ = _login(client, email='Gail@example.com', email_verified=True, is_private_email='false')
    assert resp.status_code == 302
    assert users['g-1']['apple_id'] == 'apple-sub-1' and 'apple:apple-sub-1' not in users
    with client.session_transaction() as s:
        assert s['user']['id'] == 'g-1'
    # next time the stored apple_id finds the account even if the email changed
    assert auth._resolve_account_for_apple('apple-sub-1', None) == 'g-1'


@pytest.mark.parametrize('claims', [
    {'email': 'gail@example.com', 'email_verified': 'true', 'is_private_email': 'true'},
    {'email': 'gail@example.com', 'email_verified': 'false'},
])
def test_relay_or_unverified_email_not_linked(client, users, claims):
    _login(client, **claims)
    assert 'apple_id' not in users['g-1'] and 'apple:apple-sub-1' in users


def test_bad_state_rejected(client, users):
    client.get('/auth/login/apple')
    assert client.post('/auth/apple/callback', data={'state': 'nope', 'code': 'c'}).status_code == 400
    assert client.post('/auth/apple/callback', data={'state': 'x', 'code': 'c'}).status_code == 400


def test_wrong_nonce_rejected(client, users):
    resp, _ = _login(client, nonce='attacker')
    assert resp.status_code == 400 and 'apple:apple-sub-1' not in users


def test_refresh_token_never_in_responses(client, users, monkeypatch):
    monkeypatch.setattr('db.is_admin', lambda uid: False)
    _login(client, email='ann@example.com', email_verified='true')
    for path in ('/auth/me', '/auth/login'):
        assert REFRESH not in client.get(path).get_data(as_text=True)


def test_chooser_shows_apple_only_when_configured(client, users, monkeypatch):
    assert 'Continue with Apple' in client.get('/auth/login').get_data(as_text=True)
    monkeypatch.setattr(auth, 'get_secret', lambda n: '')
    assert 'Continue with Apple' not in client.get('/auth/login').get_data(as_text=True)
    assert client.get('/auth/login/apple').status_code == 503
