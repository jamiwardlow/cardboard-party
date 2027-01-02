"""
One dispatcher for user notifications (#62; model decided in #18).

    notify(recipients, category, payload) -> [{channel: sender result}, ...]

recipient: {'google_id': <account id or None>, 'discord_id': <numeric id or None>}
payload:   {'title', 'body', 'link'}; a channel may take a native override under its own
           key (payload['discord'] = {content, embeds, components}, used as-is so existing
           DMs stay identical).

Per recipient, code defaults (CATEGORY_DEFAULTS) are merged with the user's stored
`users/<id>.notification_prefs`; every enabled channel with a sender and a reachable
address gets the message. No cross-channel fallback. Accountless recipients (ghost /
bot-only players) have no prefs, so they get the defaults (Discord DM on).
Discord, email (#63) and push (#65) ship here.

Push goes only when the payload carries payload['push'] = push_payload(...) (title, body,
deep link; nothing else, per #18), to every Expo token the account registered via
/api/me/devices. A DeviceNotRegistered ticket or receipt deletes that device; receipts are
checked by check_push_receipts() from the /tasks/push-receipts cron, ~15 minutes later.

Email goes only when the payload carries payload['email'] = {subject, html, text} (no
generic rendering, so Discord-only calls never email), to recipient['email'] or the
profile's email, and never when the profile has `apple_email_disabled` (set by #60 when
Apple says the relay address stopped forwarding).
"""

CATEGORIES = ('registration', 'rounds', 'announcements')
CHANNELS = ('push', 'discord', 'email')

# #18 matrix. Rounds & results email is "never" (not user-settable, see LOCKED).
CATEGORY_DEFAULTS = {
    'registration':  {'push': True, 'discord': True, 'email': True},
    'rounds':        {'push': True, 'discord': True, 'email': False},
    'announcements': {'push': True, 'discord': True, 'email': False},
}
LOCKED = {('rounds', 'email'): False}


def effective_prefs(stored) -> dict:
    """Defaults overlaid with the user's stored prefs (unknown keys/non-bools ignored)."""
    out = {c: dict(ch) for c, ch in CATEGORY_DEFAULTS.items()}
    for cat, chans in (stored or {}).items():
        if cat in out and isinstance(chans, dict):
            for ch, val in chans.items():
                if ch in out[cat] and isinstance(val, bool):
                    out[cat][ch] = val
    for (cat, ch), val in LOCKED.items():
        out[cat][ch] = val
    return out


def _address(recipient: dict, channel: str):
    """Where this channel would deliver, or None if the recipient isn't reachable on it."""
    if channel == 'discord':
        return recipient.get('discord_id')
    if channel == 'email':
        return recipient.get('email')   # resolved in notify(): payload-gated, Apple flag
    if channel == 'push':
        return recipient.get('push_tokens')   # resolved in notify(): payload-gated
    return None


RESEND_URL = 'https://api.resend.com/emails'


def send_email(to: str, subject: str, html: str, text: str, headers: dict = None):
    """Send one email via Resend. Returns Resend's JSON, or None if unset/failed."""
    import requests
    import emails
    from gcp_secrets import get_secret
    key = get_secret('RESEND_API_KEY')
    if not key:
        return None
    r = requests.post(RESEND_URL, timeout=10, headers={'Authorization': f'Bearer {key}'},
                      json={'from': emails.FROM, 'to': [to], 'subject': subject,
                            'html': html, 'text': text, **({'headers': headers} if headers else {})})
    return r.json() if r.ok else None


def _send_email(recipient, payload):
    return send_email(recipient['email'], **payload['email'])


def _send_discord(recipient, payload):
    import discord_api
    d = payload.get('discord') or {}
    if not d:
        d = {'embeds': [discord_api._embed(payload.get('body', ''), title=payload.get('title'),
                                           url=payload.get('link'))]}
    return discord_api.dm_user(recipient['discord_id'], d.get('content'),
                               d.get('components'), d.get('embeds'))


EXPO_SEND_URL = 'https://exp.host/--/api/v2/push/send'
EXPO_RECEIPTS_URL = 'https://exp.host/--/api/v2/push/getReceipts'


def push_payload(event: dict, title_suffix: str, body: str, section: str = 'rounds') -> dict:
    """The whole push message: event name (+ round) as title, a body of round/table/opponent,
    and the app deep link. Callers put nothing else in it (no email, no decklist)."""
    title = event.get('name') or 'Event'
    return {'title': f'{title} — {title_suffix}' if title_suffix else title, 'body': body,
            'url': f"cardboardparty://events/{event.get('id', '')}?section={section}"}


def _gone(ticket_or_receipt) -> bool:
    return (ticket_or_receipt.get('status') == 'error'
            and (ticket_or_receipt.get('details') or {}).get('error') == 'DeviceNotRegistered')


