// Runtime receipts contain aggregate counters only. No prompts or model outputs.
const keys = ['schema_version', 'generated_at', 'request_count', 'failure_count', 'mean_latency_ms', 'status'];
const count = n => Number.isSafeInteger(n) && n >= 0;
const timestamp = s => typeof s === 'string'
  && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|\+00:00)$/.test(s)
  && Number.isFinite(Date.parse(s));

export function validateRuntime(r) {
  if (!r || typeof r !== 'object' || Array.isArray(r) || Object.keys(r).length !== keys.length
    || !keys.every(k => Object.hasOwn(r, k)) || r.schema_version !== 1 || !timestamp(r.generated_at)
    || !count(r.request_count) || !count(r.failure_count) || r.failure_count > r.request_count
    || !(r.mean_latency_ms === null || (typeof r.mean_latency_ms === 'number'
      && Number.isFinite(r.mean_latency_ms) && r.mean_latency_ms >= 0))
    || !['ok', 'degraded', 'stopped'].includes(r.status)) throw new Error('Invalid runtime receipt');
  return r;
}

export function runtimeState(receipt, now = Date.now()) {
  const r = validateRuntime(receipt);
  const age = now - Date.parse(r.generated_at);
  if (age < -30000) return 'clock mismatch';
  if (r.status === 'stopped') return 'stopped';
  if (age > 60000) return 'stale';
  return r.status === 'degraded' ? 'degraded' : 'live';
}

export function renderRuntime(receipt, now = Date.now(), fixture = false) {
  const r = validateRuntime(receipt);
  const state = runtimeState(r, now);
  const failureRate = r.request_count ? (100 * r.failure_count / r.request_count).toFixed(1) + '%' : '—';
  const latency = r.mean_latency_ms === null ? '—' : r.mean_latency_ms.toFixed(1) + ' ms';
  return '<p class="badge runtime-' + state.replace(' ', '-') + '">' +
    (fixture ? 'Synthetic example · ' : '') + state + ' · ' + r.generated_at + '</p>' +
    '<div class="cards"><article><span>Requests since start</span><strong>' + r.request_count +
    '</strong></article><article><span>Failure rate</span><strong>' + failureRate +
    '</strong></article><article><span>Mean latency</span><strong>' + latency +
    '</strong></article></div>';
}
