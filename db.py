import time
from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

_db = None

def get_db():
    """Returns a Firestore client (lazily initialized)."""
    global _db
    if _db is None:
        _db = firestore.Client()
    return _db


# ── Events ─────────────────────────────────────────────────────────────────────

def create_event(data: dict) -> str:
    db = get_db()
    ref = db.collection('events').document()
    stored = {**data, 'id': ref.id}
    if 'rounds' in stored:
        stored['rounds'] = _flatten_rounds(stored['rounds'])
    ref.set(stored)
    return ref.id

def get_event(event_id: str) -> dict | None:
    doc = get_db().collection('events').document(event_id).get()
    if not doc.exists:
        return None
    data = doc.to_dict()
    if 'rounds' in data:
        data['rounds'] = _unflatten_rounds(data['rounds'])
    return data

def save_event(event_id: str, data: dict):
    stored = {**data}
    if 'rounds' in stored:
        stored['rounds'] = _flatten_rounds(stored['rounds'])
    get_db().collection('events').document(event_id).set(stored, merge=True)

def delete_event(event_id: str):
    get_db().collection('events').document(event_id).delete()

def set_player_field(event_id: str, player_id: str, field: str, value):
    """Atomically set one field on a single player.

    Read-modify-write of the whole `players` array isn't safe under concurrency:
    two overlapping requests start from the same snapshot, so the later write
    clobbers the earlier one (a lost update — e.g. a "dropped" player left active,
    or a check-in undone). Running it in a transaction serializes them.

    Returns the updated player dict, or None if the event or player is gone.
    """
    db = get_db()
    ref = db.collection('events').document(event_id)
    transaction = db.transaction()

    @firestore.transactional
    def _apply(txn):
        snapshot = ref.get(transaction=txn)
        if not snapshot.exists:
            return None
        players = snapshot.to_dict().get('players', [])
        target = next((p for p in players if p['id'] == player_id), None)
        if target is None:
            return None
        target[field] = value
        txn.update(ref, {'players': players})
        return target

    return _apply(transaction)

def set_player_dropped(event_id: str, player_id: str, dropped: bool):
    """Atomically flip a single player's `dropped` flag (see set_player_field)."""
    return set_player_field(event_id, player_id, 'dropped', dropped)

def list_events() -> list[dict]:
    events = []
    for doc in get_db().collection('events').stream():
        data = doc.to_dict()
        if 'rounds' in data:
            data['rounds'] = _unflatten_rounds(data['rounds'])
        events.append(data)
    return events


# ── Admins ─────────────────────────────────────────────────────────────────────
# Stored as a single Firestore document: { admins: [{id, email, name}] }

_ADMIN_DOC = 'config/admins'

# The admins list is read on nearly every request (is_admin / _can_manage — once
# per non-owned event in the events listing) but changes very rarely, so cache it
# in-process with a short TTL. Writes invalidate it locally; other instances pick
# up a change within the TTL. A restart/redeploy always starts fresh.
_admins_cache = {'data': None, 'ts': 0.0}
_ADMINS_TTL = 5.0

def _invalidate_admins_cache():
    _admins_cache['data'] = None

def get_admins() -> list[dict]:
    now = time.time()
    if _admins_cache['data'] is not None and (now - _admins_cache['ts']) < _ADMINS_TTL:
        return _admins_cache['data']
    doc = get_db().document(_ADMIN_DOC).get()
    admins = doc.to_dict().get('admins', []) if doc.exists else []
    _admins_cache['data'], _admins_cache['ts'] = admins, now
    return admins

def is_admin(google_id: str) -> bool:
    return any(a['id'] == google_id for a in get_admins())

def add_admin(google_id: str, email: str, name: str):
    admins = get_admins()
    if any(a['id'] == google_id for a in admins):
        return  # already an admin
    admins.append({'id': google_id, 'email': email, 'name': name})
    get_db().document(_ADMIN_DOC).set({'admins': admins})
    _invalidate_admins_cache()

def remove_admin(google_id: str):
    admins = [a for a in get_admins() if a['id'] != google_id]
    get_db().document(_ADMIN_DOC).set({'admins': admins})
    _invalidate_admins_cache()


# ── Firestore nested-array workaround ─────────────────────────────────────────

def _flatten_rounds(rounds: list) -> list:
    flat = []
    for round_num, matches in enumerate(rounds):
        for match in matches:
            flat.append({**match, 'round_num': round_num})
    return flat

def _unflatten_rounds(flat: list) -> list:
    if not flat:
        return []
    num_rounds = max(m['round_num'] for m in flat) + 1
    rounds = [[] for _ in range(num_rounds)]
    for match in flat:
        rn = match['round_num']
        rounds[rn].append({k: v for k, v in match.items() if k != 'round_num'})
    return rounds


