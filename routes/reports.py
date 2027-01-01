"""User reports (#53): POST /api/reports (cookie or bearer) and the global-admin queue.

Targets: a user (account id), an event (event id) or a public decklist
('<event_id>/<player_id>'). Each new report emails the support address, except when
the reporter, the target account or the target event is demo (#25)."""

import logging
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request, url_for

import db
import emails
import notify
from event_queries import is_decklist_public
from limiter import limiter, _client_ip
from routes.auth import login_required, get_current_user

reports_bp = Blueprint('reports', __name__)

REASONS = ('spam', 'offensive', 'harassment', 'other')
NOTE_MAX = 1000


def _reporter_key() -> str:
    """Rate-limit per signed-in user; unsigned requests (401 anyway) fall back to IP."""
    user = get_current_user()
    return f"user:{user['id']}" if user else _client_ip()


def _target(kind: str, tid: str):
    """(label, is_demo) for an existing reportable target, else None."""
    if kind == 'user':
        p = db.get_user_profile(tid) if tid else {}
        return (p.get('name', ''), bool(p.get('demo'))) if p else None
    if kind == 'event':
        e = db.get_event(tid)
        return (e.get('name', ''), bool(e.get('demo'))) if e else None
    if kind == 'decklist':
        event_id, _, player_id = tid.partition('/')
        e = db.get_event(event_id) if player_id else None
        if not e or not is_decklist_public(e):
            return None
        p = next((p for p in e.get('players', []) if p.get('id') == player_id), None)
        dl = (p or {}).get('decklist') or {}
        if not (dl.get('text') or '').strip():
            return None
        label = f"{dl.get('name') or 'Decklist'} by {p.get('name', '')} ({e.get('name', '')})"
        return label, bool(e.get('demo'))
    return None


@reports_bp.route('/api/reports', methods=['POST'])
@login_required
@limiter.limit('10 per hour', key_func=_reporter_key)
def create_report():
    uid = get_current_user()['id']
    body = request.get_json(silent=True) or {}
    kind = body.get('target_type')
    tid = str(body.get('target_id') or '').strip()
    reason = body.get('reason')
    note = body.get('note') or ''
    if reason not in REASONS:
        return jsonify({'error': f"reason must be one of: {', '.join(REASONS)}"}), 400
    if not isinstance(note, str) or len(note) > NOTE_MAX:
        return jsonify({'error': f'note must be text of at most {NOTE_MAX} characters'}), 400
    target = _target(kind, tid)
    if not target:
        return jsonify({'error': 'Nothing to report there.'}), 400
    label, target_demo = target
    report = {
        'reporter_id': uid, 'target_type': kind, 'target_id': tid, 'target_label': label,
        'reason': reason, 'note': note.strip(), 'status': 'open',
        'acted_by': None, 'created_at': datetime.now(timezone.utc), 'acted_at': None,
    }
    report_id = db.create_report(report)
    if not (target_demo or db.get_user_profile(uid).get('demo')):
        try:
            notify.send_email(emails.SUPPORT, **emails.report_notice(
                report, url_for('events.admin_page', _external=True)))
        except Exception:
            logging.exception('report email failed for %s', report_id)
    return jsonify({'ok': True, 'id': report_id,
                    'message': 'Thanks, we got your report and will review it within 24 hours.'}), 201


def _admin_or_403():
    return None if db.is_admin(get_current_user()['id']) else (jsonify({'error': 'Admins only.'}), 403)


@reports_bp.route('/api/admin/reports', methods=['GET'])
@login_required
def list_reports():
    if denied := _admin_or_403():
        return denied
    return jsonify({'reports': db.list_open_reports()})


@reports_bp.route('/api/admin/reports/<report_id>/dismiss', methods=['POST'])
@login_required
def dismiss_report(report_id):
    if denied := _admin_or_403():
        return denied
    r = db.get_report(report_id)
    if not r:
        return jsonify({'error': 'Report not found.'}), 404
    if r.get('status') != 'open':
        return jsonify({'error': f"Report is already {r.get('status')}."}), 409
    db.update_report(report_id, {'status': 'dismissed', 'acted_by': get_current_user()['id'],
                                 'acted_at': datetime.now(timezone.utc)})
    return jsonify({'ok': True})
