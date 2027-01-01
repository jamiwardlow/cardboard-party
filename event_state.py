"""
Shared event-state helpers — pure predicates and utilities over the event dict.
Imported by both routes/events.py and discord_actions.py, so they live here to
avoid a circular import between those two modules.
"""
import datetime
import hmac
import re
import uuid

from swiss import DRAW_RESULTS, default_num_rounds

MAX_TABLE = 999


# Formats with no constructed decklist (Limited pool is built at the event).
# Custom and any new format are eligible by default.
NO_DECKLIST_FORMATS = {'limited', 'draft', 'sealed'}


def is_demo(event) -> bool:
    """A demo event (#66): hidden from public lists and never sends anything outbound."""
    return bool(event and event.get('demo'))


def decklists_allowed(fmt) -> bool:
    return str(fmt or '').strip().lower() not in NO_DECKLIST_FORMATS


def now_iso() -> str:
    """Current UTC time as an ISO string (used to stamp round-timer starts)."""
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def slugify(name: str) -> str:
    return re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_')


def _active_count(event: dict) -> int:
    """Number of active (non-dropped) participants — what counts against the cap."""
    return len([p for p in event.get('players', []) if not p.get('dropped')])


def pairings_held_back(event: dict) -> bool:
    """True while the latest round's pairings are delayed and not yet released.
    Non-managers must not see that round anywhere (API, list, print)."""
    return bool(event.get('delay_pairings') and not event.get('pairings_released', True)
                and event.get('rounds'))


def is_full(event: dict) -> bool:
    """True when a cap is set and active participants have reached it."""
    cap = event.get('registration_cap', 0)
    return bool(cap) and _active_count(event) >= cap


def self_registration_blocked(event: dict) -> str | None:
    """Why a player can't self-register right now, or None if they can. Covers the
    manual open/closed toggle, invite-only type, and the scheduled date window.
    (Organizers adding players bypass this — it gates self-service only.)"""
    if event.get('registration') != 'open':
        return 'Registration is closed'
    if event.get('registration_type') == 'invite_only':
        return 'This event is by invitation — contact the organizer to be added'
    today = datetime.date.today().isoformat()
    start = event.get('registration_start')
    end   = event.get('registration_end')
    if start and today < start:
        return f'Registration opens on {start}'
    if end and today > end:
        return f'Registration closed on {end}'
    return None


def assign_draft_seat(player: dict, event: dict) -> None:
    """Stamp the next available seat number onto player if this is a Draft event."""
    if (event.get('format') or '').lower() != 'draft':
        return
    used = {p['seat'] for p in event['players'] if isinstance(p.get('seat'), int)}
    seat = 1
    while seat in used:
        seat += 1
    player['seat'] = seat


def is_bracket_round(rnd: list) -> bool:
    """A round belongs to the single-elimination playoff if its matches are tagged."""
    return bool(rnd) and rnd[0].get('stage') == 'bracket'


def swiss_complete(event: dict) -> bool:
    """True once every Swiss round has been paired and fully scored."""
    swiss = [r for r in event['rounds'] if not is_bracket_round(r)]
    num_rounds = event.get('num_rounds') or default_num_rounds(len(event['players']))
    if len(swiss) < num_rounds:
        return False
    last = swiss[-1] if swiss else []
    return all(m.get('is_bye') or m.get('winner_id') or m.get('result') in DRAW_RESULTS
               for m in last)


def event_complete(event: dict) -> bool:
    """True once the event is finished — a decided playoff final, an explicit
    'finished' status, or all Swiss rounds paired and fully scored."""
    rounds = event.get('rounds') or []
    if not rounds:
        return False
    if event.get('status') == 'finished':
        return True
    last = rounds[-1]
    if is_bracket_round(last):
        return len(last) == 1 and bool(last[0].get('winner_id'))
    return swiss_complete(event)


def auto_check_in(event: dict) -> bool:
    """True when an organizer-added player should be auto-checked-in: either
    check-in isn't required for this event, or rounds have already started."""
    return not event.get('require_check_in') or bool(event.get('rounds'))


def make_player_entry(name: str, event: dict, *, google_id=None, discord: str = '',
                      discord_id=None, guest_token=None,
                      checked_in: bool = False) -> dict:
    """Build a new player dict with a generated id and draft seat (if applicable).
    Use auto_check_in(event) as checked_in for organizer-added players."""
    player = {
        'id':         slugify(name) + '_' + uuid.uuid4().hex[:8],
        'name':       name,
        'google_id':  google_id,
        'discord':    discord,
        'dropped':    False,
        'checked_in': checked_in,
    }
    if discord_id is not None:
        player['discord_id'] = discord_id
    if guest_token is not None:
        player['guest_token'] = guest_token
    assign_draft_seat(player, event)
    return player


_RESULT_RE = re.compile(r'^(\d+)-(\d+)(?:-(\d+))?$')


def validate_result(match: dict, winner_id, result, best_of: int = 3) -> str | None:
    """Validate a reported result against a match. Returns an error string, or None
    if valid. Enforces that the winner matches the score (result is recorded from
    player1's perspective, i.e. 'p1games-p2games' or 'p1games-p2games-draws'), so
    a player can't report a score for one player while crediting the win to the other."""
    p1, p2 = match.get('player1_id'), match.get('player2_id')
    if result in DRAW_RESULTS:
        return None if winner_id is None else 'A draw cannot have a winner'
    m = _RESULT_RE.match(str(result or ''))
    if not m:
        return 'Invalid result format'
    a, b = int(m.group(1)), int(m.group(2))
    draws = int(m.group(3)) if m.group(3) is not None else 0
    if a == b:
        return 'Use a draw for an equal score'
    if draws > 0:
        if best_of == 1:
            return 'Invalid score for best-of-1'
        if a + b + draws > best_of:
            return f'Invalid score for best-of-{best_of}'
    else:
        wins_needed = best_of // 2 + 1  # 2 for BO3, 1 for BO1
        if max(a, b) != wins_needed:
            return f'Invalid score for best-of-{best_of}'
    expected = p1 if a > b else p2
    if winner_id != expected:
        return 'Winner does not match the score'
    return None


def entry_code_ok(event: dict, supplied) -> bool:
    """True if the event has no entry code or `supplied` matches it (constant-time)."""
    code = event.get('entry_code')
    return not code or hmac.compare_digest(str(supplied or '').strip().encode(), str(code).encode())


def profile_summary(event_history):
    """Numbers for the profile scoreboard strip, or None with no history.
    Best finish = lowest rank among finished events; ties counted; named by the most recent event at that rank."""
    if not event_history:
        return None
    wins, losses, draws = (sum(x[k] for x in event_history) for k in ('wins', 'losses', 'draws'))
    matches = wins + losses + draws
    dates = sorted(x['date'] for x in event_history if x['date'])
    try:
        since = datetime.date.fromisoformat(dates[0][:10]).strftime('%b %Y') if dates else ''
    except ValueError:
        since = ''
    ranks = [x for x in event_history if x['rank'] and x.get('finished', True)]
    best = min((x['rank'] for x in ranks), default=None)
    top = sorted((x for x in ranks if x['rank'] == best), key=lambda x: x['date'])
    return {
        'events': len(event_history), 'wins': wins, 'losses': losses, 'draws': draws,
        'matches': matches,
        'win_rate': round(wins / matches * 100) if matches else None,
        'since': since,
        'best_rank': best, 'best_count': len(top),
        'best_event': top[-1]['name'] if top else '',
    }
