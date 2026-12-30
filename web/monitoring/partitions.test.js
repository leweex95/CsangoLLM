import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { renderPartitions, validatePartitions } from './partitions.js';
const fixture = JSON.parse(await readFile(new URL('./partitions-fixture.json', import.meta.url), 'utf8'));

test('partition views show counts and sealed test status', () => {
  for (const split of ['train', 'validation', 'test']) {
    const html = renderPartitions(fixture, 'fixture', split, 'origins');
    assert.match(html, new RegExp(split + ' distribution'));
    assert.match(html, /Quarantined records/);
  }
  assert.match(renderPartitions(fixture, 'fixture', 'test'), /aggregate statistics only/);
  assert.match(renderPartitions(null, 'real'), /No dataset receipt/);
});
test('rejects private examples, inconsistent counts and wrong modes', () => {
  const privateData = structuredClone(fixture);
  privateData.splits.test.examples = ['private'];
  assert.throws(() => validatePartitions(privateData, 'fixture'));
  const mismatched = structuredClone(fixture);
  mismatched.splits.train.lengths['1-3']++;
  assert.throws(() => validatePartitions(mismatched, 'fixture'));
  assert.throws(() => validatePartitions(fixture, 'real'));
  assert.throws(() => renderPartitions(fixture, 'fixture', 'unknown'));
});
test('rejects arbitrary text fields and unsafe identifiers', () => {
  const unsafe = structuredClone(fixture);
  unsafe.dataset_version = '<script>';
  assert.throws(() => validatePartitions(unsafe, 'fixture'));
  const extra = structuredClone(fixture);
  extra.source_text = 'private';
  assert.throws(() => validatePartitions(extra, 'fixture'));
});


test('source-only receipts distinguish candidates and unavailable dimensions', () => {
  const receipt = {
    schema_version: '1.1.0', kind: 'real', basis: 'source_candidates', dataset_version: 'b07-source-v2',
    manifest_sha256: 'a'.repeat(64), generated_at: '2026-12-30T12:00:00Z',
    isolation: 'verified', source_count: 12, quarantined: 2,
    splits: Object.fromEntries([['train', 6], ['validation', 2], ['test', 2]]
      .map(([k, count]) => [k, { count, lengths: null, origins: null }]))
  };
  assert.match(renderPartitions(receipt, 'real', 'test'), /unavailable/);
  assert.match(renderPartitions(receipt, 'real'), /do not represent translated training pairs/);
  assert.match(renderPartitions(receipt, 'real', 'test'), /aggregate statistics only/);
  receipt.splits.test.count++;
  assert.throws(() => validatePartitions(receipt, 'real'));
});
