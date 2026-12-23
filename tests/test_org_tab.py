"""#40: the Organizer tab and panel are server-rendered only for organizers."""
from unittest.mock import patch

from tests.conftest import minimal_event


def _page(c, **ev):
    with patch('routes.events.get_event', return_value=minimal_event(**ev)), \
         patch('routes.events.is_admin', return_value=False):
        return c.get('/events/evt1').get_data(as_text=True)


def test_anonymous_gets_no_org_tab_or_panel(client):
    html = _page(client)
    assert 'id="t-org"' not in html and 'id="p-org"' not in html


def test_signed_in_non_organizer_gets_no_org_tab_or_panel(auth_client):
    html = _page(auth_client, owner_id='someone_else')
    assert 'id="t-org"' not in html and 'id="p-org"' not in html


def test_owner_gets_org_tab_and_panel(auth_client):
    html = _page(auth_client)
    assert 'id="t-org"' in html and 'id="p-org"' in html


def test_co_organizer_gets_org_tab_and_panel(auth_client):
    html = _page(auth_client, owner_id='someone_else', co_organizer_ids=['test_uid'])
    assert 'id="t-org"' in html and 'id="p-org"' in html
