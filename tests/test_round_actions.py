from unittest.mock import patch
from round_actions import pair_next_round, repair_round
from tests.conftest import minimal_event


def _players(n):
    return [{'id': f'p{i}', 'name': f'P{i}', 'google_id': None, 'dropped': False} for i in range(n)]


def _run(fn, *args):
    with patch('round_actions.save_event') as save, \
         patch('round_actions.refresh_event_announcement'), \
         patch('round_actions.discord_api') as d:
        return fn(*args, 'http://x'), save, d


def test_pair_saves_before_delivering_with_auto_timer():
    e = minimal_event(players=_players(4), num_rounds=2, round_timer_minutes=50)
    (res, err), save, d = _run(pair_next_round, e)
    assert err is None and res['round_num'] == 1
    assert save.call_args[0][1]['round_started_at']
    d.announce_round.assert_called_once()


def test_pair_blocked_by_unrecorded_results():
    e = minimal_event(players=_players(4), num_rounds=2)
    _run(pair_next_round, e)
    (res, err), save, _ = _run(pair_next_round, e)
    assert res is None and 'unrecorded' in err
    save.assert_not_called()


def test_delay_pairings_withholds_delivery():
    e = minimal_event(players=_players(4), num_rounds=2, delay_pairings=True)
    (_, err), _, d = _run(pair_next_round, e)
    assert err is None
    d.announce_round.assert_not_called()
    assert e['pairings_released'] is False


def test_repair_only_latest_round():
    e = minimal_event(players=_players(4), num_rounds=3)
    _run(pair_next_round, e)
    (res, err), _, _ = _run(repair_round, e, 2)
    assert res is None and 'latest' in err


# ── delete_latest_round ──────────────────────────────────────────────────────

from round_actions import delete_latest_round, cut_to_top  # noqa: E402


def _delete(e, n):
    with patch('round_actions.save_event') as save:
        return delete_latest_round(e, n), save


def _report_all(rnd):
    for m in rnd:
        if not m.get('is_bye'):
            m['winner_id'], m['result'] = m['player1_id'], '2-0-0'


def test_delete_only_latest_round():
    e = minimal_event(players=_players(4), num_rounds=3)
    _run(pair_next_round, e); _report_all(e['rounds'][0]); _run(pair_next_round, e)
    (res, err), save = _delete(e, 1)
    assert res is None and 'latest' in err and len(e['rounds']) == 2
    save.assert_not_called()


def test_delete_counts_lost_results_and_stays_active():
    e = minimal_event(players=_players(4), num_rounds=4)
    _run(pair_next_round, e); _report_all(e['rounds'][0]); _run(pair_next_round, e)
    _report_all(e['rounds'][1]); e.update(status='finished', round_started_at='x')
    (res, err), save = _delete(e, 2)
    assert err is None and res == {'round_num': 2, 'results_lost': 2}
    saved = save.call_args[0][1]
    assert len(saved['rounds']) == 1 and saved['status'] == 'active'
    assert saved['round_started_at'] == '' and 'cut_size' not in saved


def test_delete_last_remaining_round_back_to_setup():
    e = minimal_event(players=_players(4), num_rounds=3, delay_pairings=True)
    _run(pair_next_round, e)
    assert e['pairings_released'] is False and e['registration'] == 'closed'
    (res, err), save = _delete(e, 1)
    assert err is None and res['results_lost'] == 0
    assert e['rounds'] == [] and e['status'] == 'setup'
    assert e['pairings_released'] is True
    assert e['registration'] == 'closed'   # left for the organizer to reopen


def test_delete_first_playoff_round_resets_cut():
    e = minimal_event(players=_players(8), num_rounds=1, structure='swiss_top_cut')
    _run(pair_next_round, e); _report_all(e['rounds'][0])
    (_, err), _, _ = _run(cut_to_top, e, 4)
    assert err is None and e['cut_size'] == 4
    (res, err), save = _delete(e, 2)
    assert err is None and e['cut_size'] == 0 and e['cut_seeds'] == {}
    assert len(e['rounds']) == 1 and e['status'] == 'active'
    # The cut can be redone.
    (_, err), _, _ = _run(cut_to_top, e, 4)
    assert err is None


def test_delete_later_playoff_round_keeps_cut():
    e = minimal_event(players=_players(8), num_rounds=1, structure='swiss_top_cut')
    _run(pair_next_round, e); _report_all(e['rounds'][0])
    _run(cut_to_top, e, 4); _report_all(e['rounds'][1])
    _run(pair_next_round, e)   # finals
    (res, err), save = _delete(e, 3)
    assert err is None and 'cut_size' not in save.call_args[0][1] and e['cut_size'] == 4
