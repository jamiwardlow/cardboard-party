from unittest.mock import patch

from event_view import build_event_view
from tests.conftest import minimal_event


def test_owner_name_set_from_profile():
    event = minimal_event(owner_id='owner_gid')
    with patch('event_view.get_user_profile', return_value={'name': 'Alice', 'discord': 'alice#123'}):
        view = build_event_view(event, current_user=None)
    assert view['owner_name'] == 'Alice'
    assert view['owner_discord'] == 'alice#123'


def test_owner_name_empty_not_raw_id_when_no_profile():
    event = minimal_event(owner_id='owner_gid')
    with patch('event_view.get_user_profile', return_value={}):
        view = build_event_view(event, current_user=None)
    assert view['owner_name'] == ''  # UI shows 'Unknown'; never leak the account id


def test_is_event_staff_true_for_owner():
    event = minimal_event(owner_id='owner_gid')
    with patch('event_view.get_user_profile', return_value={}), \
         patch('event_view.is_admin', return_value=False):
        view = build_event_view(event, current_user={'id': 'owner_gid'})
    assert view['is_event_staff'] is True


def test_is_event_staff_true_for_co_organizer():
    event = minimal_event(owner_id='owner_gid', co_organizer_ids=['co_gid'])
    with patch('event_view.get_user_profile', return_value={}), \
         patch('event_view.is_admin', return_value=False):
        view = build_event_view(event, current_user={'id': 'co_gid'})
    assert view['is_event_staff'] is True


def test_is_event_staff_false_for_admin_who_is_not_owner_or_co_organizer():
    event = minimal_event(owner_id='owner_gid')
    with patch('event_view.get_user_profile', return_value={}), \
         patch('event_view.is_admin', return_value=True):
        view = build_event_view(event, current_user={'id': 'admin_gid'})
    assert view['can_manage'] is True
    assert view['is_event_staff'] is False


def test_is_event_staff_false_for_logged_out_viewer():
    event = minimal_event(owner_id='owner_gid')
    with patch('event_view.get_user_profile', return_value={}):
        view = build_event_view(event, current_user=None)
    assert view['is_event_staff'] is False


def test_standings_carry_match_record_with_bye_as_win():
    """The live board's ladder shows W-L-D under points; a bye counts as a win."""
    event = minimal_event(players=[
        {'id': 'a', 'name': 'A'}, {'id': 'b', 'name': 'B'}, {'id': 'c', 'name': 'C'}],
        rounds=[[
            {'player1_id': 'a', 'player2_id': 'b', 'winner_id': 'a', 'result': '2-1-0'},
            {'player1_id': 'c', 'player2_id': '__bye__', 'winner_id': 'c', 'result': '2-0-0', 'is_bye': True},
        ], [
            {'player1_id': 'a', 'player2_id': 'c', 'winner_id': None, 'result': 'draw'},
        ]])
    with patch('event_view.get_user_profile', return_value={}):
        view = build_event_view(event, current_user=None)
    rec = {s['id']: (s['wins'], s['losses'], s['draws']) for s in view['standings']}
    assert rec == {'a': (1, 0, 1), 'b': (0, 1, 0), 'c': (1, 0, 1)}

    # The rail's past-round view: standings as they stood after round 1.
    [after_r1] = view['round_standings']
    assert {s['id']: (s['wins'], s['losses'], s['draws']) for s in after_r1} == \
        {'a': (1, 0, 0), 'b': (0, 1, 0), 'c': (1, 0, 0)}


def test_players_carry_effective_avatar_from_account():
    """The Players list shows an avatar only when one exists: custom upload first,
    then the provider picture; ghosts and picture-less accounts get none."""
    profiles = {'g1': {'avatar_url': 'https://x/custom.jpg', 'google_picture': 'https://x/g.jpg'},
                'g2': {'discord_picture': 'https://x/d.png'},
                'g3': {}}
    event = minimal_event(players=[
        {'id': 'a', 'name': 'A', 'google_id': 'g1'}, {'id': 'b', 'name': 'B', 'google_id': 'g2'},
        {'id': 'c', 'name': 'C', 'google_id': 'g3'}, {'id': 'd', 'name': 'Ghost'}])
    with patch('event_view.get_user_profile', side_effect=lambda gid: profiles.get(gid, {})):
        view = build_event_view(event, current_user=None)
    pics = {p['id']: p.get('picture') for p in view['players']}
    assert pics == {'a': 'https://x/custom.jpg', 'b': 'https://x/d.png', 'c': '', 'd': ''}