# ── Users ──────────────────────────────────────────────────────────────────────
# Stores persistent profile data keyed by Google ID.
# This is separate from the player entries inside each event, which are
# snapshots at registration time. The users collection is the source of
# truth for display name and Discord handle going forward.

def get_user_profile(google_id: str) -> dict:
    doc = get_db().collection('users').document(google_id).get()
    return doc.to_dict() if doc.exists else {}

def save_user_profile(google_id: str, data: dict):
    get_db().collection('users').document(google_id).set(data, merge=True)

# ── Push devices (#65) ───────────────────────────────────────────────────────
# push_devices/<Expo token>: {user_id, kind, auth_token_hash, updated}. Keyed by token so a
# device belongs to one account at a time and cleanup needs no user id.
# push_tickets/<Expo ticket id>: {token, sent_at}, kept until its receipt is checked.

def _push_devices():
    return get_db().collection('push_devices')

def has_devices(google_id: str) -> bool:
    """True if the user has registered a push device."""
    return any(_push_devices().where(filter=FieldFilter('user_id', '==', google_id)).limit(1).stream())

def save_push_device(token: str, user_id: str, auth_token_hash: str | None = None):
    _push_devices().document(token).set({'user_id': user_id, 'kind': 'expo',
                                         'auth_token_hash': auth_token_hash,
                                         'updated': firestore.SERVER_TIMESTAMP})

def get_push_device(token: str) -> dict | None:
    doc = _push_devices().document(token).get()
    return doc.to_dict() if doc.exists else None

def delete_push_device(token: str):
    _push_devices().document(token).delete()

def list_push_tokens(user_id: str) -> list:
    return [d.id for d in _push_devices().where(filter=FieldFilter('user_id', '==', user_id)).stream()]

def delete_push_devices_where(field: str, value: str):
    """Drop every device whose `field` (user_id or auth_token_hash) equals value."""
    for d in _push_devices().where(filter=FieldFilter(field, '==', value)).stream():
        d.reference.delete()

def save_push_ticket(ticket_id: str, token: str):
    get_db().collection('push_tickets').document(ticket_id).set(
        {'token': token, 'sent_at': firestore.SERVER_TIMESTAMP})

def due_push_tickets(before) -> dict:
    """Up to 1000 tickets sent at or before `before`: {ticket_id: {token, sent_at}}."""
    q = get_db().collection('push_tickets').where(
        filter=FieldFilter('sent_at', '<=', before)).limit(1000).stream()
    return {d.id: d.to_dict() for d in q}

def delete_push_tickets(ids):
    for i in ids:
        get_db().collection('push_tickets').document(i).delete()

def effective_picture(profile: dict) -> str:
    """The avatar to show: custom upload, else Google picture, else Discord picture."""
    return (profile.get('avatar_url') or profile.get('google_picture')
            or profile.get('discord_picture') or '')

def user_exists(google_id: str) -> bool:
    return get_db().collection('users').document(google_id).get().exists

def delete_user_profile(google_id: str):
    get_db().collection('users').document(google_id).delete()
    delete_push_devices_where('user_id', google_id)   # #65: no pushes to a deleted account

# ── App bearer tokens (#47) ──────────────────────────────────────────────────
# auth_tokens/<sha256 of token>: {user_id, created, last_used}. Raw token never stored.

def get_auth_token(token_hash: str) -> dict | None:
    doc = get_db().collection('auth_tokens').document(token_hash).get()
    return doc.to_dict() if doc.exists else None

def save_auth_token(token_hash: str, data: dict):
    get_db().collection('auth_tokens').document(token_hash).set(data, merge=True)

def delete_auth_token(token_hash: str):
    get_db().collection('auth_tokens').document(token_hash).delete()

def delete_user_auth_tokens(user_id: str):
    """Sign a user out of every app device (Apple consent revoked, #60)."""
    for doc in get_db().collection('auth_tokens').where('user_id', '==', user_id).stream():
        doc.reference.delete()

# auth_grants/<sha256 of value>: short-lived single-use app sign-in codes and link
# nonces (#48): {kind, user_id, expires, challenge?, link?}. Firestore TTL on `expires`
# clears unconsumed ones.

def save_auth_grant(grant_hash: str, data: dict):
    get_db().collection('auth_grants').document(grant_hash).set(data)

