"""Push notifications backend (#65): device endpoints, the Expo channel of notify(),
and cleanup. Expo is mocked at the HTTP boundary (requests.post)."""
import datetime
from unittest.mock import MagicMock, patch

import discord_api
import notify
from routes import auth
from tests.conftest import minimal_event

TOK = 'ExponentPushToken[abc123]'


def _resp(data, ok=True):
    r = MagicMock(ok=ok)
    r.json.return_value = {'data': data}
    return r


# ── Device endpoints ─────────────────────────────────────────────────────────

def test_register_by_cookie(auth_client):
    with patch('db.save_push_device') as save:
        assert auth_client.post('/api/me/devices', json={'token': TOK}).status_code == 200
    save.assert_called_once_with(TOK, 'test_uid', None)


def test_register_by_bearer_records_token_hash(bearer_client):
    with patch('db.save_push_device') as save:
        assert bearer_client.post('/api/me/devices', json={'token': TOK}).status_code == 200
    save.assert_called_once_with(TOK, 'test_uid', auth.hash_token(bearer_client.token))


def test_register_rejects_bad_token(auth_client, client):
    with patch('db.save_push_device') as save:
        for body in ({'token': 'nope'}, {'token': 'ExponentPushToken[a/b]'}, {}, {'token': 5}):
            assert auth_client.post('/api/me/devices', json=body).status_code == 400
        assert client.post('/api/me/devices', json={'token': TOK}).status_code in (302, 401)
    save.assert_not_called()


def test_unregister_own_device_only(auth_client):
    with patch('db.get_push_device', return_value={'user_id': 'someone_else'}), \
         patch('db.delete_push_device') as delete:
        assert auth_client.delete(f'/api/me/devices/{TOK}').status_code == 200
        delete.assert_not_called()
    with patch('db.get_push_device', return_value={'user_id': 'test_uid'}), \
         patch('db.delete_push_device') as delete:
        assert auth_client.delete(f'/api/me/devices/{TOK}').status_code == 200
        delete.assert_called_once_with(TOK)


def test_prefs_api_reports_devices(auth_client):
    with patch('routes.notification_prefs.get_user_profile', return_value={}), \
         patch('routes.notification_prefs.has_devices', return_value=True):
        assert auth_client.get('/api/me/notification-prefs').get_json()['has_devices'] is True


# ── Sending ──────────────────────────────────────────────────────────────────

def _push_to(payload, tickets, category='rounds', profile=None):
    with patch('db.get_user_profile', return_value=profile or {}), \
         patch('db.list_push_tokens', return_value=[TOK, 'ExpoPushToken[gone]']), \
         patch('db.save_push_ticket') as save_ticket, \
         patch('db.delete_push_device') as delete, \
         patch('requests.post', return_value=_resp(tickets)) as post:
        out = notify.notify([{'google_id': 'u1'}], category, payload)
    return out, post, save_ticket, delete


def test_push_payload_contents_and_dead_device_removed():
    ev = minimal_event(id='ev1', name='Friday Draft')
    push = notify.push_payload(ev, 'Round 2', 'Paired vs Alice at Table 3.')
    out, post, save_ticket, delete = _push_to(
        {'push': push},
        [{'status': 'ok', 'id': 't1'},
         {'status': 'error', 'details': {'error': 'DeviceNotRegistered'}}])
    msgs = post.call_args.kwargs['json']
    assert post.call_args.args[0] == notify.EXPO_SEND_URL
    assert msgs[0] == {'to': TOK, 'title': 'Friday Draft — Round 2',
                       'body': 'Paired vs Alice at Table 3.',
                       'data': {'url': 'cardboardparty://events/ev1?section=rounds'},
                       'sound': 'default'}
    assert [m['to'] for m in msgs] == [TOK, 'ExpoPushToken[gone]']
    save_ticket.assert_called_once_with('t1', TOK)
    delete.assert_called_once_with('ExpoPushToken[gone]')
    assert 'push' in out[0]


def test_push_respects_prefs():
    push = notify.push_payload(minimal_event(), 'R1', 'b')
    _, post, _, _ = _push_to({'push': push}, [], profile={
        'notification_prefs': {'rounds': {'push': False}}})
    post.assert_not_called()