def test_decklists_awaiting_release_only_when_closed_complete_and_unreleased():
    def view(**kw):
        e = minimal_event(owner_id='owner_gid', requires_decklists=True, closed_decklists=True, **kw)
        with patch('event_view.get_user_profile', return_value={}), \
             patch('event_view.event_complete', return_value=True):
            return build_event_view(e, current_user={'id': 'owner_gid'})
    assert view()['decklists_awaiting_release'] is True
    assert view(decklists_released=True)['decklists_awaiting_release'] is False
    with patch('event_view.get_user_profile', return_value={}):
        anon = build_event_view(minimal_event(owner_id='owner_gid'), current_user=None)
    assert 'decklists_awaiting_release' not in anon


# ── #54: one-way blocking ────────────────────────────────────────────────────

def _blocking_event():
    players = [
        {'id': 'alice', 'name': 'Alice', 'google_id': 'ga', 'discord': 'alice',
         'decklist': {'text': '4 Bolt', 'name': 'Burn'}},
        {'id': 'bob', 'name': 'Bob', 'google_id': 'gb'},
        {'id': 'cat', 'name': 'Cat', 'google_id': 'gc'},
    ]
    rounds = [[
        {'player1_id': 'alice', 'player2_id': 'bob', 'winner_id': 'alice', 'result': '2-0-0'},
        {'player1_id': 'cat', 'player2_id': '__bye__', 'winner_id': 'cat', 'result': '2-0-0', 'is_bye': True},
    ]]
    return minimal_event(owner_id='gb', players=players, rounds=rounds,  # owner sees the waitlist
                         waitlist=[{'id': 'w', 'name': 'Alice', 'google_id': 'ga', 'status': 'waitlisted'}])


def _view(viewer, profiles):
    with patch('event_view.get_user_profile', side_effect=lambda uid: profiles.get(uid, {})), \
         patch('event_view.is_admin', return_value=False):
        return build_event_view(_blocking_event(), current_user=viewer)


def test_blocked_player_masked_for_blocker():
    v = _view({'id': 'gb'}, {'gb': {'blocked_ids': ['ga']}, 'ga': {'avatar_url': 'https://x/a.jpg'}})
    alice = next(p for p in v['players'] if p['id'] == 'alice')
    assert alice['name'] == 'Blocked user' and alice['blocked'] is True
    assert alice['picture'] == '' and alice['discord'] == ''
    assert alice['has_decklist'] is False and 'decklist' not in alice
    assert [s['name'] for s in v['standings'] if s['id'] == 'alice'] == ['Blocked user']
    assert all(s['name'] == 'Blocked user' for r in v['round_standings'] for s in r if s['id'] == 'alice')
    assert v['waitlist'][0]['name'] == 'Blocked user'


def test_blocking_leaves_pairings_and_standings_identical():
    plain = _view({'id': 'gb'}, {})
    masked = _view({'id': 'gb'}, {'gb': {'blocked_ids': ['ga']}})
    strip = lambda rows: [{k: v for k, v in s.items() if k != 'name'} for s in rows]
    assert strip(masked['standings']) == strip(plain['standings'])
    assert masked['rounds'] == plain['rounds']
    assert [p['id'] for p in masked['players']] == [p['id'] for p in plain['players']]


def test_blocked_user_and_others_see_no_change():
    profiles = {'gb': {'blocked_ids': ['ga']}}
    for viewer in ({'id': 'ga'}, {'id': 'gc'}, None):
        v = _view(viewer, profiles)
        alice = next(p for p in v['players'] if p['id'] == 'alice')
        assert alice['name'] == 'Alice' and 'blocked' not in alice
        assert alice['has_decklist'] is True
