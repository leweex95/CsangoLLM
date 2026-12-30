import { copyFile, mkdir, readFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { validateHistory } from './monitor.js';
import { validatePartitions } from './partitions.js';
const here = dirname(fileURLToPath(import.meta.url));
const out = resolve(process.argv[2] ?? join(here, 'dist'));
for (const [file, kind] of [['runs.json', 'real'], ['fixture.json', 'fixture']]) {
  validateHistory(JSON.parse(await readFile(join(here, file), 'utf8')), kind);
}
for (const [file, kind] of [['partitions.json', 'real'], ['partitions-fixture.json', 'fixture']]) {
  const data = JSON.parse(await readFile(join(here, file), 'utf8'));
  if (data !== null) validatePartitions(data, kind);
}
await mkdir(out, { recursive: true });
for (const file of ['index.html', 'style.css', 'app.js', 'monitor.js', 'runs.json', 'fixture.json', 'partitions.html', 'partitions.css', 'partitions.js', 'partitions-app.js', 'partitions.json', 'partitions-fixture.json', 'runtime.js', 'runtime-app.js']) {
  await copyFile(join(here, file), join(out, file));
}

// The usage view can be added independently of the runtime monitor.
for (const file of ['usage.js', 'usage.json']) {
  try {
    await copyFile(join(here, file), join(out, file));
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
  }
}