def consume_auth_grant(grant_hash: str) -> dict | None:
    """Read and delete a grant in one transaction, so it can be used only once."""
    db = get_db()
    ref = db.collection('auth_grants').document(grant_hash)

    @firestore.transactional
    def _take(txn):
        snap = ref.get(transaction=txn)
        if not snap.exists:
            return None
        txn.delete(ref)
        return snap.to_dict()
    return _take(db.transaction())

def list_users() -> list[dict]:
    """All known user profiles, each including its google_id (the document id)."""
    users = []
    for doc in get_db().collection('users').stream():
        data = doc.to_dict() or {}
        data['google_id'] = doc.id
        users.append(data)
    return users

def find_user_by_email(email: str) -> dict | None:
    """Return the user profile whose stored email matches (case-insensitive), or None."""
    email = email.strip().lower()
    for doc in get_db().collection('users').stream():
        data = doc.to_dict() or {}
        if (data.get('email') or '').lower() == email:
            data['google_id'] = doc.id
            return data
    return None

def find_user_by_discord_handle(handle: str) -> dict | None:
    """Return the user profile whose stored discord handle matches (case-insensitive), or None."""
    handle = handle.lstrip('@').strip().lower()
    for doc in get_db().collection('users').stream():
        data = doc.to_dict() or {}
        if (data.get('discord') or '').lower() == handle:
            data['google_id'] = doc.id
            return data
    return None

def find_user_by_discord_id(discord_id: str) -> dict | None:
    """Return the user profile whose stored discord_id matches, or None.
    Uses a targeted Firestore query rather than a full collection scan."""
    return _find_user_by('discord_id', str(discord_id))

def find_user_by_google_sub(sub: str) -> dict | None:
    """The account a Google identity was linked into (#48); Google-first accounts
    are keyed by the sub itself and have no google_sub field."""
    return _find_user_by('google_sub', sub)

def find_user_by_apple_id(apple_id: str) -> dict | None:
    """The account an Apple identity (`sub`) belongs to, or None."""
    return _find_user_by('apple_id', apple_id)

def _find_user_by(field: str, value: str) -> dict | None:
    docs = list(get_db().collection('users').where(
        filter=FieldFilter(field, '==', value)
    ).limit(1).stream())
    if not docs:
        return None
    data = docs[0].to_dict() or {}
    data['google_id'] = docs[0].id
    return data

def resolve_pending_co_organizer(email: str, google_id: str):
    """On sign-in, replace any pending:<email> co-organizer entries with the real google_id."""
    pending_key = f'pending:{email.lower()}'
    db = get_db()
    docs = db.collection('events').where(
        filter=FieldFilter('co_organizer_ids', 'array_contains', pending_key)
    ).stream()
    for doc in docs:
        ids = doc.to_dict().get('co_organizer_ids', [])
        new_ids = [google_id if x == pending_key else x for x in ids]
        doc.reference.update({'co_organizer_ids': new_ids})


# ── Event invites (Discord DMs) ──────────────────────────────────────────────
# Each invite a Discord user sends is logged so we can rate-limit senders and
# avoid re-pestering the same recipient about the same event. Recipients can
# opt out entirely (stored by their numeric Discord ID, since a recipient may
# have no account here). Queries use single-field equality filters only, so no
# composite Firestore index is needed; small result sets are filtered in Python.

def record_invite(inviter_id: str, target_id: str, event_id: str, ts: float):
    """Log that `inviter_id` invited `target_id` to `event_id` at unix time `ts`."""
    get_db().collection('invites').add({
        'inviter_id': str(inviter_id), 'target_id': str(target_id),
        'event_id': event_id, 'ts': ts})

def recent_invite_count(inviter_id: str, since_ts: float) -> int:
    """How many invites this sender has logged since `since_ts` (rate limiting)."""
    q = get_db().collection('invites').where(
        filter=FieldFilter('inviter_id', '==', str(inviter_id))).stream()
    return sum(1 for d in q if (d.to_dict().get('ts') or 0) >= since_ts)

def target_invited_since(target_id: str, event_id: str, since_ts: float) -> bool:
    """Whether `target_id` has already been invited to `event_id` since `since_ts`
    (dedupe — by anyone, so the recipient isn't pestered repeatedly)."""
    q = get_db().collection('invites').where(
        filter=FieldFilter('target_id', '==', str(target_id))).stream()
    return any(d.to_dict().get('event_id') == event_id
               and (d.to_dict().get('ts') or 0) >= since_ts for d in q)

def set_invite_optout(discord_id: str, opted_out: bool = True):
    """Record (or clear) a recipient's choice not to receive event invites."""
    ref = get_db().collection('invite_optouts').document(str(discord_id))
    if opted_out:
        ref.set({'opted_out': True})
    else:
        ref.delete()

