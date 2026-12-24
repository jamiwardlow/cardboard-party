"""Site header (#41): PartyBot chip for everyone, no Sign out in the header;
Sign out lives on your own profile page."""
from unittest.mock import patch


def _header(c):
    with patch('routes.events.get_secret', return_value=''), \
         patch('routes.events.discord_api.get_widget_info', return_value=None):
        html = c.get('/discord-bot').get_data(as_text=True)
    return html.split('<header', 1)[1].split('</header>', 1)[0]


def test_signed_out_header_has_chip_and_sign_in(client):
    h = _header(client)
    assert 'class="bot-chip"' in h and 'href="/discord-bot"' in h
    assert 'aria-label="PartyBot for Discord"' in h
    assert 'Sign in' in h
    assert '/auth/logout' not in h


def test_signed_in_header_has_chip_and_profile_but_no_sign_out(auth_client):
    h = _header(auth_client)
    assert 'class="bot-chip"' in h
    assert 'id="nav-profile-link"' in h
    assert '/auth/logout' not in h and 'Sign out' not in h


def _profile(c, pid, saved=None):
    with patch('routes.events.event_queries.events_for_player', return_value=[]), \
         patch('routes.events.get_user_profile', return_value=saved or {'name': 'X'}):
        return c.get('/players/' + pid).get_data(as_text=True)


def test_own_profile_account_panel_has_post_sign_out(auth_client):
    html = _profile(auth_client, 'test_uid')
    panel = html.split('id="account-panel"', 1)[1]
    assert '<form method="post" action="/auth/logout"' in panel
    assert 'Sign out' in panel


def test_other_profiles_have_no_account_panel_or_sign_out(client, auth_client):
    for c, pid in ((client, 'someone'), (auth_client, 'someone')):
        html = _profile(c, pid)
        assert 'id="account-panel"' not in html
        assert '/auth/logout' not in html
