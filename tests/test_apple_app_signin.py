"""Native Sign in with Apple (#59): POST /api/auth/apple and /api/auth/apple/create.
Apple's token endpoint and JWKS are mocked, as in test_apple_signin.py."""
import time
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa

import routes.auth as auth

BUNDLE = 'gg.cardboardparty.app'
RSA_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
EC_PEM = ec.generate_private_key(ec.SECP256R1()).private_bytes(
    serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption()).decode()
SECRETS = {'APPLE_TEAM_ID': 'TEAM123456', 'APPLE_KEY_ID': 'KEY1234567', 'APPLE_PRIVATE_KEY': EC_PEM}
REFRESH = 'r.secret-refresh-token'


@pytest.fixture()
def users(monkeypatch, token_store):
    store = {'g-1': {'name': 'Gail', 'email': 'gail@example.com'}}
    grants = {}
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
    monkeypatch.setattr(auth, 'save_auth_grant', lambda h, d: grants.__setitem__(h, d))
    monkeypatch.setattr(auth, 'consume_auth_grant', lambda h: grants.pop(h, None))
    monkeypatch.setattr(auth, '_apple_jwks', SimpleNamespace(
        get_signing_key_from_jwt=lambda t: SimpleNamespace(key=RSA_KEY.public_key())))
    return store


def _tok(key=RSA_KEY, **claims):
    return jwt.encode({'iss': auth.APPLE_ISSUER, 'aud': BUNDLE, 'exp': int(time.time()) + 300,
                       'sub': 'apple-sub-1', **claims}, key, algorithm='RS256')


def _signin(client, exchange_sub='apple-sub-1', headers=None, **claims):
    resp = MagicMock(json=MagicMock(return_value={
        'id_token': _tok(sub=exchange_sub), 'refresh_token': REFRESH}))
    with patch('routes.auth.requests.post', return_value=resp) as post:
        r = client.post('/api/auth/apple', headers=headers or {}, json={
            'identityToken': _tok(**claims), 'authorizationCode': 'c',
            'fullName': {'givenName': 'Ann', 'familyName': 'Apple'}})
    return r, post


def _user_for(token_store, token):
    return token_store[auth.hash_token(token)]['user_id']


def test_new_user_gets_pending_then_create(client, users, token_store):
    r, post = _signin(client, email='ann@privaterelay.appleid.com', email_verified=True)
    assert r.status_code == 200 and 'token' not in r.json and r.json['expires_in'] == 600
    # native exchange: bundle ID as client_id, no redirect_uri, secret signed for the bundle
    data = post.call_args.kwargs['data']
    assert data['client_id'] == BUNDLE and 'redirect_uri' not in data
    assert jwt.decode(data['client_secret'], options={'verify_signature': False})['sub'] == BUNDLE
    assert 'apple:apple-sub-1' not in users       # nothing created before the choice

    c = client.post('/api/auth/apple/create', json={'pending_id': r.json['pending_id']})
    assert c.status_code == 200
    assert _user_for(token_store, c.json['token']) == 'apple:apple-sub-1'
    p = users['apple:apple-sub-1']
    assert p['name'] == 'Ann Apple' and p['apple_id'] == 'apple-sub-1'
    assert p['apple_refresh_token'] == REFRESH and p['apple_client_id'] == BUNDLE
    assert REFRESH not in r.get_data(as_text=True) + c.get_data(as_text=True)
    # single use
    assert client.post('/api/auth/apple/create',
                       json={'pending_id': r.json['pending_id']}).status_code == 400


def test_verified_email_auto_links(client, users, token_store):
    r, _ = _signin(client, email='GAIL@example.com', email_verified='true')
    assert r.status_code == 200 and _user_for(token_store, r.json['token']) == 'g-1'
    assert users['g-1']['apple_id'] == 'apple-sub-1' and users['g-1']['name'] == 'Gail'
    assert users['g-1']['apple_refresh_token'] == REFRESH
    assert REFRESH not in r.get_data(as_text=True)


def test_unverified_email_does_not_link(client, users):
    r, _ = _signin(client, email='gail@example.com', email_verified='false')
    assert 'pending_id' in r.json and 'apple_id' not in users['g-1']


def test_known_apple_id_signs_in(client, users, token_store):
    users['g-1']['apple_id'] = 'apple-sub-1'
    r, _ = _signin(client)
    assert _user_for(token_store, r.json['token']) == 'g-1'


@pytest.mark.parametrize('claims', [
    {'aud': 'gg.cardboardparty.web'},              # foreign audience (the web Services ID)
    {'aud': 'com.someone.else'},
    {'iss': 'https://evil.example'},
    {'exp': int(time.time()) - 10},
    {'key': rsa.generate_private_key(public_exponent=65537, key_size=2048)},   # bad signature
])
def test_bad_identity_token_rejected(client, users, claims):
    r, post = _signin(client, **claims)
    assert r.status_code == 400 and not post.called


def test_code_for_other_user_rejected(client, users):
    r, _ = _signin(client, exchange_sub='someone-else')
    assert r.status_code == 400


def test_missing_fields_rejected(client, users):
    assert client.post('/api/auth/apple', json={}).status_code == 400


def test_not_configured(client, users, monkeypatch):
    monkeypatch.setattr(auth, 'get_secret', lambda n: '')
    r, _ = _signin(client)
    assert r.status_code == 503


def test_bad_pending_id(client, users):
    assert client.post('/api/auth/apple/create', json={'pending_id': 'nope'}).status_code == 400


def test_bearer_links_apple(client, users, token_store):
    token = auth.issue_token('g-1')
    r, _ = _signin(client, headers={'Authorization': f'Bearer {token}'})
    assert r.status_code == 200 and r.json == {'linked': True}
    assert users['g-1']['apple_id'] == 'apple-sub-1'
    assert users['g-1']['apple_refresh_token'] == REFRESH


def test_bearer_link_conflict(client, users, token_store):
    users['other'] = {'name': 'O', 'apple_id': 'apple-sub-1'}
    token = auth.issue_token('g-1')
    r, _ = _signin(client, headers={'Authorization': f'Bearer {token}'})
    assert r.status_code == 409 and 'apple_id' not in users['g-1']


def test_bad_bearer_rejected(client, users):
    r, _ = _signin(client, headers={'Authorization': 'Bearer junk'})
    assert r.status_code == 401
