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


def test_legal_page_has_disclaimer_and_support(client):
    """#27: /legal is the App Store Support URL; it carries the #24 disclaimer verbatim."""
    html = client.get('/legal').get_data(as_text=True)
    assert 'support@cardboardparty.gg' in html
    assert 'Not approved/endorsed by Wizards.' in html
    assert 'Cardboard Party is not produced by or endorsed by Scryfall.' in html
    assert 'href="/legal"' in html  # footer link


def test_store_listing_avoids_ip_names():
    """Release QA row 46: no IP or app names in name, subtitle or keywords."""
    import json, pathlib
    info = json.loads(pathlib.Path(__file__).parent.parent.joinpath(
        'mobile/store.config.json').read_text())['apple']['info']['en-US']
    searchable = ' '.join([info['title'], info['subtitle'], *info['keywords']]).lower()
    for banned in ('magic', 'mtg', 'wizards', 'scryfall', 'discord'):
        assert banned not in searchable
    assert len(info['title']) <= 30 and len(info['subtitle']) <= 30
    assert len(','.join(info['keywords'])) <= 100
    assert len(info['promoText']) <= 170
    assert info['description'].endswith('not produced by or endorsed by Scryfall.')
