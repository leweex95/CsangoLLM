// Local Chrome integration check. Run after building the translator.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { mkdtemp, mkdir, readFile, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join, extname } from 'node:path';

const chrome = process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe';
const build = process.argv[2] || 'artifacts/translator-build';
const shots = process.argv[3] || 'artifacts/f01-screenshots';
const files = new Set(['index.html', 'style.css', 'app.js', 'client.js']);
const types = { '.html': 'text/html', '.css': 'text/css', '.js': 'text/javascript' };
const server = createServer(async (req, res) => {
  const path = new URL(req.url, 'http://localhost').pathname;
  if (path === '/test-api/translate' && req.method === 'POST') {
    let body = '';
    for await (const chunk of req) body += chunk;
    const { text } = JSON.parse(body);
    await new Promise(resolve => setTimeout(resolve, 400));
    res.setHeader('Content-Type', 'application/json');
    if (text === 'error') {
      res.writeHead(503);
      res.end(JSON.stringify({ code: 'busy', message: 'Test service busy', retryable: true }));
    } else {
      res.end(JSON.stringify({ translation: 'API test fixture', model_id: 'test',
        model_version: 'fixture', latency_ms: 400, notice: 'Test fixture only' }));
    }
    return;
  }
  const name = path === '/' ? 'index.html' : path.slice(1);
  if (!files.has(name)) { res.writeHead(404).end(); return; }
  try {
    res.setHeader('Content-Type', types[extname(name)]);
    res.end(await readFile(join(build, name)));
  } catch { res.writeHead(404).end(); }
});
await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
const origin = 'http://127.0.0.1:' + server.address().port;
const profile = await mkdtemp(join(tmpdir(), 'csango-browser-'));
const child = spawn(chrome, ['--headless=new', '--disable-gpu', '--no-first-run',
  '--no-default-browser-check', '--remote-debugging-port=0', '--user-data-dir=' + profile,
  'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const closed = new Promise(resolve => child.once('close', resolve));
let socket;
try {
  const endpoint = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('Chrome startup timed out')), 15000);
    child.once('error', error => { clearTimeout(timer); reject(error); });
    child.once('exit', () => { clearTimeout(timer); reject(new Error('Chrome exited')); });
    let diagnostic = '';
    child.stderr.on('data', chunk => {
      diagnostic = (diagnostic + String(chunk)).slice(-2000);
      const match = String(chunk).match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (match) { clearTimeout(timer); resolve(match[1]); }
    });
    child.once('exit', () => { if (diagnostic) console.error(diagnostic); });
  });
  console.log('Chrome connected');
  const debug = new URL(endpoint);
  const pages = await (await fetch('http://' + debug.host + '/json/list')).json();
  socket = new WebSocket(pages.find(page => page.type === 'page').webSocketDebuggerUrl);
  await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject; });
  console.log('Page socket connected');
  let id = 0;
  const pending = new Map();
  socket.onmessage = event => {
    const msg = JSON.parse(event.data);
    if (!pending.has(msg.id)) return;
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    if (msg.error) reject(new Error(msg.error.message)); else resolve(msg.result);
  };
  const send = (method, params = {}) => new Promise((resolve, reject) => {
    const key = ++id;
    pending.set(key, { resolve, reject });
    socket.send(JSON.stringify({ id: key, method, params }));
  });
  const evaluate = async expression => {
    const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.text);
    return r.result.value;
  };
  const waitFor = async expression => {
    for (let i = 0; i < 100; i++) {
      if (await evaluate(expression)) return;
      await new Promise(resolve => setTimeout(resolve, 100));
    }
    throw new Error('Timed out waiting for ' + expression);
  };
  const navigate = async query => {
    await send('Page.navigate', { url: origin + '/' + query });
    await waitFor("document.readyState === 'complete' && document.querySelector('#submit')?.disabled");
  };
  const shot = async name => {
    const { data } = await send('Page.captureScreenshot', { format: 'png' });
    await writeFile(join(shots, name + '.png'), Buffer.from(data, 'base64'));
  };
  await mkdir(shots, { recursive: true });
  await send('Page.enable');
  for (const [name, width, height] of [['desktop', 1280, 800], ['mobile', 390, 844]]) {
    await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
    await navigate('?provider=mock');
    await evaluate("document.querySelector('#sample').click()");
    await evaluate("document.querySelector('#submit').click()");
    assert.equal(await evaluate("document.querySelector('#status').textContent"), 'Translating…');
    await waitFor("document.querySelector('#output').textContent.includes('Illustrative mock')");
    assert.equal(await evaluate("!document.querySelector('#mode').hidden"), true);
    const layout = await evaluate("({width: document.documentElement.scrollWidth, client: document.documentElement.clientWidth, columns: getComputedStyle(document.querySelector('.panels')).gridTemplateColumns.split(' ').length})");
    assert.equal(layout.width, layout.client);
    assert.equal(await evaluate("document.querySelector('h1').textContent"), 'Hungarian to Northern Csángó');
    assert.equal(layout.columns, name === 'desktop' ? 2 : 1);
    await shot(name);
  }
  await navigate('?api=/test-api');
  assert.equal(await evaluate("document.querySelector('#mode').hidden"), true);
  await evaluate("document.querySelector('#sample').click(); document.querySelector('#submit').click()");
  assert.equal(await evaluate("document.querySelector('#status').textContent"), 'Translating…');
  await waitFor("document.querySelector('#output').textContent === 'API test fixture'");
  await evaluate("document.querySelector('#source').value = 'error'; document.querySelector('#source').dispatchEvent(new Event('input')); document.querySelector('#submit').click()");
  await waitFor("document.querySelector('#status').textContent.includes('Test service busy')");
  console.log('Desktop and mobile rendering, mock, loading, API success and error passed.');
} finally {
  socket?.close();
  child.kill();
  server.close();
  await closed;
  await rm(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
}
