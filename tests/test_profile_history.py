"""Profile event history (#43): extra fields for the H1 table, additive to the old keys."""
from unittest.mock import patch

from tests.conftest import minimal_event


def _m(p1, p2, winner, stage=None):
    m = {'player1_id': p1, 'player2_id': p2, 'winner_id': winner,
         'result': '2-0-0' if winner else None, 'is_bye': False}
    if stage:
        m['stage'] = stage
    return m


def _players(n):
    return [{'id': f'p{i}', 'name': f'P{i}', 'google_id': f'g{i}'} for i in range(n)]


def _history(client, events, gid='g0'):
    captured = {}

    def fake_render(_tpl, **ctx):
        captured.update(ctx)
        return ''
    with patch('routes.events.event_queries.events_for_player', return_value=events), \
         patch('routes.events.get_user_profile', return_value={}), \
         patch('routes.events.render_template', side_effect=fake_render):
        client.get(f'/players/{gid}')
    return {h['id']: h for h in captured['event_history']}


def test_history_has_format_type_status_round_and_bracket(client):
    live = minimal_event(id='live', name='Live', format='Pauper', event_type='League',
                         num_rounds=6, players=_players(4),
                         rounds=[[_m('p0', 'p1', 'p0'), _m('p2', 'p3', 'p2')]])
    done = minimal_event(id='done', name='Done', format='Cube', event_type='Draft',
                         num_rounds=1, players=_players(4), status='finished',
                         rounds=[[_m('p0', 'p1', 'p0'), _m('p2', 'p3', 'p2')],
                                 [_m('p0', 'p2', 'p0', stage='bracket')]])
    h = _history(client, [live, done])

    assert h['live']['format'] == 'Pauper' and h['live']['type'] == 'League'
    assert h['live']['finished'] is False
    assert (h['live']['round'], h['live']['num_rounds']) == (1, 6)
    assert h['live']['top_cut'] == 0 and h['live']['champion'] is False
    # old keys stay
    assert {'id', 'name', 'date', 'rank', 'total', 'wins', 'losses', 'draws',
            'omw', 'gw', 'ogw'} <= h['live'].keys()

    assert h['done']['finished'] is True
    assert h['done']['top_cut'] == 2 and h['done']['champion'] is True


def test_bracket_loser_is_top_cut_not_champion(client):
    done = minimal_event(id='done', players=_players(4), status='finished', num_rounds=1,
                         rounds=[[_m('p0', 'p1', 'p0'), _m('p2', 'p3', 'p2')],
                                 [_m('p0', 'p2', 'p2', stage='bracket')]])
    h = _history(client, [done])['done']
    assert h['top_cut'] == 2 and h['champion'] is False


def test_finished_during_semifinals_is_not_champion(client):
    # Organizer marked the event finished before the final was played.
    semis = minimal_event(id='s', players=_players(8), status='finished', num_rounds=1,
                          rounds=[[_m('p0', 'p1', 'p0'), _m('p2', 'p3', 'p2'),
                                   _m('p4', 'p5', 'p4'), _m('p6', 'p7', 'p6')],
                                  [_m('p0', 'p2', 'p0', stage='bracket'),
                                   _m('p4', 'p6', 'p4', stage='bracket')]])
    assert _history(client, [semis])['s']['champion'] is False


def test_single_elim_draft_is_not_a_cut(client):
    # Single-elim drafts tag round 1 as bracket: there is no Swiss part to cut from.
    se = minimal_event(id='se', players=_players(4), structure='single_elim', num_rounds=2,
                       rounds=[[_m('p0', 'p1', 'p0', 'bracket'), _m('p2', 'p3', 'p2', 'bracket')]])
    h = _history(client, [se])['se']
    assert h['top_cut'] == 0 and h['round'] == 1
