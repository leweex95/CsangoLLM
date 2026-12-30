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
