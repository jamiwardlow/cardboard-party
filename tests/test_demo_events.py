"""#66: demo events stay out of public lists and never send anything outbound."""
from unittest.mock import patch

import discord_api
import event_announcements
import event_queries
import notify
from tests.conftest import minimal_event


def _demo(**kw):
    return minimal_event(demo=True, discord_channel_id='c1', **kw)


def test_listing_hides_demo_events_even_from_owner(client, auth_client):
    evs = [minimal_event(id='real'), _demo(id='demo', owner_id='test_uid')]
    with patch('routes.events.list_events', return_value=evs), \
         patch('routes.events.is_admin', return_value=False):
        assert [e['id'] for e in client.get('/api/events').get_json()] == ['real']
        assert [e['id'] for e in auth_client.get('/api/events').get_json()] == ['real']
    with patch('routes.events.list_events', return_value=evs), \
         patch('routes.events.is_admin', return_value=True):
        assert [e['id'] for e in auth_client.get('/api/events').get_json()] == ['real']


def test_demo_event_reachable_by_direct_link(client):
    with patch('routes.events.get_event', return_value=_demo(id='demo')), \
         patch('event_view.get_user_profile', return_value={}):
        r = client.get('/api/events/demo')
    assert r.status_code == 200 and r.get_json()['id'] == 'demo'


def test_query_filters_exclude_demo_but_my_events_keeps_it():
    me = {'id': 'p1', 'name': 'Me', 'google_id': 'test_uid'}
    d = _demo(id='demo', players=[me], registration='open', status='active',
              requires_decklists=True, rounds=[[{'player1_id': 'p1', 'player2_id': 'x'}]])
    with patch('event_queries.list_events', return_value=[d]):
        assert not event_queries.registerable_for_discord()
        assert not event_queries.linkable_for_discord()
        assert not event_queries.with_standings()
        current, past = event_queries.events_for_user('test_uid')
        assert [e['id'] for e in current + past] == ['demo']
    assert not event_queries.is_decklist_public(d)


def test_demo_account_creates_demo_events(auth_client):
    with patch('routes.events.get_user_profile', return_value={'demo': True}), \
         patch('routes.events.create_event', return_value='e1') as create:
        assert auth_client.post('/api/events', json={'name': 'Demo Night'}).get_json()['demo'] is True
    assert create.call_args[0][0]['demo'] is True
    with patch('routes.events.get_user_profile', return_value={}), \
         patch('routes.events.create_event', return_value='e2') as create:
        assert 'demo' not in auth_client.post('/api/events', json={'name': 'Real', 'demo': True}).get_json()
    assert 'demo' not in create.call_args[0][0]


def test_demo_events_send_nothing_outbound():
    m = {'player1_id': 'p1', 'player2_id': 'p2', 'winner_id': 'p1', 'result': '2-0-0'}
    players = [{'id': 'p1', 'name': 'A', 'discord_id': '1'}, {'id': 'p2', 'name': 'B', 'discord_id': '2'}]
    ev = _demo(id='demo', players=players, rounds=[[m]],
               discord_announce={'channel_id': 'c1', 'message_id': 'm1'})
    with patch('discord_api.post_message') as post, patch('discord_api.dm_user') as dm, \
         patch('discord_api.edit_message') as edit, patch('discord_api.add_member_role') as role, \
         patch('threading.Thread') as thread, patch('requests.post') as http, \
         patch('event_announcements.get_event', return_value=ev):
        discord_api.announce_round(ev, 1)
        discord_api.update_round_pairings(ev)
        discord_api.dm_round_pairings(ev, 1)
        discord_api.notify_result(ev, 0, 0)
        discord_api.dm_result_recorded(ev, 0, 0)
        discord_api.dm_pairing_changed(ev, 0, 0)
        discord_api.update_pairing_dm_for_match(ev, 0, 0)
        discord_api.sync_event_role(ev, 'r1')
        discord_api.dm_registration_confirmation('1', ev, 'http://x', email='a@b.c')
        assert discord_api.dm_event_invite('1', ev, 'http://x', 'Inviter') is False
        assert event_announcements.announce_event_to_channel('demo', 'c1', 'http://x')[1] is False
        event_announcements.refresh_event_announcement(ev)
        assert notify.notify([{'discord_id': '1', 'email': 'a@b.c'}], 'registration',
                             {'discord': {}, 'email': {}}, event=ev) == [{}]
    for mock in (post, dm, edit, role, thread, http):
        mock.assert_not_called()
