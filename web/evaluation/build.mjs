import { copyFile, mkdir, readFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { validate } from './dashboard.js';

const here = dirname(fileURLToPath(import.meta.url));
const out = resolve(process.argv[2] ?? join(here, 'dist'));
for (const [file, mode] of [['summaries.json', 'production'], ['fixture.json', 'fixture']]) {
  validate(JSON.parse(await readFile(join(here, file), 'utf8')), mode);
}
await mkdir(out, { recursive: true });
for (const file of ['index.html', 'app.js', 'dashboard.js', 'style.css',
  'summaries.json', 'fixture.json']) {
  await copyFile(join(here, file), join(out, file));
}
