import * as Crypto from 'expo-crypto';
import * as Linking from 'expo-linking';
import * as SecureStore from 'expo-secure-store';
import * as WebBrowser from 'expo-web-browser';
import { useSyncExternalStore } from 'react';

// Bearer token from the one-time-code flow (#48). undefined = not read from the Keychain yet.
const KEY = 'cparty.token';
const OPTS = { keychainAccessible: SecureStore.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY };
const REDIRECT = 'cardboardparty://auth';

let token: string | null | undefined;
const listeners = new Set<() => void>();
let onUnauthorized = () => {};

function set(next: string | null) {
  token = next;
  listeners.forEach((l) => l());
}

export async function loadToken() {
  // An unreadable Keychain (e.g. a build without entitlements) means signed out, not a crash.
  if (token === undefined) set(await SecureStore.getItemAsync(KEY, OPTS).catch(() => null));
  return token ?? null;
}

async function save(next: string | null) {
  if (next) await SecureStore.setItemAsync(KEY, next, OPTS);
  else await SecureStore.deleteItemAsync(KEY, OPTS);
  set(next);
}

export const useToken = () => useSyncExternalStore(
  (l) => { listeners.add(l); return () => { listeners.delete(l); }; }, () => token);

// Root layout registers "show the sign-in sheet" here.
export const setOnUnauthorized = (fn: () => void) => { onUnauthorized = fn; };

// Every API call goes through this: attaches the bearer; a 401 drops the token and asks for sign-in.
export async function apiFetch(url: string, init: RequestInit = {}) {
  const t = await loadToken();
  const res = await fetch(url, t ? { ...init, headers: { ...init.headers, Authorization: `Bearer ${t}` } } : init);
  if (res.status === 401) {
    await save(null);
    onUnauthorized();
  }
  return res;
}

// The gate for register / report / My Events / Profile: true when signed in, else opens the sign-in sheet.
export function requireSignIn(router: { push: (href: '/sign-in') => void }) {
  if (token) return true;
  router.push('/sign-in');
  return false;
}

const b64url = (b64: string) => b64.replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');

export type Provider = 'google' | 'discord';

// PKCE round trip through the browser sheet; null when the user cancels, else code + verifier.
async function authorize(base: string, provider: Provider, extra = '') {
  const verifier = b64url(btoa(String.fromCharCode(...Crypto.getRandomBytes(32))));
  const challenge = b64url(await Crypto.digestStringAsync(
    Crypto.CryptoDigestAlgorithm.SHA256, verifier, { encoding: Crypto.CryptoEncoding.BASE64 }));
  const r = await WebBrowser.openAuthSessionAsync(
    `${base}/auth/app/login/${provider}?code_challenge=${challenge}${extra}`, REDIRECT);
  if (r.type !== 'success') return null;
  const code = Linking.parse(r.url).queryParams?.code;
  if (typeof code !== 'string') throw new Error('Sign-in failed');
  return JSON.stringify({ code, code_verifier: verifier });
}

const JSON_POST = { method: 'POST', headers: { 'Content-Type': 'application/json' } };

// Returns false when the user cancels the browser sheet.
export async function signIn(provider: Provider, base: string): Promise<boolean> {
  const body = await authorize(base, provider);
  if (!body) return false;
  const res = await fetch(`${base}/api/auth/token`, { ...JSON_POST, body });
  if (!res.ok) throw new Error('Sign-in failed');
  await save((await res.json()).token);
  return true;
}

// Links another provider into the signed-in account (link-start nonce). The token swap must carry
// the current bearer: the server only honours a link grant for the account that started it.
export async function linkAccount(provider: Provider, base: string): Promise<boolean> {
  const start = await apiFetch(`${base}/api/auth/link-start`, { method: 'POST' });
  if (!start.ok) throw new Error('Linking failed');
  const { link_nonce } = await start.json();
  const body = await authorize(base, provider, `&link_nonce=${encodeURIComponent(link_nonce)}`);
  if (!body) return false;
  const res = await apiFetch(`${base}/api/auth/token`, { ...JSON_POST, body });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error('Linking failed');
  await save(json.token);
  return true;
}

// Ends only this device's session; the local token goes even if the server can't be reached.
export async function signOut(base: string) {
  const t = await loadToken();
  if (t) await fetch(`${base}/api/auth/logout`, { method: 'POST', headers: { Authorization: `Bearer ${t}` } }).catch(() => {});
  await save(null);
}
