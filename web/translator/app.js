import { createClient, MAX_LENGTH } from './client.js';

const params = new URLSearchParams(location.search);
const mock = params.get('provider') === 'mock';
const available = mock || params.has('api') || ['localhost', '127.0.0.1'].includes(location.hostname);
const translate = createClient({ baseUrl: params.get('api') || '', mock, timeoutMs: 120000 });
const el = id => document.getElementById(id);
let busy = false;
let result = '';
el('mode').hidden = !mock;

function update() {
  const length = el('source').value.length;
  el('count').textContent = length + ' / ' + MAX_LENGTH;
  el('submit').disabled = !available || busy || !el('source').value.trim() || length > MAX_LENGTH;
  if (!available) el('status').textContent = 'Translation requires the local model service.';
}
function clearResult() {
  result = '';
  el('output').textContent = 'Translation will appear here.';
  el('meta').textContent = '';
  el('copy').disabled = true;
  el('status').textContent = '';
}
el('source').addEventListener('input', () => { clearResult(); update(); });
el('sample').addEventListener('click', () => {
  el('source').value = 'Ma a könyvtárba megyek.';
  clearResult(); update(); el('source').focus();
});
el('form').addEventListener('submit', async event => {
  event.preventDefault();
  if (busy || el('submit').disabled) return;
  const input = el('source').value;
  busy = true;
  el('source').disabled = el('sample').disabled = true;
  clearResult(); update();
  el('status').textContent = 'Translating…';
  try {
    const data = await translate(input);
    result = data.translation;
    el('output').textContent = result;
    el('meta').textContent = data.model_id + ' · ' + data.model_version + ' · ' + data.latency_ms + ' ms';
    el('status').textContent = data.notice;
    el('copy').disabled = false;
  } catch (error) {
    el('status').textContent = 'Translation failed: ' + error.message;
  } finally {
    busy = false;
    el('source').disabled = el('sample').disabled = false;
    update();
  }
});
el('copy').addEventListener('click', async () => {
  if (!result) return;
  try {
    await navigator.clipboard.writeText(result);
    el('status').textContent = 'Output copied.';
  } catch {
    el('status').textContent = 'Copy unavailable. Select the output to copy it manually.';
  }
});
update();
