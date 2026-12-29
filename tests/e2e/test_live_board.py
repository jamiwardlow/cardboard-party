"""
The in-progress event page (#34, #38): a player mid Round 3 with an
unreported match sees the Your match card, the masthead clock, one collapsible
block per round (latest open) and the standings ladder with its top-N cut line.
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


LIVE = '#rlist details.rnd[open]'   # the latest round, open on load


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
    pg.wait_for_selector(LIVE + ' .tile')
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


def test_clock_and_round_list(page):
    assert page.locator('#round-timer').is_visible()
    assert page.locator('#clock-round').inner_text() == 'Round 3'
    rounds = page.locator('#rlist details.rnd')
    assert rounds.locator('h3').all_inner_texts() == ['Round 3', 'Round 2', 'Round 1']
    assert rounds.locator('.st').all_inner_texts() == ['● LIVE · 2 OF 4 REPORTED', '✓ DONE', '✓ DONE']
    assert page.locator(LIVE).count() == 1
    assert page.locator(f'{LIVE} .tile').count() == 4
    mine = page.locator(f'{LIVE} .tile.mine')
    assert 'Table 1' in mine.text_content() and 'You' in mine.text_content()
    assert page.locator(f'{LIVE} .tile.bye .tile-foot').text_content().strip() == 'Free win'


def test_player_edits_only_own_reported_match(page):
    """Own reported tiles read Reported · Edit →; everyone else's just Reported."""
    feet = page.locator('#rlist details.rnd').nth(2).locator('.tile-foot').all_text_contents()
    assert feet[0].startswith('Reported · Edit →') and feet[0].endswith('You')
    assert feet[1:] == ['Reported'] * 3
    assert page.locator('#rlist .edit').count() == 2        # Ana's rounds 1 and 2 only
    assert page.locator('#rlist button.tile').count() == 3  # Ana's own match each round
    page.locator('#rlist details.rnd').nth(2).locator('summary').click()
    page.locator('#rlist details.rnd').nth(2).locator('button.tile').click()
    assert page.locator('#result-modal').is_visible()


def test_one_column_on_phones(page):
    page.set_viewport_size({'width': 390, 'height': 844})
    cols = page.locator(f'{LIVE} .tiles').evaluate('e => getComputedStyle(e).gridTemplateColumns')
    assert len(cols.split()) == 1


def test_standings_ladder(page):
    assert page.locator('#standings-ladder .rung.top').count() == 4
    assert page.locator('#standings-ladder .cutline').count() == 1
    assert page.locator('#standings-ladder .pill.dropped').count() == 1
    first = page.locator('#standings-ladder .rung').first.inner_text()
    assert 'Ana Ruiz' in first and '2-0-0' in first


def test_player_standings_names_link_to_profiles(page):
    """#39: players get profile links; ghosts are plain text; one name style in both lists."""
    page.locator('#t-standings').click()
    links = page.locator('#standings-ladder a.player-name')
    assert links.count() == 1                       # only Ana has an account
    assert links.first.get_attribute('href') == '/players/test_uid'
    assert page.locator('#standings-ladder button.player-name').count() == 0
    names = page.locator('#standings-ladder .player-name')
    assert names.count() == 8                       # ghosts: plain text, same style
    styles = names.evaluate_all(
        'es => es.map(e => [getComputedStyle(e).fontWeight, getComputedStyle(e).textDecorationLine])')
    assert set(map(tuple, styles)) == {('600', 'none')}
    assert page.locator('#players').is_hidden()     # live: standings replace the roster


def test_player_sees_no_round_tools(page):
    assert page.locator('#rlist .racts').count() == 0
    assert not page.locator('#clock-restart').is_visible()
    page.locator('#t-standings').click()
    assert page.locator('#standings-ladder').is_visible()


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
            pg.wait_for_selector(LIVE + ' .tile')
            assert pg.locator(f'{LIVE} .racts .btn-hero').inner_text() == 'Release pairings'
            assert pg.locator('#rlist .racts .btn-hero').count() == 1   # latest round only
            assert pg.locator('#rlist .edit').count() == 9              # every reported match
            assert 'btn-hero' not in pg.locator('#yours-report').get_attribute('class')
            assert not pg.locator('#round-timer').is_visible()   # no clock until pairings are out
            assert pg.locator(f'{LIVE} button.tile').count() == 3
            assert pg.locator(f'{LIVE} .tile.bye').evaluate('e => e.tagName') == 'DIV'
            pg.locator('#t-standings').click()
            names = pg.locator('#standings-ladder button.player-name')
            assert names.count() == 8                   # every player, ghosts included
            assert pg.locator('#standings-ladder a.player-name').count() == 0
            assert names.first.evaluate('e => getComputedStyle(e).fontWeight') == '600'
            names.nth(1).click()
            assert pg.locator('#player-details-modal').is_visible()
            pg.locator('#player-details-modal .x').click()
            assert 'Tap a name' in pg.locator('#player-actions').inner_text()
            pg.locator('#t-rounds').click()
            pg.locator(f'{LIVE} button.tile').nth(1).click()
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


def test_organizer_can_change_table_on_unreported_match(playwright, app):
    """An unreported match opens the result modal; organizers can re-seat it from there."""
    event = _event()
    event.update(owner_id='test_uid')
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
            pg.wait_for_selector(LIVE + ' .tile')
            pg.locator(f'{LIVE} button.tile').first.click()   # ana vs cleo, unreported
            assert pg.locator('#result-modal').is_visible()
            pg.locator('#rm-change-table').click()
            assert not pg.locator('#result-modal').is_visible()
            assert pg.locator('#prompt-modal').is_visible()
        finally:
            browser.close()
            server.shutdown()
