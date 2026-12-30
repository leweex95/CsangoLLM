import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { render, validate } from './dashboard.js';

const fixture = JSON.parse(await readFile(new URL('./fixture.json', import.meta.url), 'utf8'));

test('fixture renders negative delta, failed and unrun models without private config', () => {
  const html = render(fixture, 'fixture');
  assert.match(html, /Fixture mode/);
  assert.match(html, /-3<\/td>/);
  assert.match(html, /failed/);
  assert.match(html, /unrun/);
  assert.match(html, /Exploratory modern/);
  assert.doesNotMatch(html, /MOCK_ONLY|mock-base/);
});

test('empty production and zero denominators have no fabricated scores', () => {
  const html = render({ mode: 'production', runs: [] }, 'production');
  assert.match(html, /Unavailable/);
  assert.doesNotMatch(html, /Fixture mode/);
  const copy = structuredClone(fixture);
  copy.runs = [copy.runs[3]];
  assert.doesNotMatch(render(copy, 'fixture'), />30<\/td>/);
});

test('different benchmark versions cannot produce a delta', () => {
  const copy = structuredClone(fixture);
  copy.runs[1].summary.dataset_version = 'different';
  assert.doesNotMatch(render(copy, 'fixture'), /-3<\/td>/);
});

test('rejects private sample payloads, duplicate runs and mode confusion', () => {
  const copy = structuredClone(fixture);
  copy.runs[0].summary.predictions = ['private'];
  assert.throws(() => validate(copy, 'fixture'));
  const duplicate = structuredClone(fixture);
  duplicate.runs.push(duplicate.runs[0]);
  assert.throws(() => validate(duplicate, 'fixture'));
  assert.throws(() => validate(fixture, 'production'));
});
