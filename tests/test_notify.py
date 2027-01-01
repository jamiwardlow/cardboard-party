from unittest.mock import patch

import notify


def test_defaults_match_matrix():
    p = notify.effective_prefs(None)
    assert p['registration'] == {'push': True, 'discord': True, 'email': True}
    assert p['rounds'] == {'push': True, 'discord': True, 'email': False}
    assert p['announcements']['email'] is False


def test_stored_prefs_override_and_junk_ignored():
    p = notify.effective_prefs({'rounds': {'discord': False, 'email': True, 'bogus': True},
                                'nope': {'discord': False}, 'announcements': {'email': 'yes'}})
    assert p['rounds']['discord'] is False
    assert p['rounds']['email'] is False          # locked: never
    assert p['announcements']['email'] is False   # non-bool ignored


def test_ghost_gets_discord_dm_by_default():
    with patch('discord_api.dm_user', return_value={'id': '1'}) as dm:
        out = notify.notify([{'google_id': None, 'discord_id': '42'}], 'rounds',
                            {'discord': {'embeds': ['e']}})
    dm.assert_called_once_with('42', None, None, ['e'])
    assert out == [{'discord': {'id': '1'}}]


def test_account_pref_off_skips_discord():
    with patch('db.get_user_profile', return_value={'notification_prefs': {'rounds': {'discord': False}}}), \
         patch('discord_api.dm_user') as dm:
        out = notify.notify([{'google_id': 'u', 'discord_id': '42'}], 'rounds', {'title': 't'})
    dm.assert_not_called()
    assert out == [{}]


def test_unlinked_discord_skipped_without_fallback():
    with patch('db.get_user_profile', return_value={}), patch('discord_api.dm_user') as dm:
        out = notify.notify([{'google_id': 'u', 'discord_id': None}], 'registration', {'title': 't'})
    dm.assert_not_called()
    assert out == [{}]


def test_title_body_payload_builds_embed():
    with patch('discord_api.dm_user') as dm:
        notify.notify([{'discord_id': '1'}], 'announcements',
                      {'title': 'T', 'body': 'B', 'link': 'http://x'})
    emb = dm.call_args[0][3][0]
    assert (emb['title'], emb['description'], emb['url']) == ('T', 'B', 'http://x')


def test_unknown_category_raises():
    import pytest
    with pytest.raises(ValueError):
        notify.notify([], 'nope', {})


def test_prefs_api_roundtrip(auth_client):
    with patch('routes.notification_prefs.get_user_profile', return_value={'discord_id': '9'}), \
         patch('routes.notification_prefs.has_devices', return_value=False):
        d = auth_client.get('/api/me/notification-prefs').get_json()
    assert d['discord_linked'] and not d['has_devices'] and d['prefs']['rounds']['discord']


def test_prefs_api_put_validates_and_saves(auth_client):
    with patch('routes.notification_prefs.get_user_profile', return_value={'name': 'x'}), \
         patch('routes.notification_prefs.save_user_profile') as save:
        ok = auth_client.put('/api/me/notification-prefs',
                             json={'prefs': {'rounds': {'discord': False}}})
        assert ok.status_code == 200
        save.assert_called_once_with('test_uid', {'notification_prefs': {'rounds': {'discord': False}}})
        for bad in ({'prefs': {'rounds': {'email': True}}}, {'prefs': {'x': {}}},
                    {'prefs': {'rounds': {'discord': 'yes'}}}, {}):
            assert auth_client.put('/api/me/notification-prefs', json=bad).status_code == 400


def test_prefs_api_bearer(bearer_client):
    with patch('routes.notification_prefs.get_user_profile', return_value={}), \
         patch('routes.notification_prefs.has_devices', return_value=False):
        assert bearer_client.get('/api/me/notification-prefs').status_code == 200


def test_prefs_api_requires_login(client):
    assert client.get('/api/me/notification-prefs').status_code in (302, 401)