def test_expo_down_is_swallowed():
    import requests
    with patch('db.get_user_profile', return_value={}), \
         patch('db.list_push_tokens', return_value=[TOK]), \
         patch('requests.post', side_effect=requests.ConnectionError):
        out = notify.notify([{'google_id': 'u1'}], 'rounds',
                            {'push': notify.push_payload(minimal_event(), 'R1', 'b')})
    assert out == [{'push': None}]


def test_pairing_pushes_player_without_discord():
    ev = minimal_event(id='ev1', name='Friday', players=[
        {'id': 'a', 'name': 'Ann', 'google_id': 'ga', 'dropped': False},
        {'id': 'b', 'name': 'Bob', 'google_id': None, 'dropped': False}],
        rounds=[[{'player1_id': 'a', 'player2_id': 'b', 'winner_id': None, 'table': 4}]])
    with patch('db.get_user_profile', return_value={'email': 'ann@example.com'}), \
         patch('db.list_push_tokens', return_value=[TOK]), \
         patch('db.save_push_ticket'), \
         patch('discord_api.dm_user') as dm, \
         patch('requests.post', return_value=_resp([{'status': 'ok', 'id': 't'}])) as post:
        discord_api._dm_round_pairings(ev, 1, 'https://x')
    dm.assert_not_called()
    post.assert_called_once()
    (msg,) = post.call_args.kwargs['json']
    assert msg['title'].startswith('Friday — ')
    assert msg['body'].startswith('Paired vs Bob')
    assert 'ann@example.com' not in str(msg)


def test_promotion_pushes(auth_client):
    ev = minimal_event(id='ev1', name='Friday', owner_id='test_uid')
    player = {'id': 'p', 'name': 'Pat', 'google_id': 'gp'}
    with patch('routes.events.get_event', return_value=ev), \
         patch('routes.events.promote_waitlist_entry', return_value=('ok', player)), \
         patch('routes.events._log_action'), \
         patch('routes.events.refresh_event_announcement'), \
         patch('threading.Thread') as thread:
        assert auth_client.post('/api/events/ev1/waitlist/w1/promote').status_code == 200
    kw = thread.call_args.kwargs
    assert kw['target'] is notify.notify
    recipients, category, payload = kw['args']
    assert recipients == [{'google_id': 'gp'}] and category == 'registration'
    assert payload['push']['url'] == 'cardboardparty://events/ev1?section=players'


# ── Receipts and cleanup ─────────────────────────────────────────────────────

def test_receipts_drop_dead_devices_and_settle_tickets():
    now = datetime.datetime.now(datetime.timezone.utc)
    tickets = {'t1': {'token': TOK, 'sent_at': now},
               't2': {'token': 'ExpoPushToken[x]', 'sent_at': now},
               't3': {'token': 'ExpoPushToken[y]', 'sent_at': now},                       # no receipt yet
               't4': {'token': 'ExpoPushToken[z]', 'sent_at': now - datetime.timedelta(days=2)}}
    receipts = {'t1': {'status': 'ok'},
                't2': {'status': 'error', 'details': {'error': 'DeviceNotRegistered'}}}
    with patch('db.due_push_tickets', return_value=tickets), \
         patch('db.delete_push_device') as delete, \
         patch('db.delete_push_tickets') as settle, \
         patch('requests.post', return_value=_resp(receipts)) as post:
        assert notify.check_push_receipts() == 3
    assert post.call_args.args[0] == notify.EXPO_RECEIPTS_URL
    delete.assert_called_once_with('ExpoPushToken[x]')
    assert sorted(settle.call_args.args[0]) == ['t1', 't2', 't4']


def test_receipts_cron_only(client):
    with patch('notify.check_push_receipts', return_value=2):
        assert client.get('/tasks/push-receipts').status_code == 403
        r = client.get('/tasks/push-receipts', headers={'X-Appengine-Cron': 'true'})
    assert r.get_json() == {'settled': 2}


def test_logout_drops_this_devices_push_tokens(bearer_client):
    with patch('db.delete_push_devices_where') as drop:
        assert bearer_client.post('/api/auth/logout').status_code == 200
    drop.assert_called_once_with('auth_token_hash', auth.hash_token(bearer_client.token))


def test_account_deletion_drops_devices():
    import db
    with patch('db.get_db'), patch('db.delete_push_devices_where') as drop:
        db.delete_user_profile('u1')
    drop.assert_called_once_with('user_id', 'u1')
