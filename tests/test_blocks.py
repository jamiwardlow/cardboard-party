"""One-way blocking (#54): block / unblock / list endpoints and public-deck masking."""
from unittest.mock import patch

import pytest

from tests.conftest import minimal_event


@pytest.fixture
def users():
    """In-memory users collection behind db.get_user_profile / save_user_profile."""
    store = {'test_uid': {'name': 'Me'}, 'bad_uid': {'name': 'Mean Player'}}

    def save(uid, data):
        store.setdefault(uid, {}).update(data)

    with patch('db.get_user_profile', side_effect=lambda uid: dict(store.get(uid, {}))), \
         patch('db.save_user_profile', side_effect=save), \
         patch('event_view.get_user_profile', side_effect=lambda uid: dict(store.get(uid, {}))):
        yield store


@pytest.mark.parametrize('fixture', ['auth_client', 'bearer_client'])
def test_block_list_unblock(request, users, fixture):
    c = request.getfixturevalue(fixture)
    r = c.post('/api/me/blocks', json={'user_id': 'bad_uid'})
    assert r.status_code == 200
    assert r.get_json() == {'blocks': [{'id': 'bad_uid', 'name': 'Mean Player'}]}
    c.post('/api/me/blocks', json={'user_id': 'bad_uid'})           # idempotent
    assert users['test_uid']['blocked_ids'] == ['bad_uid']
    assert c.get('/api/me/blocks').get_json()['blocks'][0]['id'] == 'bad_uid'
    assert c.delete('/api/me/blocks/bad_uid').get_json() == {'blocks': []}
    assert users['test_uid']['blocked_ids'] == []
    assert 'blocked_ids' not in users['bad_uid']                     # one-way, nothing on them


def test_block_rejects_self_unknown_and_signed_out(auth_client, client, users):
    assert auth_client.post('/api/me/blocks', json={'user_id': 'test_uid'}).status_code == 400
    assert auth_client.post('/api/me/blocks', json={'user_id': 'nobody'}).status_code == 404
    assert auth_client.post('/api/me/blocks', json={}).status_code == 404
    assert client.get('/api/me/blocks').status_code in (302, 401)
    assert 'blocked_ids' not in users['test_uid']


DECK_EVENT = minimal_event(
    id='e1', name='Deck Night', owner_id='org_uid', requires_decklists=True, status='finished',
    players=[{'id': 'ann', 'name': 'Ann', 'google_id': 'bad_uid', 'decklist': {'text': '4 Bolt', 'name': 'Burn'}},
             {'id': 'bo', 'name': 'Bo', 'google_id': 'g2', 'decklist': {'text': '4 Elf', 'name': 'Elves'}}],
    rounds=[[{'player1_id': 'ann', 'player2_id': 'bo', 'winner_id': 'ann', 'result': '2-0-0'}]])


def test_public_decks_hide_blocked_player(auth_client, client, users):
    users['test_uid']['blocked_ids'] = ['bad_uid']
    with patch('routes.events.event_queries.public_decklist_events', return_value=[DECK_EVENT]), \
         patch('routes.events.get_event', return_value=DECK_EVENT), \
         patch('routes.events.is_admin', return_value=False):
        mine = [d['player_id'] for d in auth_client.get('/api/decklists').get_json()['decks']]
        theirs = [d['player_id'] for d in client.get('/api/decklists').get_json()['decks']]
        assert (mine, theirs) == (['bo'], ['ann', 'bo'])
        assert auth_client.get('/api/decklists/e1/ann').status_code == 404
        assert client.get('/api/decklists/e1/ann').get_json()['deck_name'] == 'Burn'
        rows = auth_client.get('/api/events/e1/decklists').get_json()['players']
        ann = next(r for r in rows if r['player_id'] == 'ann')
        assert (ann['player_name'], ann['has_decklist'], ann['deck_name']) == ('Blocked user', False, '')
        assert auth_client.get('/api/events/e1/players/ann/decklist').status_code == 404
