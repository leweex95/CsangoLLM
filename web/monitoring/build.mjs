import { copyFile, mkdir, readFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { validateHistory } from './monitor.js';
const here = dirname(fileURLToPath(import.meta.url));
const out = resolve(process.argv[2] ?? join(here, 'dist'));
for (const [file, kind] of [['runs.json', 'real'], ['fixture.json', 'fixture']]) {
  validateHistory(JSON.parse(await readFile(join(here, file), 'utf8')), kind);
}
await mkdir(out, { recursive: true });
for (const file of ['index.html', 'style.css', 'app.js', 'monitor.js', 'runs.json', 'fixture.json']) {
  await copyFile(join(here, file), join(out, file));
}
