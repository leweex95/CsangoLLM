import assert from 'node:assert/strict';
import test from 'node:test';
import { loopbackOrigin, residentBytes } from './smoke-local-adapter.mjs';

test('only loopback HTTP origins are accepted', () => {
  assert.equal(loopbackOrigin('http://127.0.0.1:8000'), 'http://127.0.0.1:8000');
  for (const value of ['https://localhost:8000', 'http://example.org', 'http://localhost/x'])
    assert.throws(() => loopbackOrigin(value));
});

test('server memory measurement rejects invalid PIDs', () => {
  assert.throws(() => residentBytes(-1));
  if (process.platform === 'linux') assert.ok(residentBytes(process.pid) > 0);
});
