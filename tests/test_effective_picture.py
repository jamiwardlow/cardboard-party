"""effective_picture(): custom upload, else Google, else Discord picture."""
from unittest.mock import patch

from db import effective_picture


def test_fallback_order():
    full = {'avatar_url': 'c', 'google_picture': 'g', 'discord_picture': 'd'}
    assert effective_picture(full) == 'c'
    assert effective_picture({**full, 'avatar_url': ''}) == 'g'
    assert effective_picture({'discord_picture': 'd', 'google_picture': ''}) == 'd'
    assert effective_picture({}) == ''


def test_removing_avatar_falls_back_to_discord_picture(auth_client):
    saved = {'avatar_url': 'c.png', 'avatar_object': '', 'discord_picture': 'd.png'}
    with patch('routes.events.get_user_profile', return_value=saved), \
         patch('routes.events.save_user_profile'):
        r = auth_client.delete('/api/profile/avatar')
    assert r.get_json() == {'avatar_url': 'd.png'}
