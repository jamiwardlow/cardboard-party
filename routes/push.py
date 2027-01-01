"""Push devices (#65): the app registers its Expo push token here (cookie or bearer), and
App Engine cron calls /tasks/push-receipts every 15 minutes to settle Expo receipts."""

import re

from flask import Blueprint, abort, jsonify, request

import db
import notify
from routes.auth import _bearer_token, get_current_user, hash_token, login_required

push_bp = Blueprint('push', __name__)

# Also a Firestore doc id, so no '/' and a sane length.
TOKEN_RE = re.compile(r'^Expo(nent)?PushToken\[[A-Za-z0-9_\-:.]{1,200}\]$')


@push_bp.route('/api/me/devices', methods=['POST'])
@login_required
def register_device():
    token = (request.get_json(silent=True) or {}).get('token')
    if not isinstance(token, str) or not TOKEN_RE.match(token):
        return jsonify({'error': 'Expected {"token": "ExponentPushToken[...]"}'}), 400
    bearer = _bearer_token()
    # The bearer's hash lets POST /api/auth/logout drop this device with the token.
    db.save_push_device(token, get_current_user()['id'], hash_token(bearer) if bearer else None)
    return jsonify({'ok': True})


@push_bp.route('/api/me/devices/<path:token>', methods=['DELETE'])
@login_required
def unregister_device(token):
    dev = db.get_push_device(token) if TOKEN_RE.match(token) else None
    if dev and dev.get('user_id') == get_current_user()['id']:
        db.delete_push_device(token)
    return jsonify({'ok': True})   # idempotent: unknown or someone else's token is a no-op


@push_bp.route('/tasks/push-receipts', methods=['GET'])
def push_receipts():
    # App Engine strips X-Appengine-Cron from outside requests, so only cron gets past this.
    if request.headers.get('X-Appengine-Cron') != 'true':
        abort(403)
    return jsonify({'settled': notify.check_push_receipts()})
