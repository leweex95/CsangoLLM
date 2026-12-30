// Aggregate-only evaluation view. Model configuration and limitations are never rendered.
const roles = { base: 'Base', authentic_only: 'Authentic-only', mixed: 'Mixed', gpt: 'GPT' };
const strata = { authentic: 'Authentic', exploratory_modern: 'Exploratory modern' };
const metricNames = { 'chrF++': 'chrF++', TER: 'TER', lexical_f1: 'Lexical F1',
  semantic_mean: 'Semantic rubric', exact_match: 'Exact match' };
const summaryKeys = ['schema_version', 'run_id', 'dataset_version', 'split', 'model_config',
  'metrics', 'latency_ms', 'limitations'];

function keys(value, allowed) {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
    && Object.keys(value).length === allowed.length && allowed.every(k => Object.hasOwn(value, k));
}
function string(value) { return typeof value === 'string' && value.trim().length > 0; }
function count(value) { return Number.isSafeInteger(value) && value >= 0; }
function validateSummary(s) {
  if (!keys(s, summaryKeys) || s.schema_version !== '1.0.0'
      || ![s.run_id, s.dataset_version, s.model_config].every(string)
      || !/^[a-zA-Z0-9._-]{1,80}$/.test(s.dataset_version)
      || !['train', 'validation', 'test'].includes(s.split)
      || !Number.isFinite(s.latency_ms) || s.latency_ms < 0
      || !Array.isArray(s.limitations) || !s.limitations.every(string)
      || !Array.isArray(s.metrics)) return false;
  const seen = new Set();
  return s.metrics.every(m => {
    if (!keys(m, ['metric', 'score', 'denominator']) || !string(m.metric)
        || !Number.isFinite(m.score) || !count(m.denominator) || seen.has(m.metric)) return false;
    seen.add(m.metric);
    return true;
  });
}

export function validate(data, expectedMode) {
  if (!keys(data, ['mode', 'runs']) || data.mode !== expectedMode
      || !['fixture', 'production'].includes(data.mode) || !Array.isArray(data.runs)) {
    throw new Error('Invalid aggregate envelope');
  }
  const seen = new Set();
  for (const r of data.runs) {
    if (!keys(r, ['role', 'stratum', 'status', 'summary', 'train_count', 'synthetic_count'])
        || !Object.hasOwn(roles, r.role) || !Object.hasOwn(strata, r.stratum)
        || !['measured', 'failed', 'unrun'].includes(r.status)
        || ![r.train_count, r.synthetic_count].every(v => v === null || count(v))
        || (r.status === 'measured' ? !validateSummary(r.summary) : r.summary !== null)) {
      throw new Error('Invalid aggregate run');
    }
    const key = r.stratum + ':' + r.role;
    if (seen.has(key)) throw new Error('Duplicate model and stratum');
    seen.add(key);
  }
  return data;
}

function metric(run, name) {
  if (!run || run.status !== 'measured') return null;
  return run.summary.metrics.find(m => m.metric === name && m.denominator > 0) ?? null;
}
function number(value) { return Number(value.toFixed(2)).toString(); }
function escape(value) {
  return String(value).replace(/[&<>"']/g, c => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[c]);
}
function cell(value) { return '<td>' + escape(value ?? 'Unavailable') + '</td>'; }

export function render(data, expectedMode) {
  validate(data, expectedMode);
  const sections = Object.entries(strata).map(([stratum, title]) => {
    const runs = data.runs.filter(r => r.stratum === stratum);
    const base = runs.find(r => r.role === 'base');
    const baseScore = metric(base, 'chrF++');
    const rows = Object.entries(roles).map(([role, label]) => {
      const run = runs.find(r => r.role === role);
      const primary = metric(run, 'chrF++');
      const comparable = primary && baseScore && role !== 'base'
        && run.summary.dataset_version === base.summary.dataset_version
        && run.summary.split === base.summary.split
        && primary.denominator === baseScore.denominator;
      const delta = comparable ? primary.score - baseScore.score : null;
      const measured = run?.status === 'measured' && primary !== null;
      const details = Object.keys(metricNames).slice(1).map(name => {
        const m = metric(run, name);
        return m ? metricNames[name] + ' ' + number(m.score) : null;
      }).filter(Boolean).join(' · ');
      return '<tr><th scope="row">' + escape(label) + '</th>'
        + cell(run?.status ?? 'unrun')
        + cell(primary ? number(primary.score) : null)
        + cell(delta === null ? null : (delta > 0 ? '+' : '') + number(delta))
        + cell(details || null)
        + cell(measured ? number(run.summary.latency_ms) + ' ms' : null)
        + cell(primary?.denominator ?? null)
        + cell(measured ? run.summary.dataset_version + ' / ' + run.summary.split : null)
        + cell(run?.train_count ?? null) + cell(run?.synthetic_count ?? null) + '</tr>';
    }).join('');
    return '<section><h2>' + escape(title) + '</h2><div class="scroll"><table>'
      + '<thead><tr><th>Model</th><th>Status</th><th>chrF++</th><th>Δ vs base</th>'
      + '<th>Other checks</th><th>Latency</th><th>N</th><th>Benchmark</th>'
      + '<th>Train N</th><th>Synthetic N</th></tr></thead><tbody>'
      + rows + '</tbody></table></div></section>';
  }).join('');
  return (data.mode === 'fixture' ? '<p class="badge">Fixture mode · simulated measurements</p>'
    : '<p class="badge">Published aggregate results</p>') + sections
    + '<p>Automatic scores cannot establish native authenticity. Modern results are exploratory. '
    + 'Deltas require matching benchmark version, split and sample count. '
    + 'A missing value indicates an unavailable or unmeasured result.</p>';
}
