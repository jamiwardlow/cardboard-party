"""Reports and the admin reports queue (#53)."""
from unittest.mock import MagicMock, patch

import pytest

from limiter import limiter
from tests.conftest import minimal_event

PROFILES = {'test_uid': {'name': 'Test User', 'email': 'test@example.com'},
            'bad_uid': {'name': 'Mean <Player>'},
            'demo-troublemaker': {'name': 'Demo Troublemaker', 'demo': True}}
DECK_EVENT = minimal_event(id='evt2', name='Deck Night', requires_decklists=True, closed_decklists=True, decklists_released=True,
                           players=[{'id': 'p1', 'name': 'Ann', 'decklist': {'text': '4 Bolt', 'name': 'Burn'}},
                                    {'id': 'p2', 'name': 'Bo', 'decklist': {'text': ''}}])
EVENTS = {'evt1': minimal_event(), 'evt2': DECK_EVENT, 'demo-night': minimal_event(id='demo-night', demo=True)}


@pytest.fixture(autouse=True)
def store():
    """In-memory reports collection plus mocked profiles/events/Resend."""
    limiter.reset()
    reports = {}

    def create(data):
        rid = f'r{len(reports) + 1}'
        reports[rid] = dict(data)
        return rid

    with patch('db.get_user_profile', side_effect=lambda uid: dict(PROFILES.get(uid, {}))), \
         patch('db.get_event', side_effect=lambda eid: EVENTS.get(eid)), \
         patch('db.create_report', side_effect=create), \
         patch('db.get_report', side_effect=lambda rid: {**reports[rid], 'id': rid} if rid in reports else None), \
         patch('db.update_report', side_effect=lambda rid, d: reports[rid].update(d)), \
         patch('db.list_open_reports', side_effect=lambda: [{**r, 'id': k} for k, r in reports.items()
                                                             if r['status'] == 'open']), \
         patch('db.is_admin', side_effect=lambda uid: uid == 'admin_uid'), \
         patch('gcp_secrets.get_secret', return_value='re_test'), \
         patch('requests.post') as post:
        post.return_value = MagicMock(ok=True, json=lambda: {'id': 'em_1'})
        yield {'reports': reports, 'post': post}


def _report(c, **kw):
    return c.post('/api/reports', json={'target_type': 'user', 'target_id': 'bad_uid',
                                         'reason': 'harassment', **kw})


def test_create_user_report_stores_and_emails_support(auth_client, store):
    res = _report(auth_client, note='kept messaging me')
    assert res.status_code == 201 and 'review it' in res.get_json()['message']
    r = store['reports'][res.get_json()['id']]
    assert r['reporter_id'] == 'test_uid' and r['status'] == 'open'
    assert (r['target_type'], r['target_id'], r['target_label']) == ('user', 'bad_uid', 'Mean <Player>')
    assert r['note'] == 'kept messaging me' and r['created_at'] and r['acted_by'] is None
    sent = store['post'].call_args.kwargs['json']
    assert sent['to'] == ['support@cardboardparty.gg'] and 'harassment' in sent['subject']
    assert 'Mean &lt;Player&gt;' in sent['html'] and '/admin' in sent['text']


def test_bearer_can_report(bearer_client, store):
    assert _report(bearer_client).status_code == 201


def test_signed_out_rejected(client, store):
    assert _report(client).status_code in (302, 401)
    assert not store['reports']


@pytest.mark.parametrize('body', [
    {'reason': 'bored'},
    {'target_type': 'user', 'target_id': 'nobody'},
    {'target_type': 'planet', 'target_id': 'bad_uid'},
    {'target_type': 'event', 'target_id': 'nope'},
    {'target_type': 'decklist', 'target_id': 'evt2/p2'},     # no decklist
    {'target_type': 'decklist', 'target_id': 'evt1/p1'},     # decklists not public
    {'note': 'x' * 1001},
])
def test_validation(auth_client, store, body):
    assert _report(auth_client, **body).status_code == 400
    assert not store['reports'] and not store['post'].called


def test_event_and_decklist_targets(auth_client, store):
    assert _report(auth_client, target_type='event', target_id='evt1', reason='spam').status_code == 201
    res = _report(auth_client, target_type='decklist', target_id='evt2/p1', reason='offensive')
    assert res.status_code == 201
    assert store['reports'][res.get_json()['id']]['target_label'] == 'Burn by Ann (Deck Night)'


def test_demo_targets_stored_without_email(auth_client, store):
    assert _report(auth_client, target_id='demo-troublemaker').status_code == 201
    assert _report(auth_client, target_type='event', target_id='demo-night').status_code == 201
    assert len(store['reports']) == 2 and not store['post'].called


def test_email_failure_still_stores(auth_client, store):
    store['post'].side_effect = RuntimeError('resend down')
    assert _report(auth_client).status_code == 201 and store['reports']


def test_rate_limited_per_user(auth_client, bearer_client, app, store):
    for _ in range(10):
        assert _report(auth_client).status_code == 201
    assert _report(auth_client).status_code == 429
    other = app.test_client()
    with other.session_transaction() as s:
        s['user'] = {'id': 'bad_uid', 'name': 'x', 'email': '', 'picture': ''}
    assert _report(other, target_id='test_uid').status_code == 201


def _admin(app):
    c = app.test_client()
    with c.session_transaction() as s:
        s['user'] = {'id': 'admin_uid', 'name': 'Admin', 'email': '', 'picture': ''}
    return c


def test_queue_and_dismiss_admin_only(auth_client, app, store):
    rid = _report(auth_client).get_json()['id']
    assert auth_client.get('/api/admin/reports').status_code == 403
    assert auth_client.post(f'/api/admin/reports/{rid}/dismiss').status_code == 403

    admin = _admin(app)
    assert [r['id'] for r in admin.get('/api/admin/reports').get_json()['reports']] == [rid]
    assert admin.post(f'/api/admin/reports/{rid}/dismiss').status_code == 200
    r = store['reports'][rid]
    assert r['status'] == 'dismissed' and r['acted_by'] == 'admin_uid' and r['acted_at']
    assert admin.get('/api/admin/reports').get_json()['reports'] == []
    assert admin.post(f'/api/admin/reports/{rid}/dismiss').status_code == 409
    assert admin.post('/api/admin/reports/nope/dismiss').status_code == 404


def test_admin_page_has_reports_section(app):
    with patch('routes.events.is_admin', return_value=True), \
         patch('routes.events.get_admins', return_value=[]):
        html = _admin(app).get('/admin').get_data(as_text=True)
    assert 'Open reports' in html and '/api/admin/reports' in html
