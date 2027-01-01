"""Word filter (#51): the matcher itself, and rejection on every free-text save path."""
from unittest.mock import MagicMock, patch

import pytest

from blocked_words import blocked_word_error, contains_blocked_word
from tests.conftest import minimal_event

BAD = 'retard'
BAD_NAME = f'Big {BAD.upper()} Energy'


def _no_echo(msg):
    assert msg and BAD not in msg.lower()


# ── matcher ─────────────────────────────────────────────────────────────────

@pytest.mark.parametrize('text', [BAD, f'you {BAD}!', BAD.upper(), 'ｒｅｔａｒｄ', 'Heil  HITLER'])
def test_hits(text):
    assert contains_blocked_word(text)


@pytest.mark.parametrize('text', ['Scunthorpe United', 'Spicy deck', 'retardant', 'hitlerite heil',
                                  '', None, 'Friday Night Draft'])
def test_passes(text):
    assert not contains_blocked_word(text)


def test_error_is_field_specific_and_never_echoes_the_word():
    msg = blocked_word_error(BAD_NAME, 'Display name')
    assert msg.startswith('Display name')
    _no_echo(msg)
    assert blocked_word_error('Alice', 'Display name') is None


# ── event fields ────────────────────────────────────────────────────────────

@pytest.mark.parametrize('field', ['name', 'description', 'rules', 'prizes', 'contact'])
def test_event_field_rejected(field):
    from routes.event_fields import clean_event_fields
    _, errors = clean_event_fields({field: BAD_NAME}, partial=True)
    assert field in errors
    _no_echo(errors[field])


def test_table_labels_rejected():
    from routes.event_fields import clean_event_fields
    _, errors = clean_event_fields({'table_labels': {'1': BAD_NAME}}, partial=True)
    assert 'table_labels' in errors


def test_location_not_checked():
    from routes.event_fields import clean_event_fields
    _, errors = clean_event_fields({'location': BAD_NAME}, partial=True)
    assert not errors


# ── player lifecycle ────────────────────────────────────────────────────────

def test_lifecycle_register_rejected():
    from player_lifecycle import register_player
    with patch('player_lifecycle.get_event', return_value=minimal_event()), \
         patch('player_lifecycle.save_event') as save:
        result, err = register_player('evt1', name=BAD_NAME, google_id='g1')
    assert result is None and err.startswith('Display name')
    save.assert_not_called()


def test_lifecycle_waitlist_rejected():
    from player_lifecycle import join_waitlist
    with patch('player_lifecycle.get_event', return_value=minimal_event()), \
         patch('player_lifecycle.save_event') as save:
        result, err = join_waitlist('evt1', name=BAD_NAME, google_id='g1')
    assert result is None and err.startswith('Display name')
    save.assert_not_called()


def test_lifecycle_add_player_rejected():
    from player_lifecycle import add_player
    e = minimal_event()
    result, err = add_player(e, name=BAD_NAME)
    assert result is None and err.startswith('Display name')
    assert e['players'] == []


# ── API ─────────────────────────────────────────────────────────────────────

def _assert_400(resp):
    assert resp.status_code == 400
    _no_echo(resp.get_json()['error'])


def test_api_create_event(auth_client):
    with patch('routes.events.create_event') as create:
        resp = auth_client.post('/api/events', json={'name': BAD_NAME})
    _assert_400(resp)
    create.assert_not_called()


def test_api_update_event(auth_client):
    with patch('routes.events.get_event', return_value=minimal_event()), \
         patch('routes.events.save_event') as save:
        resp = auth_client.put('/api/events/evt1', json={'description': BAD_NAME})
    _assert_400(resp)
    save.assert_not_called()


def test_api_register(auth_client):
    with patch('routes.events.get_user_profile', return_value={'name': 'X'}), \
         patch('player_lifecycle.get_event', return_value=minimal_event()), \
         patch('player_lifecycle.save_event') as save:
        resp = auth_client.post('/api/events/evt1/register', json={'display_name': BAD_NAME})
    _assert_400(resp)
    save.assert_not_called()


