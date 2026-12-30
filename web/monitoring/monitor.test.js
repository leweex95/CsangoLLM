import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import { groups, render, trend, validateHistory } from './monitor.js';

const fixture = JSON.parse(await readFile(new URL('./fixture.json', import.meta.url), 'utf8'));
test('fixture renders latest, negative delta and alert', () => {
  const html = render(fixture, 'fixture');
  assert.match(html, /40/);
  assert.match(html, /-3/);
  assert.match(html, /warning/);
  assert.match(html, /<svg/);
});
test('groups never mix datasets or splits', () => {
  const copy = structuredClone(fixture);
  copy[2].dataset_version = 'different';
  assert.equal(groups(copy).length, 2);
  assert.doesNotMatch(render(copy, 'fixture', groups(copy)[0]), /fixture-3/);
});
test('rejects private payloads, duplicate IDs and mode confusion', () => {
  assert.throws(() => validateHistory(fixture, 'real'));
  assert.throws(() => validateHistory([...fixture, fixture[0]], 'fixture'));
  const copy = structuredClone(fixture);
  copy[0].prediction = 'private';
  assert.throws(() => validateHistory(copy, 'fixture'));
});
test('empty history and flat trend are safe', () => {
  assert.match(render([], 'real'), /No aggregate runs/);
  assert.match(trend([fixture[0], fixture[0]]), /<svg/);
});
test('rejects sealed test receipts and renders operational regressions', () => {
  const copy = structuredClone(fixture);
  copy[2].split = 'test';
  assert.throws(() => validateHistory(copy, 'fixture'));
  copy[2].split = 'validation';
  copy[2].deltas.failure_rate = 0.1;
  copy[2].deltas.latency_ms = 120;
  copy[2].alerts.push({ metric: 'failure_rate', severity: 'warning', code: 'regression' });
  copy[2].alerts.push({ metric: 'latency_ms', severity: 'warning', code: 'regression' });
  assert.match(render(copy, 'fixture'), /failure_rate/);
  assert.match(render(copy, 'fixture'), /latency_ms/);
});
