"""GET /api/me/events (#50): playing / waitlisted / running groups and paged past events."""
import pytest
from unittest.mock import patch
from tests.conftest import minimal_event

FUTURE, PAST = '2999-01-01', '2000-01-01'
ME = {'id': 'test_uid', 'google_id': 'test_uid', 'name': 'Me'}


def _finished(**kw):
    return minimal_event(status='finished', rounds=[[{'player1_id': 'a', 'player2_id': 'b',
                                                      'winner_id': 'a', 'result': '2-0-0'}]], **kw)


@pytest.fixture()
def events(request):
    evs = request.param if hasattr(request, 'param') else []
    with patch('event_queries.list_events', return_value=evs), \
         patch('event_view.get_user_profile', return_value={}), \
         patch('event_view.is_admin', return_value=False):
        yield evs


def _ids(items):
    return [e['id'] for e in items]


ROLE_EVENTS = [
    minimal_event(id='play', owner_id='x', date=FUTURE, players=[ME]),
    minimal_event(id='wait', owner_id='x', date=FUTURE,
                  waitlist=[{'id': 'w1', 'google_id': 'test_uid', 'status': 'waitlisted'}]),
    minimal_event(id='left', owner_id='x', date=FUTURE,
                  waitlist=[{'id': 'w2', 'google_id': 'test_uid', 'status': 'removed_by_self'}]),
    minimal_event(id='own', date=FUTURE),
    minimal_event(id='coorg', owner_id='x', date=FUTURE, co_organizer_ids=['test_uid']),
    minimal_event(id='other', owner_id='x', date=FUTURE),
]


@pytest.mark.parametrize('events', [ROLE_EVENTS], indirect=True)
@pytest.mark.parametrize('client_name', ['auth_client', 'bearer_client'])
def test_groups_by_role_with_cookie_and_bearer(events, client_name, request):
    c = request.getfixturevalue(client_name)
    body = c.get('/api/me/events').get_json()
    assert _ids(body['playing']) == ['play']
    assert _ids(body['waitlisted']) == ['wait']
    assert sorted(_ids(body['running'])) == ['coorg', 'own']
    assert body['past'] == [] and body['past_next_offset'] is None
    # Went through build_event_view.
    assert body['running'][0]['can_manage'] is True and 'standings' in body['playing'][0]


def test_signed_out_is_401(client, events):
    assert client.get('/api/me/events').status_code == 401


@pytest.mark.parametrize('events', [[
    minimal_event(id='later', players=[ME], date='2999-06-01'),
    minimal_event(id='soon', players=[ME], date='2999-01-01'),
    minimal_event(id='live', players=[ME], date=PAST,   # league started in the past, still running
                  rounds=[[{'player1_id': 'a', 'player2_id': 'b', 'winner_id': None}]], num_rounds=3),
    _finished(id='done', owner_id='x', players=[ME], date=PAST),
    minimal_event(id='stale', players=[ME], date=PAST),  # never paired, date gone
    _finished(id='oldwait', owner_id='x', date=PAST,
              waitlist=[{'id': 'w', 'google_id': 'test_uid', 'status': 'waitlisted'}]),
]], indirect=True)
def test_current_first_in_progress_pinned_and_past_split(auth_client, events):
    body = auth_client.get('/api/me/events').get_json()
    assert _ids(body['playing']) == ['live', 'soon', 'later']
    assert sorted(_ids(body['past'])) == ['done', 'stale']   # past waitlist place dropped
    assert body['past'][0]['my_roles'] == ['playing']


@pytest.mark.parametrize('events', [[
    _finished(id=f'p{i}', date=f'2001-01-{i + 1:02d}') for i in range(5)
]], indirect=True)
def test_past_is_paged_newest_first(auth_client, events):
    r1 = auth_client.get('/api/me/events?past_limit=2').get_json()
    assert _ids(r1['past']) == ['p4', 'p3'] and r1['past_total'] == 5 and r1['past_next_offset'] == 2
    r3 = auth_client.get('/api/me/events?past_limit=2&past_offset=4').get_json()
    assert _ids(r3['past']) == ['p0'] and r3['past_next_offset'] is None
    assert auth_client.get('/api/me/events?past_limit=x').status_code == 400
