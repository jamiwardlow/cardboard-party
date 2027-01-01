import { EventDetail, bracketRoundName, eventStage, myMatch, pinInProgress, resultOptions, seatGames, tableHeading } from './eventView';

const ev = (o: Partial<EventDetail> = {}): EventDetail =>
  ({ id: 'e', name: 'E', players: [{ id: 'a', name: 'A', google_id: 'u1' }, { id: 'b', name: 'B' }], rounds: [], ...o });

test('stage follows rounds', () => {
  expect(eventStage(ev())).toBe('notstarted');
  const open = [{ player1_id: 'a', player2_id: 'b' }];
  expect(eventStage(ev({ rounds: [open], num_rounds: 1 }))).toBe('inprogress');
  expect(eventStage(ev({ rounds: [[{ ...open[0], winner_id: 'a' }]], num_rounds: 1 }))).toBe('completed');
  expect(eventStage(ev({ rounds: [[{ ...open[0], winner_id: 'a', stage: 'bracket' }]] }))).toBe('completed');
  expect(eventStage(ev({ rounds: [open], status: 'finished' }))).toBe('completed');
});

test('my match is the unreported one in the latest round', () => {
  const m = { player1_id: 'b', player2_id: 'a' };
  expect(myMatch(ev({ rounds: [[m]] }), 'u1')).toBe(m);
  expect(myMatch(ev({ rounds: [[{ ...m, winner_id: 'a' }]] }), 'u1')).toBeUndefined();
  expect(myMatch(ev({ rounds: [[m]] }), 'someone-else')).toBeUndefined();
});

test('labels and scores', () => {
  expect([1, 2, 4, 8].map(bracketRoundName)).toEqual(['Finals', 'Semifinals', 'Quarterfinals', 'Top 16']);
  const m = { player1_id: 'a', player2_id: 'b', winner_id: 'b', result: '2-1-0', table: 3 };
  expect([seatGames(m, 'b'), seatGames(m, 'a')]).toEqual([2, 1]);
  expect(tableHeading(ev({ table_labels: { '3': 'Back' } }), m)).toBe('Table 3 · Back');
  expect(tableHeading(ev({ tables_enabled: true }), { ...m, table: null })).toBe('Table TBD');
});

test('in-progress events pin to the top, order otherwise kept', () => {
  const open = [{ player1_id: 'a', player2_id: 'b' }];
  const list = [ev({ id: 'x' }), ev({ id: 'live', rounds: [open], num_rounds: 1 }), ev({ id: 'y' })];
  expect(pinInProgress(list).map((r) => [r.e.id, r.live])).toEqual([['live', true], ['x', false], ['y', false]]);
});

test('resultOptions flips scores to player1 perspective and gates intentional draws', () => {
  const m = { player1_id: 'a', player2_id: 'b' };
  const e = { id: 'x', name: 'x', players: [{ id: 'a', name: 'Ann' }, { id: 'b', name: 'Bo' }], rounds: [[m]], best_of: 3 };
  const o = resultOptions(e, m);
  expect(o.find((x) => x.label === 'Bo wins 2–1')).toMatchObject({ winner_id: 'b', result: '1-2' });
  expect(o.find((x) => x.label === 'Bo wins 1–0–1')).toMatchObject({ result: '0-1-1' });
  expect(o.some((x) => x.result === '0-0-3')).toBe(false);
  expect(resultOptions({ ...e, advanced: true }, m).some((x) => x.result === '0-0-3')).toBe(true);
  expect(resultOptions({ ...e, best_of: 1 }, m).map((x) => x.result)).toEqual(['1-0', '0-1', 'draw']);
});
