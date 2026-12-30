// Render only aggregate receipts. No source, reference or prediction fields.
const fields = ['schema_version', 'generated_at', 'run_id', 'run_kind', 'model_id',
  'dataset_version', 'split', 'manifest_sha256', 'model_config_sha256', 'sample_count', 'failures', 'latency_ms', 'metrics', 'deltas', 'alerts'];
const metricNames = ['chrF++', 'TER', 'lexical_f1', 'exact_match'];
const operationalNames = ['failure_rate', 'latency_ms'];
const object = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const exact = (v, keys) => object(v) && Object.keys(v).length === keys.length && keys.every(k => Object.hasOwn(v, k));
const id = v => typeof v === 'string' && /^[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}$/.test(v);
const sha = v => typeof v === 'string' && /^[0-9a-f]{64}$/.test(v);
const count = v => Number.isSafeInteger(v) && v >= 0;
const finite = v => typeof v === 'number' && Number.isFinite(v);
const metricMap = v => object(v) && Object.keys(v).every(k => metricNames.includes(k) && finite(v[k]));

export function validateReceipt(r, kind) {
  if (!exact(r, fields) || r.schema_version !== '1.0.0' || r.run_kind !== kind
      || !['fixture', 'real'].includes(kind) || !id(r.run_id) || !id(r.model_id)
      || !id(r.dataset_version) || !sha(r.manifest_sha256) || !sha(r.model_config_sha256) || r.split !== 'validation'
      || typeof r.generated_at !== 'string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(r.generated_at)
      || !Number.isFinite(Date.parse(r.generated_at)) || new Date(r.generated_at).toISOString().replace('.000Z', 'Z') !== r.generated_at || !count(r.sample_count) || !r.sample_count
      || !count(r.failures) || r.failures > r.sample_count || !finite(r.latency_ms) || r.latency_ms < 0
      || !metricMap(r.metrics) || !Object.keys(r.metrics).length
      || !object(r.deltas) || !Object.entries(r.deltas).every(([k, v]) => [...metricNames, ...operationalNames].includes(k) && finite(v))
      || !Object.entries(r.metrics).every(([k, v]) => v >= 0 && (k === 'TER' || v <= (k === 'chrF++' ? 100 : 1)))
      || !Object.keys(r.deltas).every(k => operationalNames.includes(k) || Object.hasOwn(r.metrics, k)) || !Array.isArray(r.alerts)
      || !r.alerts.every(a => exact(a, ['metric', 'severity', 'code'])
        && [...metricNames, ...operationalNames].includes(a.metric) && a.severity === 'warning'
        && a.code === 'regression')) throw new Error('Invalid aggregate receipt');
  return r;
}

export function validateHistory(history, kind) {
  if (!Array.isArray(history)) throw new Error('Invalid history');
  const seen = new Set();
  for (const r of history) {
    validateReceipt(r, kind);
    if (seen.has(r.run_id)) throw new Error('Duplicate run');
    seen.add(r.run_id);
  }
  return [...history].sort((a, b) => Date.parse(a.generated_at) - Date.parse(b.generated_at));
}

const esc = v => String(v).replace(/[&<>"']/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
const fmt = v => Number(v.toFixed(2)).toString();
const signed = v => (v > 0 ? '+' : '') + fmt(v);

export function trend(history, metric = 'chrF++') {
  const points = history.filter(r => finite(r.metrics[metric]));
  if (!points.length) return '<p>No comparable measurements.</p>';
  const values = points.map(r => r.metrics[metric]);
  const min = Math.min(...values), max = Math.max(...values);
  const coords = values.map((v, i) => [20 + i * 560 / Math.max(1, values.length - 1),
    max === min ? 80 : 140 - (v - min) / (max - min) * 120]);
  const line = coords.map(([x, y]) => `${x},${y}`).join(' ');
  const dots = coords.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="4"/>`).join('');
  return `<svg viewBox="0 0 600 160" role="img" aria-label="${esc(metric)} trend, ${esc(values.map(fmt).join(', '))}">
    <path d="M20 140 H580" class="axis"/><polyline points="${line}"/>${dots}</svg>
    <p class="muted">${esc(metric)} · ${points.length} runs · range ${fmt(min)}–${fmt(max)}</p>`;
}

function cohort(r) {
  return JSON.stringify([r.model_id, r.dataset_version, r.split, r.manifest_sha256, r.model_config_sha256, r.sample_count, Object.keys(r.metrics).sort()]);
}
export function groups(history) {
  return [...new Set(history.map(cohort))];
}

export function render(history, kind, group) {
  const rows = validateHistory(history, kind);
  const selected = group ?? groups(rows).at(-1);
  const subset = rows.filter(r => cohort(r) === selected);
  if (!subset.length) return '<p class="empty">No aggregate runs available.</p>';
  const latest = subset.at(-1);
  const alerts = latest.alerts.length ? latest.alerts.map(a => `<li>${esc(a.severity)} · ${esc(a.metric)} · ${esc(a.code)}</li>`).join('')
    : '<li>No alerts reported</li>';
  const body = [...subset].reverse().map(r => `<tr><td>${esc(r.generated_at)}</td><td>${esc(r.run_id)}</td>
    <td>${r.sample_count}</td><td>${r.failures}</td><td>${fmt(r.latency_ms)} ms</td>
    <td>${finite(r.metrics['chrF++']) ? fmt(r.metrics['chrF++']) : '—'}</td>
    <td>${finite(r.deltas['chrF++']) ? signed(r.deltas['chrF++']) : '—'}</td></tr>`).join('');
  return `<div class="cards"><article><span>Latest chrF++</span><strong>${finite(latest.metrics['chrF++']) ? fmt(latest.metrics['chrF++']) : '—'}</strong></article>
    <article><span>Failures</span><strong>${latest.failures} / ${latest.sample_count}</strong></article>
    <article><span>Mean latency</span><strong>${fmt(latest.latency_ms)} ms</strong></article></div>
    <section><h2>Quality trend</h2>${trend(subset)}</section><section><h2>Latest checks</h2><ul>${alerts}</ul></section>
    <section><h2>Run history</h2><div class="scroll"><table><thead><tr><th>UTC</th><th>Run</th><th>N</th><th>Failures</th><th>Latency</th><th>chrF++</th><th>Δ</th></tr></thead><tbody>${body}</tbody></table></div></section>`;
}
