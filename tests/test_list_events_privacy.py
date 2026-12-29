from unittest.mock import patch

from tests.conftest import minimal_event


def test_listing_hides_organizer_ids(client):
    ev = minimal_event(owner_id='o1', co_organizer_ids=['pending:x@y.com', 'g2'])
    with patch('routes.events.list_events', return_value=[ev]):
        e = client.get('/api/events').get_json()[0]
    assert 'owner_id' not in e and 'co_organizer_ids' not in e
    assert e['is_organizer'] is False


def test_listing_flags_own_events(auth_client):
    ev = minimal_event(owner_id='test_uid')
    with patch('routes.events.list_events', return_value=[ev]), \
         patch('routes.events.is_admin', return_value=False):
        assert auth_client.get('/api/events').get_json()[0]['is_organizer'] is True


def test_listing_flags_my_open_match(auth_client, client):
    players = [{'id': 'me', 'name': 'Me', 'google_id': 'test_uid'},
               {'id': 'op', 'name': 'Opp', 'google_id': 'g2'}]
    m = {'player1_id': 'me', 'player2_id': 'op', 'winner_id': None, 'result': None, 'table': 3}
    ev = minimal_event(players=players, rounds=[[m]], status='active')
    with patch('routes.events.list_events', return_value=[ev]), \
         patch('routes.events.is_admin', return_value=False):
        mm = auth_client.get('/api/events').get_json()[0]['my_match']
        assert mm == {'round': 'Round 1', 'p1': 'Me', 'p2': 'Opp', 'table': 'Table 3', 'pts': [0, 0]}
        assert 'my_match' not in client.get('/api/events').get_json()[0]
        m.update(winner_id='me', result='2-0-0')   # reported → no card
        assert 'my_match' not in auth_client.get('/api/events').get_json()[0]
