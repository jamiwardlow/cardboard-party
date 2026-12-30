"""Bearer-token auth for the iOS app (#47), alongside cookie sessions."""
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import routes.auth as auth

PROBE = '/auth/me'


def _protected(client):
    # GET /api/profile: a cheap @login_required JSON route to probe auth with.
    with patch('routes.events.get_user_profile', return_value={'name': 'Test User'}):
        return client.get('/api/profile')


def test_valid_token_signs_in(bearer_client, token_store):
    with patch('db.is_admin', return_value=False):
        d = bearer_client.get(PROBE).get_json()
    assert d['signed_in'] and d['user']['id'] == 'test_uid'
    assert d['user']['name'] == 'Test User'


def test_token_stored_only_as_hash(bearer_client, token_store):
    [(key, rec)] = token_store.items()
    assert bearer_client.token not in key and bearer_client.token not in rec.values()
    assert key == auth.hash_token(bearer_client.token)
    assert rec['user_id'] == 'test_uid' and rec['created'] and rec['last_used']


def test_unknown_token_is_401(bearer_client):
    bearer_client.environ_base['HTTP_AUTHORIZATION'] = 'Bearer nope'
    assert _protected(bearer_client).status_code == 401


def test_expired_token_is_401(bearer_client, token_store):
    rec = token_store[auth.hash_token(bearer_client.token)]
    rec['last_used'] = datetime.now(timezone.utc) - timedelta(days=91)
    assert _protected(bearer_client).status_code == 401


def test_use_slides_expiry(bearer_client, token_store):
    rec = token_store[auth.hash_token(bearer_client.token)]
    rec['last_used'] = datetime.now(timezone.utc) - timedelta(days=89)
    assert _protected(bearer_client).status_code != 401
    assert datetime.now(timezone.utc) - rec['last_used'] < timedelta(minutes=1)


def test_deleted_account_token_is_401(bearer_client, monkeypatch):
    monkeypatch.setattr(auth, 'get_user_profile', lambda uid: {})
    assert _protected(bearer_client).status_code == 401


def test_deleted_account_cookie_is_401(auth_client, monkeypatch):
    monkeypatch.setattr(auth, 'user_exists', lambda uid: False)
    assert _protected(auth_client).status_code == 401


def test_live_cookie_unchanged(auth_client):
    assert _protected(auth_client).status_code == 200


def test_no_credentials_still_redirects(client):
    r = client.get('/api/profile')
    assert r.status_code == 302 and '/auth/login' in r.location


def test_logout_deletes_only_this_device(bearer_client, token_store):
    other = auth.issue_token('test_uid')
    assert bearer_client.post('/api/auth/logout').status_code == 200
    assert auth.hash_token(bearer_client.token) not in token_store
    assert auth.hash_token(other) in token_store
    assert _protected(bearer_client).status_code == 401
