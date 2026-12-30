// Aggregate run usage only. No examples, identifiers or predictions are accepted.
const keys = ['schema_version', 'kind', 'generated_at', 'train_available', 'train_consumed',
  'validation_evaluated', 'validation_components', 'test_evaluated', 'test_accessed',
  'labels', 'evaluation'];
const count = n => Number.isSafeInteger(n) && n >= 0;

export function validateUsage(r) {
  if (!r || typeof r !== 'object' || Object.keys(r).length !== keys.length
    || !keys.every(k => Object.hasOwn(r, k)) || r.schema_version !== '1.0.0' || r.kind !== 'real'
    || typeof r.generated_at !== 'string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(r.generated_at)
    || !['train_available', 'train_consumed', 'validation_evaluated', 'validation_components',
      'test_evaluated'].every(k => count(r[k]))
    || r.train_consumed > r.train_available || r.test_evaluated !== 0 || r.test_accessed !== false
    || r.labels !== 'weak' || r.evaluation !== 'synthetic_source_proxy')
    throw new Error('Invalid usage receipt');
  return r;
}

export function renderUsage(r) {
  if (r === null) return '';
  validateUsage(r);
  return '<h2>Run data usage</h2><p class="muted">Recorded local experiment · ' +
    r.generated_at + '</p><div class="partition-row"><span>Train consumed</span><b>' +
    r.train_consumed + ' / ' + r.train_available + ' prepared</b></div>' +
    '<div class="partition-row"><span>Validation proxy</span><b>' + r.validation_evaluated +
    ' examples · ' + r.validation_components + ' component(s)</b></div>' +
    '<div class="partition-row"><span>Sealed test</span><b>0 evaluated</b></div>' +
    '<p class="muted">Training labels are weak. Validation inputs are generated locally.</p>';
}

if (typeof document !== 'undefined') {
  const section = document.querySelector('#run-usage');
  if (section) fetch('./usage.json').then(r => {
    if (!r.ok) throw new Error('Unavailable');
    return r.json();
  }).then(data => {
    const html = renderUsage(data);
    if (html) { section.innerHTML = html; section.hidden = false; }
  }).catch(() => { section.textContent = 'Run usage receipt unavailable.'; section.hidden = false; });
}

