import os
import sys

# Strip GCP project so get_secret() never calls Secret Manager during tests.
os.environ.pop('GOOGLE_CLOUD_PROJECT', None)
os.environ.setdefault('GOOGLE_CLIENT_ID', 'test-client-id')

import pytest


@pytest.fixture(autouse=True)
def _no_real_firestore(monkeypatch):
    # Popping GOOGLE_CLOUD_PROJECT isn't enough: firestore.Client() falls back to
    # the gcloud default project, which on a dev machine is prod. A test that
    # patched the wrong import path once wrote fixture data to prod (events/evt1).
    import db
    def _blocked():
        raise RuntimeError('Test reached real Firestore: patch the db call it makes')
    monkeypatch.setattr(db, 'get_db', _blocked)


@pytest.fixture(autouse=True)
def _no_blocks_by_default(monkeypatch):
    # Signed-in views look up the viewer's block list (#54). Default to none so tests
    # that don't care about blocking need not patch it; tests that do patch it.
    import event_view
    monkeypatch.setattr(event_view, 'get_user_profile', lambda uid: {})


@pytest.fixture(autouse=True)
def _no_firestore_nav_check(monkeypatch):
    # The inject_globals context processor calls has_public_decklists() on every
    # render, which scans Firestore. CI has no credentials, so stub it out.
    import main
    monkeypatch.setattr(main, 'has_public_decklists', lambda: False)


@pytest.fixture(autouse=True)
def _session_users_exist(monkeypatch):
    # login_required rejects a cookie whose account was deleted (#47). Tests that
    # seed a session mean a live account; a deleted-account test overrides this.
    import routes.auth
    monkeypatch.setattr(routes.auth, 'user_exists', lambda uid: True)


@pytest.fixture(autouse=True)
def _terms_already_accepted(monkeypatch):
    # The web Terms gate (#52) would redirect every seeded session; tests of the
    # gate itself override this.
    import routes.auth
    monkeypatch.setattr(routes.auth, 'terms_accepted', lambda uid: True)


@pytest.fixture()
def token_store(monkeypatch):
    """In-memory auth_tokens collection: {token_hash: record}."""
    import routes.auth
    store = {}
    monkeypatch.setattr(routes.auth, 'get_auth_token', lambda h: store.get(h))
    monkeypatch.setattr(routes.auth, 'save_auth_token',
                        lambda h, data: store.setdefault(h, {}).update(data))
    monkeypatch.setattr(routes.auth, 'delete_auth_token', lambda h: store.pop(h, None))
    import db   # logout also drops that device's push registrations (#65)
    monkeypatch.setattr(db, 'delete_push_devices_where', lambda field, value: None)
    return store


@pytest.fixture()
def bearer_client(app, token_store, monkeypatch):
    """Test client that signs in as test_uid with an app bearer token, no cookie."""
    import routes.auth
    monkeypatch.setattr(routes.auth, 'get_user_profile',
                        lambda uid: {'name': 'Test User', 'email': 'test@example.com'}
                        if uid == 'test_uid' else {})
    c = app.test_client()
    c.token = routes.auth.issue_token('test_uid')
    c.environ_base['HTTP_AUTHORIZATION'] = f'Bearer {c.token}'
    return c


@pytest.fixture()
def app():
    from main import app as flask_app
    flask_app.config.update({'TESTING': True, 'SECRET_KEY': 'test-secret-key'})
    yield flask_app


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def auth_client(app):
    """Test client with a pre-seeded signed-in session (user is event owner)."""
    c = app.test_client()
    with c.session_transaction() as sess:
        sess['user'] = {
            'id': 'test_uid',
            'name': 'Test User',
            'email': 'test@example.com',
            'picture': '',
        }
    return c


def minimal_event(**overrides) -> dict:
    """Return a minimal valid event dict, optionally overriding fields."""
    base = {
        'id': 'evt1',
        'name': 'Test Event',
        'owner_id': 'test_uid',
        'players': [],
        'rounds': [],
        'status': 'upcoming',
        'registration': 'open',
        'co_organizer_ids': [],
    }
    base.update(overrides)
    return base
