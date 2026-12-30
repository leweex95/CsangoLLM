import { copyFile, mkdir, readFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { validateHistory } from './monitor.js';
import { validatePartitions } from './partitions.js';
import { validateUsage } from './usage.js';
import { validateContinuous } from './continuous.js';
const here = dirname(fileURLToPath(import.meta.url));
const out = resolve(process.argv[2] ?? join(here, 'dist'));
for (const [file, kind] of [['runs.json', 'real'], ['fixture.json', 'fixture']]) {
  validateHistory(JSON.parse(await readFile(join(here, file), 'utf8')), kind);
}
for (const [file, kind] of [['partitions.json', 'real'], ['partitions-fixture.json', 'fixture']]) {
  const data = JSON.parse(await readFile(join(here, file), 'utf8'));
  if (data !== null) validatePartitions(data, kind);
}
const usage = JSON.parse(await readFile(join(here, 'usage.json'), 'utf8'));
if (usage !== null) validateUsage(usage);
for (const file of ['continuous.json', 'continuous-fixture.json']) {
  const data = JSON.parse(await readFile(join(here, file), 'utf8'));
  if (data !== null) validateContinuous(data);
}
await mkdir(out, { recursive: true });
for (const file of ['index.html', 'style.css', 'app.js', 'monitor.js', 'runs.json', 'fixture.json', 'partitions.html', 'partitions.css', 'partitions.js', 'partitions-app.js', 'partitions.json', 'partitions-fixture.json', 'runtime.js', 'runtime-app.js', 'usage.js', 'usage.json', 'continuous.html', 'continuous.js', 'continuous-app.js', 'continuous.json', 'continuous-fixture.json']) {
  await copyFile(join(here, file), join(out, file));
}
