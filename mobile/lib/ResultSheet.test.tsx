jest.mock('expo-secure-store', () => ({ getItemAsync: async () => null, setItemAsync: async () => {}, deleteItemAsync: async () => {} }));
import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import { ResultSheet } from './ResultSheet';
import type { EventDetail } from './eventView';

const m = { player1_id: 'a', player2_id: 'b', winner_id: null, result: null };
const e = {
  id: 'ev1', name: 'Friday', best_of: 3,
  players: [{ id: 'a', name: 'Ann' }, { id: 'b', name: 'Bo' }],
  rounds: [[{ player1_id: 'c', player2_id: 'd' }, m]],
} as EventDetail;

test('a failed report keeps the sheet and pick, and Retry resends it', async () => {
  global.fetch = jest.fn()
    .mockResolvedValueOnce({ status: 500, ok: false, json: async () => ({ error: 'Server hiccup' }) })
    .mockResolvedValueOnce({ status: 200, ok: true, json: async () => ({}) }) as any;
  const onDone = jest.fn();
  const onClose = jest.fn();
  await render(<ResultSheet e={e} m={m} onClose={onClose} onDone={onDone} />);

  await fireEvent.press(screen.getByText('Ann wins 2–1'));
  await fireEvent.press(screen.getByText('Submit'));

  await screen.findByText("Couldn't save: Server hiccup");
  expect(onDone).not.toHaveBeenCalled();
  expect(onClose).not.toHaveBeenCalled();
  expect(screen.getByRole('radio', { selected: true })).toHaveTextContent('Ann wins 2–1');

  await fireEvent.press(screen.getByText('Retry'));
  await waitFor(() => expect(onDone).toHaveBeenCalled());
  expect(fetch).toHaveBeenCalledTimes(2);
  const [url, init] = (fetch as jest.Mock).mock.calls[1];
  expect(url).toBe('/api/events/ev1/rounds/1/results');
  expect(JSON.parse(init.body)).toEqual({ match_index: 1, winner_id: 'a', result: '2-1' });
});
