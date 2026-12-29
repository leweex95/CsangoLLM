import test from 'node:test';
import assert from 'node:assert/strict';
import { createClient, MAX_LENGTH } from './client.js';
const response = { translation: 'fixture', model_id: 'test', model_version: '1',
  latency_ms: 4, notice: 'Synthetic fixture' };

test('mock is explicit and validates input', async () => {
  const translate = createClient({ mock: true });
  await assert.rejects(translate(' '));
  await assert.rejects(translate('a'.repeat(MAX_LENGTH + 1)));
  assert.equal((await translate('sample')).model_id, 'mock');
});
test('posts contract to configured endpoint', async () => {
  const translate = createClient({ baseUrl: '/api/', fetchImpl: async (url, options) => {
    assert.equal(url, '/api/translate');
    assert.deepEqual(JSON.parse(options.body), { text: 'sample' });
    return { ok: true, json: async () => response };
  } });
  assert.deepEqual(await translate('sample'), response);
});
test('structured error and invalid response', async () => {
  const fail = createClient({ fetchImpl: async () => ({ ok: false,
    json: async () => ({ code: 'busy', message: 'Try later', retryable: true }) }) });
  await assert.rejects(fail('sample'), e => e.code === 'busy' && e.retryable);
  const invalid = createClient({ fetchImpl: async () => ({ ok: true, json: async () => ({}) }) });
  await assert.rejects(invalid('sample'), e => e.code === 'invalid_response');
});
test('timeout aborts request', async () => {
  const translate = createClient({ timeoutMs: 5, fetchImpl: (_, { signal }) =>
    new Promise((resolve, reject) => signal.addEventListener('abort', () => reject(new Error()))) });
  await assert.rejects(translate('sample'), e => e.code === 'timeout');
});
