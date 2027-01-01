"""Apple server-to-server notifications (#60): POST /auth/apple/notifications.
Apple's JWKS is mocked with a local RSA key, as in test_apple_app_signin.py."""
import json
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

import routes.auth as auth

KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
URL = '/auth/apple/notifications'


@pytest.fixture()
def users(monkeypatch, token_store):
    store = {'g-1': {'name': 'Gail', 'apple_id': 'apple-sub-1'}, 'g-2': {'name': 'Other'}}
    monkeypatch.setattr(auth, 'get_secret', lambda n: 'gg.cardboardparty.web' if n == 'APPLE_CLIENT_ID' else '')
    monkeypatch.setattr(auth, 'get_user_profile', lambda uid: dict(store.get(uid, {})))
    monkeypatch.setattr(auth, 'save_user_profile', lambda uid, d: store.setdefault(uid, {}).update(d))
    monkeypatch.setattr(auth, 'find_user_by_apple_id', lambda a: next(
        ({**p, 'google_id': u} for u, p in store.items() if p.get('apple_id') == a), None))
    monkeypatch.setattr(auth, 'delete_user_auth_tokens', lambda uid: [
        token_store.pop(h) for h, r in list(token_store.items()) if r['user_id'] == uid])
    monkeypatch.setattr(auth, '_apple_jwks', SimpleNamespace(
        get_signing_key_from_jwt=lambda t: SimpleNamespace(key=KEY.public_key())))
    return store


def _payload(kind, key=KEY, sub='apple-sub-1', **claims):
    events = json.dumps({'type': kind, 'sub': sub, 'event_time': 1})
    return jwt.encode({'iss': auth.APPLE_ISSUER, 'aud': auth.APPLE_BUNDLE_ID, 'iat': int(time.time()),
                       'exp': int(time.time()) + 300, 'jti': 'j', 'events': events, **claims},
                      key, algorithm='RS256')


def _post(client, payload):
    return client.post(URL, json={'payload': payload})


def test_email_disabled_then_enabled_toggles_flag(client, users):
    assert _post(client, _payload('email-disabled')).status_code == 200
    assert users['g-1']['apple_email_disabled'] is True
    assert _post(client, _payload('email-enabled')).status_code == 200
    assert users['g-1']['apple_email_disabled'] is False


@pytest.mark.parametrize('kind', ['consent-revoked', 'account-delete'])
def test_revoke_flags_user_and_drops_only_their_tokens(client, users, token_store, kind):
    mine = [auth.issue_token('g-1'), auth.issue_token('g-1')]
    theirs = auth.issue_token('g-2')
    assert _post(client, _payload(kind)).status_code == 200
    assert users['g-1']['apple_revoked'] == kind
    assert all(auth.hash_token(t) not in token_store for t in mine)
    assert auth.hash_token(theirs) in token_store
    r = client.get('/auth/me', headers={'Authorization': f'Bearer {mine[0]}'})
    assert r.json['signed_in'] is False


def test_web_services_id_audience_accepted(client, users):
    assert _post(client, _payload('email-disabled', aud='gg.cardboardparty.web')).status_code == 200
    assert users['g-1']['apple_email_disabled'] is True


def test_unknown_apple_user_is_ignored(client, users):
    assert _post(client, _payload('consent-revoked', sub='nobody')).status_code == 200
    assert all('apple_revoked' not in p for p in users.values())


@pytest.mark.parametrize('payload', [
    _payload('consent-revoked', key=rsa.generate_private_key(public_exponent=65537, key_size=2048)),
    _payload('consent-revoked', aud='someone.else'),
    _payload('consent-revoked', iss='https://evil.example'),
    _payload('consent-revoked', exp=int(time.time()) - 10),
    jwt.encode({'iss': auth.APPLE_ISSUER, 'aud': auth.APPLE_BUNDLE_ID,
                'events': json.dumps({'type': 'consent-revoked', 'sub': 'apple-sub-1'})},
               None, algorithm='none'),
    'not-a-jwt',
    None,
], ids=['bad-signature', 'wrong-aud', 'wrong-iss', 'expired', 'unsigned', 'garbage', 'missing'])
def test_invalid_payload_rejected(client, users, token_store, payload):
    tok = auth.issue_token('g-1')
    assert _post(client, payload).status_code == 400
    assert 'apple_revoked' not in users['g-1']
    assert auth.hash_token(tok) in token_store
