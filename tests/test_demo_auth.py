"""POST /api/auth/demo: App Reviewer sign-in (#67)."""
from unittest.mock import patch

import pytest

import routes.auth
from limiter import limiter

PROFILES = {'demo-reviewer': {'name': 'Demo Reviewer', 'demo': True},
            'demo-realish': {'name': 'Not flagged'},
            'test_uid': {'name': 'Test User'}}


@pytest.fixture(autouse=True)
def demo(token_store, monkeypatch):
    limiter.reset()
    monkeypatch.setattr(routes.auth, 'get_user_profile', lambda uid: dict(PROFILES.get(uid, {})))
    secrets = {'DEMO_ACCOUNT_PASSWORD': 'hunter2'}
    monkeypatch.setattr(routes.auth, 'get_secret', lambda n: secrets.get(n, ''))
    return secrets


def _post(client, username='demo-reviewer', password='hunter2'):
    return client.post('/api/auth/demo', json={'username': username, 'password': password})


def test_demo_sign_in_returns_working_bearer_token(client, token_store):
    r = _post(client)
    assert r.status_code == 200
    token = r.get_json()['token']
    rec = token_store[routes.auth.hash_token(token)]
    assert rec['user_id'] == 'demo-reviewer'
    with patch('db.is_admin', return_value=False):
        me = client.get('/auth/me', headers={'Authorization': f'Bearer {token}'}).get_json()
    assert me['user']['id'] == 'demo-reviewer'
    assert me['terms_accepted'] is False     # seeded without terms_accepted_at


@pytest.mark.parametrize('username,password', [
    ('demo-reviewer', 'wrong'),
    ('demo-reviewer', ''),
    ('demo-realish', 'hunter2'),     # exists, but not demo: true
    ('test_uid', 'hunter2'),         # real account, right password
    ('demo-nobody', 'hunter2'),
    ('../users/x', 'hunter2'),
])
def test_rejected(client, token_store, username, password):
    r = _post(client, username, password)
    assert r.status_code == 401
    assert 'token' not in r.get_json()
    assert not token_store


def test_404_when_secret_unset(client, demo):
    demo.clear()
    assert _post(client).status_code == 404


def test_rate_limited(client):
    for _ in range(5):
        _post(client, password='wrong')
    assert _post(client).status_code == 429


def test_no_web_page(client):
    assert client.get('/api/auth/demo').status_code == 405
