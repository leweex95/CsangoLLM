import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { renderContinuous, validateContinuous } from './continuous.js';

const fixture = JSON.parse(await readFile(new URL('./continuous-fixture.json', import.meta.url)));
test('renders decisions and stale receipts', () => {
  assert.match(renderContinuous(fixture, Date.parse(fixture.generated_at) + 90000000), /Stale/);
  assert.match(renderContinuous(fixture), /Retain champion/);
  assert.match(renderContinuous(null), /No recorded/);
});
test('rejects private content and invalid identifiers', () => {
  assert.throws(() => validateContinuous({ ...fixture, source: 'private' }));
  assert.throws(() => validateContinuous({ ...fixture, champion: '<script>' }));
  assert.throws(() => validateContinuous({ ...fixture, dataset_version: '<script>' }));
});
