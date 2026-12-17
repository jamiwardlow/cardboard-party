"""/discord-bot page: "pick your door" layout (#32)."""
from unittest.mock import patch



def _get(client, app_id='123', widget=None, cmd='cpstaging'):
    with patch('routes.events.get_secret', return_value=app_id), \
         patch('routes.events.discord_api.get_widget_info', return_value=widget), \
         patch('routes.events.COMMAND_NAME', cmd):
        r = client.get('/discord-bot')
    assert r.status_code == 200
    return r.get_data(as_text=True)


def test_all_three_doors_render_with_their_links(client):
    html = _get(client, widget={'name': 'Test Guild', 'online': 7, 'invite': 'https://discord.gg/x'})
    assert 'Add PartyBot to your server' in html
    assert 'scope=bot+applications.commands' in html
    assert 'Add PartyBot to your account' in html
    assert 'integration_type=1' in html
    assert 'Join the server' in html
    assert 'Test Guild' in html and '7 online' in html
    assert 'href="https://discord.gg/x"' in html


def test_hero_strip_and_command_panels(client):
    html = _get(client)
    assert 'PartyBot runs your event in Discord' in html
    assert 'Report my result' in html          # the drawn pairing DM
    assert 'What happens on its own' in html
    assert 'Player commands' in html and 'Organizer commands' in html
    assert 'Create Discord role' in html


def test_every_command_uses_the_env_command_name(client):
    html = _get(client, cmd='cpstaging')
    for sub in ('register', 'report', 'standings', 'drop', 'invite', 'help', 'announce', 'link'):
        assert f'/cpstaging {sub}' in html
    assert '/cparty' not in html


def test_install_doors_hidden_without_app_id_community_door_still_renders(client):
    html = _get(client, app_id='', widget=None)
    assert 'Add PartyBot to your server' not in html
    assert 'Add PartyBot to your account' not in html
    assert 'Join the server' in html
    assert 'CardboardParty.gg' in html
