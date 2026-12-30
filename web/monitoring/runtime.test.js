import test from 'node:test';
import assert from 'node:assert/strict';
import { renderRuntime, runtimeState, validateRuntime } from './runtime.js';

const sample = { schema_version: 1, generated_at: '2026-12-30T15:10:00.123+00:00',
  request_count: 10, failure_count: 1, mean_latency_ms: 125.5, status: 'ok' };
const now = Date.parse(sample.generated_at);
test('accepts producer UTC format and displays cumulative metrics', () => {
  assert.equal(runtimeState(sample, now), 'live');
  const html = renderRuntime(sample, now, true);
  assert.match(html, /Synthetic example/);
  assert.match(html, /10.0%/);
  assert.match(html, /125.5 ms/);
});
test('stale, stopped, degraded and clock mismatch are visible', () => {
  assert.equal(runtimeState(sample, now + 60001), 'stale');
  assert.equal(runtimeState({ ...sample, status: 'stopped' }, now), 'stopped');
  assert.equal(runtimeState({ ...sample, status: 'degraded' }, now), 'degraded');
  assert.equal(runtimeState(sample, now - 31000), 'clock mismatch');
});
test('rejects private fields and invalid counters', () => {
  assert.throws(() => validateRuntime({ ...sample, prompt: 'private' }));
  assert.throws(() => validateRuntime({ ...sample, failure_count: 11 }));
  assert.throws(() => validateRuntime({ ...sample, mean_latency_ms: -1 }));
  assert.throws(() => validateRuntime({ ...sample, generated_at: 'yesterday' }));
  assert.match(renderRuntime({ ...sample, request_count: 0, failure_count: 0,
    mean_latency_ms: null }, now), /—/);
});
