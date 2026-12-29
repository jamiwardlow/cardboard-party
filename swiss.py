"""
Swiss pairing algorithm for Cardboard Party.

Given a list of players with their match history, generates pairings for the
next round following Swiss rules:
  - Players are sorted by points (descending)
  - Players with equal points are paired against each other where possible
  - No player faces the same opponent twice
  - If there's an odd number of active players, the lowest-ranked player
    who hasn't yet received a bye gets a bye (counts as a win)
"""

import itertools
import math
import random
from typing import Optional


BYE_PLAYER_ID = '__bye__'

# Result values that count as a drawn match (1 match point each, no game wins):
# 'draw' = an ordinary 1–1 draw; '0-0-3' = an intentional draw (Advanced events).
DRAW_RESULTS = ('draw', '0-0-3')


def pair_round(players: list[dict], rounds: list[list[dict]], shuffle: bool = False,
               best_of: int = 3) -> list[dict]:
    """
    Generate pairings for the next round.

    Args:
        players: list of player dicts, each with at least:
                 { 'id': str, 'name': str, 'dropped': bool }
        rounds:  list of previous rounds, each a list of match dicts:
                 { 'player1_id': str, 'player2_id': str,
                   'winner_id': str | None,   # None = not yet played / draw
                   'is_bye': bool }
        best_of: 1 or 3 — controls the bye result score (1-0-0 vs 2-0-0)

    Returns:
        list of match dicts for the new round (winner_id and result left empty)
    """
    active = [p for p in players if not p.get('dropped', False)]

    points   = _compute_points(active, rounds)
    bye_hist = _bye_history(rounds)
    opp_hist = _opponent_history(rounds)

    # Sort by points desc. Normally tie-break by name for a deterministic, stable
    # pairing; on a re-pair, shuffle first so equal-point players get a *different*
    # valid pairing (sort is stable, so the random order survives within a bracket).
    if shuffle:
        random.shuffle(active)
        active.sort(key=lambda p: -points[p['id']])
    else:
        active.sort(key=lambda p: (-points[p['id']], p['name']))

    # Handle bye for odd player count. The bye recipient is chosen together with
    # the pairing: walk candidates in preference order and keep the first one that
    # leaves the fewest rematches, so a bye never forces a rematch another bye avoids.
    bye_player_id: Optional[str] = None
    if len(active) % 2 == 1:
        best = None
        for cand in _bye_candidates(active, points, bye_hist):
            rest = [p for p in active if p['id'] != cand]
            result = _pair(rest, opp_hist)
            if best is None or result[1] < best[1][1]:
                best = (cand, result)
            if result[1] == 0:
                break
        bye_player_id, (pairings, _) = best
    else:
        pairings, _ = _pair(active, opp_hist)

    if bye_player_id:
        wins_needed = best_of // 2 + 1
        pairings.append({
            'player1_id': bye_player_id,
            'player2_id': BYE_PLAYER_ID,
            'winner_id':  bye_player_id,
            'result':     f'{wins_needed}-0-0',
            'is_bye':     True,
            'table':      None,   # byes are never seated at a table
        })

    return pairings