def is_invite_opted_out(discord_id: str) -> bool:
    return get_db().collection('invite_optouts').document(str(discord_id)).get().exists


# ── Reports (#53) ────────────────────────────────────────────────────────────
# One doc per report: reporter_id, target_type/target_id/target_label, reason, note,
# status (open / dismissed / actioned), acted_by, created_at, acted_at.

def create_report(data: dict) -> str:
    _, ref = get_db().collection('reports').add(data)
    return ref.id

def get_report(report_id: str) -> dict | None:
    doc = get_db().collection('reports').document(report_id).get()
    return {**doc.to_dict(), 'id': doc.id} if doc.exists else None

def update_report(report_id: str, data: dict):
    get_db().collection('reports').document(report_id).set(data, merge=True)

def list_open_reports() -> list[dict]:
    """Open reports, oldest first (single-field filter, sorted in Python)."""
    q = get_db().collection('reports').where(
        filter=FieldFilter('status', '==', 'open')).stream()
    return sorted(({**d.to_dict(), 'id': d.id} for d in q), key=lambda r: r.get('created_at'))


# ── Event activity log ───────────────────────────────────────────────────────
# Append-only audit of notable actions on an event (e.g. waitlist promotions),
# stored one doc per entry so the log can grow without bloating the event
# document. Queried by event_id (single-field equality, no composite index) and
# sorted by timestamp in Python — same shape as the invites collection above.

def add_event_log(event_id: str, entry: dict):
    """Append an audit entry for an event. `entry` carries the action/actor/detail
    and an ISO `at` timestamp (set by the caller); event_id is added here."""
    get_db().collection('event_logs').add({**entry, 'event_id': str(event_id)})

def list_event_log(event_id: str, limit: int = 200) -> list[dict]:
    """An event's audit entries, newest first."""
    q = get_db().collection('event_logs').where(
        filter=FieldFilter('event_id', '==', str(event_id))).stream()
    entries = [d.to_dict() for d in q]
    entries.sort(key=lambda x: x.get('at', ''), reverse=True)
    return entries[:limit]


# ── Waitlist (transactional promotion) ───────────────────────────────────────

def promote_waitlist_entry(event_id: str, wid: str, build_player, promoter: dict, now: str):
    """Promote a waitlisted entry into the players list, transactionally so two
    organizers can't both fill the last seat. `build_player(record, index)` returns
    the new player dict. Returns one of:
      ('ok', player) | ('full', None) | ('gone', None) | ('missing', None)
    ('missing' = no such still-waitlisted entry; 'gone' = event deleted)."""
    db = get_db()
    ref = db.collection('events').document(event_id)
    transaction = db.transaction()

    @firestore.transactional
    def _apply(txn):
        snapshot = ref.get(transaction=txn)
        if not snapshot.exists:
            return ('gone', None)
        data = snapshot.to_dict()
        players = data.get('players', [])
        waitlist = data.get('waitlist', [])
        rec = next((w for w in waitlist if w.get('id') == wid), None)
        if not rec or rec.get('status') != 'waitlisted':
            return ('missing', None)
        cap = data.get('registration_cap', 0)
        active = [p for p in players if not p.get('dropped')]
        if cap and len(active) >= cap:
            return ('full', None)
        player = build_player(rec, len(players))
        players.append(player)
        rec['status'] = 'promoted'
        rec['promoted_at'] = now
        rec['promoted_by'] = promoter
        txn.update(ref, {'players': players, 'waitlist': waitlist})
        return ('ok', player)

    return _apply(transaction)


def merge_profiles(source_id: str, target_id: str) -> dict:
    """Re-point every event entry from `source_id` to `target_id`, backfill any
    profile fields the target is missing from the source, then delete the source
    profile. A shared-event collision just leaves two target-linked entries (safe —
    deleting an entry would break its matches)."""
    reassigned = 0
    for e in list_events():
        changed = False
        for p in e.get('players', []):
            if p.get('google_id') == source_id:
                p['google_id'] = target_id
                changed = True
                reassigned += 1
        if changed:
            save_event(e['id'], {'players': e['players']})
    src, tgt = get_user_profile(source_id), get_user_profile(target_id)
    fill = {k: src[k] for k in ('apple_id', 'apple_refresh_token', 'apple_client_id',
                                'discord', 'discord_id', 'discord_picture',
                                'google_picture', 'avatar_url', 'avatar_object',
                                'email', 'about', 'pronouns', 'pronunciation', 'name')
            if src.get(k) and not tgt.get(k)}
    if fill:
        save_user_profile(target_id, fill)
    delete_user_profile(source_id)
    return {'reassigned': reassigned}
