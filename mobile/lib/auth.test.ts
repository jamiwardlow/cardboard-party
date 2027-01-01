const mockStore = new Map<string, string>();
jest.mock('expo-secure-store', () => ({
  AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY: 0,
  getItemAsync: async (k: string) => mockStore.get(k) ?? null,
  setItemAsync: async (k: string, v: string) => void mockStore.set(k, v),
  deleteItemAsync: async (k: string) => void mockStore.delete(k),
}));

// Fresh module per test: the token is cached in module state.
let auth: typeof import('./auth');
beforeEach(() => {
  mockStore.clear();
  jest.resetModules();
  auth = require('./auth');
});
const mock = (status: number) =>
  (global.fetch = jest.fn().mockResolvedValue({ status, ok: status < 400, json: async () => ({}) }) as any);

test('attaches the stored token as a Bearer header', async () => {
  mockStore.set('cparty.token', 'tok');
  mock(200);
  await auth.apiFetch('https://x/api/events');
  expect(fetch).toHaveBeenCalledWith('https://x/api/events', { headers: { Authorization: 'Bearer tok' } });
});

test('sends no Authorization header when signed out', async () => {
  mock(200);
  await auth.apiFetch('https://x/api/events');
  expect(fetch).toHaveBeenCalledWith('https://x/api/events', {});
});

test('401 clears the token and returns to sign-in', async () => {
  mockStore.set('cparty.token', 'tok');
  const onUnauthorized = jest.fn();
  auth.setOnUnauthorized(onUnauthorized);
  mock(401);
  await auth.apiFetch('https://x/auth/me');
  expect(mockStore.has('cparty.token')).toBe(false);
  expect(await auth.loadToken()).toBeNull();
  expect(onUnauthorized).toHaveBeenCalled();
});

test('requireSignIn opens the sign-in sheet only when signed out', async () => {
  const router = { push: jest.fn() };
  await auth.loadToken();
  expect(auth.requireSignIn(router)).toBe(false);
  expect(router.push).toHaveBeenCalledWith('/sign-in');

  jest.resetModules();
  mockStore.set('cparty.token', 'tok');
  auth = require('./auth');
  await auth.loadToken();
  router.push.mockClear();
  expect(auth.requireSignIn(router)).toBe(true);
  expect(router.push).not.toHaveBeenCalled();
});

test('signOut revokes this device token and clears it', async () => {
  mockStore.set('cparty.token', 'tok');
  mock(200);
  await auth.signOut('https://x');
  expect(fetch).toHaveBeenCalledWith('https://x/api/auth/logout', { method: 'POST', headers: { Authorization: 'Bearer tok' } });
  expect(mockStore.has('cparty.token')).toBe(false);
});
