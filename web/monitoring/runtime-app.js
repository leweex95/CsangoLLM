import { renderRuntime, validateRuntime } from './runtime.js';

const root = document.querySelector('#runtime-results');
const fixture = new URLSearchParams(location.search).get('fixture') === '1';
const local = ['localhost', '127.0.0.1', '[::1]'].includes(location.hostname);
let inFlight = false;
async function refresh() {
  if (inFlight) return;
  if (!fixture && !local) {
    root.textContent = 'Runtime telemetry is available on the local dashboard only.';
    return;
  }
  inFlight = true;
  try {
    let receipt;
    if (fixture) {
      receipt = { schema_version: 1, generated_at: new Date().toISOString(),
        request_count: 128, failure_count: 3, mean_latency_ms: 412.6, status: 'ok' };
    } else {
      const response = await fetch('./runtime.json', { cache: 'no-store', signal: AbortSignal.timeout(8000) });
      if (response.status === 404) {
        root.textContent = 'No runtime receipt yet. Start the local model server with telemetry enabled.';
        return;
      }
      if (!response.ok) throw new Error('Unavailable');
      receipt = await response.json();
    }
    validateRuntime(receipt);
    root.innerHTML = renderRuntime(receipt, Date.now(), fixture);
  } catch {
    root.textContent = 'Runtime receipt unavailable or invalid. Check the local server and receipt file.';
  } finally {
    inFlight = false;
  }
}
refresh();
setInterval(refresh, 15000);
