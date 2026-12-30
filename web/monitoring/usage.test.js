import test from 'node:test';
import assert from 'node:assert/strict';
import { renderUsage, validateUsage } from './usage.js';

const receipt = {
  schema_version: '1.0.0', kind: 'real', generated_at: '2026-12-30T12:00:00Z',
  train_available: 20, train_consumed: 10, validation_evaluated: 4,
  validation_components: 1, test_evaluated: 0, test_accessed: false,
  labels: 'weak', evaluation: 'synthetic_source_proxy',
};

test('usage shows only aggregate counts', () => {
  assert.equal(validateUsage(receipt), receipt);
  assert.match(renderUsage(receipt), /10 \/ 20/);
  assert.equal(renderUsage(null), '');
});
test('usage rejects test access and unexpected fields', () => {
  assert.throws(() => validateUsage({ ...receipt, test_accessed: true }));
  assert.throws(() => validateUsage({ ...receipt, text: 'private' }));
  assert.throws(() => validateUsage({ ...receipt, train_consumed: 21 }));
});