def _pair(players: list[dict], opp_hist: dict) -> tuple[list[dict], int]:
    """
    Swiss pairing: walk down the sorted list pairing each player with the
    highest-ranked opponent they haven't faced, backtracking whenever a choice
    strands a later player with no legal opponent. If no rematch-free pairing
    exists, allow as few rematches as possible (1, then 2, ...).

    Greedy alone isn't enough: with A,B,C,D left and only C-D having met, the
    first pass takes A-B and leaves C-D forced into a rematch even though
    A-C/B-D was available.

    Returns (pairings, number_of_rematches).
    """
    # ponytail: exponential in the worst case (a field with no valid pairing at
    # all); the failed-subset memo keeps real events cheap. Swap in a proper
    # max-weight matching if a 100+ player event ever stalls here.
    failed: set = set()

    def solve(unpaired: list[dict], budget: int):
        if len(unpaired) < 2:
            return []
        key = (frozenset(p['id'] for p in unpaired), budget)
        if key in failed:
            return None
        p1, rest = unpaired[0], unpaired[1:]
        seen = opp_hist.get(p1['id'], set())
        # Legal opponents first (in rank order), then rematches if budget allows.
        order = [i for i, p in enumerate(rest) if p['id'] not in seen]
        if budget:
            order += [i for i, p in enumerate(rest) if p['id'] in seen]
        for i in order:
            cost = rest[i]['id'] in seen
            tail = solve(rest[:i] + rest[i + 1:], budget - cost)
            if tail is not None:
                return [_make_pairing(p1, rest[i])] + tail
        failed.add(key)
        return None

    for budget in range(len(players) // 2 + 1):
        pairings = solve(list(players), budget)
        if pairings is not None:
            return pairings, budget
    return [], 0   # unreachable: a budget of n/2 always succeeds


def _make_pairing(p1: dict, p2: dict) -> dict:
    return {
        'player1_id': p1['id'],
        'player2_id': p2['id'],
        'winner_id':  None,
        'result':     None,
        'is_bye':     False,
        'table':      None,   # filled in by assign_tables() when tables are enabled
    }


def assign_tables(matches: list[dict], players: list[dict], settings: dict) -> list[dict]:
    """Set each match's 'table' in place from the event's table settings.

    `settings` carries tables_enabled / table_start / table_end / tables_excluded /
    table_labels (the event doc works directly). Rules:
      - Byes never get a table (None).
      - A player with a positive int 'fixed_table' keeps that exact table every
        round; it's removed from the auto pool so nothing else lands on it.
      - Remaining matches fill the range [start..end] in pairing order (which
        already tracks standings), skipping reserved (excluded) and labeled tables
        (labeled tables are placed manually) and any fixed tables.
      - No end (table_end unset/0) means open-ended: number up from start.
      - If tables are off, the range is invalid, or the pool runs out, the
        affected matches get table=None (the UI shows "Table TBD").
    """
    start = settings.get('table_start') or 1
    end = settings.get('table_end') or 0
    if not settings.get('tables_enabled') or (end and end < start):
        for m in matches:
            m['table'] = None
        return matches

    excluded = {int(n) for n in (settings.get('tables_excluded') or [])}
    labeled = {int(k) for k in (settings.get('table_labels') or {})}
    fixed = {p['id']: p['fixed_table'] for p in players
             if isinstance(p.get('fixed_table'), int) and p['fixed_table'] > 0}
    claimed = set(fixed.values())

    nums = range(start, end + 1) if end else itertools.count(start)
    nxt = (n for n in nums
           if n not in excluded and n not in labeled and n not in claimed)
    for m in matches:
        if m.get('is_bye'):
            m['table'] = None
            continue
        # Honour a fixed seat. If BOTH players are fixed to different tables, the
        # lower-numbered table wins (venue priority) — the organizer is alerted to
        # the clash in the UI and can override it manually.
        ft1, ft2 = fixed.get(m.get('player1_id')), fixed.get(m.get('player2_id'))
        ft = min(ft1, ft2) if (ft1 and ft2) else (ft1 or ft2)
        m['table'] = ft if ft else next(nxt, None)
    return matches


def _pairing_state(rnd: list) -> dict:
    """Map each player in a round to their (opponent_id_or_'bye', table) — used to
    detect which players' pairings actually changed after an edit."""
    st = {}
    for m in rnd:
        t = m.get('table')
        if m.get('is_bye'):
            st[m.get('player1_id')] = ('bye', t)
        else:
            p1, p2 = m.get('player1_id'), m.get('player2_id')
            st[p1] = (p2, t)
            st[p2] = (p1, t)
    return st


def apply_pairing_edit(current_round: list, new_pairings: list, players: list[dict],
                       event: dict) -> tuple:
    """Validate and apply an organizer's edit to one round's pairings.

    Locks matches that already have a result (the client's proposed pairing for
    that pair is discarded and the original match dict restored regardless of
    position), validates the rest (unknown/self-paired/duplicate/missing
    players, well-formed byes), re-seats tables, and diffs old vs. new state to
    find who needs a "your pairing changed" notification.

    Returns (new_round, changed_player_ids, None) on success, or
    (None, None, error_str) on the first validation failure.
    """
    valid_ids = {p['id'] for p in players} | {BYE_PLAYER_ID}
    names = {p['id']: p['name'] for p in players}

    locked = {
        frozenset((m.get('player1_id'), m.get('player2_id'))): m
        for m in current_round
        if not m.get('is_bye') and (m.get('winner_id') is not None or m.get('result') in DRAW_RESULTS)
    }
    for i, match in enumerate(new_pairings):
        if match.get('is_bye'):
            continue
        pair_key = frozenset((match.get('player1_id'), match.get('player2_id')))
        if pair_key in locked:
            new_pairings[i] = locked.pop(pair_key)
    if locked:
        who = ', '.join(
            f"{names.get(m.get('player1_id'), m.get('player1_id'))} vs "
            f"{names.get(m.get('player2_id'), m.get('player2_id'))}"
            for m in locked.values()
        )
        return None, None, f"{who} already has a result and can't be re-paired."

    seen: set = set()
    for match in new_pairings:
        for key in ('player1_id', 'player2_id'):
            if match.get(key) not in valid_ids:
                return None, None, f"Unknown player: {match.get(key)}"
        p1, p2 = match.get('player1_id'), match.get('player2_id')
        if match.get('is_bye'):
            reals = [x for x in (p1, p2) if x != BYE_PLAYER_ID]
            if len(reals) != 1:
                return None, None, 'A bye must include exactly one player'
        elif p1 == p2:
            return None, None, 'A player cannot be paired against themselves'
        for pid in (p1, p2):
            if pid == BYE_PLAYER_ID:
                continue
            if pid in seen:
                return None, None, f"{names.get(pid, pid)} is assigned to more than one match"
            seen.add(pid)

    original = {pid for m in current_round
                for pid in (m.get('player1_id'), m.get('player2_id'))
                if pid and pid != BYE_PLAYER_ID}
    missing = original - seen
    if missing:
        who = ', '.join(sorted(names.get(p, p) for p in missing))
        return None, None, f"{who} {'is' if len(missing) == 1 else 'are'} not in any match"

    old_state = _pairing_state(current_round)   # before re-seating/replacing
    assign_tables(new_pairings, players, event)  # re-seat the rearranged matches
    new_state = _pairing_state(new_pairings)
    changed = [pid for pid, v in new_state.items() if pid and v != old_state.get(pid)]
    return new_pairings, changed, None


def rematch_warnings(prior_rounds: list, old_round: list, new_round: list,
                     players: list[dict]) -> list[str]:
    """Non-blocking: 'A vs B' for each pair newly introduced by an edit that already
    met in an earlier round. Pairs the round already had aren't re-flagged."""
    names = {p['id']: p['name'] for p in players}
    hist = _opponent_history(prior_rounds)
    had = {frozenset((m['player1_id'], m['player2_id'])) for m in old_round}
    return [f"{names.get(m['player1_id'], '?')} vs {names.get(m['player2_id'], '?')}"
            for m in new_round
            if not m.get('is_bye')
            and m['player2_id'] in hist.get(m['player1_id'], ())
            and frozenset((m['player1_id'], m['player2_id'])) not in had]


def _bye_candidates(players: list[dict], points: dict, bye_hist: set) -> list[str]:
    """Bye recipients in preference order: players without a bye first, each group
    lowest-ranked first."""
    ranked = sorted(players, key=lambda p: (p['id'] in bye_hist, points[p['id']], p['name']))
    return [p['id'] for p in ranked]


def _choose_bye(players: list[dict], points: dict, bye_hist: set) -> str:
    """Most-preferred bye recipient (see _bye_candidates), ignoring pairing."""
    return _bye_candidates(players, points, bye_hist)[0]


def _compute_points(players: list[dict], rounds: list[list[dict]]) -> dict:
    pts = {p['id']: 0 for p in players}
    for rnd in rounds:
        for match in rnd:
            if match.get('is_bye'):
                pts[match['player1_id']] = pts.get(match['player1_id'], 0) + 3
            elif match.get('winner_id'):
                pts[match['winner_id']] = pts.get(match['winner_id'], 0) + 3
            elif match.get('result') in DRAW_RESULTS:
                pts[match['player1_id']] = pts.get(match['player1_id'], 0) + 1
                pts[match['player2_id']] = pts.get(match['player2_id'], 0) + 1
    return pts


def _bye_history(rounds: list[list[dict]]) -> set:
    """Returns the set of player IDs who have already received a bye."""
    had_bye = set()
    for rnd in rounds:
        for match in rnd:
            if match.get('is_bye'):
                had_bye.add(match['player1_id'])
    return had_bye


def _opponent_history(rounds: list[list[dict]]) -> dict:
    """Returns {player_id: set(opponent_ids)} across all previous rounds."""
    hist: dict = {}
    for rnd in rounds:
        for match in rnd:
            p1, p2 = match['player1_id'], match['player2_id']
            if p2 == BYE_PLAYER_ID:
                continue
            hist.setdefault(p1, set()).add(p2)
            hist.setdefault(p2, set()).add(p1)
    return hist


def compute_standings(players: list[dict], rounds: list[list[dict]]) -> list[dict]:
    """
    Returns player standings sorted by:
      1. Match points (win=3, draw=1, loss/bye=0 for opponent)
      2. Opponent match win % (OMW)
      3. Game win % (GW)
      4. Opponent game win % (OGW)

    Each entry: { id, name, points, omw, gw, ogw }
    """
    # Dropped players remain in the standings (ranked by their record at drop
    # time). Computing over every player also keeps opponents' tiebreakers
    # accurate — a dropped opponent's points/games still count toward OMW/OGW.
    ranked = list(players)
    points = _compute_points(ranked, rounds)

    game_wins   = {p['id']: 0 for p in ranked}
    game_losses = {p['id']: 0 for p in ranked}

    for rnd in rounds:
        for match in rnd:
            result = match.get('result')
            # Decisive results are stored as a two-part 'p1games-p2games'
            # score (e.g. '2-1'). Byes and draws (ordinary or intentional) carry
            # no per-game split, so they don't contribute to game win %.
            if match.get('is_bye') or not result or result in DRAW_RESULTS:
                continue
            parts = str(result).split('-')
            try:
                w, l = int(parts[0]), int(parts[1])
            except (ValueError, IndexError):
                continue
            p1, p2 = match['player1_id'], match['player2_id']
            game_wins[p1]   = game_wins.get(p1, 0)   + w
            game_losses[p1] = game_losses.get(p1, 0)  + l
            game_wins[p2]   = game_wins.get(p2, 0)    + l
            game_losses[p2] = game_losses.get(p2, 0)  + w

    opp_hist = _opponent_history(rounds)

    # A player has "played" once they have a recorded result or a bye; until
    # then their tiebreakers are meaningless and shown as '—' (None).
    played = {p['id']: 0 for p in ranked}
    for rnd in rounds:
        for match in rnd:
            if match.get('is_bye'):
                played[match['player1_id']] = played.get(match['player1_id'], 0) + 1
            elif match.get('result'):
                for key in ('player1_id', 'player2_id'):
                    played[match[key]] = played.get(match[key], 0) + 1

    def gw_pct(pid):
        w = game_wins.get(pid, 0)
        total = w + game_losses.get(pid, 0)
        return max(w / total, 1/3) if total else 1/3

    def omw_pct(pid):
        opps = opp_hist.get(pid, set())
        if not opps:
            return 1/3
        return sum(max(points.get(o, 0) / max(len(rounds) * 3, 1), 1/3) for o in opps) / len(opps)

    def ogw_pct(pid):
        opps = opp_hist.get(pid, set())
        if not opps:
            return 1/3
        return sum(gw_pct(o) for o in opps) / len(opps)

    standings = []
    for p in ranked:
        pid = p['id']
        has_played = played.get(pid, 0) > 0
        standings.append({
            'id':   pid,
            'name': p['name'],
            'points': points.get(pid, 0),
            'omw':  round(omw_pct(pid), 4) if has_played else None,
            'gw':   round(gw_pct(pid), 4) if has_played else None,
            'ogw':  round(ogw_pct(pid), 4) if has_played else None,
            'dropped': bool(p.get('dropped', False)),
        })

    standings.sort(key=lambda s: (-s['points'], -(s['omw'] or 0),
                                  -(s['gw'] or 0), -(s['ogw'] or 0)))
    return standings


def final_standings(standings: list[dict], rounds: list[list[dict]]) -> list[dict]:
    """Reorder compute_standings output into final placements once a playoff exists.

    Bracket players come first, grouped by how far they got (the latest bracket
    round they reached; within it, those still alive or who won it ahead of
    those who lost it), then everyone who missed the cut. Swiss order is kept
    within each group (sort is stable). No bracket rounds -> input unchanged.
    Display only: never seed or pair from this.
    """
    reached = {}  # pid -> (index of latest bracket round reached, lost there)
    for i, rnd in enumerate(rounds):
        if not (rnd and rnd[0].get('stage') == 'bracket'):
            continue
        for m in rnd:
            for pid in (m['player1_id'], m['player2_id']):
                if pid != BYE_PLAYER_ID:
                    reached[pid] = (i, m.get('winner_id') not in (None, pid))
    if not reached:
        return standings
    return sorted(standings, key=lambda s: (-reached[s['id']][0], reached[s['id']][1])
                  if s['id'] in reached else (1, False))


def player_match_record(player_id: str, rounds: list[list[dict]], *, count_byes: bool = False) -> tuple:
    """Returns (wins, losses, draws) for a player across all rounds.

    Byes are excluded by default. Pass count_byes=True to count a bye as a win,
    which is appropriate for player-facing win/loss display.
    """
    wins = losses = draws = 0
    for rnd in rounds:
        for match in rnd:
            if match.get('is_bye'):
                if count_byes and match.get('player1_id') == player_id:
                    wins += 1
                continue
            if player_id not in (match['player1_id'], match['player2_id']):
                continue
            result = match.get('result')
            if not result:
                continue
            if result in DRAW_RESULTS or match.get('winner_id') is None:
                draws += 1
            elif match.get('winner_id') == player_id:
                wins += 1
            else:
                losses += 1
    return wins, losses, draws


def default_num_rounds(num_players: int) -> int:
    """Standard Swiss round count: ceil(log2(players))."""
    if num_players < 2:
        return 1
    return math.ceil(math.log2(num_players))


def id_safe_players(players: list[dict], rounds: list[list[dict]],
                    num_rounds: int, cut_size: int) -> set:
    """Player ids who can intentionally draw their current match and still be
    GUARANTEED a Top-`cut_size` finish. Only applies during the final Swiss round
    of an event with a top cut; returns an empty set otherwise.

    A player is "safe" only if fewer than cut_size *other* players can possibly
    finish with at least the player's post-draw points — so at most cut_size-1
    can sit at or above them, a locked top-cut slot. This is deliberately
    conservative: pairing constraints (rivals play each other, so they can't all
    win) and same-point tiebreakers can only help the player, never hurt, so a
    "safe" answer never misleads.
    """
    if not cut_size or not rounds:
        return set()
    swiss = [r for r in rounds if not (r and r[0].get('stage') == 'bracket')]
    if not swiss or len(swiss) != num_rounds:   # only the final Swiss round
        return set()
    active = [p for p in players if not p.get('dropped')]
    if len(active) <= cut_size:
        return {p['id'] for p in active}         # whole field makes the cut

    last = swiss[-1]
    points = _compute_points(active, swiss[:-1])  # standing before this round
    opponent = {}
    for m in last:
        if m.get('is_bye'):
            continue
        opponent[m['player1_id']] = m['player2_id']
        opponent[m['player2_id']] = m['player1_id']

    safe = set()
    for p in active:
        pid = p['id']
        # Needs a still-open (no result, non-bye) match this round to draw.
        match = next((m for m in last
                      if not m.get('is_bye')
                      and pid in (m.get('player1_id'), m.get('player2_id'))), None)
        if not match or match.get('winner_id') or match.get('result') in DRAW_RESULTS:
            continue
        p_final = points.get(pid, 0) + 1          # a draw adds 1 point
        opp_id  = opponent.get(pid)
        ahead = 0
        for q in active:
            if q['id'] == pid:
                continue
            # P's opponent must also draw (a draw is mutual) → +1; anyone else
            # could win their match → +3.
            gain = 1 if q['id'] == opp_id else 3
            if points.get(q['id'], 0) + gain >= p_final:
                ahead += 1
        if ahead < cut_size:
            safe.add(pid)
    return safe


# ── Draft pod pairing ───────────────────────────────────────────────────────────

def pair_draft_r2(players: list[dict], rounds: list[list[dict]],
                  best_of: int = 3) -> list[dict]:
    """Round 2 pairing for a Draft event.

    Odd-seated round-1 pairs compete within their group: winner(1v5) plays
    winner(3v7), loser(1v5) plays loser(3v7). Even-seated groups do the same
    (winner(2v6) vs winner(4v8), etc.). Any players not covered by a complete
    group pairing (e.g. from drops or non-standard pod sizes) fall through to
    standard Swiss.
    """
    active = [p for p in players if not p.get('dropped')]
    active_ids = {p['id'] for p in active}
    seat_of = {p['id']: p.get('seat', 0) for p in players}
    player_by_id = {p['id']: p for p in players}
    r1 = rounds[0]
    points = _compute_points(active, rounds)
    opp_hist = _opponent_history(rounds)
    bye_hist = _bye_history(rounds)

    # Build sorted list of round-1 non-bye match results
    r1_summaries = []
    for match in r1:
        if match.get('is_bye'):
            continue
        p1, p2 = match['player1_id'], match['player2_id']
        s1, s2 = seat_of.get(p1, 0), seat_of.get(p2, 0)
        lower = min(s1, s2)
        winner = match.get('winner_id')
        # For draws or unresolved matches, treat p1 as winner (arbitrary but consistent)
        w = winner if winner in (p1, p2) else p1
        l = p2 if w == p1 else p1
        r1_summaries.append({'lower_seat': lower, 'winner': w, 'loser': l})
    r1_summaries.sort(key=lambda m: m['lower_seat'])

    odd_g = [m for m in r1_summaries if m['lower_seat'] % 2 == 1]
    even_g = [m for m in r1_summaries if m['lower_seat'] % 2 == 0]

    pod_sets: list[list[dict]] = []  # one entry per complete 4-player group
    for group in (odd_g, even_g):
        for i in range(0, len(group) - 1, 2):
            m1, m2 = group[i], group[i + 1]
            ids = [m1['winner'], m1['loser'], m2['winner'], m2['loser']]
            if not all(pid in active_ids for pid in ids):
                continue  # a player dropped; leave them for the fallback
            pod_sets.append([
                _make_pairing(player_by_id[m1['winner']], player_by_id[m2['winner']]),
                _make_pairing(player_by_id[m1['loser']], player_by_id[m2['loser']]),
            ])

    def swiss_pool(pool_ids: set) -> list[dict]:
        remaining = [p for p in active if p['id'] in pool_ids]
        out: list[dict] = []
        if len(remaining) % 2 == 1:
            bye_id = _choose_bye(remaining, points, bye_hist)
            remaining = [p for p in remaining if p['id'] != bye_id]
            wins_needed = best_of // 2 + 1
            out.append({
                'player1_id': bye_id, 'player2_id': BYE_PLAYER_ID,
                'winner_id': bye_id, 'result': f'{wins_needed}-0-0',
                'is_bye': True, 'table': None,
            })
        remaining.sort(key=lambda p: (-points[p['id']], p['name']))
        out.extend(_pair(remaining, opp_hist)[0])
        return out

    # An odd number of round-1 matches (10, 14, ... players, or a drop) can leave a pool
    # that is forced to replay. Plain Swiss beats a rematch, so release pod groups back
    # into the Swiss pool one at a time (keeping the rest) until nothing rematches.
    for released in range(len(pod_sets) + 1):
        kept = pod_sets[:len(pod_sets) - released]
        covered = {m[k] for pod in kept for m in pod for k in ('player1_id', 'player2_id')}
        pool_ids = {p['id'] for p in active} - covered
        swiss = swiss_pool(pool_ids) if pool_ids else []
        if not any(not m.get('is_bye') and m['player2_id'] in opp_hist.get(m['player1_id'], set())
                   for m in swiss):
            return [m for pod in kept for m in pod] + swiss

    return pair_round(players, rounds, best_of=best_of)


def pair_draft_r1(players: list[dict], bracket: bool = False,
                  best_of: int = 3) -> list[dict]:
    """First-round pairing for a Draft event.

    Players must already have a 'seat' integer (1..n).  Pairs seat k vs seat
    (half + k), giving top-half-of-pod vs bottom-half: 1v5, 2v6, 3v7, 4v8 for
    an 8-player pod.  If bracket is True, matches are tagged stage='bracket' for
    single-elimination advancement.  An odd player at the end gets a bye.
    """
    active = sorted([p for p in players if not p.get('dropped')],
                    key=lambda p: p.get('seat', 0))
    n = len(active)
    half = n // 2
    pairings = []
    for i in range(half):
        m = _make_pairing(active[i], active[i + half])
        if bracket:
            m['stage'] = 'bracket'
        pairings.append(m)
    if n % 2 == 1:
        bye_p = active[-1]
        wins_needed = best_of // 2 + 1
        pairings.append({
            'player1_id': bye_p['id'],
            'player2_id': BYE_PLAYER_ID,
            'winner_id':  bye_p['id'],
            'result':     f'{wins_needed}-0-0',
            'is_bye':     True,
            'table':      None,
        })
    return pairings


# ── Single-elimination playoff bracket ──────────────────────────────────────────
#
# After Swiss, the organizer may "cut to top N" (4, 8, or 16): the top N players
# by standings are seeded into a single-elimination bracket. Bracket matches are
# ordinary match dicts tagged with stage == 'bracket' and appended to `rounds`,
# so the rest of the app treats them like any other round.

CUT_SIZES = (4, 8, 16)


def _bracket_match(p1_id: str, p2_id: str) -> dict:
    return {'player1_id': p1_id, 'player2_id': p2_id,
            'winner_id': None, 'result': None, 'is_bye': False,
            'stage': 'bracket', 'table': None}


def bracket_seed_order(n: int) -> list[int]:
    """Standard single-elimination seeding slots for a bracket of size n.

    Returns seed numbers in slot order so that top seeds only meet late and
    each round's adjacent winners feed the next round. e.g. n=8 ->
    [1, 8, 4, 5, 2, 7, 3, 6], giving first-round matches (1,8) (4,5) (2,7) (3,6).
    """
    order = [1]
    while len(order) < n:
        size = len(order) * 2
        order = [x for s in order for x in (s, size + 1 - s)]
    return order


def make_bracket(standings: list[dict], cut_size: int) -> tuple[list[dict], dict]:
    """Build the first bracket round for the top `cut_size` players.

    Args:
        standings: output of compute_standings (sorted best-first; carries a
                   'dropped' flag). Dropped players are skipped.
        cut_size:  one of CUT_SIZES.

    Returns (matches, seeds) where seeds maps player_id -> seed number (1-based).
    """
    seeded = [s for s in standings if not s.get('dropped')][:cut_size]
    seeds = {s['id']: i + 1 for i, s in enumerate(seeded)}
    by_seed = {seed: pid for pid, seed in seeds.items()}
    order = bracket_seed_order(cut_size)
    matches = [_bracket_match(by_seed[order[i]], by_seed[order[i + 1]])
               for i in range(0, len(order), 2)]
    return matches, seeds


def next_bracket_round(prev_round: list[dict]) -> list[dict]:
    """Pair the winners of a completed bracket round, preserving bracket order.

    Every match in prev_round must already have a winner_id (draws must be
    resolved first — single elimination needs someone to advance).
    """
    winners = [m['winner_id'] for m in prev_round]
    return [_bracket_match(winners[i], winners[i + 1])
            for i in range(0, len(winners), 2)]
