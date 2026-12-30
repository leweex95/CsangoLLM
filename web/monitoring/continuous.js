// Only aggregate, schema-checked receipts are rendered.
const keys = ['schema_version', 'generated_at', 'dataset_version', 'decision', 'champion',
  'selected', 'validation_count', 'validation_groups', 'chrf_delta', 'latency_delta_ms',
  'retrain', 'health', 'release', 'rollback', 'reference_origin'];
const hash = v => typeof v === 'string' && /^[a-f0-9]{64}$/.test(v);
const optionalHash = v => v === null || hash(v);
const number = v => v === null || (typeof v === 'number' && Number.isFinite(v));
const count = v => Number.isSafeInteger(v) && v > 0;

export function validateContinuous(r) {
  if (!r || typeof r !== 'object' || Object.keys(r).length !== keys.length
    || !keys.every(k => Object.hasOwn(r, k)) || r.schema_version !== 1
    || typeof r.generated_at !== 'string'
    || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(r.generated_at)
    || !Number.isFinite(Date.parse(r.generated_at))
    || typeof r.dataset_version !== 'string' || !/^v\d+\.\d+\.\d+$/.test(r.dataset_version)
    || !['promote_local', 'retain_champion'].includes(r.decision) || !hash(r.champion)
    || !optionalHash(r.selected) || (r.decision === 'promote_local') !== (r.selected !== null)
    || !count(r.validation_count) || !count(r.validation_groups)
    || r.validation_groups > r.validation_count || !number(r.chrf_delta)
    || !number(r.latency_delta_ms) || typeof r.retrain !== 'boolean'
    || !['active', 'failed', 'unchanged', 'unavailable'].includes(r.health)
    || !optionalHash(r.release) || !optionalHash(r.rollback) || r.reference_origin !== 'weak')
    throw new Error('Invalid continuous improvement receipt');
  return r;
}

export function renderContinuous(receipt, now = Date.now()) {
  if (receipt === null) return '<p>No recorded improvement decisions yet.</p>';
  const r = validateContinuous(receipt);
  const stale = now - Date.parse(r.generated_at) > 86400000;
  const metric = (v, suffix) => v === null ? '—' : Number(v.toFixed(2)) + suffix;
  const short = v => v ? v.slice(0, 12) : '—';
  return '<p class="badge">' + (stale ? 'Stale receipt · ' : 'Recorded · ') + r.generated_at + '</p>'
    + '<div class="cards"><article><span>Decision</span><strong>'
    + (r.decision === 'promote_local' ? 'Promote locally' : 'Retain champion')
    + '</strong></article><article><span>Quality change · chrF++</span><strong>'
    + metric(r.chrf_delta, '') + '</strong></article><article><span>Latency change</span><strong>'
    + metric(r.latency_delta_ms, ' ms') + '</strong></article></div>'
    + '<section><h2>Release context</h2><p>Dataset ' + r.dataset_version + ' · '
    + r.validation_count + ' validation pairs · ' + r.validation_groups + ' groups</p>'
    + '<p>Retraining ' + (r.retrain ? 'triggered' : 'not triggered') + ' · Health ' + r.health + '</p>'
    + '<p>Release ' + short(r.release) + ' · Rollback ' + short(r.rollback) + '</p>'
    + '<p class="muted">Weak references. Local decisions require separate authorization for public release.</p></section>';
}
