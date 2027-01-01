"""
Semantic query functions over the event collection.

Each function encapsulates a call to db.list_events() plus any filter predicate,
giving callers a named, testable interface and a single place to swap in a
server-side Firestore query if needed.

Callers should import from here rather than calling list_events() directly with
inline filters.
"""
from db import list_events
import datetime

from event_state import self_registration_blocked, is_full, event_complete, is_demo


# ── Predicates ────────────────────────────────────────────────────────────────

def is_decklist_public(event: dict) -> bool:
    """True when this event's decklists are publicly visible:
    requires_decklists is set, and either the event is complete or decklists have
    been explicitly released (but not still closed without a release)."""
    if not event.get('requires_decklists') or is_demo(event):
        return False
    closed = bool(event.get('closed_decklists'))
    released = bool(event.get('decklists_released'))
    if closed and not released:
        return False
    if not closed and not event_complete(event):
        return False
    return True


# ── Query functions ───────────────────────────────────────────────────────────

def public_decklist_events() -> list[dict]:
    """Events whose decklists are publicly visible."""
    return [e for e in list_events() if is_decklist_public(e)]


def events_for_player(google_id: str) -> list[dict]:
    """All events a Google account has participated in, newest first."""
    return sorted(
        [e for e in list_events()
         if any(p.get('google_id') == google_id for p in e.get('players', []))],
        key=lambda e: e.get('date', ''),
        reverse=True,
    )


def registerable_for_discord(owner_gid: str = None, include_full: bool = False,
                              limit: int = 25) -> list[dict]:
    """Events open for Discord self-registration.

    `owner_gid` (Google ID) restricts to events owned by that organizer.
    Full events are excluded unless `include_full=True` (used for announce/invite
    pickers where a waitlist button is still valid). Soonest first.
    """
    out = []
    for e in list_events():
        if owner_gid and e.get('owner_id') != owner_gid:
            continue
        if e.get('test_mode') or e.get('entry_code') or is_demo(e):
            continue
        if self_registration_blocked(e):
            continue
        if not include_full and is_full(e):
            continue
        out.append(e)
    out.sort(key=lambda e: e.get('date', ''))
    return out[:limit]


def linkable_for_discord(owner_gid: str = None, limit: int = 25) -> list[dict]:
    """Non-test events an organizer can link to a Discord channel; newest first.

    `owner_gid` restricts to events owned by that organizer.
    """
    out = [e for e in list_events()
           if not e.get('test_mode') and not is_demo(e)
           and (not owner_gid or e.get('owner_id') == owner_gid)]
    out.sort(key=lambda e: e.get('date', ''), reverse=True)
    return out[:limit]


def with_standings(limit: int = 25) -> list[dict]:
    """Non-test events that have at least one round (i.e. have standings); newest first."""
    out = [e for e in list_events() if e.get('rounds') and not e.get('test_mode') and not is_demo(e)]
    out.sort(key=lambda e: e.get('date', ''), reverse=True)
    return out[:limit]


def my_roles(event: dict, uid: str) -> list[str]:
    """The caller's roles in an event: 'playing', 'waitlisted' and/or 'running'."""
    roles = []
    if any(p.get('google_id') == uid for p in event.get('players') or []):
        roles.append('playing')
    if any(w.get('google_id') == uid and w.get('status') == 'waitlisted'
           for w in event.get('waitlist') or []):
        roles.append('waitlisted')
    if uid == event.get('owner_id') or uid in (event.get('co_organizer_ids') or []):
        roles.append('running')
    return roles


def listable(event: dict, uid: str = None, admin: bool = False) -> bool:
    """Whether an event shows in the public listing (/api/events, and so "near me"):
    never a demo event (reachable by link only); a test-mode event only for its owner
    and global admins."""
    if is_demo(event):
        return False
    return not event.get('test_mode') or admin or event.get('owner_id') == uid


def is_past(event: dict) -> bool:
    """Finished, or its date has gone by without a round ever being paired
    (a league that started on a past date but is still running is not past)."""
    if event_complete(event):
        return True
    date = (event.get('date') or '')[:10]
    return not event.get('rounds') and bool(date) and date < datetime.date.today().isoformat()


def events_for_user(uid: str) -> tuple[list[dict], list[dict]]:
    """(current, past) events the user plays in, is waitlisted for or runs; each
    gets `my_roles`. Current: in-progress first, then soonest. Past: newest first,
    and a waitlist place on a past event doesn't count."""
    current, past = [], []
    for e in list_events():
        roles = my_roles(e, uid)
        if is_past(e):
            roles = [r for r in roles if r != 'waitlisted']
            if roles:
                past.append({**e, 'my_roles': roles})
        elif roles:
            current.append({**e, 'my_roles': roles})
    current.sort(key=lambda e: (not e.get('rounds'), e.get('date', '')))
    past.sort(key=lambda e: e.get('date', ''), reverse=True)
    return current, past
