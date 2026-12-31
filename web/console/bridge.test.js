import test from 'node:test';
import assert from 'node:assert/strict';

test('remote pairing uses authenticated loopback requests and clears on disconnect', async () => {
  const values = new Map(), calls = [];
  globalThis.location = {hostname: 'leweex95.github.io'};
  globalThis.sessionStorage = {
    getItem: key => values.get(key) || null,
    setItem: (key, value) => values.set(key, value),
    removeItem: key => values.delete(key)
  };
  globalThis.fetch = async (url, options) => {
    calls.push({url, options});
    return {ok: true, json: async () => ({configured: true})};
  };
  const bridge = await import('./bridge.js?remote');
  await assert.rejects(bridge.request('/api/status'));
  await assert.rejects(bridge.connect(''));
  await bridge.connect('secret');
  assert.equal(bridge.savedPairing(), 'secret');
  assert.equal(calls[0].url, 'http://127.0.0.1:18770/api/status');
  assert.equal(calls[0].options.headers['X-Console-Token'], 'secret');
  assert.equal(calls[0].options.credentials, 'omit');
  assert.equal(calls[0].options.redirect, 'error');
  await bridge.request('/api/atlas/save', {changes: []});
  assert.equal(calls[1].options.method, 'POST');
  assert.equal(calls[1].options.headers['Content-Type'], 'application/json');
  await assert.rejects(bridge.request('https://example.com/'));
  bridge.disconnect();
  assert.equal(bridge.savedPairing(), '');
  await assert.rejects(bridge.request('/api/status'));
});

test('failed pairing clears the token', async () => {
  globalThis.location = {hostname: 'leweex95.github.io'};
  globalThis.sessionStorage = {removeItem() {}};
  globalThis.fetch = async () => ({ok: false, status: 403});
  const bridge = await import('./bridge.js?denied');
  await assert.rejects(bridge.connect('wrong'), /Connection failed/);
  await assert.rejects(bridge.request('/api/status'));
});

test('local connection obtains the same-origin session', async () => {
  const calls = [];
  globalThis.location = {hostname: '127.0.0.1'};
  globalThis.fetch = async (url, options) => {
    calls.push({url, options});
    return {ok: true, json: async () => url === '/api/session' ? {token: 'local'} : {}};
  };
  const bridge = await import('./bridge.js?local');
  await bridge.connect();
  assert.equal(calls[0].url, '/api/session');
  assert.equal(calls[1].url, '/api/status');
  assert.equal(bridge.localPairing(), 'local');
});
