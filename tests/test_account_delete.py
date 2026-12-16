"""Self-service account deletion (#30, App Review 5.1.1(v))."""
from unittest.mock import patch

from tests.conftest import minimal_event

ME = 'test_uid'


def _events():
    owned_with_coorg = minimal_event(
        id='owned1', owner_id=ME, co_organizer_ids=['pending:x@y.z', 'co1', 'co2'],
        players=[{'id': 'me_1', 'name': 'Test User', 'google_id': ME,
                  'discord': 'tester', 'discord_id': '42', 'dropped': False}],
        rounds=[[{'player1_id': 'me_1', 'player2_id': '__bye__', 'winner_id': 'me_1'}]],
        waitlist=[{'id': 'w1', 'google_id': 'other', 'status': 'waitlisted'}],
    )
    owned_alone = minimal_event(id='owned2', owner_id=ME, co_organizer_ids=[], players=[])
    co_organised = minimal_event(
        id='coorg', owner_id='boss', co_organizer_ids=[ME, 'co3'], players=[],
        waitlist=[{'id': 'w2', 'google_id': ME, 'status': 'waitlisted'},
                  {'id': 'w3', 'google_id': 'other', 'status': 'waitlisted'}],
    )
    not_started = minimal_event(id='upcoming', owner_id='boss', players=[
        {'id': 'me_2', 'name': 'Test User', 'google_id': ME, 'dropped': False},
        {'id': 'o_2', 'name': 'Other', 'google_id': 'other', 'dropped': False}])
    untouched = minimal_event(id='other', owner_id='boss', players=[
        {'id': 'o_1', 'name': 'Other', 'google_id': 'other', 'dropped': False}])
    return [owned_with_coorg, owned_alone, co_organised, not_started, untouched]


def _delete(auth_client, body, admins=()):
    with patch('routes.events.list_events', return_value=_events()), \
         patch('routes.events.save_event') as save, \
         patch('routes.events.get_user_profile', return_value={'avatar_object': 'avatars/me.jpg'}), \
         patch('routes.events.delete_user_profile') as del_profile, \
         patch('routes.events.delete_object') as del_obj, \
         patch('routes.events.get_admins', return_value=[{'id': a} for a in admins]), \
         patch('routes.events.is_admin', side_effect=lambda uid: uid in admins), \
         patch('routes.events.remove_admin') as rm_admin:
        res = auth_client.delete('/api/account', json=body)
    saves = {c.args[0]: c.args[1] for c in save.call_args_list}
    return res, saves, del_profile, del_obj, rm_admin


def test_requires_typed_confirmation(auth_client):
    res, saves, del_profile, _, _ = _delete(auth_client, {})
    assert res.status_code == 400
    assert not saves and not del_profile.called


def test_deletes_profile_avatar_and_signs_out(auth_client):
    res, _, del_profile, del_obj, rm_admin = _delete(auth_client, {'confirm': 'DELETE'})
    assert res.status_code == 200
    del_profile.assert_called_once_with(ME)
    del_obj.assert_called_once_with('avatars/me.jpg')
    assert not rm_admin.called
    with auth_client.session_transaction() as sess:
        assert 'user' not in sess


def test_unlinks_event_entries_keeping_results(auth_client):
    _, saves, *_ = _delete(auth_client, {'confirm': 'DELETE'})
    p = saves['owned1']['players'][0]
    assert p['id'] == 'me_1' and p['name'] == 'Test User'   # matches still resolve
    assert p['google_id'] is None
    assert p['discord'] == '' and 'discord_id' not in p
    assert 'other' not in saves


def test_entry_removed_from_event_not_yet_started(auth_client):
    _, saves, *_ = _delete(auth_client, {'confirm': 'DELETE'})
    assert [p['id'] for p in saves['upcoming']['players']] == ['o_2']


def test_owned_event_passes_to_first_real_co_organiser(auth_client):
    _, saves, *_ = _delete(auth_client, {'confirm': 'DELETE'})
    assert saves['owned1']['owner_id'] == 'co1'
    assert saves['owned1']['co_organizer_ids'] == ['pending:x@y.z', 'co2']


def test_owned_event_without_co_organiser_is_left_to_admins(auth_client):
    _, saves, *_ = _delete(auth_client, {'confirm': 'DELETE'})
    assert saves['owned2']['owner_id'] == 'deleted-account'


def test_removed_as_co_organiser_and_from_waitlists(auth_client):
    _, saves, *_ = _delete(auth_client, {'confirm': 'DELETE'})
    assert saves['coorg']['co_organizer_ids'] == ['co3']
    assert [w['id'] for w in saves['coorg']['waitlist']] == ['w3']
    assert 'owner_id' not in saves['coorg']


def test_admin_is_removed_from_admin_list(auth_client):
    res, _, _, _, rm_admin = _delete(auth_client, {'confirm': 'DELETE'}, admins=(ME, 'a2'))
    assert res.status_code == 200
    rm_admin.assert_called_once_with(ME)


def test_last_admin_cannot_delete_themselves(auth_client):
    res, saves, del_profile, _, _ = _delete(auth_client, {'confirm': 'DELETE'}, admins=(ME,))
    assert res.status_code == 400
    assert not saves and not del_profile.called


def test_pending_admin_does_not_count_as_another_admin(auth_client):
    res, _, del_profile, _, _ = _delete(auth_client, {'confirm': 'DELETE'},
                                        admins=(ME, 'pending:x@y.z'))
    assert res.status_code == 400 and not del_profile.called


def test_profile_edit_after_deletion_does_not_recreate_account(auth_client):
    with patch('routes.events.get_user_profile', return_value={}), \
         patch('routes.events.save_user_profile') as save:
        res = auth_client.put('/api/profile', json={'about': 'hi'})
    assert res.status_code == 401 and not save.called
