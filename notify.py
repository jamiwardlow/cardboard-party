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
Only Discord ships here; push (#65) and email (#63/#64) register in SENDERS.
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
    return None   # push/email addresses arrive with #65/#63


def _send_discord(recipient, payload):
    import discord_api
    d = payload.get('discord') or {}
    if not d:
        d = {'embeds': [discord_api._embed(payload.get('body', ''), title=payload.get('title'),
                                           url=payload.get('link'))]}
    return discord_api.dm_user(recipient['discord_id'], d.get('content'),
                               d.get('components'), d.get('embeds'))


SENDERS = {'discord': _send_discord}


def notify(recipients, category: str, payload: dict) -> list:
    if category not in CATEGORIES:
        raise ValueError(f'unknown notification category: {category}')
    results = []
    for r in recipients:
        gid = r.get('google_id')
        stored = None
        if gid:
            from db import get_user_profile
            stored = get_user_profile(gid).get('notification_prefs')
        prefs = effective_prefs(stored)[category]
        sent = {}
        for ch, send in SENDERS.items():
            if prefs.get(ch) and _address(r, ch):
                sent[ch] = send(r, payload)
        results.append(sent)
    return results