def _send_push(recipient, payload):
    """One Expo call for all of the recipient's devices. Returns Expo's tickets or None."""
    import requests
    import db
    p, tokens = payload['push'], recipient['push_tokens']
    msgs = [{'to': t, 'title': p['title'], 'body': p['body'], 'data': {'url': p['url']},
             'sound': 'default'} for t in tokens]
    # ponytail: no retry on 429/5xx; a missed push is tolerable. Add backoff if Expo throttles us.
    try:
        r = requests.post(EXPO_SEND_URL, json=msgs, timeout=10)
        tickets = (r.json().get('data') or []) if r.ok else []
    except (requests.RequestException, ValueError):
        return None
    for token, ticket in zip(tokens, tickets):
        if ticket.get('status') == 'ok' and ticket.get('id'):
            db.save_push_ticket(ticket['id'], token)
        elif _gone(ticket):
            db.delete_push_device(token)
    return tickets


def check_push_receipts() -> int:
    """Fetch receipts for tickets sent 15+ minutes ago and drop devices Expo says are gone.
    A ticket is forgotten once its receipt is in, or after a day (Expo keeps receipts 24 h).
    Returns how many tickets were settled."""
    import datetime
    import requests
    import db
    now = datetime.datetime.now(datetime.timezone.utc)
    tickets = db.due_push_tickets(now - datetime.timedelta(minutes=15))
    if not tickets:
        return 0
    try:
        r = requests.post(EXPO_RECEIPTS_URL, json={'ids': list(tickets)}, timeout=10)
        receipts = (r.json().get('data') or {}) if r.ok else {}
    except (requests.RequestException, ValueError):
        receipts = {}
    for tid, rec in receipts.items():
        if tid in tickets and _gone(rec):
            db.delete_push_device(tickets[tid]['token'])
    stale = now - datetime.timedelta(days=1)
    done = [tid for tid, t in tickets.items()
            if tid in receipts or (t.get('sent_at') and t['sent_at'] <= stale)]
    db.delete_push_tickets(done)
    return len(done)


SENDERS = {'discord': _send_discord, 'email': _send_email, 'push': _send_push}


def notify(recipients, category: str, payload: dict, event=None) -> list:
    """`event`, when the message is about one: a demo event (#66) sends nothing."""
    from event_state import is_demo
    if is_demo(event):
        return [{} for _ in recipients]
    if category not in CATEGORIES:
        raise ValueError(f'unknown notification category: {category}')
    results = []
    for r in recipients:
        gid = r.get('google_id')
        profile = {}
        if gid:
            from db import get_user_profile
            profile = get_user_profile(gid)
        prefs = effective_prefs(profile.get('notification_prefs'))[category]
        email = (payload.get('email') and not profile.get('apple_email_disabled')
                 and (r.get('email') or profile.get('email')))
        tokens = []
        if gid and payload.get('push') and prefs.get('push'):
            from db import list_push_tokens
            tokens = list_push_tokens(gid)
        r = {**r, 'email': email or None, 'push_tokens': tokens}
        sent = {}
        for ch, send in SENDERS.items():
            if prefs.get(ch) and _address(r, ch):
                sent[ch] = send(r, payload)
        results.append(sent)
    return results


# ── Announcements (#64) ────────────────────────────────────────────────────────

def _unsub_serializer(secret: str):
    from itsdangerous import URLSafeSerializer
    return URLSafeSerializer(secret, salt='unsubscribe-announcements')


def unsubscribe_token(secret: str, uid: str) -> str:
    """Signed, non-expiring token naming the account whose announcement email to stop."""
    return _unsub_serializer(secret).dumps(uid)


def read_unsubscribe_token(secret: str, token: str):
    """The account id in a token, or None if it's forged/garbled."""
    from itsdangerous import BadData
    try:
        uid = _unsub_serializer(secret).loads(token)
    except BadData:
        return None
    return uid if isinstance(uid, str) and uid else None


def announce(event: dict, message: str, host_url: str, secret: str) -> int:
    """Send an organizer announcement to every active player on their enabled channels.
    One notify() call per player, since each email carries that player's own unsubscribe
    link. Returns how many players were tried."""
    import discord_api
    import emails
    base = host_url.rstrip('/')
    event_url = f"{base}/events/{event.get('id', '')}"
    title = f"{event.get('name') or 'Event'}: announcement"
    push = push_payload(event, 'Announcement', message[:178], section='info')
    n = 0
    for p in event.get('players') or []:
        if p.get('dropped'):
            continue
        gid, did = p.get('google_id'), discord_api._player_discord_id(p)
        if not (gid or did):
            continue
        payload = {'title': title, 'body': message, 'link': event_url, 'push': push}
        if gid:   # email needs an account: prefs gate it and the link unsubscribes it
            unsub = f'{base}/unsubscribe/{unsubscribe_token(secret, gid)}'
            payload['email'] = emails.announcement(event, message, event_url, unsub)
        notify([{'google_id': gid, 'discord_id': did}], 'announcements', payload, event=event)
        n += 1
    return n