def test_api_join_waitlist(auth_client):
    with patch('routes.events.get_user_profile', return_value={'name': 'X'}), \
         patch('player_lifecycle.get_event', return_value=minimal_event()), \
         patch('player_lifecycle.save_event') as save:
        resp = auth_client.post('/api/events/evt1/waitlist', json={'display_name': BAD_NAME})
    _assert_400(resp)
    save.assert_not_called()


def test_api_add_player(auth_client):
    with patch('routes.events.get_event', return_value=minimal_event()), \
         patch('routes.events.save_event') as save:
        resp = auth_client.post('/api/events/evt1/players', json={'name': BAD_NAME})
    _assert_400(resp)
    save.assert_not_called()


def test_api_join_guest(client):
    with patch('routes.events.get_event', return_value=minimal_event()), \
         patch('routes.events.save_event') as save:
        resp = client.post('/api/events/evt1/join', json={'display_name': BAD_NAME})
    _assert_400(resp)
    save.assert_not_called()


def test_api_rename_player(auth_client):
    e = minimal_event(players=[{'id': 'p1', 'name': 'Alice', 'google_id': 'test_uid'}])
    with patch('routes.events.get_event', return_value=e), \
         patch('routes.events.save_event') as save:
        resp = auth_client.post('/api/events/evt1/players/p1/rename', json={'name': BAD_NAME})
    _assert_400(resp)
    save.assert_not_called()


@pytest.mark.parametrize('field', ['about', 'pronouns', 'pronunciation'])
def test_api_update_profile(auth_client, field):
    with patch('routes.events.get_user_profile', return_value={'name': 'X'}), \
         patch('routes.events.save_user_profile') as save:
        resp = auth_client.put('/api/profile', json={field: BAD_NAME})
    _assert_400(resp)
    save.assert_not_called()


def test_api_update_profile_admin_not_exempt(auth_client):
    with patch('routes.events.get_user_profile', return_value={'name': 'X'}), \
         patch('routes.events.is_admin', return_value=True), \
         patch('routes.events.save_user_profile') as save:
        resp = auth_client.put('/api/profile', json={'about': BAD_NAME})
    _assert_400(resp)
    save.assert_not_called()


# ── Discord (errors go back as an ephemeral reply) ─────────────────────────

def _discord_patches(event, save):
    return [patch('discord_actions.get_event', return_value=event),
            patch('player_lifecycle.get_event', return_value=event),
            patch('player_lifecycle.save_event', save),
            patch('discord_identity.list_users', return_value=[]),
            patch('discord_actions.save_event', save),
            patch('discord_actions.save_user_profile'),
            patch('discord_actions.refresh_event_announcement'),
            patch('discord_actions.add_event_log'),
            patch('discord_actions.discord_api')]


def _run(fn, event):
    save = MagicMock()
    ps = _discord_patches(event, save)
    for p in ps:
        p.start()
    try:
        result, err = fn()
    finally:
        for p in reversed(ps):
            p.stop()
    assert result is None
    _no_echo(err)
    save.assert_not_called()


def test_discord_register_rejected():
    from discord_actions import register_player_via_discord
    _run(lambda: register_player_via_discord('evt1', '999', BAD_NAME, 'bob'), minimal_event())


def test_discord_waitlist_rejected():
    from discord_actions import waitlist_player_via_discord
    _run(lambda: waitlist_player_via_discord('evt1', '999', BAD_NAME, 'bob'),
         minimal_event(registration_cap=1, players=[{'id': 'p0', 'name': 'A'}]))


def test_discord_register_button_reply_is_ephemeral(app):
    from routes import discord as d
    body = {'type': 3, 'data': {'custom_id': 'cbp_reg_btn:evt1'},
            'member': {'user': {'id': '999', 'username': 'bob', 'global_name': BAD_NAME}}}
    with patch.object(d, 'register_player_via_discord',
                      return_value=(None, blocked_word_error(BAD_NAME, 'Display name'))), \
         app.test_request_context('/discord/interactions'):
        resp = d._handle_component(body)
    payload = resp.get_json() if hasattr(resp, 'get_json') else resp
    assert payload['data']['flags'] & d.EPHEMERAL
    _no_echo(payload['data']['content'])
