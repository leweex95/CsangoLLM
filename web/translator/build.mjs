import { mkdir, copyFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import { join } from 'node:path';
const out = process.argv[2];
if (!out) throw new Error('Usage: node build.mjs <output-directory>');
await mkdir(out, { recursive: true });
for (const name of ['index.html', 'style.css', 'app.js', 'client.js'])
  await copyFile(fileURLToPath(new URL(name, import.meta.url)), join(out, name));
