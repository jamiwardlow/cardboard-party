"""GET/PUT /api/me/notification-prefs — per-category, per-channel notification settings
(cookie or bearer). Stored prefs only change when the user PUTs; OS-permission or token
state never rewrites them (#18)."""

from flask import Blueprint, jsonify, request

from db import get_user_profile, save_user_profile, has_devices
from notify import CATEGORIES, CHANNELS, LOCKED, effective_prefs
from routes.auth import login_required, get_current_user

prefs_bp = Blueprint('notification_prefs', __name__)


@prefs_bp.route('/api/me/notification-prefs', methods=['GET'])
@login_required
def get_prefs():
    uid = get_current_user()['id']
    profile = get_user_profile(uid)
    return jsonify({
        'prefs': effective_prefs(profile.get('notification_prefs')),
        'discord_linked': bool(profile.get('discord_id')),
        'has_devices': has_devices(uid),
    })


@prefs_bp.route('/api/me/notification-prefs', methods=['PUT'])
@login_required
def put_prefs():
    uid = get_current_user()['id']
    if not get_user_profile(uid):
        return jsonify({'error': 'Account not found. Please sign in again.'}), 401
    body = (request.get_json(silent=True) or {}).get('prefs')
    if not isinstance(body, dict):
        return jsonify({'error': 'Expected {"prefs": {category: {channel: bool}}}'}), 400
    updates = {}
    for cat, chans in body.items():
        if cat not in CATEGORIES or not isinstance(chans, dict):
            return jsonify({'error': f'Unknown category: {cat}'}), 400
        for ch, val in chans.items():
            if ch not in CHANNELS or not isinstance(val, bool):
                return jsonify({'error': f'Invalid setting: {cat}.{ch}'}), 400
            if (cat, ch) in LOCKED:
                return jsonify({'error': f'{cat}.{ch} is not configurable'}), 400
            updates.setdefault(cat, {})[ch] = val
    if updates:
        save_user_profile(uid, {'notification_prefs': updates})   # merge=True deep-merges maps
    return jsonify({'prefs': effective_prefs(get_user_profile(uid).get('notification_prefs'))})
