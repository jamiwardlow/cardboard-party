"""#28: universal-links file, Smart App Banner, privacy note."""
from unittest.mock import patch

import main
from tests.conftest import minimal_event

AASA = '/.well-known/apple-app-site-association'


def test_aasa_is_json_for_events(client):
    resp = client.get(AASA)
    assert resp.status_code == 200
    assert resp.mimetype == 'application/json'
    detail = resp.get_json()['applinks']['details'][0]
    assert detail['appIDs'] == ['D5TLK455G6.gg.cardboardparty.app']
    assert detail['components'] == [{'/': '/events/*'}]


def test_aasa_not_redirected_by_canonical_host(client):
    with patch.object(main, 'CANONICAL_HOST', 'cardboardparty.gg'):
        assert client.get(AASA).status_code == 200
        assert client.get('/privacy').status_code == 301  # other paths still redirect


def _event_page(client, monkeypatch, app_store_id):
    if app_store_id:
        monkeypatch.setenv('APP_STORE_ID', app_store_id)
    else:
        monkeypatch.delenv('APP_STORE_ID', raising=False)
    with patch('routes.events.get_event', return_value=minimal_event()):
        return client.get('/events/e1').get_data(as_text=True)


def test_banner_absent_without_app_store_id(client, monkeypatch):
    assert 'apple-itunes-app' not in _event_page(client, monkeypatch, None)


def test_banner_present_with_app_store_id(client, monkeypatch):
    html = _event_page(client, monkeypatch, '123456789')
    assert '<meta name="apple-itunes-app" content="app-id=123456789">' in html


def test_privacy_mentions_sentry(client):
    assert 'Sentry' in client.get('/privacy').get_data(as_text=True)
