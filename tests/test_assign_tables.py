from swiss import assign_tables


def _matches(n):
    return [{'player1_id': f'a{i}', 'player2_id': f'b{i}'} for i in range(n)]


def test_blank_end_is_open_ended():
    # Organizer ticked "Assign tables" but left "Last table number" blank (stored as 0).
    ms = assign_tables(_matches(3), [], {'tables_enabled': True, 'table_start': 1,
                                          'table_end': 0, 'tables_excluded': [2]})
    assert [m['table'] for m in ms] == [1, 3, 4]


def test_bounded_range_runs_out_to_tbd():
    ms = assign_tables(_matches(3), [], {'tables_enabled': True, 'table_start': 5, 'table_end': 6})
    assert [m['table'] for m in ms] == [5, 6, None]


def test_tables_off():
    ms = assign_tables(_matches(2), [], {'tables_enabled': False, 'table_end': 10})
    assert [m['table'] for m in ms] == [None, None]
