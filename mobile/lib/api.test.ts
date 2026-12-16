import { fetchEvent } from './api';

const mock = (status: number, body: unknown = {}) =>
  (global.fetch = jest.fn().mockResolvedValue({ status, ok: status < 400, json: async () => body }) as any);

test('returns the event on 200', async () => {
  mock(200, { id: 'a', name: 'Friday' });
  expect(await fetchEvent('a', 'https://x')).toEqual({ id: 'a', name: 'Friday' });
  expect(fetch).toHaveBeenCalledWith('https://x/api/events/a');
});
test('null for unknown or hidden event', async () => {
  mock(404);
  expect(await fetchEvent('nope', 'https://x')).toBeNull();
  mock(403);
  expect(await fetchEvent('hidden', 'https://x')).toBeNull();
});
test('throws on server error', async () => {
  mock(500);
  await expect(fetchEvent('a', 'https://x')).rejects.toThrow('API 500');
});
