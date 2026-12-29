import { spawnSync } from 'node:child_process';
import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';

const [out, api] = process.argv.slice(2);
if (!out || !api) throw new Error('Usage: node deploy/build-static.mjs <output> <api-url>');
const url = new URL(api);
if (url.username || url.password || url.search || url.hash ||
    !(url.protocol === 'https:' || (url.protocol === 'http:' &&
      ['localhost', '127.0.0.1'].includes(url.hostname)))) {
  throw new Error('Use HTTPS or a loopback HTTP API URL without credentials or query.');
}
const build = spawnSync(process.execPath, ['web/translator/build.mjs', out], { stdio: 'inherit' });
if (build.status !== 0) throw new Error('Frontend build failed.');
const app = join(out, 'app.js');
const original = await readFile(app, 'utf8');
const needle = "createClient({ baseUrl: params.get('api') || '', mock })";
if (!original.includes(needle)) throw new Error('Frontend client configuration changed.');
await writeFile(app, original.replace(needle,
  `createClient({ baseUrl: params.get('api') || ${JSON.stringify(url.href.replace(/\/$/, ''))}, mock, timeoutMs: 180000 })`));
