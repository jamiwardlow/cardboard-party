"""Linking a Discord channel from the web stores the server name too, so the Players
toolbar can say "#channel on Server"."""

from unittest.mock import patch
from tests.conftest import minimal_event


def test_link_stores_guild_name(auth_client):
    with patch('routes.events.get_event', return_value=minimal_event(owner_id='test_uid')), \
         patch('routes.events.get_user_profile', return_value={'discord_id': '42'}), \
         patch('routes.events.discord_api.is_user_guild_admin', return_value=True), \
         patch('routes.events._log_action'), \
         patch('routes.events.save_event') as save:
        resp = auth_client.post('/api/events/evt1/discord/link', json={
            'channel_id': 'c1', 'guild_id': 'g1', 'channel_name': 'fnm', 'guild_name': 'The Hoard'})
    assert resp.status_code == 200
    assert save.call_args[0][1]['discord_guild_name'] == 'The Hoard'
