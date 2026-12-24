"""Edit profile modal + owner-only Account panel (#44)."""
from unittest.mock import patch


def _profile(c, pid, saved=None):
    with patch('routes.events.event_queries.events_for_player', return_value=[]), \
         patch('routes.events.get_user_profile', return_value=saved or {'name': 'X'}), \
         patch('routes.events.discord_login_enabled', return_value=True):
        return c.get('/players/' + pid).get_data(as_text=True)


def test_owner_gets_edit_modal_with_public_fields_only(auth_client):
    html = _profile(auth_client, 'test_uid')
    modal = html.split('id="edit-profile-modal"', 1)[1].split('id="delete-account-modal"', 1)[0]
    for field in ('edit-pronouns', 'edit-pronunciation', 'edit-about', 'Upload new picture'):
        assert field in modal
    assert '/auth/logout' not in modal and 'DeleteAccount(' not in modal
    assert 'id="edit-profile-form"' not in html


def test_other_viewers_get_no_edit_ui(client, auth_client):
    for c in (client, auth_client):
        html = _profile(c, 'someone')
        assert 'id="edit-profile-modal"' not in html and 'id="delete-account-modal"' not in html
        assert 'openEditProfile()">' not in html


def test_delete_account_uses_in_app_confirm_not_prompt(auth_client):
    html = _profile(auth_client, 'test_uid')
    assert 'id="delete-account-modal"' in html
    assert 'Type DELETE to confirm' in html
    assert 'prompt(' not in html


def test_google_picture_link_only_with_custom_avatar(auth_client):
    plain = _profile(auth_client, 'test_uid', {'name': 'X', 'google_picture': 'g.png'})
    custom = _profile(auth_client, 'test_uid', {'name': 'X', 'google_picture': 'g.png',
                                                'avatar_url': 'c.png'})
    assert 'class="btn-link hidden"' in plain.split('id="remove-avatar-btn"', 1)[1][:60]
    assert 'class="btn-link"' in custom.split('id="remove-avatar-btn"', 1)[1][:60]
    assert 'Use my Google picture' in custom


def test_account_panel_offers_link_discord_or_shows_handle(auth_client):
    unlinked = _profile(auth_client, 'test_uid').split('id="account-panel"', 1)[1]
    assert 'Link Discord' in unlinked and 'link=1' in unlinked
    linked = _profile(auth_client, 'test_uid', {'name': 'X', 'discord': 'riley',
                                                'discord_id': '123'})
    panel = linked.split('id="account-panel"', 1)[1].split('id="edit-profile-modal"', 1)[0]
    assert 'riley' in panel and 'Link Discord' not in panel
