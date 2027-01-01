jest.mock('expo-secure-store', () => ({ getItemAsync: async () => null, setItemAsync: async () => {}, deleteItemAsync: async () => {} }));
import { fetchEvent, fetchEvents } from './api';

const mock = (status: number, body: unknown = {}) =>
  (global.fetch = jest.fn().mockResolvedValue({ status, ok: status < 400, json: async () => body }) as any);

test('returns the event on 200', async () => {
  mock(200, { id: 'a', name: 'Friday' });
  expect(await fetchEvent('a', 'https://x')).toEqual({ id: 'a', name: 'Friday' });
  expect(fetch).toHaveBeenCalledWith('https://x/api/events/a', {});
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

describe('base URL', () => {
  const saved = process.env.EXPO_PUBLIC_API_URL;
  afterEach(() => { process.env.EXPO_PUBLIC_API_URL = saved; });
  test('fetchEvents reads EXPO_PUBLIC_API_URL', async () => {
    process.env.EXPO_PUBLIC_API_URL = 'https://env.example';
    mock(200, []);
    await fetchEvents();
    expect(fetch).toHaveBeenCalledWith('https://env.example/api/events', {});
  });
  test('fetchEvent reads EXPO_PUBLIC_API_URL', async () => {
    process.env.EXPO_PUBLIC_API_URL = 'https://env.example';
    mock(200, { id: 'a', name: 'x' });
    await fetchEvent('a');
    expect(fetch).toHaveBeenCalledWith('https://env.example/api/events/a', {});
  });
  test('fetchEvents throws on server error', async () => {
    mock(500);
    await expect(fetchEvents('https://x')).rejects.toThrow('API 500');
  });
});
