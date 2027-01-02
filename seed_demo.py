"""
Reset the App Review demo world (#25, #67). Idempotent: run it again and you get
the same state back.

    python seed_demo.py --project=cardboard-party-staging

--project is required, with no default, so prod is only ever seeded on purpose
(right before each App Store (re)submission, per the #26 checklist).

Touches only demo docs: users/events with fixed `demo-*` ids, events flagged
`demo: true` (deleted unless one of ours: those are what the reviewer created),
reports filed by or against a demo account, and the demo accounts' tokens, push
devices and event logs. Recreating the users with a full set() wipes their blocks
and leaves Terms unaccepted, so every review starts at the Terms gate.
"""

import argparse
import datetime

REVIEWER, ORGANIZER, TROUBLEMAKER = 'demo-reviewer', 'demo-organizer', 'demo-troublemaker'
USERS = {REVIEWER: 'Demo Reviewer', ORGANIZER: 'Demo Organizer', TROUBLEMAKER: 'Demo Troublemaker'}


def _player(pid, name, google_id=None):
    return {'id': pid, 'name': name, 'google_id': google_id, 'discord': '',
            'dropped': False, 'checked_in': True}


def _match(p1, p2, table, winner=None, result=None):
    return {'player1_id': p1, 'player2_id': p2, 'winner_id': winner, 'result': result,
            'is_bye': False, 'table': table}


def demo_events(today: datetime.date) -> dict:
    from routes.event_fields import clean_event_fields

    def event(eid, owner, **fields):
        cleaned, errors = clean_event_fields({'format': 'Pauper', 'date': today.isoformat(), **fields})
        assert not errors, errors
        return {**cleaned, 'id': eid, 'demo': True, 'owner_id': owner, 'owner_name': USERS[owner],
                'co_organizer_ids': [], 'cut_size': 0, 'cut_seeds': {}, 'registration': 'open',
                'status': 'setup', 'rounds': [], 'waitlist': [], 'decklists_released': False,
                'round_started_at': '', 'pairings_released': True, 'standings_released': True,
                'brand_image_url': '', 'brand_image_object': ''}

    night_names = ['Demo Troublemaker', 'Ada Sample', 'Ben Example', 'Cy Placeholder',
                   'Dee Fixture', 'Eli Mock', 'Fay Stub', 'Gus Dummy']
    night = [_player('demo-p%d' % i, n, TROUBLEMAKER if i == 0 else None)
             for i, n in enumerate(night_names)]
    ids = [p['id'] for p in night]
    r1 = [_match(ids[i], ids[i + 1], i // 2 + 1, ids[i], '2-1-0') for i in range(0, 8, 2)]
    r2 = [_match(ids[0], ids[2], 1, ids[2], '2-0-0'),     # the one result in
          _match(ids[4], ids[6], 2), _match(ids[1], ids[3], 3), _match(ids[5], ids[7], 4)]

    league = [_player('demo-l-reviewer', 'Demo Reviewer', REVIEWER),
              _player('demo-l-troublemaker', 'Demo Troublemaker', TROUBLEMAKER),
              _player('demo-l-hal', 'Hal Sample'), _player('demo-l-ivy', 'Ivy Example')]
    lr1 = [_match('demo-l-reviewer', 'demo-l-hal', 1),     # the reviewer's open match
           _match('demo-l-troublemaker', 'demo-l-ivy', 2, 'demo-l-ivy', '2-1-0')]

    upcoming = [_player('demo-u-%d' % i, n) for i, n in enumerate(['Jo Sample', 'Kit Example', 'Lou Mock'])]

    return {e['id']: e for e in (
        {**event('demo-night', REVIEWER, name='Demo Night', event_type='One-day', num_rounds=3,
                 description='A demo event you run. Round 2 is in progress.'),
         'players': night, 'rounds': [r1, r2], 'status': 'active', 'registration': 'closed'},
        {**event('demo-league', ORGANIZER, name='Demo League', event_type='League', num_rounds=4,
                 description='A demo league you play in. Report your open match.'),
         'players': league, 'rounds': [lr1], 'status': 'active'},
        {**event('demo-upcoming', ORGANIZER, name='Demo Upcoming', event_type='One-day', num_rounds=3,
                 registration_cap=len(upcoming) + 1,      # exactly one seat left
                 date=(today + datetime.timedelta(days=14)).isoformat(),
                 description='A demo event with one seat left. Register for it.'),
         'players': upcoming},
    )}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--project', required=True, help='GCP project id (no default, on purpose)')
    project = ap.parse_args().project

    from google.cloud import firestore
    from google.cloud.firestore_v1.base_query import FieldFilter
    import db
    db._db = firestore.Client(project=project)   # never the gcloud default project
    fs = db.get_db()

    events = demo_events(datetime.date.today())
    stale = [d.id for d in fs.collection('events').where(filter=FieldFilter('demo', '==', True)).stream()
             if d.id not in events]
    for eid in stale:                             # events the demo account created
        fs.collection('events').document(eid).delete()
    for eid in stale + list(events):
        for d in fs.collection('event_logs').where(filter=FieldFilter('event_id', '==', eid)).stream():
            d.reference.delete()

    reports = [d for d in fs.collection('reports').stream()
               if {d.get('reporter_id'), d.get('target_id')} & set(USERS)]
    for d in reports:
        d.reference.delete()

    for uid, name in USERS.items():
        db.delete_user_auth_tokens(uid)
        db.delete_push_devices_where('user_id', uid)
        fs.collection('users').document(uid).set({'name': name, 'email': '', 'discord': '',
                                                  'google_picture': '', 'demo': True})
    for eid, e in events.items():
        fs.collection('events').document(eid).set({**e, 'rounds': db._flatten_rounds(e['rounds'])})

    print(f'{project}: deleted {len(stale)} demo-created event(s), {len(reports)} report(s); '
          f'reset {len(USERS)} demo accounts and {len(events)} demo events.')


if __name__ == '__main__':
    main()
