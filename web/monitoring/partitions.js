// Partition receipts contain counts only. There is deliberately no example-view API.
const splits = ['train', 'validation', 'test'];
const origins = ['attested', 'synthetic', 'mixed', 'unknown'];
const lengths = ['1-3', '4-10', '11-25', '26+'];
const exact = (v, keys) => v !== null && typeof v === 'object' && !Array.isArray(v)
  && Object.keys(v).length === keys.length && keys.every(k => Object.hasOwn(v, k));
const count = n => Number.isSafeInteger(n) && n >= 0;
const histogram = (v, keys, total) => exact(v, keys) && keys.every(k => count(v[k]))
  && keys.reduce((a, k) => a + v[k], 0) === total;
const iso = s => typeof s === 'string' && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(s)
  && Number.isFinite(Date.parse(s)) && new Date(s).toISOString().replace('.000Z', 'Z') === s;

export function validatePartitions(r, kind) {
  if (r?.schema_version === '1.1.0') {
    if (!exact(r, ['schema_version', 'kind', 'basis', 'dataset_version', 'manifest_sha256',
      'generated_at', 'isolation', 'source_count', 'quarantined', 'splits'])
      || r.kind !== kind || !['real', 'fixture'].includes(kind) || r.basis !== 'source_candidates'
      || typeof r.dataset_version !== 'string' || !/^[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}$/.test(r.dataset_version)
      || typeof r.manifest_sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(r.manifest_sha256)
      || !iso(r.generated_at) || !['verified', 'failed', 'unverified'].includes(r.isolation)
      || !count(r.source_count) || !count(r.quarantined) || !exact(r.splits, splits))
      throw new Error('Invalid source receipt');
    for (const split of splits) {
      const s = r.splits[split];
      if (!exact(s, ['count', 'origins', 'lengths']) || !count(s.count)
        || s.origins !== null || s.lengths !== null) throw new Error('Invalid source summary');
    }
    if (splits.reduce((n, k) => n + r.splits[k].count, r.quarantined) !== r.source_count)
      throw new Error('Source counts differ');
    return r;
  }
  if (!exact(r, ['schema_version', 'kind', 'dataset_version', 'manifest_sha256', 'generated_at',
    'isolation', 'quarantined', 'splits']) || r.schema_version !== '1.0.0'
    || !['real', 'fixture'].includes(kind) || r.kind !== kind
    || typeof r.dataset_version !== 'string' || !/^v[0-9]+(?:\.[0-9]+){0,3}$/.test(r.dataset_version)
    || typeof r.manifest_sha256 !== 'string' || !/^[a-f0-9]{64}$/.test(r.manifest_sha256)
    || !iso(r.generated_at) || !['verified', 'failed', 'unverified'].includes(r.isolation)
    || !count(r.quarantined) || !exact(r.splits, splits)) throw new Error('Invalid partition receipt');
  for (const split of splits) {
    const s = r.splits[split];
    if (!exact(s, ['count', 'origins', 'lengths']) || !count(s.count)
      || !histogram(s.origins, origins, s.count) || !histogram(s.lengths, lengths, s.count))
      throw new Error('Invalid partition summary');
  }
  return r;
}

const bar = (n, total) => total ? (100 * n / total).toFixed(2) : '0';
const chart = (values, keys, total) => keys.map(k =>
  '<div class="partition-row"><span>' + k + '</span><div class="track"><i style="width:' +
  bar(values[k], total) + '%"></i></div><b>' + values[k] + '</b></div>').join('');

export function renderPartitions(receipt, kind, selected = 'train', dimension = 'lengths') {
  if (receipt === null) return '<p class="empty">No dataset receipt recorded yet.</p>';
  const r = validatePartitions(receipt, kind);
  if (!splits.includes(selected) || !['lengths', 'origins'].includes(dimension))
    throw new Error('Invalid view');
  const total = splits.reduce((n, k) => n + r.splits[k].count, 0);
  const buttons = splits.map(k => '<button type="button" data-split="' + k + '" aria-pressed="' +
    (k === selected) + '">' + k + ' · ' + r.splits[k].count + '</button>').join('');
  const stack = splits.map(k => '<div class="segment ' + k + '" style="width:' +
    bar(r.splits[k].count, total) + '%" title="' + k + '"></div>').join('');
  const s = r.splits[selected];
  return '<section><h2>Partition overview</h2><p class="muted">' + r.dataset_version +
    ' · ' + total + (r.basis === 'source_candidates' ? ' source candidates after quarantine' : ' records') + ' · ' + r.generated_at + '</p><div class="stack" role="img" aria-label="Partition sizes">' +
    stack + '</div><div class="partition-tabs">' + buttons + '</div>' +
    (r.basis === 'source_candidates' ? '<p class="muted">Frozen source allocation: ' + r.source_count +
      ' before quarantine. These counts do not represent translated training pairs.</p>' : '') + '</section>' +
    '<section><h2>' + selected + ' distribution</h2>' +
    (selected === 'test' ? '<p class="badge">Sealed test · aggregate statistics only</p>' : '') +
    '<div class="partition-tabs">' + ['lengths', 'origins'].map(k =>
      '<button type="button" data-dimension="' + k + '" aria-pressed="' + (k === dimension) + '">' +
      (k === 'lengths' ? 'Word length' : 'Origin') + '</button>').join('') + '</div>' +
    (s[dimension] === null ? '<p class="muted">This dimension is unavailable in assignment metadata.</p>'
      : chart(s[dimension], dimension === 'lengths' ? lengths : origins, s.count)) + '</section>' +
    '<section><h2>Isolation</h2><p class="badge">Recorded status · ' + r.isolation +
    '</p><p class="muted">Quarantined records: ' + r.quarantined +
    '. Manifest SHA-256: <code>' + r.manifest_sha256 + '</code></p>' +
    '<p class="muted">This view contains no sentences or predictions. Isolation status is supplied by the dataset audit.</p></section>';
}
