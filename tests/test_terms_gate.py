"""Terms of Use gate (#52): web sessions must accept before taking part; the API
reports and records acceptance for bearer (app) clients."""
from datetime import datetime, timezone

import pytest

import routes.auth


@pytest.fixture()
def profiles(monkeypatch):
    """In-memory users collection, with the real terms_accepted back in place."""
    store = {'test_uid': {'name': 'Test User', 'email': 'test@example.com'}}
    monkeypatch.setattr(routes.auth, 'get_user_profile', lambda uid: store.get(uid, {}))
    monkeypatch.setattr(routes.auth, 'save_user_profile',
                        lambda uid, data: store.setdefault(uid, {}).update(data))
    monkeypatch.setattr(routes.auth, 'terms_accepted',
                        lambda uid: routes.auth._terms_ok(store.get(uid)))
    monkeypatch.setattr('db.is_admin', lambda uid: False)
    return store


def test_unaccepted_page_redirects_to_gate(auth_client, profiles):
    r = auth_client.get('/nope?x=1')
    assert r.status_code == 302
    assert r.headers['Location'].startswith('/auth/terms?next=/nope')


def test_unaccepted_api_write_is_refused(auth_client, profiles):
    r = auth_client.post('/api/events', json={})
    assert r.status_code == 403
    assert r.get_json() == {'error': 'terms_not_accepted'}


@pytest.mark.parametrize('path', ['/terms', '/auth/terms', '/auth/me', '/api/auth/terms'])
def test_gate_leaves_accept_path_open(auth_client, profiles, path):
    assert auth_client.get(path).status_code == 200


def test_gate_accept_stores_timestamp_and_gate_goes_away(auth_client, profiles):
    assert auth_client.post('/auth/terms', data={'next': '/nope'}).status_code == 400   # box unticked
    r = auth_client.post('/auth/terms', data={'agree': 'on', 'next': '/nope'})
    assert r.status_code == 302 and r.headers['Location'] == '/nope'
    assert isinstance(profiles['test_uid']['terms_accepted_at'], datetime)
    assert auth_client.get('/nope').status_code == 404   # through to routing, no gate


def test_gate_ignores_offsite_next(auth_client, profiles):
    r = auth_client.post('/auth/terms', data={'agree': 'on', 'next': 'https://evil.example/'})
    assert r.headers['Location'] == '/'


def test_acceptance_before_current_terms_is_gated_again(auth_client, profiles):
    profiles['test_uid']['terms_accepted_at'] = datetime(2025, 1, 1, tzinfo=timezone.utc)
    assert auth_client.get('/nope').status_code == 302


def test_signed_out_visitor_is_not_gated(client, profiles):
    assert client.get('/nope').status_code == 404


def test_bearer_reads_then_accepts(bearer_client, profiles):
    r = bearer_client.get('/api/auth/terms')
    assert r.get_json()['terms_accepted'] is False
    assert bearer_client.get('/auth/me').get_json()['terms_accepted'] is False

    r = bearer_client.post('/api/auth/terms')
    assert r.status_code == 200 and r.get_json()['terms_accepted'] is True
    assert 'terms_accepted_at' in profiles['test_uid']
    assert bearer_client.get('/api/auth/terms').get_json()['terms_accepted'] is True
    assert bearer_client.get('/auth/me').get_json()['terms_accepted'] is True


def test_bearer_requests_are_not_redirected(bearer_client, profiles):
    assert bearer_client.get('/nope').status_code == 404


def test_terms_api_needs_sign_in(client):
    assert client.post('/api/auth/terms').status_code == 302


def test_terms_page_has_required_clauses(client):
    html = client.get('/terms').get_data(as_text=True)
    assert 'Zero tolerance' in html and '24 hours' in html and 'support@cardboardparty.gg' in html
