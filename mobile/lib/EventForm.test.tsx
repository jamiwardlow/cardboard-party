jest.mock('expo-secure-store', () => ({ getItemAsync: async () => null, setItemAsync: async () => {}, deleteItemAsync: async () => {} }));
import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import { EventForm, fieldForError } from './EventForm';
import type { EventDetail } from './eventView';

const e = {
  id: 'ev1', name: 'Friday', format: 'Draft', event_type: 'One-day', best_of: 3, structure: 'swiss',
  players: [], rounds: [[{ player1_id: 'a', player2_id: 'b' }]],
} as unknown as EventDetail;

test('edit sends only the changed field and shows a word-filter error under it', async () => {
  global.fetch = jest.fn().mockResolvedValue({
    status: 400, ok: false, json: async () => ({ error: "Event name contains a word that isn't allowed. Please choose different wording." }),
  }) as any;
  await render(<EventForm e={e} onClose={jest.fn()} onSaved={jest.fn()} />);
  await fireEvent.changeText(screen.getByLabelText('Name'), 'Saturday');
  await fireEvent.press(screen.getByText('Save'));
  await screen.findByText(/Event name contains a word/);
  expect(JSON.parse((global.fetch as jest.Mock).mock.calls[0][1].body)).toEqual({ name: 'Saturday' });
});

test('match format is locked once rounds are paired', async () => {
  await render(<EventForm e={e} onClose={jest.fn()} onSaved={jest.fn()} />);
  expect(screen.getByText('Locked once rounds are paired.')).toBeTruthy();
  expect(screen.getByRole('radio', { name: 'Best of 1' })).toBeDisabled();
});

test('create requires a name before calling the API', async () => {
  global.fetch = jest.fn() as any;
  await render(<EventForm onClose={jest.fn()} onSaved={jest.fn()} />);
  await fireEvent.press(screen.getByText('Create'));
  await screen.findByText('Event name is required');
  await waitFor(() => expect(global.fetch).not.toHaveBeenCalled());
});

test('server messages map to their field', () => {
  expect(fieldForError('Match format cannot be changed after rounds have been paired')).toBe('best_of');
  expect(fieldForError("Description contains a word that isn't allowed.")).toBe('description');
  expect(fieldForError('Something else')).toBeNull();
});
