"""#42: scoreboard-strip numbers derived from a player's event_history."""
from event_state import profile_summary


def h(name, date, rank, w=0, l=0, d=0):
    return {'name': name, 'date': date, 'rank': rank, 'wins': w, 'losses': l, 'draws': d}


def test_no_history_is_none():
    assert profile_summary([]) is None


def test_record_win_rate_and_best_finish():
    s = profile_summary([
        h('Cube Draft #9', '2025-03-02', 3, 2, 1),
        h('Cube Draft #12', '2025-06-10', 1, 3, 0),
        h('Modern Night', '2025-05-01', 1, 2, 1, 1),
        h('Standard', '2025-07-01', 4, 1, 2),
    ])
    assert (s['events'], s['wins'], s['losses'], s['draws']) == (4, 8, 4, 1)
    assert s['matches'] == 13 and s['win_rate'] == 62   # 8/13
    assert s['since'] == 'Mar 2025'
    assert s['best_rank'] == 1 and s['best_count'] == 2
    assert s['best_event'] == 'Cube Draft #12'          # most recent rank-1


def test_unranked_and_matchless_history():
    s = profile_summary([h('A', '', None)])
    assert s['win_rate'] is None and s['best_rank'] is None and s['since'] == ''


def test_unfinished_event_is_not_a_finish():
    live = h('Live', '2026-12-01', 1)
    live['finished'] = False
    s = profile_summary([live, h('Done', '2025-01-01', 3, 1, 2)])
    assert s['best_rank'] == 3 and s['best_event'] == 'Done'
    live_only = profile_summary([live])
    assert live_only['best_rank'] is None and live_only['best_event'] == ''
