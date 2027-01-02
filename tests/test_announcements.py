"""Organizer announcements (#64): POST /api/events/<id>/announce, default-off email with
List-Unsubscribe headers, and the signed /unsubscribe/<token> page."""
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import pytest

import notify
from limiter import limiter
from tests.conftest import minimal_event

PLAYERS = [{'id': 'p1', 'name': 'Ada', 'google_id': 'g1'},
           {'id': 'p2', 'name': 'Gone', 'google_id': 'g2', 'dropped': True},
           {'id': 'p3', 'name': 'Ghost', 'google_id': None}]


def _event(**kw):
    return minimal_event(**{'id': 'evt1', 'owner_id': 'test_uid', 'players': PLAYERS, **kw})


class _SyncThread:
    def __init__(self, target, args=(), **kw):
        self.target, self.args = target, args

    def start(self):
        self.target(*self.args)


@pytest.fixture(autouse=True)
def _reset_limits():
    limiter.reset()
    yield
    limiter.reset()


@contextmanager
def world(event, profile):
    """Serve `event` and `profile` (for every account); mock Resend, Discord and push."""
    with patch('routes.events.get_event', return_value=event), \
         patch('routes.events.is_admin', return_value=False), \
         patch('routes.events._log_action'), \
         patch('routes.events.threading', MagicMock(Thread=_SyncThread)), \
         patch('db.get_user_profile', return_value=profile), \
         patch('db.list_push_tokens', return_value=[]), \
         patch('gcp_secrets.get_secret', return_value='re_test'), \
         patch('discord_api.dm_user'), \
         patch('requests.post') as post:
        post.return_value = MagicMock(ok=True, json=lambda: {'id': 'em_1'})
        yield post


def _emails(post):
    return [c.kwargs['json'] for c in post.call_args_list if 'resend' in c.args[0]]


def _announce(client, msg='Doors at 6'):
    return client.post('/api/events/evt1/announce', json={'message': msg})


# ── permission ─────────────────────────────────────────────────────────────────

def test_non_manager_gets_403(auth_client):
    with world(_event(owner_id='someone_else'), {}) as post:
        assert _announce(auth_client).status_code == 403
    assert _emails(post) == []


def test_co_organizer_may_announce(auth_client):
    with world(_event(owner_id='x', co_organizer_ids=['test_uid']), {}):
        assert _announce(auth_client).status_code == 202


def test_signed_out_is_refused(client):
    with world(_event(), {}):
        assert _announce(client).status_code in (302, 401)


def test_missing_event_404(auth_client):
    with world(None, {}):
        assert _announce(auth_client).status_code == 404


def test_empty_message_400(auth_client):
    with world(_event(), {}):
        assert _announce(auth_client, '   ').status_code == 400


# ── rate limit ─────────────────────────────────────────────────────────────────

def test_rate_limited_per_event(auth_client):
    with world(_event(), {}):
        for _ in range(5):
            assert _announce(auth_client).status_code == 202
        r = _announce(auth_client)
    assert r.status_code == 429


def test_rejected_calls_do_not_spend_the_budget(auth_client):
    with world(_event(), {}):
        for _ in range(6):
            assert _announce(auth_client, '').status_code == 400
        assert _announce(auth_client).status_code == 202


# ── delivery ───────────────────────────────────────────────────────────────────

def test_email_off_by_default(auth_client):
    with world(_event(), {'email': 'ada@example.com'}) as post:
        assert _announce(auth_client).status_code == 202
    assert _emails(post) == []


def test_opted_in_player_gets_email_with_unsubscribe_headers(auth_client, app):
    profile = {'email': 'ada@example.com',
               'notification_prefs': {'announcements': {'email': True}}}
    with world(_event(), profile) as post:
        assert _announce(auth_client, 'Doors at <6>').status_code == 202
    sent = _emails(post)
    assert len(sent) == 1   # the dropped player and the ghost get nothing
    body = sent[0]
    assert body['to'] == ['ada@example.com'] or body['to'] == 'ada@example.com'
    assert 'Doors at &lt;6&gt;' in body['html']
    h = body['headers']
    assert h['List-Unsubscribe-Post'] == 'List-Unsubscribe=One-Click'
    url = h['List-Unsubscribe'].strip('<>')
    token = url.rsplit('/unsubscribe/', 1)[1]
    assert notify.read_unsubscribe_token(app.secret_key, token) == 'g1'
    assert url in body['html'] and url in body['text']


def test_demo_event_sends_nothing(auth_client):
    profile = {'email': 'ada@example.com',
               'notification_prefs': {'announcements': {'email': True}}}
    with world(_event(demo=True), profile) as post, patch('discord_api.dm_user') as dm:
        assert _announce(auth_client).status_code == 202
    assert _emails(post) == [] and not dm.called


# ── unsubscribe ────────────────────────────────────────────────────────────────

def _token(app, uid='g1'):
    return notify.unsubscribe_token(app.secret_key, uid)


def test_unsubscribe_get_changes_nothing(client, app):
    with patch('routes.notification_prefs.get_user_profile', return_value={'name': 'Ada'}), \
         patch('routes.notification_prefs.save_user_profile') as save:
        r = client.get(f'/unsubscribe/{_token(app)}')
    assert r.status_code == 200 and b'<form method="post"' in r.data
    save.assert_not_called()


def test_unsubscribe_post_turns_announcement_email_off(client, app):
    with patch('routes.notification_prefs.get_user_profile', return_value={'name': 'Ada'}), \
         patch('routes.notification_prefs.save_user_profile') as save:
        r = client.post(f'/unsubscribe/{_token(app)}')
    assert r.status_code == 200
    save.assert_called_once_with('g1', {'notification_prefs': {'announcements': {'email': False}}})


def test_unsubscribe_forged_token_404(client):
    with patch('routes.notification_prefs.save_user_profile') as save:
        assert client.post('/unsubscribe/forged.token').status_code == 404
        assert client.get('/unsubscribe/forged.token').status_code == 404
    save.assert_not_called()
