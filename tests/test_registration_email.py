"""Registration confirmation email (#63): notify()'s email channel via Resend, and every
registration path sending exactly one."""
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

import emails
import notify
from tests.conftest import minimal_event

EVENT = minimal_event(name='Friday <Night> Premodern', date='2026-12-27', start_time='19:00',
                      location='Dragon’s Den, 412 Alder St', format='Premodern',
                      registration_cap=24, unenroll_end='2026-12-26')
URL = 'https://cardboard-party-staging.wl.r.appspot.com/events/evt1'


class _SyncThread:
    def __init__(self, target, args=(), **kw):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)


@contextmanager
def resend(profile):
    """Mock Resend + the key + Discord, and serve `profile` to notify()."""
    with patch('db.get_user_profile', return_value=profile), \
         patch('gcp_secrets.get_secret', return_value='re_test'), \
         patch('requests.post') as post, \
         patch('discord_api.dm_user'):
        post.return_value = MagicMock(ok=True, json=lambda: {'id': 'em_1'})
        yield post


def _email_payload():
    return {'email': emails.registration_confirmation(EVENT, URL)}


def test_resend_request_shape():
    with resend({'email': 'riley@example.com'}) as post:
        out = notify.notify([{'google_id': 'u'}], 'registration', _email_payload())
    assert out == [{'email': {'id': 'em_1'}}]
    post.assert_called_once()
    (url,), kw = post.call_args
    assert url == 'https://api.resend.com/emails'
    assert kw['headers'] == {'Authorization': 'Bearer re_test'}
    body = kw['json']
    assert body['from'] == 'Cardboard Party <noreply@mail.cardboardparty.gg>'
    assert body['to'] == ['riley@example.com']
    assert body['subject'] == 'You’re in: Friday <Night> Premodern'
    assert 'Friday &lt;Night&gt; Premodern' in body['html'] and '<Night>' not in body['html']
    assert URL + '#drop' in body['html'] and 'Drop by Sat 26 Dec' in body['text']
    assert 'Sun 27 Dec · 7:00 PM' in body['text'] and '0 of 24 players' in body['text']
    assert 'cardboard-party-staging.wl.r.appspot.com/static/apple-touch-icon.png' in body['html']


def test_accountless_recipient_with_email_gets_it():
    with resend({}) as post:
        notify.notify([{'google_id': None, 'email': 'ghost@example.com'}], 'registration',
                      _email_payload())
    assert post.call_args.kwargs['json']['to'] == ['ghost@example.com']


@pytest.mark.parametrize('profile,category,payload', [
    ({'email': 'a@b.c', 'apple_email_disabled': True}, 'registration', 'email'),   # Apple flag
    ({'email': 'a@b.c'}, 'rounds', 'email'),                                       # never by email
    ({'email': 'a@b.c'}, 'registration', 'discord-only'),                          # no email part
    ({'email': 'a@b.c', 'notification_prefs': {'registration': {'email': False}}}, 'registration', 'email'),
    ({}, 'registration', 'email'),                                                 # no address
])
def test_no_email(profile, category, payload):
    p = _email_payload() if payload == 'email' else {'discord': {'content': 'hi'}}
    with resend(profile) as post:
        notify.notify([{'google_id': 'u'}], category, p)
    post.assert_not_called()


def test_rounds_email_cannot_be_enabled():
    with resend({'email': 'a@b.c', 'notification_prefs': {'rounds': {'email': True}}}) as post:
        notify.notify([{'google_id': 'u'}], 'rounds', _email_payload())
    post.assert_not_called()


def test_no_key_no_send():
    with resend({'email': 'a@b.c'}) as post, patch('gcp_secrets.get_secret', return_value=''):
        notify.notify([{'google_id': 'u'}], 'registration', _email_payload())
    post.assert_not_called()


# ── registration paths ────────────────────────────────────────────────────────

PROFILE = {'name': 'Riley', 'email': 'riley@example.com', 'discord_id': '42'}


@pytest.mark.parametrize('client_fixture', ['auth_client', 'bearer_client'])   # web, app
def test_api_register_sends_one_email(request, client_fixture):
    client = request.getfixturevalue(client_fixture)
    with resend(PROFILE) as post, \
         patch('routes.events.get_user_profile', return_value=PROFILE), \
         patch('routes.events.save_user_profile'), \
         patch('player_lifecycle.get_event', return_value=minimal_event()), \
         patch('player_lifecycle.save_event'), \
         patch('routes.events.get_event', return_value=minimal_event(name='Draft Night')), \
         patch('routes.events.refresh_event_announcement'), \
         patch('routes.events.add_event_log'), \
         patch('routes.events.threading', SimpleNamespace(Thread=_SyncThread)):
        resp = client.post('/api/events/evt1/register', json={})
    assert resp.status_code == 201
    post.assert_called_once()
    assert post.call_args.kwargs['json']['to'] == ['riley@example.com']
    assert post.call_args.kwargs['json']['subject'] == 'You’re in: Draft Night'


def test_api_register_without_discord_still_emails(auth_client):
    profile = {'name': 'Riley', 'email': 'riley@example.com'}
    with resend(profile) as post, \
         patch('routes.events.get_user_profile', return_value=profile), \
         patch('player_lifecycle.get_event', return_value=minimal_event()), \
         patch('player_lifecycle.save_event'), \
         patch('routes.events.get_event', return_value=minimal_event()), \
         patch('routes.events.refresh_event_announcement'), \
         patch('routes.events.add_event_log'), \
         patch('routes.events.threading', SimpleNamespace(Thread=_SyncThread)):
        assert auth_client.post('/api/events/evt1/register', json={}).status_code == 201
    post.assert_called_once()


def test_discord_register_emails_linked_account():
    from discord_actions import register_player_via_discord
    evt = minimal_event()
    with resend({'email': 'riley@example.com'}) as post, \
         patch('discord_actions.find_profile_for_discord',
               return_value={'google_id': 'g1', 'name': 'Riley', 'discord': 'riley'}), \
         patch('discord_actions.get_event', return_value=evt), \
         patch('player_lifecycle.get_event', return_value=evt), \
         patch('player_lifecycle.save_event'), \
         patch('discord_actions.refresh_event_announcement'), \
         patch('discord_actions.add_event_log'), \
         patch('discord_actions.threading', SimpleNamespace(Thread=_SyncThread)):
        result, err = register_player_via_discord('evt1', '42', 'Riley', 'riley', host_url='http://t/')
    assert err is None
    post.assert_called_once()
    assert post.call_args.kwargs['json']['to'] == ['riley@example.com']
