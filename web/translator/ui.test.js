import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

test('form interaction and clipboard failure', async () => {
  const elements = new Map();
  function element(id) {
    if (!elements.has(id)) elements.set(id, { value: '', textContent: '', handlers: {},
      addEventListener(type, fn) { this.handlers[type] = fn; }, focus() {} });
    return elements.get(id);
  }
  globalThis.document = { getElementById: element };
  globalThis.location = { search: '?provider=mock' };
  Object.defineProperty(globalThis, 'navigator', { configurable: true,
    value: { clipboard: { writeText: async () => { throw new Error('denied'); } } } });
  await import('./app.js');
  assert.equal(element('submit').disabled, true);
  element('sample').handlers.click();
  assert.equal(element('submit').disabled, false);
  await element('form').handlers.submit({ preventDefault() {} });
  assert.match(element('output').textContent, /Illustrative mock/);
  assert.equal(element('copy').disabled, false);
  await element('copy').handlers.click();
  assert.match(element('status').textContent, /Copy unavailable/);
});
test('layout includes narrow viewport rule and accessible controls', async () => {
  const css = await readFile(new URL('./style.css', import.meta.url), 'utf8');
  const html = await readFile(new URL('./index.html', import.meta.url), 'utf8');
  assert.match(css, /@media \(max-width: 650px\).*grid-template-columns: 1fr/);
  assert.match(html, /label for="source"/);
  assert.match(html, /aria-live="polite"/);
});
