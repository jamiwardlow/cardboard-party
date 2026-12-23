"""
The in-progress event page (Mockup B, #34): a player mid Round 3 with an
unreported match sees the Your match card, the masthead clock, the round rail,
the live board tiles and the standings ladder with its top-N cut line.
"""
import threading
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

import pytest
from werkzeug.serving import make_server

from tests.e2e.conftest import TEST_EVENT_ID, _minimal_event, _free_port, make_session_cookie


def _m(p1, p2, winner=None, result=None, table=None, bye=False):
    return {'player1_id': p1, 'player2_id': p2, 'winner_id': winner, 'result': result,
            'is_bye': bye, 'table': table}


def _event():
    names = {'ana': 'Ana Ruiz', 'cleo': 'Cleo Park', 'dev': 'Dev Shah', 'eli': 'Eli Moss',
             'fay': 'Fay Lin', 'gus': 'Gus Ode', 'hal': 'Hal Ng', 'ivy': 'Ivy Roe'}
    players = [{'id': k, 'name': v, 'google_id': 'test_uid' if k == 'ana' else None}
               for k, v in names.items()]
    players[-1]['dropped'] = True
    return _minimal_event(
        owner_id='someone_else', status='in_progress', registration='closed',
        players=players, num_rounds=4, structure='swiss_top_cut', planned_cut_size=4,
        tables_enabled=True, round_timer_minutes=50,
        round_started_at=(datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat(),
        rounds=[
            [_m('ana', 'dev', 'ana', '2-0-0', 1), _m('cleo', 'eli', 'cleo', '2-1-0', 2),
             _m('fay', 'gus', 'fay', '2-0-0', 3), _m('hal', 'ivy', 'hal', '2-1-0', 4)],
            [_m('ana', 'fay', 'ana', '2-1-0', 1), _m('cleo', 'hal', 'cleo', '2-0-0', 2),
             _m('dev', 'gus', 'dev', '2-0-0', 3), _m('eli', 'ivy', 'eli', '2-0-0', 4)],
            [_m('ana', 'cleo', table=1), _m('fay', 'dev', 'fay', '2-1-0', 2),
             _m('hal', 'eli', table=3), _m('gus', '__bye__', 'gus', '2-0-0', bye=True)],
        ])


@pytest.fixture(scope='module')
def board_server(app):
    event = _event()
    patches = [
        patch('routes.events.get_event', side_effect=lambda eid: dict(event) if eid == TEST_EVENT_ID else None),
        patch('routes.events.get_user_profile', return_value={}),
    ]
    for p in patches:
        p.start()
    server = make_server('127.0.0.1', _free_port(), app)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{server.server_port}'
    for p in patches:
        p.stop()
    server.shutdown()


@pytest.fixture
def page(playwright, board_server, app):
    browser = playwright.chromium.launch()
    ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
    ctx.add_cookies([{'name': 'session', 'value': make_session_cookie(app), 'url': board_server}])
    pg = ctx.new_page()
    pg.goto(f'{board_server}/events/{TEST_EVENT_ID}')
    pg.wait_for_selector('#tiles .tile')
    yield pg
    browser.close()


def test_your_match_card(page):
    card = page.locator('#yours')
    assert card.is_visible()
    text = card.text_content()
    assert 'Your match · Round 3' in text
    assert 'Table 1' in text and 'both on 6 pts' in text and 'left' in text
    page.locator('#yours-report').click()
    assert page.locator('#result-modal').is_visible()


def test_clock_rail_and_board(page):
    assert page.locator('#round-timer').is_visible()
    assert page.locator('#clock-round').inner_text() == 'Round 3'
    stops = page.locator('#rail .stop b').all_inner_texts()
    assert stops == ['Done', 'Done', 'Live · 2/4', 'Next']
    assert page.locator('#tiles .tile').count() == 4
    mine = page.locator('#tiles .tile.mine')
    assert 'Table 1' in mine.text_content() and 'You' in mine.text_content()
    assert page.locator('#tiles .tile.bye .tile-foot').text_content().strip() == 'Free win'


def test_standings_ladder(page):
    assert page.locator('#standings-ladder .rung.top').count() == 4
    assert page.locator('#standings-ladder .cutline').count() == 1
    assert page.locator('#standings-ladder .pill.dropped').count() == 1
    first = page.locator('#standings-ladder .rung').first.inner_text()
    assert 'Ana Ruiz' in first and '2-0-0' in first


def test_past_round_stop_shows_that_round(page):
    """A played rail stop switches the board and ladder to that round; planned stops aren't links."""
    assert page.locator('#rail .stop.later').evaluate_all('es => es.map(e => e.tagName)') == ['DIV']
    page.locator('#rail a.stop').first.click()
    assert page.locator('#board-title').inner_text().startswith('Round 1')
    assert page.locator('#rail .stop.sel').count() == 1
    page.locator('#t-standings').click()
    assert page.locator('#standings-after').inner_text() .lower() == 'after round 1'
    first = page.locator('#standings-ladder .rung').first.inner_text()
    assert '1-0-0' in first

def test_player_sees_display_only_tiles(page):
    assert page.locator('#tiles button.tile').count() == 0
    assert not page.locator('#racts').is_visible()
    assert not page.locator('#clock-restart').is_visible()


def test_organizer_round_tools(playwright, app):
    """#36: held pairings make Release the one hero; tiles open the right modal; the bye is inert."""
    event = _event()
    event.update(owner_id='test_uid', delay_pairings=True, pairings_released=False, round_started_at=None)
    with patch('routes.events.get_event', side_effect=lambda eid: dict(event)), \
         patch('routes.events.get_user_profile', return_value={}):
        server = make_server('127.0.0.1', _free_port(), app)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}'
        browser = playwright.chromium.launch()
        try:
            ctx = browser.new_context(viewport={'width': 1280, 'height': 900})
            ctx.add_cookies([{'name': 'session', 'value': make_session_cookie(app), 'url': url}])
            pg = ctx.new_page()
            pg.goto(f'{url}/events/{TEST_EVENT_ID}')
            pg.wait_for_selector('#tiles .tile')
            assert pg.locator('#racts .btn-hero').inner_text() == 'Release pairings'
            assert 'btn-hero' not in pg.locator('#yours-report').get_attribute('class')
            assert not pg.locator('#round-timer').is_visible()   # no clock until pairings are out
            assert pg.locator('#tiles button.tile').count() == 3
            assert pg.locator('#tiles .tile.bye').evaluate('e => e.tagName') == 'DIV'
            pg.locator('#tiles button.tile').nth(1).click()
            assert pg.locator('#match-modal').is_visible()
            assert pg.locator('#mm-title').inner_text().startswith('Table 2')
            pg.locator('#mm-edit').click()
            assert pg.locator('#result-modal').is_visible()
        finally:
            browser.close()
            server.shutdown()


def test_landing_tab_and_hash(page):
    """Organizer/player live → Rounds; a hash overrides; clicking a tab rewrites it."""
    assert page.locator('#t-rounds').get_attribute('aria-selected') == 'true'
    assert page.locator('#p-rounds').is_visible() and page.locator('#p-standings').is_hidden()
    page.locator('#t-standings').click()
    assert page.evaluate('location.hash') == '#standings'
    assert page.locator('#p-standings').is_visible()
