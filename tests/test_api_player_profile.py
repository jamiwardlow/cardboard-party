"""GET /api/players/<id> (#49): public profile JSON, same data as the web player page."""
from unittest.mock import patch

from tests.conftest import minimal_event

SAVED = {
    'name': 'Alice', 'discord': 'alice', 'discord_id': '123', 'about': 'Hi',
    'pronouns': 'she/her', 'pronunciation': 'AL-iss', 'avatar_url': 'https://x/a.jpg',
    'email': 'alice@example.com', 'apple_refresh_token': 'rt', 'apple_client_id': 'cid',
    'google_sub': 'sub', 'apple_id': 'aid',
}


def _get(client, events, saved, gid='g0'):
    with patch('routes.events.event_queries.events_for_player', return_value=events), \
         patch('routes.events.get_user_profile', return_value=saved):
        return client.get(f'/api/players/{gid}')


def _event():
    players = [{'id': 'p0', 'name': 'Alice', 'google_id': 'g0', 'email': 'alice@example.com'},
               {'id': 'p1', 'name': 'Bob', 'google_id': 'g1'}]
    rounds = [[{'player1_id': 'p0', 'player2_id': 'p1', 'winner_id': 'p0',
                'result': '2-0-0', 'is_bye': False}]]
    return minimal_event(id='e1', name='Friday', players=players, rounds=rounds,
                         num_rounds=1, status='finished')


def test_shape_signed_out(client):
    r = _get(client, [_event()], dict(SAVED))
    assert r.status_code == 200
    d = r.get_json()
    assert set(d) == {'id', 'name', 'picture', 'pronouns', 'pronunciation', 'about',
                      'discord', 'event_history', 'summary'}
    assert (d['id'], d['name'], d['discord'], d['picture']) == ('g0', 'Alice', 'alice', 'https://x/a.jpg')
    h = d['event_history'][0]
    assert (h['id'], h['wins'], h['losses'], h['rank']) == ('e1', 1, 0, 1)
    assert d['summary']['wins'] == 1


def test_private_fields_never_leak(client):
    body = _get(client, [_event()], dict(SAVED)).get_data(as_text=True)
    for secret in ('alice@example.com', 'rt', 'cid', 'sub', 'aid', '"123"', 'email',
                   'apple_', 'token', 'discord_linked', 'custom_avatar'):
        assert secret not in body, secret


def test_discord_display_name_hidden_like_web_page(client):
    d = _get(client, [], {'name': 'Alice', 'discord': 'Alice Smith'}).get_json()
    assert d['discord'] == ''


def test_no_history_uses_saved_profile(client):
    d = _get(client, [], {'name': 'Alice'}).get_json()
    assert d['name'] == 'Alice' and d['event_history'] == [] and d['summary'] is None


def test_unknown_id_404(client):
    r = _get(client, [], {}, gid='nobody')
    assert r.status_code == 404
