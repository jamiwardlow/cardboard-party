from unittest.mock import patch


def test_me_refreshes_stale_session_picture(auth_client):
    """Avatar changed on another device: /auth/me must replace the session's stale URL."""
    with auth_client.session_transaction() as s:
        s['user']['picture'] = 'https://storage.googleapis.com/deleted-custom.jpg'
    prof = {'avatar_url': '', 'google_picture': 'https://lh3.googleusercontent.com/a/x'}
    with patch('routes.auth.get_user_profile', return_value=prof), \
         patch('db.is_admin', return_value=False):
        d = auth_client.get('/auth/me').get_json()
    assert d['user']['picture'] == prof['google_picture']
    with auth_client.session_transaction() as s:
        assert s['user']['picture'] == prof['google_picture']


def test_me_reports_google_linked_into_discord_account(auth_client):
    with auth_client.session_transaction() as s:
        s['user'] = {**s['user'], 'id': 'discord:123'}
    with patch('routes.auth.get_user_profile', return_value={'google_sub': 'g1'}), \
         patch('db.is_admin', return_value=False):
        assert auth_client.get('/auth/me').get_json()['google_linked'] is True
    with patch('routes.auth.get_user_profile', return_value={}), \
         patch('db.is_admin', return_value=False):
        assert auth_client.get('/auth/me').get_json()['google_linked'] is False
