const mockStore: Record<string, string> = {};
jest.mock('expo-secure-store', () => ({
  getItemAsync: async (k: string) => mockStore[k] ?? null,
  setItemAsync: async (k: string, v: string) => { mockStore[k] = v; },
  deleteItemAsync: async (k: string) => { delete mockStore[k]; },
}));
import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import { DeleteAccount } from './DeleteAccount';

beforeEach(() => { mockStore['cparty.token'] = 'tok'; });
const ok = { status: 200, ok: true, json: async () => ({ ok: true }) };

test('Delete stays disabled until DELETE is typed; success signs out and clears the token', async () => {
  global.fetch = jest.fn().mockResolvedValue(ok) as any;
  const onDone = jest.fn();
  await render(<DeleteAccount onDone={onDone} />);
  const btn = () => screen.getByRole('button', { name: 'Delete my account' });

  await fireEvent.changeText(screen.getByLabelText('Type DELETE to confirm'), 'delete');
  expect(btn()).toBeDisabled();
  await fireEvent.changeText(screen.getByLabelText('Type DELETE to confirm'), 'DELETE');
  expect(btn()).toBeEnabled();

  await fireEvent.press(btn());
  await waitFor(() => expect(onDone).toHaveBeenCalled());
  const [url, init] = (fetch as jest.Mock).mock.calls[0];
  expect(url).toBe('/api/account');
  expect(init.method).toBe('DELETE');
  expect(JSON.parse(init.body)).toEqual({ confirm: 'DELETE' });
  expect((fetch as jest.Mock).mock.calls[1][0]).toBe('/api/auth/logout');
  expect(mockStore['cparty.token']).toBeUndefined();
});

test('a blocked deletion shows the API reason and keeps the user signed in', async () => {
  global.fetch = jest.fn().mockResolvedValue(
    { status: 400, ok: false, json: async () => ({ error: "You're the only admin. Add another admin first." }) }) as any;
  const onDone = jest.fn();
  await render(<DeleteAccount onDone={onDone} />);
  await fireEvent.changeText(screen.getByLabelText('Type DELETE to confirm'), 'DELETE');
  await fireEvent.press(screen.getByRole('button', { name: 'Delete my account' }));

  await screen.findByText("You're the only admin. Add another admin first.");
  expect(onDone).not.toHaveBeenCalled();
  expect(fetch).toHaveBeenCalledTimes(1);
  expect(mockStore['cparty.token']).toBe('tok');
});
