// Loopback requests are explicit and credentials never leave browser memory.
const local = ['127.0.0.1', 'localhost'].includes(location.hostname);
const base = local ? '' : 'http://127.0.0.1:18770';
let token = '';
const storageKey = 'csango-console-pairing';
const paths = new Set(['/api/status', '/api/profile', '/api/atlas', '/api/prelabels',
  '/api/lexical-matcher', '/api/lexical-matcher/save',
  '/api/atlas/save', '/api/training-settings', '/api/train', '/api/datasets/release-annotations']);
export const isLocal = local;
export async function health() {
  const response = await fetch(base + '/api/health', {
    cache: 'no-store', credentials: 'omit', redirect: 'error', referrerPolicy: 'no-referrer',
    signal: AbortSignal.timeout(4000)
  });
  if (!response.ok) throw Error('Local console unavailable.');
  return response.json();
}
export function savedPairing() {
  try { return sessionStorage.getItem(storageKey) || ''; } catch { return ''; }
}
export function localPairing() { return local ? token : ''; }
export function disconnect() {
  token = '';
  try { sessionStorage.removeItem(storageKey); } catch { /* Storage may be disabled. */ }
}
export async function connect(value) {
  if (!local && !value?.trim()) throw Error('Enter the local console token.');
  token = value?.trim() || '';
  try {
    if (local) {
      const response = await fetch('/api/session', {cache: 'no-store', redirect: 'error'});
      if (!response.ok) throw Error();
      token = (await response.json()).token;
    }
    if (typeof token !== 'string' || !token) throw Error();
    const status = await request('/api/status');
    if (!local) {
      try { sessionStorage.setItem(storageKey, token); } catch { /* Pairing remains in memory. */ }
    }
    return status;
  } catch {
    disconnect();
    throw Error('Connection failed. Check the local console and pairing token.');
  }
}
export async function request(path, body) {
  if (!paths.has(path) || !token) throw Error('Connect to the local console first.');
  let response;
  try {
    response = await fetch(base + path, {
      method: body === undefined ? 'GET' : 'POST',
      headers: {'X-Console-Token': token, ...(body === undefined ? {} : {'Content-Type': 'application/json'})},
      ...(body === undefined ? {} : {body: JSON.stringify(body)}),
      cache: 'no-store', credentials: 'omit', redirect: 'error', referrerPolicy: 'no-referrer'
    });
  } catch {
    throw Error('Local console unreachable or browser access denied.');
  }
  if (!response.ok) throw Error(response.status === 401 || response.status === 403
    ? 'Console access denied. Reconnect with the current token.' : 'The local request was rejected.');
  return response.json();
}
