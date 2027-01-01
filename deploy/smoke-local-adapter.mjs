// Exercise the real frontend client against an already-running loopback API.
// The receipt contains generated text and must remain private.
import { execFileSync } from 'node:child_process';
import { readFileSync, writeFileSync } from 'node:fs';
import { performance } from 'node:perf_hooks';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createClient } from '../web/translator/client.js';

export function residentBytes(pid) {
  if (!Number.isSafeInteger(pid) || pid < 1) throw new Error('Invalid server PID');
  if (process.platform === 'linux') {
    const status = readFileSync(`/proc/${pid}/status`, 'utf8');
    const match = status.match(/^VmRSS:\s+(\d+)\s+kB$/m);
    if (!match) throw new Error('Server RSS unavailable');
    return Number(match[1]) * 1024;
  }
  if (process.platform === 'win32') {
    return Number(execFileSync('powershell.exe', ['-NoProfile', '-NonInteractive', '-Command',
      `(Get-Process -Id ${pid} -ErrorAction Stop).WorkingSet64`], { encoding: 'utf8' }).trim());
  }
  throw new Error('Server RSS measurement unsupported');
}

export function loopbackOrigin(value) {
  const url = new URL(value);
  if (url.protocol !== 'http:' || !['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname)
      || url.username || url.password || url.pathname !== '/' || url.search || url.hash)
    throw new Error('An HTTP loopback origin is required');
  return url.origin;
}

export async function smoke(origin, pid, expectedModel, expectedVersion) {
  const baseUrl = loopbackOrigin(origin);
  if (expectedModel !== 'Qwen/Qwen3-1.7B'
      || !/^70d244cc86ccca08cf5af4e1e306ecf908b1ad5e\+[a-f0-9]{12}$/.test(expectedVersion))
    throw new Error('Expected the pinned 1.7B adapter identity');
  const localFetch = (url, options) => fetch(url, { ...options, redirect: 'error' });
  const response = await localFetch(baseUrl + '/health');
  if (!response.ok) throw new Error('Health request failed');
  const health = await response.json();
  if (health.status !== 'ok' || health.model_id !== expectedModel
      || health.model_version !== expectedVersion || /mock/i.test(expectedModel))
    throw new Error('Unexpected or unhealthy model');
  const translate = createClient({ baseUrl, fetchImpl: localFetch, timeoutMs: 120000 });
  const records = [];
  for (const text of ['Jó reggelt kívánok!', 'Hol van a vasútállomás?', 'Ma esik az eső.']) {
    const before = residentBytes(pid);
    const started = performance.now();
    let result = null, failure = null;
    try {
      result = await translate(text);
      if (result.model_id !== expectedModel || result.model_version !== expectedVersion)
        throw new Error('Model identity changed');
      if (!result.notice.startsWith('Experimental translation.'))
        throw new Error('Expected experimental real-provider response');
    } catch (error) {
      failure = error.code || error.message;
    }
    records.push({ source: text, result, failure, latency_ms: performance.now() - started,
      server_rss_before_bytes: before, server_rss_after_bytes: residentBytes(pid) });
  }
  return { kind: 'experimental_local_adapter_smoke_private', model: expectedModel,
    version: expectedVersion, records, failures: records.filter(r => r.failure).length };
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  const [origin, pid, model, version, output] = process.argv.slice(2);
  if (!output || !model || !version) throw new Error('Expected origin PID model version private-output');
  const receipt = await smoke(origin, Number(pid), model, version);
  writeFileSync(output, JSON.stringify(receipt, null, 2) + '\n', { flag: 'wx', mode: 0o600 });
  process.exitCode = receipt.failures ? 1 : 0;
}
