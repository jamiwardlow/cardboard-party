"""One-way blocking (#54): the signed-in user (cookie or bearer) blocks, unblocks and
lists other accounts. Stored as `blocked_ids` on users/<id>; applied on read by
event_view.mask_blocked and the profile/public-deck routes. The blocked user sees no change."""

from flask import Blueprint, jsonify, request

import db
from routes.auth import login_required, get_current_user

blocks_bp = Blueprint('blocks', __name__)

MAX_BLOCKS = 1000   # keeps users/<id> well under Firestore's 1 MiB doc limit


def _blocked(uid: str) -> list[str]:
    return list(db.get_user_profile(uid).get('blocked_ids') or [])


def _listing(uid: str):
    blocks = []
    for bid in _blocked(uid):
        p = db.get_user_profile(bid)
        blocks.append({'id': bid, 'name': p.get('name', '') if p else ''})
    return jsonify({'blocks': blocks})


@blocks_bp.route('/api/me/blocks', methods=['GET'])
@login_required
def list_blocks():
    return _listing(get_current_user()['id'])


@blocks_bp.route('/api/me/blocks', methods=['POST'])
@login_required
def block_user():
    uid = get_current_user()['id']
    target = str((request.get_json(silent=True) or {}).get('user_id') or '').strip()
    if not target or not db.get_user_profile(target):
        return jsonify({'error': 'Player not found.'}), 404
    if target == uid:
        return jsonify({'error': "You can't block yourself."}), 400
    ids = _blocked(uid)
    if target not in ids:
        if len(ids) >= MAX_BLOCKS:
            return jsonify({'error': f'You can block at most {MAX_BLOCKS} players.'}), 400
        db.save_user_profile(uid, {'blocked_ids': ids + [target]})
    return _listing(uid)


@blocks_bp.route('/api/me/blocks/<path:target>', methods=['DELETE'])
@login_required
def unblock_user(target):
    uid = get_current_user()['id']
    ids = _blocked(uid)
    if target in ids:
        db.save_user_profile(uid, {'blocked_ids': [i for i in ids if i != target]})
    return _listing(uid)
