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
