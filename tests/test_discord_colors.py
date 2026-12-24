import discord_api as d


def test_card_color_follows_event_status():
    ev = {'id': 'e', 'name': 'E', 'players': [], 'rounds': []}
    assert d._card_color(ev, 'open') == d.COLOR_OPEN
    assert d._card_color(ev, 'full') == d.COLOR_OPEN
    assert d._card_color(ev, 'closed') == d.COLOR_OPEN
    ev['rounds'] = [[{'player1_id': 'a', 'player2_id': 'b', 'winner_id': None}]]
    assert d._card_color(ev, 'closed') == d.COLOR_LIVE
    ev['status'] = 'finished'
    assert d._card_color(ev, 'closed') == d.COLOR_DONE
